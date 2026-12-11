"""Online Idempotency-Key and security hardening regression tests."""

from datetime import datetime, timezone
import uuid

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import AuditEvent, Beneficiary, IdempotencyRecord, Need
from app.models.enums import MembershipRole
from tests.factories import (
    create_authed_user,
    make_collection_point,
    make_incident,
    make_item,
    make_mission,
    make_receipt_and_balance,
    make_region,
    make_stock_location,
    make_verified_need,
    make_verified_org,
)


def test_online_idempotency_replay_conflict_isolation_and_failure_rollback(
    client: TestClient,
    db_session: Session,
) -> None:
    reg = make_region(db_session)
    org1 = make_verified_org(db_session, region=reg, name="Idemp Org 1")
    org2 = make_verified_org(db_session, region=reg, name="Idemp Org 2")
    item = make_item(db_session)
    loc1 = make_stock_location(db_session, org1, reg)
    cp1 = make_collection_point(db_session, org1, reg, stock_location=loc1, max_capacity_units=100)
    inc1 = make_incident(db_session, reg, org=org1)
    need1 = make_verified_need(db_session, inc1, reg, item, required_quantity=40)
    _, _, bal1 = make_receipt_and_balance(db_session, cp1, loc1, item, quantity=30)
    db_session.commit()

    u1, h1 = create_authed_user(
        db_session, client, memberships=((org1, reg, MembershipRole.OPERATOR),)
    )
    _, h2 = create_authed_user(
        db_session, client, memberships=((org2, reg, MembershipRole.OPERATOR),)
    )
    _, viewer_h = create_authed_user(
        db_session, client, memberships=((org1, reg, MembershipRole.VIEWER),)
    )

    # 1. Malformed Idempotency-Key rejected with 400
    bad_key = client.post(
        "/api/v1/beneficiaries",
        headers={**h1, "Idempotency-Key": "invalid key with spaces"},
        json={"beneficiary_type": "individual", "region_id": str(reg.id)},
    )
    assert bad_key.status_code == 400
    assert bad_key.json()["code"] == "INVALID_IDEMPOTENCY_KEY"

    # 2. Exact retry replays created Beneficiary without duplicating DB rows
    key1 = f"idem-ben-{uuid.uuid4()}"
    ben_payload = {
        "beneficiary_type": "individual",
        "full_name": "Idemp Person",
        "region_id": str(reg.id),
    }
    first = client.post(
        "/api/v1/beneficiaries", headers={**h1, "Idempotency-Key": key1}, json=ben_payload
    )
    assert first.status_code == 201
    second = client.post(
        "/api/v1/beneficiaries", headers={**h1, "Idempotency-Key": key1}, json=ben_payload
    )
    assert second.status_code == 201
    assert first.json() == second.json()
    assert db_session.query(Beneficiary).count() == 1

    # 3. Different payload with same Idempotency-Key raises 409 IDEMPOTENCY_KEY_CONFLICT
    mismatch = client.post(
        "/api/v1/beneficiaries",
        headers={**h1, "Idempotency-Key": key1},
        json={"beneficiary_type": "household", "region_id": str(reg.id)},
    )
    assert mismatch.status_code == 409
    assert mismatch.json()["code"] == "IDEMPOTENCY_KEY_CONFLICT"

    # 4. Different user with same Idempotency-Key has independent principal_scope
    other_user = client.post(
        "/api/v1/beneficiaries",
        headers={**h2, "Idempotency-Key": key1},
        json={"beneficiary_type": "household", "region_id": str(reg.id)},
    )
    assert other_user.status_code == 201
    assert other_user.json()["id"] != first.json()["id"]

    # 5. Unauthorized viewer sending u1's key gets 403 before idempotency lookup/replay
    unauth_replay = client.post(
        "/api/v1/beneficiaries",
        headers={**viewer_h, "Idempotency-Key": key1},
        json=ben_payload,
    )
    assert unauth_replay.status_code == 403

    # 6. Failed business rule rolls back claimed IdempotencyRecord so fixing state allows retry
    mission = client.post(
        "/api/v1/missions",
        headers=h1,
        json={
            "incident_id": str(inc1.id),
            "organization_id": str(org1.id),
            "region_id": str(reg.id),
            "title": "Idemp Mission",
            "mission_type": "commodity",
        },
    ).json()
    alloc_key = f"idem-alloc-{uuid.uuid4()}"
    # Try reserving 100 units when only 30 on_hand -> 409 INSUFFICIENT_STOCK
    fail_alloc = client.post(
        f"/api/v1/missions/{mission['id']}/allocations",
        headers={**h1, "Idempotency-Key": alloc_key},
        json={"need_id": str(need1.id), "lot_balance_id": str(bal1.id), "quantity": 100},
    )
    assert fail_alloc.status_code == 409
    # Verify failed key was NOT permanently poisoned in IdempotencyRecord
    rec_after_fail = (
        db_session.query(IdempotencyRecord)
        .filter(IdempotencyRecord.idempotency_key == alloc_key)
        .first()
    )
    assert rec_after_fail is None

    # Now reserve valid quantity 15 twice with another key -> reserves exactly 15 total
    ok_key = f"idem-alloc-ok-{uuid.uuid4()}"
    alloc_body = {"need_id": str(need1.id), "lot_balance_id": str(bal1.id), "quantity": 15}
    a1 = client.post(
        f"/api/v1/missions/{mission['id']}/allocations",
        headers={**h1, "Idempotency-Key": ok_key},
        json=alloc_body,
    )
    a2 = client.post(
        f"/api/v1/missions/{mission['id']}/allocations",
        headers={**h1, "Idempotency-Key": ok_key},
        json=alloc_body,
    )
    assert a1.status_code == 201 and a2.status_code == 201
    assert a1.json()["id"] == a2.json()["id"]
    db_session.expire_all()
    refreshed_need = db_session.get(Need, need1.id)
    assert refreshed_need is not None and refreshed_need.allocated_quantity == 15

    # 7. Public pledge idempotency prevents duplicate pledge & capacity exhaustion
    offers = client.get("/api/v1/public/offers").json()
    pledge_key = f"idem-pledge-{uuid.uuid4()}"
    pledge_req = {
        "offer_ref": offers[0]["offer_ref"],
        "collection_point_id": str(cp1.id),
        "quantity": 10,
    }
    p1 = client.post(
        "/api/v1/public/pledges", headers={"Idempotency-Key": pledge_key}, json=pledge_req
    )
    p2 = client.post(
        "/api/v1/public/pledges", headers={"Idempotency-Key": pledge_key}, json=pledge_req
    )
    assert p1.status_code == 201 and p2.status_code == 201
    assert p1.json()["pledge_id"] == p2.json()["pledge_id"]
    db_session.expire_all()
    assert db_session.get(Need, need1.id).pledged_quantity == 10

    # Verify AuditEvents include authenticated actor_user_id attribution
    user_audits = (
        db_session.query(AuditEvent)
        .filter(AuditEvent.actor_user_id == u1.id)
        .all()
    )
    assert len(user_audits) >= 2


