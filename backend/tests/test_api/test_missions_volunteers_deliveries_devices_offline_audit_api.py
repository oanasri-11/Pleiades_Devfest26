"""API integration tests for Missions, Volunteers, Deliveries, Devices, Offline, Audit, and OpenAPI coverage."""

from datetime import date, datetime, timedelta, timezone
import os
import uuid

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.main import app
from app.models import (
    Conflict,
    Organization,
    Region,
    RescueEvidence,
    StatusIntent,
    SyncBatch,
    SyncBatchItem,
)
from app.models.enums import ConflictType, MembershipRole, MessageDisposition
from tests.factories import (
    create_authed_user,
    login_headers,
    make_device_with_credential,
    make_incident,
    make_region,
    make_sos_request_with_event,
    make_verified_org,
)


def test_missions_volunteers_and_deliveries_api(
    client: TestClient,
    db_session: Session,
) -> None:
    _, admin_headers = create_authed_user(db_session, client, global_roles=("admin",))
    reg = client.post(
        "/api/v1/regions",
        headers=admin_headers,
        json={"name": "Constantine", "level_type": "wilaya"},
    ).json()
    org = client.post(
        "/api/v1/organizations",
        headers=admin_headers,
        json={
            "name": "Relief Team",
            "slug": "relief-team",
            "organization_type": "ngo",
            "primary_region_id": reg["id"],
        },
    ).json()
    org = client.patch(
        f"/api/v1/organizations/{org['id']}",
        headers=admin_headers,
        json={"expected_version": 1, "verification_status": "verified"},
    ).json()

    reg_orm = db_session.get(Region, uuid.UUID(reg["id"]))
    org_orm = db_session.get(Organization, uuid.UUID(org["id"]))
    assert reg_orm is not None and org_orm is not None

    _, op_headers = create_authed_user(
        db_session, client, memberships=((org_orm, reg_orm, MembershipRole.OPERATOR),)
    )
    vol_user, vol_headers = create_authed_user(
        db_session,
        client,
        email="vol@example.org",
        memberships=((org_orm, reg_orm, MembershipRole.VOLUNTEER),),
    )
    user = {"id": str(vol_user.id)}

    # Skills CRUD (platform admin manages taxonomy)
    temp_sk = client.post(
        "/api/v1/skills", headers=admin_headers, json={"code": "tmp_sk", "name": "Temp Skill"}
    ).json()
    assert client.get(f"/api/v1/skills/{temp_sk['id']}", headers=vol_headers).status_code == 200
    assert (
        client.patch(
            f"/api/v1/skills/{temp_sk['id']}",
            headers=admin_headers,
            json={"category": "ops"},
        ).status_code
        == 200
    )
    assert client.delete(f"/api/v1/skills/{temp_sk['id']}", headers=admin_headers).status_code == 204

    sk = client.post(
        "/api/v1/skills", headers=admin_headers, json={"code": "logistics", "name": "Logistics"}
    ).json()
    assert len(client.get("/api/v1/skills", headers=vol_headers).json()["items"]) == 1

    # Qualification + Availability (volunteer submits, admin/coord verifies)
    qual = client.post(
        "/api/v1/qualifications",
        headers=vol_headers,
        json={
            "user_id": user["id"],
            "skill_id": sk["id"],
            "credential_title": "Logistics Lead",
            "issuing_authority": "GAITH Academy",
            "valid_from": (date.today() - timedelta(days=5)).isoformat(),
            "valid_until": (date.today() + timedelta(days=60)).isoformat(),
        },
    ).json()
    assert len(client.get("/api/v1/qualifications", headers=vol_headers).json()["items"]) == 1
    assert client.get(f"/api/v1/qualifications/{qual['id']}", headers=vol_headers).status_code == 200
    assert (
        client.patch(
            f"/api/v1/qualifications/{qual['id']}",
            headers=admin_headers,
            json={"verification_status": "verified"},
        ).status_code
        == 200
    )

    avail = client.put(
        f"/api/v1/volunteers/{user['id']}/availability",
        headers=vol_headers,
        json={"availability_status": "available", "approx_region_id": reg["id"]},
    )
    assert avail.status_code == 200
    assert client.get(f"/api/v1/volunteers/{user['id']}/availability", headers=op_headers).status_code == 200

    # Mission, stock, allocation, assignment, delivery, feedback
    now = datetime.now(timezone.utc).isoformat()
    inc = client.post(
        "/api/v1/incidents",
        headers=op_headers,
        json={"title": "Flood", "severity": "high", "region_id": reg["id"], "started_at": now},
    ).json()
    item = client.post(
        "/api/v1/items",
        headers=admin_headers,
        json={"name": "Food Pack", "category": "food", "canonical_unit": "pack"},
    ).json()
    loc = client.post(
        "/api/v1/stock-locations",
        headers=op_headers,
        json={"name": "Depot", "organization_id": org["id"], "region_id": reg["id"]},
    ).json()
    cp = client.post(
        "/api/v1/collection-points",
        headers=op_headers,
        json={
            "name": "CP",
            "organization_id": org["id"],
            "region_id": reg["id"],
            "stock_location_id": loc["id"],
        },
    ).json()
    client.post(
        "/api/v1/stock/receipts",
        headers=op_headers,
        json={
            "collection_point_id": cp["id"],
            "handoff_reference": "HO-M1",
            "item_id": item["id"],
            "received_quantity": 50,
            "batch_code": "LOT-M1",
        },
    )
    bal_id = client.get("/api/v1/stock", headers=op_headers).json()["items"][0]["id"]

    need = client.post(
        "/api/v1/needs",
        headers=op_headers,
        json={
            "incident_id": inc["id"],
            "region_id": reg["id"],
            "subject_type": "incident",
            "item_id": item["id"],
            "category": "food",
            "required_quantity": 40,
        },
    ).json()
    client.post(
        f"/api/v1/needs/{need['id']}/revisions",
        headers=op_headers,
        json={
            "expected_version": 1,
            "target_quantity": 40,
            "priority": "urgent",
            "verification_status": "verified",
            "rationale": "Verified",
        },
    )

    mission = client.post(
        "/api/v1/missions",
        headers=op_headers,
        json={
            "incident_id": inc["id"],
            "organization_id": org["id"],
            "region_id": reg["id"],
            "title": "Food Delivery",
            "mission_type": "commodity",
        },
    ).json()
    m_id = mission["id"]
    assert len(client.get("/api/v1/missions", headers=op_headers).json()["items"]) == 1
    assert client.get(f"/api/v1/missions/{m_id}", headers=op_headers).status_code == 200
    assert (
        client.patch(
            f"/api/v1/missions/{m_id}",
            headers=op_headers,
            json={"expected_version": 1, "title": "Food Delivery 1"},
        ).status_code
        == 200
    )

    # Candidates list before assignment
    cands = client.get(f"/api/v1/missions/{m_id}/candidates", headers=op_headers)
    assert cands.status_code == 200
    assert len(cands.json()) == 1

    # Reserve, partial release, dispatch
    alloc = client.post(
        f"/api/v1/missions/{m_id}/allocations",
        headers=op_headers,
        json={"need_id": need["id"], "lot_balance_id": bal_id, "quantity": 30},
    ).json()
    a_id = alloc["id"]
    assert len(client.get(f"/api/v1/missions/{m_id}/allocations", headers=op_headers).json()["items"]) == 1
    assert client.get(f"/api/v1/allocations/{a_id}", headers=op_headers).status_code == 200

    assert (
        client.post(
            f"/api/v1/allocations/{a_id}/release",
            headers=op_headers,
            json={"expected_version": 1, "quantity": 5, "reason": "Trim reservation"},
        ).status_code
        == 200
    )

    # Assign & accept
    asgn = client.post(
        f"/api/v1/missions/{m_id}/assignments",
        headers=op_headers,
        json={"user_id": user["id"], "role_in_mission": "driver"},
    ).json()
    asgn_id = asgn["id"]
    assert len(client.get(f"/api/v1/missions/{m_id}/assignments", headers=op_headers).json()["items"]) == 1
    assert len(client.get("/api/v1/assignments", headers=vol_headers).json()["items"]) == 1
    assert client.get(f"/api/v1/assignments/{asgn_id}", headers=vol_headers).status_code == 200
    assert (
        client.post(
            f"/api/v1/assignments/{asgn_id}/respond",
            headers=vol_headers,
            json={"expected_version": 1, "status": "accepted"},
        ).status_code
        == 200
    )

    # Test second offer + revoke
    user2 = client.post(
        "/api/v1/users",
        headers=admin_headers,
        json={"email": "vol2@example.org", "full_name": "V2", "password": "synthetic-password-123"},
    ).json()
    asgn2 = client.post(
        f"/api/v1/missions/{m_id}/assignments",
        headers=op_headers,
        json={"user_id": user2["id"]},
    ).json()
    assert (
        client.post(
            f"/api/v1/assignments/{asgn2['id']}/revoke",
            headers=op_headers,
            json={"expected_version": 1, "reason": "Not needed"},
        ).status_code
        == 200
    )

    # Start mission -> dispatch -> custody disposition (return 5) -> vol delivers 20 -> op verifies -> complete
    assert (
        client.post(
            f"/api/v1/missions/{m_id}/actions",
            headers=op_headers,
            json={"action": "start", "expected_version": 4},
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/api/v1/allocations/{a_id}/dispatch",
            headers=op_headers,
            json={"expected_version": 2, "quantity": 25, "reason": "Loaded truck"},
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/api/v1/allocations/{a_id}/custody-disposition",
            headers=op_headers,
            json={
                "expected_version": 3,
                "disposition": "returned",
                "quantity": 5,
                "reason": "5 returned unused",
            },
        ).status_code
        == 200
    )

    # Re-fetch vol_headers? No need, accepted_mission_ids are loaded per request in AuthContext.load!
    dlv_res = client.post(
        f"/api/v1/missions/{m_id}/deliveries",
        headers=vol_headers,
        json={
            "assignment_id": asgn_id,
            "client_observation_id": "obs-api-1",
            "handoff_reference": "HO-API-1",
            "evidence_type": "signed_sheet",
            "lines": [{"allocation_id": a_id, "reported_quantity": 20}],
        },
    )
    assert dlv_res.status_code == 201
    dlv_id = dlv_res.json()["id"]
    assert len(client.get("/api/v1/deliveries", headers=op_headers).json()["items"]) == 1
    assert client.get(f"/api/v1/deliveries/{dlv_id}", headers=op_headers).status_code == 200

    rev_dlv = client.post(
        f"/api/v1/deliveries/{dlv_id}/review",
        headers=op_headers,
        json={
            "expected_version": 1,
            "review_status": "verified",
            "lines": [{"allocation_id": a_id, "quantity": 20}],
            "reason": "Verified",
        },
    )
    assert rev_dlv.status_code == 200
    assert rev_dlv.json()["review_status"] == "verified"

    assert (
        client.post(
            f"/api/v1/missions/{m_id}/actions",
            headers=op_headers,
            json={"action": "complete", "expected_version": 5},
        ).status_code
        == 200
    )

    # Feedback
    fb_res = client.post(
        "/api/v1/feedback",
        headers=vol_headers,
        json={"incident_id": inc["id"], "mission_id": m_id, "delivery_id": dlv_id, "narrative": "Secret feedback"},
    )
    assert fb_res.status_code == 201
    fb = fb_res.json()
    assert "narrative" not in fb
    assert len(client.get("/api/v1/feedback", headers=op_headers).json()["items"]) == 1
    assert client.get(f"/api/v1/feedback/{fb['id']}", headers=op_headers).status_code == 200

    # Audit events populated
    audits = client.get("/api/v1/audit-events", headers=admin_headers).json()["items"]
    assert len(audits) >= 5
    assert client.get(f"/api/v1/audit-events/{audits[0]['id']}", headers=admin_headers).status_code == 200


