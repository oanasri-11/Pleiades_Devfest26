"""API integration tests for Public, Donations, Inventory, and Transfers domains."""

from datetime import datetime, timezone
import uuid

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Organization, Region
from app.models.enums import MembershipRole
from tests.factories import create_authed_user


def _setup_org_region_item(client: TestClient, admin_headers: dict[str, str], suffix: str):
    reg = client.post(
        "/api/v1/regions",
        headers=admin_headers,
        json={"name": f"Region {suffix}", "level_type": "wilaya"},
    ).json()
    org = client.post(
        "/api/v1/organizations",
        headers=admin_headers,
        json={
            "name": f"Org {suffix}",
            "slug": f"org-{suffix}",
            "organization_type": "ngo",
            "primary_region_id": reg["id"],
        },
    ).json()
    org = client.patch(
        f"/api/v1/organizations/{org['id']}",
        headers=admin_headers,
        json={"expected_version": 1, "verification_status": "verified"},
    ).json()
    item = client.post(
        "/api/v1/items",
        headers=admin_headers,
        json={"name": f"Blanket {suffix}", "category": "blankets_supplies", "canonical_unit": "unit"},
    ).json()
    return reg, org, item


def test_public_donations_inventory_and_transfers_api(
    client: TestClient,
    db_session: Session,
) -> None:
    _, admin_headers = create_authed_user(db_session, client, global_roles=("admin",))
    reg, org1, item = _setup_org_region_item(client, admin_headers, "pub1")
    _, org2, _ = _setup_org_region_item(client, admin_headers, "pub2")

    reg_orm = db_session.get(Region, uuid.UUID(reg["id"]))
    org1_orm = db_session.get(Organization, uuid.UUID(org1["id"]))
    org2_orm = db_session.get(Organization, uuid.UUID(org2["id"]))
    assert reg_orm is not None and org1_orm is not None and org2_orm is not None

    _, org1_headers = create_authed_user(
        db_session, client, memberships=((org1_orm, reg_orm, MembershipRole.OPERATOR),)
    )
    _, org2_headers = create_authed_user(
        db_session, client, memberships=((org2_orm, reg_orm, MembershipRole.OPERATOR),)
    )
    now = datetime.now(timezone.utc).isoformat()

    # Items get/list/patch/delete
    temp_item_id = client.post(
        "/api/v1/items",
        headers=admin_headers,
        json={"name": "Disposable", "category": "other", "canonical_unit": "unit"},
    ).json()["id"]
    assert client.get(f"/api/v1/items/{temp_item_id}", headers=org1_headers).status_code == 200
    assert len(client.get("/api/v1/items", headers=org1_headers).json()["items"]) >= 2
    assert (
        client.patch(
            f"/api/v1/items/{temp_item_id}",
            headers=admin_headers,
            json={"name": "Disposable 2"},
        ).status_code
        == 200
    )
    assert client.delete(f"/api/v1/items/{temp_item_id}", headers=admin_headers).status_code == 204

    # Stock locations & Collection points (each org creates its own)
    loc1 = client.post(
        "/api/v1/stock-locations",
        headers=org1_headers,
        json={
            "name": "Warehouse 1",
            "organization_id": org1["id"],
            "region_id": reg["id"],
            "location_type": "warehouse",
        },
    ).json()
    loc2 = client.post(
        "/api/v1/stock-locations",
        headers=org2_headers,
        json={
            "name": "Warehouse 2",
            "organization_id": org2["id"],
            "region_id": reg["id"],
            "location_type": "hub",
        },
    ).json()
    assert len(client.get("/api/v1/stock-locations", headers=org1_headers).json()["items"]) == 1
    assert client.get(f"/api/v1/stock-locations/{loc1['id']}", headers=org1_headers).status_code == 200
    assert (
        client.patch(
            f"/api/v1/stock-locations/{loc1['id']}",
            headers=org1_headers,
            json={"name": "Warehouse 1 Main"},
        ).status_code
        == 200
    )

    cp_res = client.post(
        "/api/v1/collection-points",
        headers=org1_headers,
        json={
            "name": "Central Drop-off",
            "organization_id": org1["id"],
            "region_id": reg["id"],
            "stock_location_id": loc1["id"],
            "max_capacity_units": 500,
        },
    )
    assert cp_res.status_code == 201
    cp_id = cp_res.json()["id"]
    assert client.get("/api/v1/collection-points", headers=org1_headers).status_code == 200
    assert client.get(f"/api/v1/collection-points/{cp_id}", headers=org1_headers).status_code == 200
    assert (
        client.patch(
            f"/api/v1/collection-points/{cp_id}",
            headers=admin_headers,
            json={"is_verified": True},
        ).status_code
        == 200
    )

    # Create incident + verified need (>= 10 units so offer is published)
    inc = client.post(
        "/api/v1/incidents",
        headers=org1_headers,
        json={"title": "Winter Storm", "severity": "high", "region_id": reg["id"], "started_at": now},
    ).json()
    need = client.post(
        "/api/v1/needs",
        headers=org1_headers,
        json={
            "incident_id": inc["id"],
            "region_id": reg["id"],
            "subject_type": "incident",
            "item_id": item["id"],
            "category": "blankets_supplies",
            "priority": "urgent",
            "required_quantity": 100,
        },
    ).json()
    client.post(
        f"/api/v1/needs/{need['id']}/revisions",
        headers=org1_headers,
        json={
            "expected_version": 1,
            "target_quantity": 100,
            "priority": "urgent",
            "verification_status": "verified",
            "rationale": "Verified winter demand",
        },
    )

    # Public offers & statistics remain accessible anonymously with safe labels
    offers = client.get(f"/api/v1/public/offers?region_id={reg['id']}").json()
    assert len(offers) == 1
    assert offers[0]["quantity_band"] == "50-199"
    assert offers[0]["item_name"] == "Blanket pub1"
    assert offers[0]["region_name"] == "Region pub1"
    assert offers[0]["collection_point_name"] == "Central Drop-off"
    stats_resp = client.get("/api/v1/public/statistics")
    assert stats_resp.status_code == 200
    assert stats_resp.json()[0]["region_name"] == "Region pub1"

    # Public pledge create, status, drop-off lookup, and cancel
    pledge_res = client.post(
        "/api/v1/public/pledges",
        json={
            "offer_ref": offers[0]["offer_ref"],
            "collection_point_id": cp_id,
            "quantity": 40,
        },
    )
    assert pledge_res.status_code == 201
    pledge_data = pledge_res.json()
    pg_id = pledge_data["pledge_id"]
    token = pledge_data["management_token"]
    drop_off_ref = pledge_data["drop_off_ref"]

    status_res = client.post(
        f"/api/v1/public/pledges/{pg_id}/status",
        json={"management_token": token},
    )
    assert status_res.status_code == 200
    assert status_res.json()["outstanding_total"] == 40

    assert (
        client.get(
            f"/api/v1/collection-points/{cp_id}/drop-offs/{drop_off_ref}",
            headers=org1_headers,
        ).status_code
        == 200
    )
    assert len(client.get("/api/v1/pledge-groups", headers=org1_headers).json()["items"]) == 1
    assert client.get(f"/api/v1/pledge-groups/{pg_id}", headers=org1_headers).status_code == 200

    # Physical receipt consuming 25 units, then cancel remaining 15
    rec_res = client.post(
        "/api/v1/stock/receipts",
        headers=org1_headers,
        json={
            "collection_point_id": cp_id,
            "pledge_group_id": pg_id,
            "handoff_reference": "CP-HO-1",
            "item_id": item["id"],
            "received_quantity": 25,
            "condition": "good",
            "batch_code": "B-001",
        },
    )
    assert rec_res.status_code == 201
    rec_id = rec_res.json()["id"]
    assert rec_res.json()["unassigned_quantity"] == 0

    assert len(client.get("/api/v1/receipts", headers=org1_headers).json()["items"]) == 1
    assert client.get(f"/api/v1/receipts/{rec_id}", headers=org1_headers).status_code == 200

    cancel_res = client.post(
        f"/api/v1/public/pledges/{pg_id}/cancel",
        json={"management_token": token},
    )
    assert cancel_res.status_code == 200
    assert cancel_res.json()["status"] == "cancelled"
    assert cancel_res.json()["received_total"] == 25

    # Lots, balances, adjustments, movements
    lots = client.get("/api/v1/lots", headers=org1_headers).json()["items"]
    assert len(lots) == 1
    lot_id = lots[0]["id"]
    assert client.get(f"/api/v1/lots/{lot_id}", headers=org1_headers).status_code == 200
    assert (
        client.patch(
            f"/api/v1/lots/{lot_id}", headers=org1_headers, json={"notes": "Inspected"}
        ).status_code
        == 200
    )

    stock = client.get("/api/v1/stock", headers=org1_headers).json()["items"]
    assert len(stock) == 1
    bal_id = stock[0]["id"]
    assert stock[0]["on_hand"] == 25

    adj = client.post(
        "/api/v1/stock/adjustments",
        headers=org1_headers,
        json={"lot_balance_id": bal_id, "quantity_delta": 5, "reason": "Cycle count +5"},
    )
    assert adj.status_code == 200
    assert adj.json()["on_hand"] == 30

    moves = client.get("/api/v1/stock/movements", headers=org1_headers).json()["items"]
    assert len(moves) == 2
    assert (
        client.get(f"/api/v1/stock/movements/{moves[0]['id']}", headers=org1_headers).status_code
        == 200
    )

    # Transfer API: propose (org1) -> accept origin (org1) & dest (org2) -> reserve & dispatch (org1) -> receive (org2)
    tr_res = client.post(
        "/api/v1/transfers",
        headers=org1_headers,
        json={
            "destination_location_id": loc2["id"],
            "reason": "Rebalance to Hub 2",
            "lines": [{"source_lot_balance_id": bal_id, "quantity": 10}],
        },
    )
    assert tr_res.status_code == 201
    tr = tr_res.json()
    tr_id = tr["id"]
    line_id = tr["lines"][0]["id"]

    assert len(client.get("/api/v1/transfers", headers=org1_headers).json()["items"]) == 1
    assert client.get(f"/api/v1/transfers/{tr_id}", headers=org2_headers).status_code == 200

    for hdrs, step in (
        (org1_headers, {"action": "accept", "expected_version": 1, "side": "origin"}),
        (org2_headers, {"action": "accept", "expected_version": 2, "side": "destination"}),
        (org1_headers, {"action": "reserve", "expected_version": 3}),
        (org1_headers, {"action": "dispatch", "expected_version": 4}),
        (
            org2_headers,
            {
                "action": "receive",
                "expected_version": 5,
                "lines": [{"line_id": line_id, "quantity": 10}],
            },
        ),
    ):
        act = client.post(f"/api/v1/transfers/{tr_id}/actions", headers=hdrs, json=step)
        assert act.status_code == 200
    assert act.json()["status"] == "received"