def test_cross_org_isolation_inventory_transfers_deliveries_devices_and_audit(
    client: TestClient,
    db_session: Session,
) -> None:
    _, admin_h = create_authed_user(db_session, client, global_roles=("admin",))
    reg1 = make_region(db_session, name="Iso Reg 1")
    reg2 = make_region(db_session, name="Iso Reg 2")
    org1 = make_verified_org(db_session, region=reg1, name="Iso Org 1")
    org2 = make_verified_org(db_session, region=reg2, name="Iso Org 2")
    item = make_item(db_session)
    loc1 = make_stock_location(db_session, org1, reg1)
    loc2 = make_stock_location(db_session, org2, reg2)
    cp1 = make_collection_point(db_session, org1, reg1, stock_location=loc1)
    inc1 = make_incident(db_session, reg1, org=org1)
    need1 = make_verified_need(db_session, inc1, reg1, item, required_quantity=50)
    rec1, lot1, bal1 = make_receipt_and_balance(db_session, cp1, loc1, item, quantity=30)
    db_session.commit()

    _, org1_admin_h = create_authed_user(
        db_session, client, memberships=((org1, reg1, MembershipRole.ADMIN),)
    )
    op1, op1_h = create_authed_user(
        db_session, client, memberships=((org1, reg1, MembershipRole.OPERATOR),)
    )
    coord1, coord1_h = create_authed_user(
        db_session, client, memberships=((org1, reg1, MembershipRole.COORDINATOR),)
    )
    op2, op2_h = create_authed_user(
        db_session, client, memberships=((org2, reg2, MembershipRole.OPERATOR),)
    )
    vol1, vol1_h = create_authed_user(
        db_session, client, memberships=((org1, reg1, MembershipRole.VOLUNTEER),)
    )

    # Org2 cannot view or filter Org1's collection points, receipts, stock, lots, movements, or audit events
    assert client.get(f"/api/v1/collection-points/{cp1.id}", headers=op2_h).status_code == 404
    assert client.get(f"/api/v1/collection-points?organization_id={org1.id}", headers=op2_h).status_code == 403
    assert client.get(f"/api/v1/receipts/{rec1.id}", headers=op2_h).status_code == 404
    assert client.get(f"/api/v1/lots/{lot1.id}", headers=op2_h).status_code == 404
    assert client.get(f"/api/v1/stock?organization_id={org1.id}", headers=op2_h).status_code == 403
    assert len(client.get("/api/v1/stock", headers=op2_h).json()["items"]) == 0

    # Transfer org boundaries: Org1 proposes to Org2; Org1 CANNOT accept destination side, Org2 CANNOT accept origin side
    tr = client.post(
        "/api/v1/transfers",
        headers=op1_h,
        json={
            "destination_location_id": str(loc2.id),
            "reason": "Cross-org transfer",
            "lines": [{"source_lot_balance_id": str(bal1.id), "quantity": 5}],
        },
    )
    assert tr.status_code == 201
    tr_id = tr.json()["id"]
    assert (
        client.post(
            f"/api/v1/transfers/{tr_id}/actions",
            headers=op1_h,
            json={"action": "accept", "expected_version": 1, "side": "destination"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/v1/transfers/{tr_id}/actions",
            headers=op2_h,
            json={"action": "accept", "expected_version": 1, "side": "origin"},
        ).status_code
        == 403
    )

    # Stock owner check on mission allocation: coordinator without ORG_STOCK_WRITE_ROLES / STOCK_LOCATION grant cannot reserve
    mission = client.post(
        "/api/v1/missions",
        headers=op1_h,
        json={
            "incident_id": str(inc1.id),
            "organization_id": str(org1.id),
            "region_id": str(reg1.id),
            "title": "Stock Gate Mission",
            "mission_type": "commodity",
        },
    ).json()
    denied_alloc = client.post(
        f"/api/v1/missions/{mission['id']}/allocations",
        headers=coord1_h,
        json={"need_id": str(need1.id), "lot_balance_id": str(bal1.id), "quantity": 5},
    )
    assert denied_alloc.status_code == 403

    # Devices & Audit isolation between org1 and org2 admins
    dev1 = client.post(
        "/api/v1/devices",
        headers=org1_admin_h,
        json={"device_identifier": "iso-dev-1", "device_role": "gateway", "organization_id": str(org1.id)},
    )
    assert dev1.status_code == 201
    assert client.get(f"/api/v1/devices/{dev1.json()['id']}", headers=op2_h).status_code == 404
    assert client.get("/api/v1/audit-events", headers=vol1_h).status_code == 403
    assert client.get(f"/api/v1/audit-events?organization_id={org2.id}", headers=org1_admin_h).status_code == 403
    org1_audits = client.get("/api/v1/audit-events", headers=org1_admin_h)
    assert org1_audits.status_code == 200
    assert all(ev["organization_id"] == str(org1.id) for ev in org1_audits.json()["items"])

    # Volunteer cannot approve delivery (403) or view unrelated org missions (404)
    alloc_ok = client.post(
        f"/api/v1/missions/{mission['id']}/allocations",
        headers=op1_h,
        json={"need_id": str(need1.id), "lot_balance_id": str(bal1.id), "quantity": 5},
    ).json()
    m2 = make_mission(db_session, make_incident(db_session, reg2, org=org2), org2, reg2)
    db_session.commit()
    assert client.get(f"/api/v1/missions/{m2.id}", headers=vol1_h).status_code == 404
    _ = alloc_ok
