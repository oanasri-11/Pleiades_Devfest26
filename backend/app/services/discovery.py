"""Discovery Map rule engine and mission operations.

Information coverage (UNKNOWN/REPORTED/VISITED/ASSESSED/STALE) is derived ONLY from evidence and is independent of
mission status, accessibility, communication observations and humanitarian needs. See ../DISCOVERY_MAP.md.
"""

from datetime import datetime, timedelta, timezone
import json
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.authz import ORG_ADMIN_ROLES, ORG_ASSESS_WRITE_ROLES, ORG_OPS_WRITE_ROLES, AuthContext
from app.core.errors import BadRequestError, BusinessRuleError, ConflictError, ForbiddenError, NotFoundError
from app.crud.base import transaction
from app.database.base import ensure_aware, utc_now
from app.models import Assignment, Availability, Incident, Mission, Report, User
from app.models.discovery import DiscoveryMission, DiscoveryObservation, DiscoveryZone
from app.models.enums import AssignmentStatus, MissionStatus, MissionType, VerificationStatus, VolunteerAvailabilityStatus
from app.models.mesh import MeshPacket
from app.services.audit import record_audit

# ---- Configurable rules (documented in DISCOVERY_MAP.md) -------------------------------------------------------------
CONFIG = {
    "stale_hours": 72,  # evidence older than this no longer counts as current
    "weights": {"population": 25, "exposure": 20, "gap": 25, "age": 15, "neighbor": 15},
    "high_at": 60,
    "medium_at": 35,
}
GAP_FACTOR = {"UNKNOWN": 1.0, "STALE": 0.7, "REPORTED": 0.5, "VISITED": 0.25, "ASSESSED": 0.0}
ACTIVE = ("pending", "assigned", "in_progress")
KINDS = ("request_origin", "collection", "visit", "assessment")
OUTCOMES = ("needs_confirmed", "no_urgent_needs_found", "partial", "inaccessible")
ACTIONS = {  # action -> (allowed from, new status, underlying Mission status)
    "assign": (("pending", "assigned"), "assigned", MissionStatus.ASSIGNED),
    "start": (("assigned",), "in_progress", MissionStatus.IN_PROGRESS),
    "complete": (("in_progress",), "completed", MissionStatus.COMPLETED),
    "cancel": (ACTIVE, "cancelled", MissionStatus.CANCELLED),
    "inaccessible": (("assigned", "in_progress"), "inaccessible", MissionStatus.FAILED),
}


def _iso(dt):
    return ensure_aware(dt).isoformat() if dt else None


def _fresh(dt, now):
    return dt is not None and (now - ensure_aware(dt)) <= timedelta(hours=CONFIG["stale_hours"])


def _coarse(v):  # ~1 km precision: map needs the area, not an exact civilian position
    return round(float(v), 2)


def _in_polygon(lat, lon, poly) -> bool:  # ray casting; poly = [[lat, lon], ...]
    inside, n = False, len(poly)
    for i in range(n):
        (y1, x1), (y2, x2) = poly[i], poly[(i + 1) % n]
        if (y1 > lat) != (y2 > lat) and lon < (x2 - x1) * (lat - y1) / (y2 - y1) + x1:
            inside = not inside
    return inside


def _in_zone(z: DiscoveryZone, lat, lon, margin=0.0):
    """Point-in-zone test. Zones with a polygon use the exact shape; plain rectangles use the bounding box (+margin)."""
    if not (z.min_lat - margin <= lat <= z.max_lat + margin and z.min_lon - margin <= lon <= z.max_lon + margin):
        return False
    return _in_polygon(lat, lon, z.polygon) if z.polygon else True


def _adjacent(a: DiscoveryZone, b: DiscoveryZone):
    return a.id != b.id and a.min_lat <= b.max_lat + 1e-9 and b.min_lat <= a.max_lat + 1e-9 and a.min_lon <= b.max_lon + 1e-9 and b.min_lon <= a.max_lon + 1e-9


def _max(*vals):
    vals = [ensure_aware(v) for v in vals if v is not None]
    return max(vals) if vals else None


