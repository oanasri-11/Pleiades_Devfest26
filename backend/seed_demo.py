"""Seed the dev database with presentation/test data: accounts for every workspace plus realistic relief data.

Usage (from backend/):  python seed_demo.py        (idempotent: does nothing if the demo admin already exists)
Credentials are documented in ../test.md. SYNTHETIC DATA ONLY.
"""

from datetime import date, datetime, timedelta, timezone
import random
import sys
import uuid

sys.path.insert(0, ".")

from sqlalchemy import select  # noqa: E402

from app.core.security import hash_password  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.models import (  # noqa: E402
    Assignment, Availability, Incident, Item, Mission, Need, Organization, Qualification, Region,
    Report, Skill, User,
)
from app.models.enums import (  # noqa: E402
    AssignmentStatus, CredentialVerificationStatus, IncidentSeverity, ItemCategory, MembershipRole, MissionType,
    NeedCategory, NeedFulfillmentStatus, NeedPriority, NeedSubjectType, NeedVerificationStatus, OrganizationType,
    OrganizationVerificationStatus, ReportSourceType, VerificationStatus, VolunteerAvailabilityStatus,
)
from tests.factories import (  # noqa: E402
    assign_global_role, make_collection_point, make_device_with_credential, make_incident, make_membership,
    make_receipt_and_balance, make_sos_request_with_event, make_stock_location,
)

PASSWORD = "Gaith@Demo2026"
rnd = random.Random(26)
now = datetime.now(timezone.utc)

REGIONS = [("Algiers", "DZ-16", 36.7538, 3.0588), ("Bejaia", "DZ-06", 36.7509, 5.0567), ("Blida", "DZ-09", 36.4703, 2.8277),
           ("Djelfa", "DZ-17", 34.6704, 3.2630), ("Ghardaia", "DZ-47", 32.4909, 3.6735)]
ORGS = [("Al-Amal Relief Association", 0), ("Tadamoun Relief Network", 1), ("Sahara Logistics Relief Initiative", 3),
        ("Saharan Emergency Response Network", 4)]
ITEMS = [("Water bottles 1.5L", ItemCategory.WATER, "pack"), ("Blankets", ItemCategory.BLANKETS_SUPPLIES, "unit"),
         ("Canned food kit", ItemCategory.FOOD, "kit"), ("First-aid kit", ItemCategory.MEDICAL, "kit"),
         ("Family tent", ItemCategory.SHELTER, "unit"), ("Hygiene kit", ItemCategory.HYGIENE, "kit")]
INCIDENTS = [("Bejaia flash floods", "flood", IncidentSeverity.CRITICAL, 1), ("Blida earthquake aftershocks", "earthquake", IncidentSeverity.HIGH, 2),
             ("Djelfa winter cold wave", "cold_wave", IncidentSeverity.MODERATE, 3), ("Ghardaia wadi overflow", "flood", IncidentSeverity.HIGH, 4),
             ("Algiers urban fire", "fire", IncidentSeverity.MODERATE, 0)]

ACCOUNTS = [  # email, full name, global role, [(org idx, region idx, role)]
    ("admin@gaith-demo.org", "Platform Admin", "admin", []),
    ("operator@gaith-demo.org", "Amine Operator", None, [(0, 0, MembershipRole.OPERATOR), (1, 1, MembershipRole.ADMIN)]),
    ("coordinator@gaith-demo.org", "Samira Coordinator", None, [(2, 3, MembershipRole.COORDINATOR)]),
    ("reporter@gaith-demo.org", "Yacine Reporter", None, [(1, 1, MembershipRole.ASSESSOR)]),
    ("volunteer@gaith-demo.org", "Lina Volunteer", None, [(3, 4, MembershipRole.VOLUNTEER)]),
    ("viewer@gaith-demo.org", "Karim Viewer", None, [(2, 3, MembershipRole.VIEWER)]),
]


