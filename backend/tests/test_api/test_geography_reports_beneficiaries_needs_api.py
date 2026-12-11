"""API integration tests for Geography, Reports, Beneficiaries, and Needs domains."""

from datetime import datetime, timezone
import uuid

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.enums import MembershipRole
from tests.factories import create_authed_user, make_region, make_verified_org


def test_geography_incidents_assessments_and_outcomes_api(
    client: TestClient,
    db_session: Session,
) -> None:
    admin_user, admin_headers = create_authed_user(db_session, client, global_roles=("admin",))
    reg_res = client.post(
        "/api/v1/regions",
        headers=admin_headers,
        json={"name": "Blida", "code": "BLD", "level_type": "wilaya"},
    )
    assert reg_res.status_code == 201
    reg_id = reg_res.json()["id"]

    from app.models import Region

    reg = db_session.get(Region, uuid.UUID(reg_id))
    assert reg is not None
    org = make_verified_org(db_session, region=reg)
    _, op1_headers = create_authed_user(
        db_session, client, memberships=((org, reg, MembershipRole.OPERATOR),)
    )
    _, verifier_headers = create_authed_user(
        db_session, client, memberships=((org, reg, MembershipRole.COORDINATOR),)
    )

    temp_reg_id = client.post(
        "/api/v1/regions",
        headers=admin_headers,
        json={"name": "Temp", "code": "TMP", "level_type": "sector"},
    ).json()["id"]
    assert client.get("/api/v1/regions", headers=op1_headers).status_code == 200
    assert client.get(f"/api/v1/regions/{reg_id}", headers=op1_headers).status_code == 200
    assert (
        client.patch(
            f"/api/v1/regions/{temp_reg_id}",
            headers=admin_headers,
            json={"name": "Temp 2"},
        ).status_code
        == 200
    )
    assert client.delete(f"/api/v1/regions/{temp_reg_id}", headers=admin_headers).status_code == 204

    now = datetime.now(timezone.utc).isoformat()
    inc_res = client.post(
        "/api/v1/incidents",
        headers=op1_headers,
        json={
            "title": "Earthquake Response",
            "hazard_type": "earthquake",
            "severity": "critical",
            "region_id": reg_id,
            "started_at": now,
        },
    )
    assert inc_res.status_code == 201
    inc_id = inc_res.json()["id"]

    assert (
        len(
            client.get(f"/api/v1/incidents?region_id={reg_id}", headers=op1_headers).json()[
                "items"
            ]
        )
        == 1
    )
    assert client.get(f"/api/v1/incidents/{inc_id}", headers=op1_headers).status_code == 200
    assert (
        client.patch(
            f"/api/v1/incidents/{inc_id}",
            headers=op1_headers,
            json={"expected_version": 1, "status": "monitoring"},
        ).status_code
        == 200
    )

    ass_res = client.post(
        "/api/v1/assessments",
        headers=op1_headers,
        json={
            "incident_id": inc_id,
            "region_id": reg_id,
            "coverage_area_label": "North Zone",
            "population_denominator": 1200,
            "observer_type": "user",
            "observed_at": now,
            "summary": "Initial rapid assessment",
            "latitude": "36.470000",
            "longitude": "2.830000",
        },
    )
    assert ass_res.status_code == 201
    ass_data = ass_res.json()
    ass_id = ass_data["id"]
    assert "latitude" not in ass_data
    assert "longitude" not in ass_data

    assert (
        len(
            client.get(f"/api/v1/assessments?incident_id={inc_id}", headers=op1_headers).json()[
                "items"
            ]
        )
        == 1
    )
    assert client.get(f"/api/v1/assessments/{ass_id}", headers=op1_headers).status_code == 200

    # Independent verifier approves assessment
    assert (
        client.patch(
            f"/api/v1/assessments/{ass_id}",
            headers=verifier_headers,
            json={"expected_version": 1, "verification_status": "verified"},
        ).status_code
        == 200
    )

    out_res = client.post(
        f"/api/v1/incidents/{inc_id}/outcome",
        headers=op1_headers,
        json={"evidence_type": "field_log", "reason": "Evacuation completed"},
    )
    assert out_res.status_code == 201
    out_id = out_res.json()["id"]

    assert (
        len(
            client.get(f"/api/v1/incidents/{inc_id}/outcomes", headers=op1_headers).json()["items"]
        )
        == 1
    )
    rev_out = client.post(
        f"/api/v1/service-outcomes/{out_id}/review",
        headers=verifier_headers,
        json={"review_status": "verified", "reason": "Confirmed by supervisor"},
    )
    assert rev_out.status_code == 200
    assert rev_out.json()["review_status"] == "verified"