# ---- Map computation -------------------------------------------------------------------------------------------------
def build_map(db: Session, incident: Incident) -> dict:
    now = utc_now()
    zones = db.scalars(select(DiscoveryZone).where(DiscoveryZone.incident_id == incident.id).order_by(DiscoveryZone.code)).all()
    obs_by = {z.id: [] for z in zones}
    for o in db.scalars(select(DiscoveryObservation).where(DiscoveryObservation.zone_id.in_([z.id for z in zones]))).all() if zones else []:
        obs_by[o.zone_id].append(o)
    missions = db.scalars(select(DiscoveryMission).where(DiscoveryMission.incident_id == incident.id).order_by(DiscoveryMission.created_at.desc())).all()
    users = {u.id: u.full_name for u in db.scalars(select(User).where(User.id.in_({m.assigned_user_id for m in missions if m.assigned_user_id}))).all()} if missions else {}
    reports = db.scalars(select(Report).where(Report.incident_id == incident.id, Report.latitude.is_not(None))).all()
    mesh = []
    for p in db.scalars(select(MeshPacket)).all():  # only coordinates are read; payload text is never exposed
        try:
            d = json.loads(p.plaintext)
            mesh.append((float(d["lat"]), float(d["lon"]), p.received_at))
        except (ValueError, KeyError, TypeError):
            continue

    infos = {}
    for z in zones:
        obs = obs_by[z.id]
        zr = [r for r in reports if _in_zone(z, float(r.latitude), float(r.longitude))]
        zm = [(la, lo, at) for la, lo, at in mesh if _in_zone(z, la, lo)]
        trusted = [o for o in obs if o.trusted]
        assessments = [o for o in trusted if o.kind == "assessment" and o.outcome != "inaccessible"]
        assessed_at = _max(*[o.observed_at for o in assessments])
        visited_at = _max(assessed_at, *[o.observed_at for o in trusted if o.kind in ("visit", "collection", "assessment")])
        origins = [o for o in obs if o.kind == "request_origin"]
        reported_at = _max(*[o.observed_at for o in origins], *[r.observed_at for r in zr], *[at for _, _, at in zm])
        if assessed_at:
            status = "ASSESSED" if _fresh(assessed_at, now) else "STALE"
        elif visited_at:
            status = "VISITED" if _fresh(visited_at, now) else "STALE"
        elif reported_at:
            status = "REPORTED" if _fresh(reported_at, now) else "STALE"
        else:
            status = "UNKNOWN"
        collections = [o for o in trusted if o.kind == "collection"]
        last_assessment = max(assessments, key=lambda o: ensure_aware(o.observed_at), default=None)
        verified_reports = [r for r in zr if r.verification_status == VerificationStatus.VERIFIED]
        origin_requests = sum(o.request_count for o in origins)
        infos[z.id] = dict(
            z=z, obs=obs, status=status, assessed_at=assessed_at, visited_at=visited_at, reported_at=reported_at,
            reports=zr, mesh=zm, verified_reports=verified_reports, origin_requests=origin_requests, collections=collections,
            last_assessment=last_assessment,
            last_sync=_max(*[o.recorded_at for o in obs]), pending=len(zr) - len(verified_reports) + origin_requests + len(zm),
        )

    zmissions = {}
    for m in missions:
        zmissions.setdefault(m.zone_id, []).append(m)

    out = []
    for z in zones:
        i = infos[z.id]
        neighbors = [infos[o.id] for o in zones if _adjacent(z, o)]
        pr = _priority(i, neighbors, now)
        mlist = zmissions.get(z.id, [])
        active = [m for m in mlist if m.status in ACTIVE]
        out.append({
            "id": str(z.id), "code": z.code, "name": z.name,
            "bbox": [z.min_lat, z.min_lon, z.max_lat, z.max_lon],
            "polygon": z.polygon or [[z.min_lat, z.min_lon], [z.min_lat, z.max_lon], [z.max_lat, z.max_lon], [z.max_lat, z.min_lon]],
            "status": i["status"], "blind_spot": i["status"] in ("UNKNOWN", "STALE"),
            "accessibility": z.accessibility, "population_estimate": z.population_estimate, "exposure": z.exposure,
            "priority": pr, "pending_requests": i["pending"],
            "last_report_at": _iso(i["reported_at"]), "last_collection_at": _iso(_max(*[o.observed_at for o in i["collections"]])),
            "last_visit_at": _iso(i["visited_at"]), "last_assessment_at": _iso(i["assessed_at"]), "last_sync_at": _iso(i["last_sync"]),
            "layers": {
                "A": {
                    "requests_received": i["origin_requests"] + len(i["reports"]) + len(i["mesh"]),
                    "origin_points": [{"lat": _coarse(la), "lon": _coarse(lo)} for la, lo, _ in i["mesh"]]
                    + [{"lat": _coarse(o.lat), "lon": _coarse(o.lon)} for o in i["obs"] if o.kind == "request_origin" and o.lat is not None],
                    "collection_points": [{"lat": _coarse(o.lat), "lon": _coarse(o.lon), "at": _iso(o.observed_at), "synced_at": _iso(o.recorded_at)} for o in i["collections"] if o.lat is not None],
                },
                "B": {
                    "visited": i["visited_at"] is not None, "assessed": i["assessed_at"] is not None,
                    "assessment_fresh": _fresh(i["assessed_at"], now), "inaccessible": z.accessibility == "inaccessible",
                    "last_assessment_outcome": i["last_assessment"].outcome if i["last_assessment"] else None,
                    "active_missions": len(active),
                },
                "C": {
                    "reported_requests": i["origin_requests"] + len(i["reports"]) + len(i["mesh"]),
                    "verified_needs": len(i["verified_reports"]) + (1 if i["last_assessment"] and i["last_assessment"].outcome == "needs_confirmed" else 0),
                    "pending_interventions": len(active),
                    "confirmed_deliveries": None,  # not derivable per zone with current data model (see DISCOVERY_MAP.md)
                },
            },
            "evidence": sorted(
                [{"kind": o.kind, "observed_at": _iso(o.observed_at), "synced_at": _iso(o.recorded_at), "fresh": _fresh(o.observed_at, now),
                  "source": "authorized field team" if o.trusted else "unverified report", "request_count": o.request_count, "outcome": o.outcome}
                 for o in i["obs"]] + [{"kind": "field_report", "observed_at": _iso(r.observed_at), "synced_at": _iso(r.recorded_at), "fresh": _fresh(r.observed_at, now),
                                        "source": "authorized field report" if r.verification_status == VerificationStatus.VERIFIED else "unverified report",
                                        "request_count": 1, "outcome": None} for r in i["reports"]],
                key=lambda e: e["observed_at"] or "", reverse=True)[:12],
            "missions": [_mission_dict(m, z, users) for m in mlist],
        })

    scored = [z for z in out if z["status"] != "ASSESSED"]
    stats = {
        "total_zones": len(out),
        "assessed_zones": sum(z["status"] == "ASSESSED" for z in out),
        "unknown_zones": sum(z["status"] == "UNKNOWN" for z in out),
        "stale_zones": sum(z["status"] == "STALE" for z in out),
        "high_priority_zones": sum(z["priority"]["level"] == "High" for z in scored),
        "active_missions": sum(m.status in ACTIVE for m in missions),
        "coverage_pct": round(100 * sum(z["status"] == "ASSESSED" for z in out) / len(out), 1) if out else 0.0,
        "coverage_definition": f"Zones in this incident's scope with a trusted field assessment younger than {CONFIG['stale_hours']} h, divided by all monitored zones. It is NOT the share of people rescued or needs fulfilled.",
    }
    zone_names = {z.id: z.name for z in zones}
    return {
        "incident": {"id": str(incident.id), "title": incident.title, "region_id": str(incident.region_id)},
        "config": CONFIG, "generated_at": _iso(now), "stats": stats, "zones": out,
        "ranking": [z["id"] for z in sorted(scored, key=lambda z: -z["priority"]["score"])],
        "missions": [_mission_dict(m, None, users, zone_names.get(m.zone_id)) for m in missions],
    }