def ensure_polygons(db) -> None:
    """Give each incident's 3x3 grid irregular, gap-free polygon shapes (shared jittered vertices + bent shared edges)."""
    from app.models.discovery import DiscoveryObservation, DiscoveryZone
    for inc in db.scalars(select(Incident)).all():
        zs = db.scalars(select(DiscoveryZone).where(DiscoveryZone.incident_id == inc.id).order_by(DiscoveryZone.code)).all()
        if len(zs) != 9 or all(z.polygon for z in zs):
            continue
        r = random.Random(inc.code or str(inc.id))
        la0, lo0 = min(z.min_lat for z in zs), min(z.min_lon for z in zs)
        step = (max(z.max_lat for z in zs) - la0) / 3
        v = {}
        for i in range(4):
            for j in range(4):
                edge = i in (0, 3) or j in (0, 3)
                jit = step * (0.14 if edge else 0.30)
                v[i, j] = (la0 + i * step + r.uniform(-jit, jit), lo0 + j * step + r.uniform(-jit, jit))
        def mid(a, b):  # one bent midpoint per shared edge, so neighbours stay gap-free
            return ((a[0] + b[0]) / 2 + r.uniform(-.13, .13) * step, (a[1] + b[1]) / 2 + r.uniform(-.13, .13) * step)
        hm = {(i, j): mid(v[i, j], v[i, j + 1]) for i in range(4) for j in range(3)}  # horizontal edges
        vm = {(i, j): mid(v[i, j], v[i + 1, j]) for i in range(3) for j in range(4)}  # vertical edges
        for z in zs:
            n = int(z.code[-2]) * 3 + int(z.code[-1])
            i, j = divmod(n, 3)
            poly = [v[i, j], hm[i, j], v[i, j + 1], vm[i, j + 1], v[i + 1, j + 1], hm[i + 1, j], v[i + 1, j], vm[i, j]]
            z.polygon = [[round(a, 6), round(b, 6)] for a, b in poly]
            z.min_lat, z.max_lat = min(p[0] for p in poly), max(p[0] for p in poly)
            z.min_lon, z.max_lon = min(p[1] for p in poly), max(p[1] for p in poly)
            cl, co = sum(p[0] for p in poly) / 8, sum(p[1] for p in poly) / 8
            for o in db.scalars(select(DiscoveryObservation).where(DiscoveryObservation.zone_id == z.id, DiscoveryObservation.lat.is_not(None))).all():
                o.lat, o.lon = cl + r.uniform(-.008, .008), co + r.uniform(-.008, .008)
    db.commit()


# Grids are centred on inland land (never on the coastal city itself, which would put zones in the Mediterranean).
INLAND_CENTERS = {"Bejaia flash floods": (36.58, 4.95), "Algiers urban fire": (36.60, 3.08), "Batna Aures snowstorm": (35.50, 6.20)}