def test_reports_beneficiaries_identity_links_and_needs_api(
    client: TestClient,
    db_session: Session,
) -> None:
    reg = make_region(db_session, name="Tipaza")
    org = make_verified_org(db_session, region=reg)
    _, admin_headers = create_authed_user(db_session, client, global_roles=("admin",))
    _, op1_headers = create_authed_user(
        db_session, client, memberships=((org, reg, MembershipRole.OPERATOR),)
    )
    _, verifier_headers = create_authed_user(
        db_session, client, memberships=((org, reg, MembershipRole.COORDINATOR),)
    )
    reg_id = str(reg.id)

    now = datetime.now(timezone.utc).isoformat()
    inc1 = client.post(
        "/api/v1/incidents",
        headers=op1_headers,
        json={"title": "Inc 1", "severity": "high", "region_id": reg_id, "started_at": now},
    ).json()["id"]
    inc2 = client.post(
        "/api/v1/incidents",
        headers=op1_headers,
        json={"title": "Inc 2", "severity": "high", "region_id": reg_id, "started_at": now},
    ).json()["id"]

    b1_res = client.post(
        "/api/v1/beneficiaries",
        headers=op1_headers,
        json={
            "beneficiary_type": "individual",
            "full_name": "Karim Mansour",
            "contact_phone": "+213555000100",
            "region_id": reg_id,
            "location_description": "Restricted Alley 4",
            "qr_reference": "QR-100",
        },
    )
    assert b1_res.status_code == 201
    b1 = b1_res.json()
    assert "full_name" not in b1
    assert "contact_phone" not in b1
    assert "qr_reference" not in b1

    b2 = client.post(
        "/api/v1/beneficiaries",
        headers=op1_headers,
        json={
            "beneficiary_type": "individual",
            "full_name": "karim  mansour",
            "region_id": reg_id,
        },
    ).json()

    assert len(client.get("/api/v1/beneficiaries", headers=op1_headers).json()["items"]) == 2
    assert client.get(f"/api/v1/beneficiaries/{b1['id']}", headers=op1_headers).status_code == 200
    assert (
        client.patch(
            f"/api/v1/beneficiaries/{b1['id']}",
            headers=op1_headers,
            json={"expected_version": 1, "approximate_age": 42},
        ).status_code
        == 200
    )

    cands = client.get(
        f"/api/v1/beneficiaries/{b1['id']}/duplicate-candidates",
        headers=op1_headers,
    )
    assert cands.status_code == 200
    assert cands.json() == [
        {"beneficiary_id": b2["id"], "match_reasons": ["normalized_name"]}
    ]

    link_res = client.post(
        "/api/v1/identity-links",
        headers=op1_headers,
        json={
            "source_beneficiary_id": b1["id"],
            "target_beneficiary_id": b2["id"],
            "link_type": "candidate",
            "reason": "Matching normalized name",
        },
    )
    assert link_res.status_code == 201
    link_id = link_res.json()["id"]
    assert len(client.get("/api/v1/identity-links", headers=op1_headers).json()["items"]) == 1
    assert client.get(f"/api/v1/identity-links/{link_id}", headers=op1_headers).status_code == 200

    # Reports
    rep_res = client.post(
        "/api/v1/reports",
        headers=op1_headers,
        json={
            "incident_id": inc1,
            "region_id": reg_id,
            "beneficiary_id": b1["id"],
            "source_type": "field_staff",
            "reported_category": "water",
            "reported_urgency": "critical",
            "reported_quantity": 25,
            "location_text": "Private house",
            "notes": "Private distress note",
            "observed_at": now,
        },
    )
    assert rep_res.status_code == 201
    rep = rep_res.json()
    assert "location_text" not in rep
    assert "notes" not in rep

    assert len(client.get("/api/v1/reports", headers=op1_headers).json()["items"]) == 1
    assert client.get(f"/api/v1/reports/{rep['id']}", headers=op1_headers).status_code == 200

    # Independent coordinator reviews the submitted report
    rev_rep = client.post(
        f"/api/v1/reports/{rep['id']}/review",
        headers=verifier_headers,
        json={
            "expected_version": 1,
            "verification_status": "verified",
            "review_reason": "Field verified",
        },
    )
    assert rev_rep.status_code == 200
    assert rev_rep.json()["verification_status"] == "verified"

    relink_res = client.post(
        f"/api/v1/reports/{rep['id']}/incident-links",
        headers=verifier_headers,
        json={"new_incident_id": inc2, "reason": "Consolidated into incident 2"},
    )
    assert relink_res.status_code == 201
    assert (
        len(
            client.get(
                f"/api/v1/reports/{rep['id']}/incident-links", headers=op1_headers
            ).json()["items"]
        )
        == 1
    )

    # Needs & Revisions
    item_id = client.post(
        "/api/v1/items",
        headers=admin_headers,
        json={"name": "Bottled Water", "category": "water", "canonical_unit": "liter"},
    ).json()["id"]

    need_res = client.post(
        "/api/v1/needs",
        headers=op1_headers,
        json={
            "incident_id": inc2,
            "region_id": reg_id,
            "subject_type": "beneficiary",
            "subject_beneficiary_id": b1["id"],
            "source_report_id": rep["id"],
            "item_id": item_id,
            "category": "water",
            "priority": "urgent",
            "required_quantity": 100,
        },
    )
    assert need_res.status_code == 201
    need_id = need_res.json()["id"]

    assert (
        len(client.get(f"/api/v1/needs?incident_id={inc2}", headers=op1_headers).json()["items"])
        == 1
    )
    assert client.get(f"/api/v1/needs/{need_id}", headers=op1_headers).status_code == 200

    nrev_res = client.post(
        f"/api/v1/needs/{need_id}/revisions",
        headers=op1_headers,
        json={
            "expected_version": 1,
            "target_quantity": 120,
            "priority": "critical",
            "verification_status": "verified",
            "rationale": "Reassessed household need",
        },
    )
    assert nrev_res.status_code == 201
    assert (
        len(client.get(f"/api/v1/needs/{need_id}/revisions", headers=op1_headers).json()["items"])
        == 1
    )