def test_devices_offline_and_openapi_route_coverage(client: TestClient, db_session: Session) -> None:
    _, admin_headers = create_authed_user(db_session, client, global_roles=("admin",))
    reg = make_region(db_session)
    org = make_verified_org(db_session, region=reg)
    inc = make_incident(db_session, reg, org=org)
    dev_orm, cred_orm = make_device_with_credential(db_session, org, reg)
    sos, evt = make_sos_request_with_event(db_session, incident=inc, region=reg)
    _, coord_headers = create_authed_user(
        db_session, client, memberships=((org, reg, MembershipRole.COORDINATOR),)
    )

    now = datetime.now(timezone.utc)
    intent = StatusIntent(
        sos_request_id=sos.id,
        event_id=os.urandom(16),
        request_id=sos.request_id,
        stream_position=1,
        base_revision=1,
        issuer_id=os.urandom(16),
        issuer_seq=1,
        status_code=2,
    )
    batch = SyncBatch(batch_id=uuid.uuid4(), gateway_device_id=dev_orm.id, item_count=1, accepted_count=1)
    ev = RescueEvidence(
        sos_request_id=sos.id,
        message_event_id=evt.event_id,
        rescue_device_id=dev_orm.id,
        operation_key="resc-api-1",
        evidence_type="local_triage",
        evidence_note="Local note",
    )
    conflict = Conflict(
        sos_request_id=sos.id,
        existing_event_id=evt.event_id,
        conflict_type=ConflictType.REVISION_COLLISION,
    )
    db_session.add_all([intent, batch, ev, conflict])
    db_session.flush()
    db_session.add(
        SyncBatchItem(
            sync_batch_id=batch.id,
            item_index=0,
            message_event_id=evt.event_id,
            disposition=MessageDisposition.ACCEPTED,
        )
    )
    db_session.commit()

    # Devices & credentials API
    d_res = client.post(
        "/api/v1/devices",
        headers=admin_headers,
        json={"device_identifier": "dev-api-2", "device_role": "gateway", "organization_id": str(org.id)},
    )
    assert d_res.status_code == 201
    d_id = d_res.json()["id"]
    assert len(client.get("/api/v1/devices", headers=coord_headers).json()["items"]) == 2
    assert client.get(f"/api/v1/devices/{d_id}", headers=coord_headers).status_code == 200
    assert (
        client.patch(
            f"/api/v1/devices/{d_id}",
            headers=admin_headers,
            json={"is_active": False},
        ).status_code
        == 200
    )

    import base64

    pk_b64 = base64.urlsafe_b64encode(os.urandom(32)).rstrip(b"=").decode("ascii")
    cred_res = client.post(
        f"/api/v1/devices/{d_id}/credentials",
        headers=admin_headers,
        json={
            "device_id": d_id,
            "key_id": os.urandom(16).hex(),
            "purpose": "signing",
            "algorithm": "Ed25519",
            "public_key_bytes": pk_b64,
            "valid_from": (now - timedelta(hours=1)).isoformat(),
            "valid_until": (now + timedelta(days=7)).isoformat(),
        },
    )
    assert cred_res.status_code == 201
    cred_id = cred_res.json()["id"]
    assert (
        len(client.get(f"/api/v1/devices/{d_id}/credentials", headers=coord_headers).json()["items"])
        == 1
    )
    assert client.get(f"/api/v1/device-credentials/{cred_id}", headers=coord_headers).status_code == 200
    assert (
        client.post(
            f"/api/v1/device-credentials/{cred_id}/revoke",
            headers=admin_headers,
            json={"revocation_reason": "Lost handset"},
        ).status_code
        == 200
    )

    # Offline staff projection & conflict review endpoints (authenticated & scoped)
    assert len(client.get("/api/v1/offline/sos-requests", headers=coord_headers).json()["items"]) == 1
    assert client.get(f"/api/v1/offline/sos-requests/{sos.id}", headers=coord_headers).status_code == 200
    ev_resp = client.get(f"/api/v1/offline/sos-requests/{sos.id}/events", headers=coord_headers)
    assert ev_resp.status_code == 200
    assert "raw_packet" not in ev_resp.json()["items"][0]

    si_resp = client.get(
        f"/api/v1/offline/sos-requests/{sos.id}/status-intents", headers=coord_headers
    )
    assert si_resp.status_code == 200
    assert "signed_packet" not in si_resp.json()["items"][0]

    assert len(client.get("/api/v1/offline/sync-batches", headers=coord_headers).json()["items"]) == 1
    assert client.get(f"/api/v1/offline/sync-batches/{batch.id}", headers=coord_headers).status_code == 200

    assert len(client.get("/api/v1/offline/rescue-evidence", headers=coord_headers).json()["items"]) == 1
    assert client.get(f"/api/v1/offline/rescue-evidence/{ev.id}", headers=coord_headers).status_code == 200
    assert (
        client.post(
            f"/api/v1/offline/rescue-evidence/{ev.id}/review",
            headers=coord_headers,
            json={"review_status": "verified"},
        ).status_code
        == 200
    )

    assert len(client.get("/api/v1/conflicts", headers=coord_headers).json()["items"]) == 1
    assert client.get(f"/api/v1/conflicts/{conflict.id}", headers=coord_headers).status_code == 200
    assert (
        client.post(
            f"/api/v1/conflicts/{conflict.id}/decisions",
            headers=coord_headers,
            json={"resolution_status": "resolved", "resolution_notes": "Kept latest snapshot"},
        ).status_code
        == 200
    )

    # Verify OpenAPI schema exposes expected 120 paths / 169 operations
    spec = app.openapi()
    op_count = sum(
        len([m for m in methods if m in ("get", "post", "put", "patch", "delete")])
        for methods in spec["paths"].values()
    )
    assert len(spec["paths"]) == 120
    assert op_count == 169