def _priority(i: dict, neighbors: list[dict], now) -> dict:
    z, w = i["z"], CONFIG["weights"]
    missing, reasons, f = [], [], {}
    if z.population_estimate is None:
        f["population"] = 0.5; missing.append("population")
    else:
        f["population"] = 1.0 if z.population_estimate >= 2000 else 0.6 if z.population_estimate >= 500 else 0.3
        reasons.append(f"~{z.population_estimate} residents")
    if z.exposure is None:
        f["exposure"] = 0.5; missing.append("disaster exposure")
    else:
        f["exposure"] = {"high": 1.0, "medium": 0.6, "low": 0.2}.get(z.exposure, 0.5)
        reasons.append(f"{z.exposure} exposure")
    f["gap"] = GAP_FACTOR[i["status"]]
    reasons.append({"UNKNOWN": "no reliable information", "STALE": "information is outdated", "REPORTED": "reports but no field assessment",
                    "VISITED": "visited, not assessed", "ASSESSED": "recently assessed"}[i["status"]])
    if i["assessed_at"] is None:
        f["age"] = 1.0; reasons.append("never assessed")
    else:
        hours = (now - ensure_aware(i["assessed_at"])).total_seconds() / 3600
        f["age"] = min(1.0, hours / (2 * CONFIG["stale_hours"])); reasons.append(f"last assessed {int(hours)} h ago")
    informed = [n for n in neighbors if n["status"] != "UNKNOWN"]
    risky = [n for n in neighbors if n["verified_reports"] or (n["last_assessment"] and n["last_assessment"].outcome == "needs_confirmed")]
    if neighbors and not informed:
        f["neighbor"] = 0.5; missing.append("neighbouring-zone information")
    else:
        f["neighbor"] = min(1.0, len(risky) / 2)
        if risky:
            reasons.append(f"{len(risky)} neighbouring zone(s) with verified risk")
    score = round(100 * sum(w[k] * f[k] for k in w) / sum(w.values()))
    level = "High" if score >= CONFIG["high_at"] else "Medium" if score >= CONFIG["medium_at"] else "Low"
    why = "; ".join(reasons[:4]) + (f". Missing data (scored neutral, not zero): {', '.join(missing)}." if missing else ".")
    return {"level": level, "score": score, "explanation": why, "missing": missing,
            "note": "Information-gathering priority only, not confirmed humanitarian severity."}


