"""Security, data-minimization, injection resistance, and immutability tests."""

import os
import uuid

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import AuditEvent, Feedback, StatusIntent
from app.models.enums import MembershipRole
from tests.factories import (
    create_authed_user,
    make_collection_point,
    make_device_with_credential,
    make_incident,
    make_item,
    make_region,
    make_sos_request_with_event,
    make_stock_location,
    make_verified_need,
    make_verified_org,
)


def test_no_sensitive_or_restricted_fields_leaked_across_api(
    client: TestClient,
    db_session: Session,
) -> None:
    reg = make_region(db_session)
    org = make_verified_org(db_session, region=reg)
    item = make_item(db_session)
    loc = make_stock_location(db_session, org, reg)
    cp = make_collection_point(db_session, org, reg, stock_location=loc)
    inc = make_incident(db_session, reg, org=org)
    need = make_verified_need(db_session, inc, reg, item, required_quantity=50)
    dev, _ = make_device_with_credential(db_session, org, reg)
    sos, evt = make_sos_request_with_event(db_session, incident=inc, region=reg)
    db_session.add(
        StatusIntent(
            sos_request_id=sos.id,
            event_id=os.urandom(16),
            request_id=sos.request_id,
            stream_position=1,
            base_revision=1,
            issuer_id=os.urandom(16),
            issuer_seq=1,
            status_code=2,
            signed_packet=b"secret-signed-bytes",
        )
    )
    db_session.add(
        Feedback(incident_id=inc.id, narrative="Highly sensitive beneficiary narrative")
    )
    db_session.commit()

    _, op_headers = create_authed_user(
        db_session, client, memberships=((org, reg, MembershipRole.OPERATOR),)
    )

    # Public endpoints never expose private need_id or management_token_hash
    offers = client.get("/api/v1/public/offers").json()
    assert len(offers) == 1
    assert "need_id" not in offers[0]
    pledge = client.post(
        "/api/v1/public/pledges",
        json={
            "offer_ref": offers[0]["offer_ref"],
            "collection_point_id": str(cp.id),
            "quantity": 10,
        },
    ).json()
    pg_resp = client.get(
        f"/api/v1/pledge-groups/{pledge['pledge_id']}", headers=op_headers
    ).json()
    assert "management_token_hash" not in pg_resp
    assert "donor_session_id" not in pg_resp

    # Feedback list omits narrative
    fb_items = client.get("/api/v1/feedback", headers=op_headers).json()["items"]
    assert "narrative" not in fb_items[0]

    # Offline endpoints omit raw_packet, sealed_key, signed_packet
    ev_items = client.get(
        f"/api/v1/offline/sos-requests/{sos.id}/events", headers=op_headers
    ).json()["items"]
    assert "raw_packet" not in ev_items[0]
    assert "recipients" not in ev_items[0]

    si_items = client.get(
        f"/api/v1/offline/sos-requests/{sos.id}/status-intents", headers=op_headers
    ).json()["items"]
    assert "signed_packet" not in si_items[0]


def test_mass_assignment_and_invalid_pagination_rejected(
    client: TestClient,
    db_session: Session,
) -> None:
    _, admin_headers = create_authed_user(db_session, client, global_roles=("admin",))

    # Mass assignment of protected fields rejected with 422 (extra="forbid")
    res_user = client.post(
        "/api/v1/users",
        headers=admin_headers,
        json={
            "email": "mass@example.org",
            "full_name": "Mass Assign",
            "password": "synthetic-password-123",
            "is_verified": True,
            "password_hash": "spoofed",
        },
    )
    assert res_user.status_code == 422

    # Pagination abuse
    assert client.get("/api/v1/users?limit=0", headers=admin_headers).status_code == 422
    assert client.get("/api/v1/users?limit=-10", headers=admin_headers).status_code == 422
    assert client.get("/api/v1/users?limit=500", headers=admin_headers).status_code == 422

    bad_cursor = client.get("/api/v1/users?cursor=@@@=", headers=admin_headers)
    assert bad_cursor.status_code == 400
    assert bad_cursor.json()["code"] == "INVALID_CURSOR"

    empty_cursor = client.get("/api/v1/users?cursor=", headers=admin_headers)
    assert empty_cursor.status_code == 400


def test_sql_injection_and_error_sanitization(
    client: TestClient,
    db_session: Session,
) -> None:
    _, admin_headers = create_authed_user(db_session, client, global_roles=("admin",))
    sqli_payloads = [
        "' OR 1=1 --",
        "\"; DROP TABLE users; --",
        "' UNION SELECT * FROM users --",
    ]
    for payload in sqli_payloads:
        res = client.get("/api/v1/regions", headers=admin_headers, params={"level_type": payload})
        assert res.status_code == 200
        assert res.json() == {"items": [], "next_cursor": None}

        res_id = client.get(f"/api/v1/users/{payload}", headers=admin_headers)
        assert res_id.status_code == 422

    # DomainError JSON omits tracebacks / SQL
    missing = client.get(f"/api/v1/users/{uuid.uuid4()}", headers=admin_headers)
    assert missing.status_code == 404
    body = missing.json()
    assert set(body.keys()) == {"code", "retryable", "detail"}
    assert body["code"] == "NOT_FOUND"
    assert "SELECT" not in body["detail"].upper()


def test_immutability_of_historical_endpoints_and_delete_protection(
    client: TestClient,
    db_session: Session,
) -> None:
    reg = make_region(db_session)
    org = make_verified_org(db_session, region=reg)
    make_incident(db_session, reg, org=org)
    sos, _ = make_sos_request_with_event(db_session, region=reg)
    audit = AuditEvent(
        operation_id=uuid.uuid4(),
        organization_id=org.id,
        action="test.audit",
        change_code="TEST",
        entity_domain="test",
    )
    db_session.add(audit)
    db_session.commit()

    _, admin_headers = create_authed_user(db_session, client, global_roles=("admin",))

    # Immutable resources reject PATCH/PUT/DELETE with 405 Method Not Allowed
    for path in (
        f"/api/v1/audit-events/{audit.id}",
        f"/api/v1/offline/sos-requests/{sos.id}/events",
        "/api/v1/stock/movements",
        "/api/v1/receipts",
        "/api/v1/identity-links",
        "/api/v1/feedback",
    ):
        assert client.delete(path, headers=admin_headers).status_code == 405
        assert client.patch(path, headers=admin_headers, json={}).status_code == 405
        assert client.put(path, headers=admin_headers, json={}).status_code == 405

    # Referenced region cannot be deleted (409 CONSTRAINT_VIOLATION)
    del_res = client.delete(f"/api/v1/regions/{reg.id}", headers=admin_headers)
    assert del_res.status_code == 409
    assert del_res.json()["code"] == "CONSTRAINT_VIOLATION"