def _make_grid(db, inc, region, la0, lo0, rich=False):
    from app.models.discovery import DiscoveryObservation, DiscoveryZone
    def hrs(h): return now - timedelta(hours=h)
    step, zs = 0.08, []
    for r in range(3):
        for c in range(3):
            n = r * 3 + c
            z = DiscoveryZone(incident_id=inc.id, code=f"{region.code}-{inc.code or str(inc.id)[:4]}-{r}{c}", name=f"{region.name} Sector {'ABC'[r]}{c + 1}",
                              min_lat=la0 + (r - 1.5) * step, max_lat=la0 + (r - .5) * step, min_lon=lo0 + (c - 1.5) * step, max_lon=lo0 + (c - .5) * step,
                              population_estimate=[None, 2400, 800, 350, 5200, None, 1300, 150, 3100][n], exposure=[None, "high", "medium", "low", "high", None, "medium", "low", "high"][n],
                              accessibility="unknown")
            db.add(z); zs.append(z)
    db.flush()
    def obs(z, kind, ago, **kw):
        la, lo = (z.min_lat + z.max_lat) / 2, (z.min_lon + z.max_lon) / 2
        db.add(DiscoveryObservation(zone_id=z.id, kind=kind, observed_at=hrs(ago), recorded_at=hrs(max(ago - 1, 0)), lat=la + rnd.uniform(-.01, .01), lon=lo + rnd.uniform(-.01, .01), **kw))
    if not rich:  # fresh verified assessment + collection; old (stale) assessment; visit only; unverified requests; inaccessible
        obs(zs[1], "visit", 7, trusted=True); obs(zs[1], "collection", 7, trusted=True, request_count=4)
        obs(zs[1], "assessment", 6, trusted=True, outcome="needs_confirmed", note="Synthetic: shelter and water shortage confirmed."); zs[1].accessibility = "accessible"
        obs(zs[2], "assessment", 120, trusted=True, outcome="no_urgent_needs_found", note="Synthetic: assessed five days ago."); zs[2].accessibility = "accessible"
        obs(zs[5], "visit", 10, trusted=True); zs[5].accessibility = "restricted"
        obs(zs[4], "request_origin", 5, trusted=False, request_count=3); obs(zs[3], "request_origin", 30, trusted=False, request_count=1)
        zs[7].accessibility = "inaccessible"  # zs[0], zs[6], zs[8] remain UNKNOWN blind spots
    else:  # fully inland demo area with a richer evidence mix
        for i, (ago, outcome) in {1: (4, "needs_confirmed"), 4: (9, "needs_confirmed"), 5: (20, "partial")}.items():
            obs(zs[i], "visit", ago + 1, trusted=True); obs(zs[i], "collection", ago, trusted=True, request_count=rnd.randint(2, 6))
            obs(zs[i], "assessment", ago, trusted=True, outcome=outcome, note="Synthetic: field assessment completed."); zs[i].accessibility = "accessible"
        for i, ago in {2: 110, 7: 160}.items():
            obs(zs[i], "assessment", ago, trusted=True, outcome="no_urgent_needs_found", note="Synthetic: outdated assessment."); zs[i].accessibility = "accessible"
        for i in (3,): obs(zs[i], "visit", 14, trusted=True); zs[i].accessibility = "restricted"
        obs(zs[0], "request_origin", 3, trusted=False, request_count=5); obs(zs[8], "request_origin", 40, trusted=False, request_count=2)
        zs[6].accessibility = "inaccessible"  # snow-blocked pass; zs[6] stays UNKNOWN
    return zs


def ensure_batna(db):
    """Fully inland demo incident (Batna) + memberships so the demo accounts can see it."""
    if db.scalar(select(Incident).where(Incident.title == "Batna Aures snowstorm")):
        return
    org = db.scalar(select(Organization).where(Organization.name == "Tadamoun Relief Network"))
    region = db.scalar(select(Region).where(Region.code == "DZ-05")) or Region(name="Batna", code="DZ-05", level_type="wilaya", timezone="Africa/Algiers")
    db.add(region); db.flush()
    inc = make_incident(db, region, org=org, title="Batna Aures snowstorm")
    inc.hazard_type, inc.severity, inc.started_at = "snowstorm", IncidentSeverity.HIGH, now - timedelta(days=3)
    for email, role in (("operator@gaith-demo.org", MembershipRole.ADMIN), ("coordinator@gaith-demo.org", MembershipRole.COORDINATOR)):
        u = db.scalar(select(User).where(User.email == email))
        if u:
            make_membership(db, u, org, region, role=role)
    rep = db.scalar(select(User).where(User.email == "reporter@gaith-demo.org"))
    la0, lo0 = INLAND_CENTERS[inc.title]
    for k in range(12):
        db.add(Report(incident_id=inc.id, region_id=region.id, source_type=rnd.choice([ReportSourceType.FIELD_STAFF, ReportSourceType.COMMUNITY_REPORTER]),
                      submitted_by_user_id=rep.id if rep else None, reported_category=rnd.choice(list(NeedCategory)), reported_urgency=rnd.choice(list(NeedPriority)),
                      reported_quantity=rnd.randint(10, 200), location_text=f"Batna - sector {k + 1}", latitude=la0 + rnd.uniform(-.11, .11), longitude=lo0 + rnd.uniform(-.11, .11),
                      location_accuracy_m=25, notes="Synthetic field report for demonstration.",
                      verification_status=rnd.choice([VerificationStatus.REPORTED, VerificationStatus.VERIFIED]), observed_at=now - timedelta(hours=rnd.randint(1, 100))))
    db.flush()
    _make_grid(db, inc, region, la0, lo0, rich=True)
    db.commit()