def _mission_dict(m: DiscoveryMission, z, users, zone_name=None) -> dict:
    return {"id": str(m.id), "zone_id": str(m.zone_id), "zone_name": zone_name or (z.name if z else None), "mission_id": str(m.mission_id),
            "objective": m.objective, "status": m.status, "assigned_user_id": str(m.assigned_user_id) if m.assigned_user_id else None,
            "assigned_to": users.get(m.assigned_user_id), "created_at": _iso(m.created_at), "updated_at": _iso(m.updated_at)}


# ---- Mission operations ----------------------------------------------------------------------------------------------
def available_teams(db: Session, incident: Incident) -> list[dict]:
    rows = db.execute(select(User, Availability).join(Availability, Availability.user_id == User.id)
                      .where(Availability.availability_status == VolunteerAvailabilityStatus.AVAILABLE, User.is_active.is_(True))).all()
    return [{"user_id": str(u.id), "full_name": u.full_name} for u, _ in rows]


def create_mission(db: Session, auth: AuthContext, *, zone_id, objective: str, organization_id=None, assigned_user_id=None, allow_duplicate=False) -> dict:
    zone = db.get(DiscoveryZone, zone_id)
    inc = db.get(Incident, zone.incident_id) if zone else None
    if zone is None or inc is None or not auth.can_read_incident(inc):
        raise NotFoundError("Zone")
    org_id = auth.resolve_target_organization_id(organization_id, roles=ORG_OPS_WRITE_ROLES, region_id=inc.region_id)
    active = db.scalars(select(DiscoveryMission).where(DiscoveryMission.zone_id == zone.id, DiscoveryMission.status.in_(ACTIVE))).first()
    if active:
        if not allow_duplicate:
            raise ConflictError(code="DUPLICATE_ACTIVE_DISCOVERY_MISSION", detail="This zone already has an active discovery mission")
        if not auth.has_org_role(org_id, ORG_ADMIN_ROLES, region_id=inc.region_id):
            raise ForbiddenError(detail="Only an organization admin may authorize a duplicate discovery mission")
    if assigned_user_id and db.get(User, assigned_user_id) is None:
        raise NotFoundError("User")
    with transaction(db):
        base = Mission(incident_id=inc.id, organization_id=org_id, region_id=inc.region_id, title=f"Discovery: {zone.name}"[:255],
                       code=f"DSC-{uuid.uuid4().hex[:8]}", mission_type=MissionType.ASSESSMENT)
        db.add(base); db.flush()
        dm = DiscoveryMission(zone_id=zone.id, incident_id=inc.id, organization_id=org_id, mission_id=base.id, objective=objective.strip(),
                              status="pending", created_by_id=auth.user.id)
        db.add(dm); db.flush()
        if assigned_user_id:
            _assign(db, dm, base, assigned_user_id, auth.user.id)
        record_audit(db, action="discovery.mission.create", change_code="DISCOVERY_MISSION_CREATED", entity_domain="discovery_mission",
                     entity_id=dm.id, organization_id=org_id, actor_user_id=auth.user.id, reason=f"zone {zone.code}")
    return _mdict(db, dm)


