"""Discovery Map: zone classification, blind spots, mission lifecycle, field submissions and authorization."""

from datetime import datetime, timedelta, timezone

from app.models import Availability
from app.models.discovery import DiscoveryZone
from app.models.enums import MembershipRole, VolunteerAvailabilityStatus
from tests.factories import create_authed_user, make_incident, make_region, make_verified_org

API = "/api/v1/discovery"
NOW = lambda h=0: (datetime.now(timezone.utc) - timedelta(hours=h)).isoformat()  # noqa: E731


def _setup(db, client):
    region, org = make_region(db, name="Scope"), None
    org = make_verified_org(db, region=region)
    inc = make_incident(db, region, org=org)
    zones = []
    for i in range(4):  # 2x2 cells: zones[0..3]
        z = DiscoveryZone(incident_id=inc.id, code=f"Z{i}-{inc.code}", name=f"Zone {i}", min_lat=36 + (i // 2) * .1, max_lat=36.1 + (i // 2) * .1,
                          min_lon=3 + (i % 2) * .1, max_lon=3.1 + (i % 2) * .1, population_estimate=1500, exposure="high")
        db.add(z); zones.append(z)
    db.flush()
    coord, h_coord = create_authed_user(db, client, memberships=((org, region, MembershipRole.COORDINATOR),))
    viewer, h_view = create_authed_user(db, client, memberships=((org, region, MembershipRole.VIEWER),))
    assessor, h_ass = create_authed_user(db, client, memberships=((org, region, MembershipRole.ASSESSOR),))
    vol, h_vol = create_authed_user(db, client, memberships=((org, region, MembershipRole.VOLUNTEER),))
    db.add(Availability(user_id=assessor.id, availability_status=VolunteerAvailabilityStatus.AVAILABLE, approx_region_id=region.id, refreshed_at=datetime.now(timezone.utc)))
    db.commit()
    return inc, zones, {"coord": h_coord, "viewer": h_view, "assessor": h_ass, "vol": h_vol}, assessor, vol


def _zone(client, h, inc, zid):
    m = client.get(f"{API}/map", params={"incident_id": str(inc.id)}, headers=h).json()
    return next(z for z in m["zones"] if z["id"] == str(zid)), m


def _run_mission(client, hs, zone, assessor, obs):
    r = client.post(f"{API}/missions", headers=hs["coord"], json={"zone_id": str(zone.id), "objective": "Explore and assess", "assigned_user_id": str(assessor.id)})
    assert r.status_code == 201, r.text
    mid = r.json()["id"]
    assert client.post(f"{API}/missions/{mid}/transition", headers=hs["assessor"], json={"action": "start"}).status_code == 200
    r = client.post(f"{API}/missions/{mid}/observations", headers=hs["assessor"], json={"observations": obs})
    return mid, r


def test_blind_spot_classification_and_full_flow(client, db_session):
    inc, zones, hs, assessor, vol = _setup(db_session, client)
    zid = lambda i: zones[i].id  # noqa: E731
    # Zone 1: stale assessment via a fresh mission is not possible (14 d window) -> use 100 h old assessment below.
    z, m = _zone(client, hs["coord"], inc, zid(0))
    assert z["status"] == "UNKNOWN" and z["blind_spot"] is True
    assert m["stats"]["unknown_zones"] == 4 and m["stats"]["coverage_pct"] == 0.0

    # 3 unverified emergency requests originating in zone 1: REPORTED, never assessed/safe
    mid1, r = _run_mission(client, hs, zones[1], assessor, [
        {"kind": "request_origin", "observed_at": NOW(2), "lat": 36.05, "lon": 3.15, "request_count": 3}])
    assert r.status_code == 201
    z1, _ = _zone(client, hs["coord"], inc, zid(1))
    assert z1["status"] == "REPORTED" and z1["layers"]["A"]["requests_received"] == 3 and z1["layers"]["B"]["assessed"] is False

    # Zone 2: assessed 100 h ago -> STALE (blind spot)
    _, r = _run_mission(client, hs, zones[2], assessor, [{"kind": "assessment", "observed_at": NOW(100), "outcome": "no_urgent_needs_found"}])
    assert r.status_code == 201
    z2, _ = _zone(client, hs["coord"], inc, zid(2))
    assert z2["status"] == "STALE" and z2["blind_spot"] is True

    # Zone 3: blind spot -> coordinator creates mission; duplicate blocked; team submits assessment -> ASSESSED
    z3, _ = _zone(client, hs["coord"], inc, zid(3))
    assert z3["status"] == "UNKNOWN"
    r = client.post(f"{API}/missions", headers=hs["coord"], json={"zone_id": str(zid(3)), "objective": "Explore sector"})
    assert r.status_code == 201 and r.json()["status"] == "pending"
    assert client.post(f"{API}/missions", headers=hs["coord"], json={"zone_id": str(zid(3)), "objective": "Again"}).status_code == 409
    mid = r.json()["id"]
    assert client.post(f"{API}/missions/{mid}/transition", headers=hs["coord"], json={"action": "assign", "assigned_user_id": str(assessor.id)}).json()["status"] == "assigned"
    assert client.post(f"{API}/missions/{mid}/transition", headers=hs["assessor"], json={"action": "start"}).json()["status"] == "in_progress"
    done = client.post(f"{API}/missions/{mid}/transition", headers=hs["coord"], json={"action": "complete"}).json()
    assert done["assessment_required"] is True  # completion alone must not classify the zone
    assert _zone(client, hs["coord"], inc, zid(3))[0]["status"] == "UNKNOWN"


def test_assessment_updates_map_after_sync(client, db_session):
    inc, zones, hs, assessor, vol = _setup(db_session, client)
    mid, r = _run_mission(client, hs, zones[3], assessor, [
        {"kind": "collection", "observed_at": NOW(1), "lat": 36.15, "lon": 3.15, "request_count": 2},
        {"kind": "assessment", "observed_at": NOW(1), "outcome": "needs_confirmed", "note": "Water shortage"}])
    assert r.status_code == 201 and r.json()["accepted"] == 2
    z, m = _zone(client, hs["coord"], inc, zones[3].id)
    assert z["status"] == "ASSESSED" and z["blind_spot"] is False and z["layers"]["B"]["assessment_fresh"] is True
    assert z["last_collection_at"] and z["last_sync_at"] and z["layers"]["C"]["verified_needs"] == 1
    assert m["stats"]["assessed_zones"] == 1 and m["stats"]["active_missions"] == 1 and m["stats"]["coverage_pct"] == 25.0


def test_authorization_and_validation(client, db_session):
    inc, zones, hs, assessor, vol = _setup(db_session, client)
    body = {"zone_id": str(zones[0].id), "objective": "Explore"}
    for who in ("viewer", "assessor", "vol"):
        assert client.post(f"{API}/missions", headers=hs[who], json=body).status_code in (403, 404), who  # 404 = incident not visible
    # volunteer without assessor role cannot submit a verified assessment
    r = client.post(f"{API}/missions", headers=hs["coord"], json={**body, "assigned_user_id": str(vol.id)})
    mid = r.json()["id"]
    assert client.post(f"{API}/missions/{mid}/transition", headers=hs["vol"], json={"action": "start"}).status_code == 200
    bad = client.post(f"{API}/missions/{mid}/observations", headers=hs["vol"], json={"observations": [{"kind": "assessment", "observed_at": NOW(1), "outcome": "partial"}]})
    assert bad.status_code == 403
    ok = client.post(f"{API}/missions/{mid}/observations", headers=hs["vol"], json={"observations": [{"kind": "visit", "observed_at": NOW(1)}]})
    assert ok.status_code == 201
    z, _ = _zone(client, hs["coord"], inc, zones[0].id)
    assert z["status"] == "VISITED"  # visited is not assessed
    # validation: coordinates outside zone, future timestamps
    assert client.post(f"{API}/missions/{mid}/observations", headers=hs["vol"], json={"observations": [{"kind": "request_origin", "observed_at": NOW(1), "lat": 10, "lon": 10, "request_count": 1}]}).status_code == 400
    future = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
    assert client.post(f"{API}/missions/{mid}/observations", headers=hs["vol"], json={"observations": [{"kind": "visit", "observed_at": future}]}).status_code == 400
    # no access without membership
    outsider, h_out = create_authed_user(db_session, client)
    assert client.get(f"{API}/map", params={"incident_id": str(inc.id)}, headers=h_out).status_code == 404


def test_polygon_zones_use_exact_shape(client, db_session):
    inc, zones, hs, assessor, vol = _setup(db_session, client)
    z = zones[3]  # bbox lat 36.1-36.2, lon 3.1-3.2 -> triangle covering only the lower-left half
    z.polygon = [[36.1, 3.1], [36.2, 3.1], [36.1, 3.2]]
    db_session.commit()
    mid, r = _run_mission(client, hs, z, assessor, [{"kind": "request_origin", "observed_at": NOW(1), "lat": 36.19, "lon": 3.19, "request_count": 1}])
    assert r.status_code == 400  # inside the bounding box but outside the polygon
    ok = client.post(f"{API}/missions/{mid}/observations", headers=hs["assessor"], json={"observations": [{"kind": "request_origin", "observed_at": NOW(1), "lat": 36.12, "lon": 3.12, "request_count": 1}]})
    assert ok.status_code == 201
    zone, _ = _zone(client, hs["coord"], inc, z.id)
    assert zone["status"] == "REPORTED" and len(zone["polygon"]) == 3