def relocate_inland(db) -> None:
    """Move coastal incidents' grids (zones, evidence, reports) onto land. Idempotent; deletes nothing."""
    from app.models.discovery import DiscoveryObservation, DiscoveryZone
    for title, (tla, tlo) in INLAND_CENTERS.items():
        inc = db.scalar(select(Incident).where(Incident.title == title))
        if inc is None:
            continue
        zs = db.scalars(select(DiscoveryZone).where(DiscoveryZone.incident_id == inc.id)).all()
        if not zs:
            continue
        cla, clo = sum((z.min_lat + z.max_lat) / 2 for z in zs) / len(zs), sum((z.min_lon + z.max_lon) / 2 for z in zs) / len(zs)
        dla, dlo = tla - cla, tlo - clo
        if abs(dla) > 0.004 or abs(dlo) > 0.004:
            for z in zs:
                z.min_lat, z.max_lat, z.min_lon, z.max_lon = z.min_lat + dla, z.max_lat + dla, z.min_lon + dlo, z.max_lon + dlo
                if z.polygon:
                    z.polygon = [[a + dla, b + dlo] for a, b in z.polygon]
                for o in db.scalars(select(DiscoveryObservation).where(DiscoveryObservation.zone_id == z.id, DiscoveryObservation.lat.is_not(None))).all():
                    o.lat, o.lon = o.lat + dla, o.lon + dlo
        r = random.Random(title)
        lo_a, hi_a = min(z.min_lat for z in zs), max(z.max_lat for z in zs)
        lo_o, hi_o = min(z.min_lon for z in zs), max(z.max_lon for z in zs)
        for rep in db.scalars(select(Report).where(Report.incident_id == inc.id, Report.latitude.is_not(None))).all():
            if not (lo_a <= float(rep.latitude) <= hi_a and lo_o <= float(rep.longitude) <= hi_o):  # e.g. seeded on the coastal city
                rep.latitude, rep.longitude = r.uniform(lo_a + .01, hi_a - .01), r.uniform(lo_o + .01, hi_o - .01)
    db.commit()


def seed_discovery(db) -> None:
    """Discovery-map demo: a 3x3 grid of zones per incident with a mix of evidence (idempotent, additive)."""
    from app.models.discovery import DiscoveryMission, DiscoveryZone
    ensure_batna(db)
    coords = {name: (la, lo) for name, _c, la, lo in REGIONS}
    created = False
    for inc in db.scalars(select(Incident)).all():
        if db.scalar(select(DiscoveryZone.id).where(DiscoveryZone.incident_id == inc.id).limit(1)):
            continue
        region = db.get(Region, inc.region_id)
        la0, lo0 = INLAND_CENTERS.get(inc.title) or coords[region.name]
        _make_grid(db, inc, region, la0, lo0); created = True
    vol = db.scalar(select(User).where(User.email == "volunteer@gaith-demo.org"))
    op = db.scalar(select(User).where(User.email == "operator@gaith-demo.org"))
    inc0 = db.scalar(select(Incident).where(Incident.title == "Bejaia flash floods"))
    if created and vol and op and inc0:
        z0 = db.scalar(select(DiscoveryZone).where(DiscoveryZone.incident_id == inc0.id).order_by(DiscoveryZone.code))
        org = db.scalar(select(Organization).where(Organization.name == "Tadamoun Relief Network"))
        base = Mission(incident_id=inc0.id, organization_id=org.id, region_id=inc0.region_id, title=f"Discovery: {z0.name}", code=f"DSC-{uuid.uuid4().hex[:8]}",
                       mission_type=MissionType.ASSESSMENT)
        db.add(base); db.flush()
        db.add(DiscoveryMission(zone_id=z0.id, incident_id=inc0.id, organization_id=org.id, mission_id=base.id, status="in_progress", assigned_user_id=vol.id,
                                created_by_id=op.id, objective="Explore the sector, collect pending offline requests and complete a field assessment."))
        db.add(Assignment(mission_id=base.id, user_id=vol.id, role_in_mission="Discovery team", status=AssignmentStatus.ACCEPTED, offered_by_id=op.id, offered_at=now))
    db.commit()
    ensure_polygons(db)
    relocate_inland(db)
    print("Discovery zones ready.")