def _mdict(db: Session, dm: DiscoveryMission) -> dict:
    user = db.get(User, dm.assigned_user_id) if dm.assigned_user_id else None
    return _mission_dict(dm, db.get(DiscoveryZone, dm.zone_id), {dm.assigned_user_id: user.full_name} if user else {})


def _assign(db, dm, base, user_id, offered_by):
    dm.assigned_user_id, dm.status, base.status = user_id, "assigned", MissionStatus.ASSIGNED
    ex = db.scalars(select(Assignment).where(Assignment.mission_id == base.id, Assignment.user_id == user_id)).first()
    if ex is None:
        db.add(Assignment(mission_id=base.id, user_id=user_id, role_in_mission="Discovery team", status=AssignmentStatus.ACCEPTED,
                          offered_by_id=offered_by, offered_at=utc_now()))


def transition(db: Session, auth: AuthContext, mission_id, *, action: str, assigned_user_id=None, reason=None) -> dict:
    dm = db.get(DiscoveryMission, mission_id)
    inc = db.get(Incident, dm.incident_id) if dm else None
    if dm is None or not auth.can_read_incident(inc):
        raise NotFoundError("Discovery mission")
    if action not in ACTIONS:
        raise BadRequestError(code="INVALID_ACTION", detail="Unknown action")
    allowed_from, new, base_status = ACTIONS[action]
    is_ops = auth.has_org_role(dm.organization_id, ORG_OPS_WRITE_ROLES, region_id=inc.region_id)
    own = dm.assigned_user_id == auth.user.id and action in ("start", "complete", "inaccessible")
    if not (is_ops or own):
        raise ForbiddenError(detail="Not authorized to change this discovery mission")
    if dm.status not in allowed_from:
        raise BusinessRuleError(code="INVALID_TRANSITION", detail=f"Cannot {action} a mission that is {dm.status}")
    base = db.get(Mission, dm.mission_id)
    with transaction(db):
        if action == "assign":
            if not assigned_user_id or db.get(User, assigned_user_id) is None:
                raise BadRequestError(code="ASSIGNEE_REQUIRED", detail="assigned_user_id is required")
            _assign(db, dm, base, assigned_user_id, auth.user.id)
        else:
            dm.status, base.status = new, base_status
            if action == "inaccessible":
                db.get(DiscoveryZone, dm.zone_id).accessibility = "inaccessible"
        record_audit(db, action=f"discovery.mission.{action}", change_code=f"DISCOVERY_MISSION_{action.upper()}", entity_domain="discovery_mission",
                     entity_id=dm.id, organization_id=dm.organization_id, actor_user_id=auth.user.id, reason=(reason or "")[:200] or None)
    res = _mdict(db, dm)
    if action == "complete":
        has = db.scalars(select(DiscoveryObservation).where(DiscoveryObservation.mission_id == dm.id, DiscoveryObservation.kind == "assessment", DiscoveryObservation.trusted.is_(True))).first()
        res["assessment_required"] = has is None
        res["notice"] = "Completing a mission does not mark the zone assessed or safe; a valid field assessment is required." if has is None else None
    return res