def main() -> None:
    db = SessionLocal()
    if db.scalar(select(User).where(User.email == "admin@gaith-demo.org")):
        seed_discovery(db)
        print("Demo data already present.")
        return

    regions = []
    for name, code, *_ in REGIONS:
        r = Region(name=name, code=code, level_type="wilaya", timezone="Africa/Algiers")
        db.add(r); regions.append(r)
    db.flush()

    orgs = []
    for name, ri in ORGS:
        o = Organization(name=name, slug=f"{name.lower().replace(' ', '-')}-{uuid.uuid4().hex[:4]}", organization_type=OrganizationType.NGO,
                         verification_status=OrganizationVerificationStatus.VERIFIED, is_active=True, primary_region_id=regions[ri].id)
        db.add(o); orgs.append(o)
    db.flush()

    users = {}
    for email, full, grole, mems in ACCOUNTS:
        u = User(email=email, full_name=full, phone=f"+2135{rnd.randint(50000000, 79999999)}", password_hash=hash_password(PASSWORD),
                 is_active=True, is_verified=True)
        db.add(u); db.flush(); users[email] = u
        if grole:
            assign_global_role(db, u, grole)
        for oi, ri, role in mems:
            make_membership(db, u, orgs[oi], regions[ri], role=role)

    items = []
    for name, cat, unit in ITEMS:
        it = Item(sku=f"SKU-{uuid.uuid4().hex[:8]}", name=name, category=cat, canonical_unit=unit, is_active=True)
        db.add(it); items.append(it)
    db.flush()

    # Warehouses, collection points and stock in every org's region.
    for oi, org in enumerate(orgs):
        region = regions[ORGS[oi][1]]
        loc = make_stock_location(db, org, region, name=f"{region.name} Central Warehouse")
        cp = make_collection_point(db, org, region, stock_location=loc, max_capacity_units=5000)
        cp.name = f"{region.name} Collection Point"
        for it in items:
            make_receipt_and_balance(db, cp, loc, it, quantity=rnd.randint(150, 900), expiry_date=date.today() + timedelta(days=rnd.randint(60, 700)))

    # Incidents, needs (>=6 verified per region so public statistics are visible), reports, missions.
    incidents = []
    for title, hazard, sev, ri in INCIDENTS:
        inc = make_incident(db, regions[ri], org=orgs[min(ri, 3) if ri < 4 else 0], title=title)
        inc.hazard_type, inc.severity, inc.started_at = hazard, sev, now - timedelta(days=rnd.randint(1, 20))
        incidents.append(inc)
    cats = {ItemCategory.WATER: NeedCategory.WATER, ItemCategory.BLANKETS_SUPPLIES: NeedCategory.BLANKETS_SUPPLIES, ItemCategory.FOOD: NeedCategory.FOOD,
            ItemCategory.MEDICAL: NeedCategory.MEDICAL, ItemCategory.SHELTER: NeedCategory.SHELTER, ItemCategory.HYGIENE: NeedCategory.HYGIENE}
    for (title, _h, _s, ri), inc in zip(INCIDENTS, incidents):
        for it in items:
            for _ in range(2):
                req = rnd.choice([100, 200, 300, 500, 800])
                conf = rnd.choice([0, req // 4, req // 2, req])
                db.add(Need(incident_id=inc.id, region_id=regions[ri].id, subject_type=NeedSubjectType.INCIDENT, item_id=it.id,
                            category=cats[it.category], priority=rnd.choice(list(NeedPriority)),
                            verification_status=NeedVerificationStatus.VERIFIED,
                            fulfillment_status=(NeedFulfillmentStatus.FULFILLED if conf == req else NeedFulfillmentStatus.PARTIAL if conf else NeedFulfillmentStatus.OPEN),
                            required_quantity=req, confirmed_quantity=conf))
        for k in range(6):
            db.add(Report(incident_id=inc.id, region_id=regions[ri].id, source_type=rnd.choice([ReportSourceType.FIELD_STAFF, ReportSourceType.COMMUNITY_REPORTER, ReportSourceType.PARTNER_ORG]),
                          submitted_by_user_id=users["reporter@gaith-demo.org"].id, reported_category=rnd.choice(list(NeedCategory)),
                          reported_urgency=rnd.choice(list(NeedPriority)), reported_quantity=rnd.randint(10, 300),
                          location_text=f"{REGIONS[ri][0]} - sector {k + 1}", latitude=REGIONS[ri][2] + rnd.uniform(-.05, .05), longitude=REGIONS[ri][3] + rnd.uniform(-.05, .05),
                          location_accuracy_m=rnd.choice([10, 25, 80]), notes="Synthetic field report for demonstration.",
                          verification_status=rnd.choice([VerificationStatus.REPORTED, VerificationStatus.VERIFIED]),
                          observed_at=now - timedelta(hours=rnd.randint(1, 200))))
    db.flush()

    # Volunteers + missions + assignments (the volunteer account gets several).
    skill = Skill(code="first_aid", name="First aid"); db.add(skill); db.flush()
    vols = [users["volunteer@gaith-demo.org"]]
    for i in range(8):
        u = User(email=f"volunteer{i + 1}@gaith-demo.org", full_name=f"Volunteer {i + 1}", phone=f"+2136{rnd.randint(10000000, 99999999)}",
                 password_hash=hash_password(PASSWORD), is_active=True, is_verified=True)
        db.add(u); db.flush(); vols.append(u)
        make_membership(db, u, orgs[3], regions[4], role=MembershipRole.VOLUNTEER)
    for u in vols:
        db.add(Availability(user_id=u.id, availability_status=VolunteerAvailabilityStatus.AVAILABLE, approx_region_id=regions[4].id, refreshed_at=now))
        db.add(Qualification(user_id=u.id, skill_id=skill.id, credential_title="First Aid Certificate", issuing_authority="Algerian Red Crescent",
                             valid_from=date.today() - timedelta(days=60), valid_until=date.today() + timedelta(days=500),
                             verification_status=CredentialVerificationStatus.VERIFIED))
    missions = []
    for i, (title, _h, _s, ri) in enumerate(INCIDENTS):
        for mt, label in ((MissionType.COMMODITY, "Supply distribution"), (MissionType.ASSESSMENT, "Damage assessment")):
            m = Mission(incident_id=incidents[i].id, organization_id=orgs[min(ri, 3)].id, region_id=regions[ri].id, title=f"{label} - {REGIONS[ri][0]}",
                        code=f"MSN-{uuid.uuid4().hex[:6]}", mission_type=mt, deadline_at=now + timedelta(days=rnd.randint(1, 10)))
            db.add(m); missions.append(m)
    db.flush()
    for m in missions[:6]:
        db.add(Assignment(mission_id=m.id, user_id=vols[0].id, role_in_mission="Field volunteer", status=rnd.choice([AssignmentStatus.OFFERED, AssignmentStatus.ACCEPTED]),
                          offered_by_id=users["operator@gaith-demo.org"].id, offered_at=now))
    for m in missions[:4]:
        for u in rnd.sample(vols[1:], 3):
            db.add(Assignment(mission_id=m.id, user_id=u.id, role_in_mission="Field volunteer", status=AssignmentStatus.ACCEPTED, offered_at=now))

    # Offline/mesh side: devices and SOS requests.
    for oi in (0, 1, 3):
        make_device_with_credential(db, orgs[oi], regions[ORGS[oi][1]])
    for k in range(10):
        ri = rnd.randrange(len(regions))
        make_sos_request_with_event(db, incident=incidents[ri], region=regions[ri])

    db.commit()
    seed_discovery(db)
    print("Seeded demo data. See ../test.md for credentials.")


if __name__ == "__main__":
    main()