def submit_observations(db: Session, auth: AuthContext, mission_id, items: list[dict]) -> dict:
    dm = db.get(DiscoveryMission, mission_id)
    inc = db.get(Incident, dm.incident_id) if dm else None
    if dm is None or not auth.can_read_incident(inc):
        raise NotFoundError("Discovery mission")
    is_ops = auth.has_org_role(dm.organization_id, ORG_ASSESS_WRITE_ROLES, region_id=inc.region_id)
    if not (is_ops or dm.assigned_user_id == auth.user.id):
        raise ForbiddenError(detail="Only the assigned team or authorized staff can submit field data")
    if dm.status != "in_progress":
        raise BusinessRuleError(code="MISSION_NOT_IN_PROGRESS", detail="Field data can only be submitted while the mission is in progress")
    zone = db.get(DiscoveryZone, dm.zone_id)
    can_assess = bool(auth.org_ids(ORG_ASSESS_WRITE_ROLES)) or auth.is_platform_admin
    now = utc_now()
    rows = []
    for it in items:
        kind = it.get("kind")
        if kind not in KINDS:
            raise BadRequestError(code="INVALID_KIND", detail=f"kind must be one of {', '.join(KINDS)}")
        if kind == "assessment" and not can_assess:
            raise ForbiddenError(detail="Verified field assessments require an assessor role")
        at = it.get("observed_at")
        if not isinstance(at, datetime):
            raise BadRequestError(code="INVALID_TIMESTAMP", detail="observed_at is required")
        at = ensure_aware(at)
        if at > now + timedelta(minutes=5) or at < now - timedelta(days=14):
            raise BadRequestError(code="INVALID_TIMESTAMP", detail="observed_at must be within the last 14 days and not in the future")
        lat, lon = it.get("lat"), it.get("lon")
        if (lat is None) != (lon is None) or (lat is not None and not (-90 <= lat <= 90 and -180 <= lon <= 180 and _in_zone(zone, lat, lon, 0.01))):
            raise BadRequestError(code="INVALID_COORDINATES", detail="Coordinates must be valid and inside the zone")
        if kind in ("request_origin", "collection") and lat is None:
            raise BadRequestError(code="INVALID_COORDINATES", detail=f"{kind} observations need coordinates")
        count = int(it.get("request_count") or 0)
        if not 0 <= count <= 1000:
            raise BadRequestError(code="INVALID_COUNT", detail="request_count must be between 0 and 1000")
        outcome = it.get("outcome")
        if kind == "assessment" and outcome not in OUTCOMES:
            raise BadRequestError(code="INVALID_OUTCOME", detail=f"assessment outcome must be one of {', '.join(OUTCOMES)}")
        rows.append(DiscoveryObservation(zone_id=zone.id, mission_id=dm.id, kind=kind, observed_at=at, recorded_at=now, lat=lat, lon=lon, request_count=count,
                                         outcome=outcome if kind == "assessment" else None, trusted=True, submitted_by_id=auth.user.id,
                                         note=(it.get("note") or "").strip()[:500] or None))
    with transaction(db):
        db.add_all(rows)
        for r in rows:
            if r.kind == "assessment" and r.outcome == "inaccessible":
                zone.accessibility = "inaccessible"
            elif r.kind in ("visit", "assessment", "collection") and zone.accessibility in ("unknown", "inaccessible"):
                zone.accessibility = "accessible"
        record_audit(db, action="discovery.observations.submit", change_code="DISCOVERY_OBSERVATIONS_SUBMITTED", entity_domain="discovery_mission",
                     entity_id=dm.id, organization_id=dm.organization_id, actor_user_id=auth.user.id,
                     reason=", ".join(sorted({r.kind for r in rows})))
    return {"accepted": len(rows), "synced_at": _iso(now)}
