"""API integration tests for Identity and Organization domains."""

from datetime import datetime, timedelta, timezone
import uuid

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from tests.factories import create_authed_user


def test_identity_users_roles_invitations_and_enroll_api(
    client: TestClient,
    db_session: Session,
) -> None:
    admin_user, admin_headers = create_authed_user(db_session, client, global_roles=("admin",))

    # Only bootstrap admin user exists initially
    res = client.get("/api/v1/users", headers=admin_headers)
    assert res.status_code == 200
    assert len(res.json()["items"]) == 1

    # Create, get, list, update user
    res = client.post(
        "/api/v1/users",
        headers=admin_headers,
        json={
            "email": "API.User@Example.Org",
            "phone": "+213555111222",
            "full_name": "API User",
            "password": "synthetic-password-123",
        },
    )
    assert res.status_code == 201
    user = res.json()
    assert user["email"] == "api.user@example.org"
    assert "password_hash" not in user
    user_id = user["id"]

    assert client.get(f"/api/v1/users/{user_id}", headers=admin_headers).status_code == 200
    assert client.get(f"/api/v1/users/{uuid.uuid4()}", headers=admin_headers).status_code == 404
    assert len(client.get("/api/v1/users?is_active=true", headers=admin_headers).json()["items"]) == 2

    upd = client.patch(
        f"/api/v1/users/{user_id}",
        headers=admin_headers,
        json={"expected_version": 1, "full_name": "API User Updated"},
    )
    assert upd.status_code == 200
    assert upd.json()["row_version"] == 2

    # Roles CRUD + user role assignment
    r_res = client.post(
        "/api/v1/roles",
        headers=admin_headers,
        json={"name": "coordinator", "description": "Coordinator role"},
    )
    assert r_res.status_code == 201
    role_id = r_res.json()["id"]

    assert client.get("/api/v1/roles", headers=admin_headers).status_code == 200
    assert client.get(f"/api/v1/roles/{role_id}", headers=admin_headers).status_code == 200
    assert (
        client.patch(
            f"/api/v1/roles/{role_id}",
            headers=admin_headers,
            json={"description": "Updated"},
        ).status_code
        == 200
    )

    ur_res = client.post(
        f"/api/v1/users/{user_id}/roles",
        headers=admin_headers,
        json={"role_id": role_id},
    )
    assert ur_res.status_code == 201
    assert len(client.get(f"/api/v1/users/{user_id}/roles", headers=admin_headers).json()) == 1
    assert ur_res.json()["assigned_by_id"] == str(admin_user.id)
    assert (
        client.delete(
            f"/api/v1/users/{user_id}/roles/{role_id}", headers=admin_headers
        ).status_code
        == 204
    )
    assert client.delete(f"/api/v1/roles/{role_id}", headers=admin_headers).status_code == 204

    # Need region + org + global role for invitation & enroll
    reg_id = client.post(
        "/api/v1/regions",
        headers=admin_headers,
        json={"name": "Algiers", "level_type": "wilaya"},
    ).json()["id"]
    org_id = client.post(
        "/api/v1/organizations",
        headers=admin_headers,
        json={
            "name": "Algerian Crescent",
            "slug": "algerian-crescent",
            "organization_type": "ngo",
            "primary_region_id": reg_id,
        },
    ).json()["id"]
    client.post("/api/v1/roles", headers=admin_headers, json={"name": "operator"})

    expires_at = (datetime.now(timezone.utc) + timedelta(hours=12)).isoformat()
    inv_res = client.post(
        "/api/v1/enrollment-invitations",
        headers=admin_headers,
        json={
            "organization_id": org_id,
            "region_id": reg_id,
            "email": "Enrolled@Example.Org",
            "approved_global_role": "operator",
            "approved_org_role": "operator",
            "expires_at": expires_at,
        },
    )
    assert inv_res.status_code == 201
    inv_data = inv_res.json()
    inv_id = inv_data["id"]
    raw_token = inv_data["token"]

    assert client.get("/api/v1/enrollment-invitations", headers=admin_headers).status_code == 200
    inv_get = client.get(f"/api/v1/enrollment-invitations/{inv_id}", headers=admin_headers)
    assert inv_get.status_code == 200
    assert "token" not in inv_get.json()
    assert "token_hash" not in inv_get.json()

    enroll_res = client.post(
        "/api/v1/session/enroll",
        json={
            "token": raw_token,
            "password": "enrolled-password-123",
            "full_name": "Enrolled Operator",
        },
    )
    assert enroll_res.status_code == 201
    enrolled_user = enroll_res.json()
    assert enrolled_user["email"] == "enrolled@example.org"

    # Reusing single-use token fails with 404 INVITATION_INVALID
    reuse_res = client.post(
        "/api/v1/session/enroll",
        json={
            "token": raw_token,
            "password": "enrolled-password-123",
            "full_name": "Reuse",
        },
    )
    assert reuse_res.status_code == 404
    assert reuse_res.json()["code"] == "INVITATION_INVALID"


def test_organizations_memberships_and_scope_grants_api(
    client: TestClient,
    db_session: Session,
) -> None:
    admin_user, admin_headers = create_authed_user(db_session, client, global_roles=("admin",))

    reg_id = client.post(
        "/api/v1/regions",
        headers=admin_headers,
        json={"name": "Oran", "level_type": "wilaya"},
    ).json()["id"]
    user_id = client.post(
        "/api/v1/users",
        headers=admin_headers,
        json={
            "email": "member@example.org",
            "full_name": "Member",
            "password": "synthetic-password-123",
        },
    ).json()["id"]

    org_res = client.post(
        "/api/v1/organizations",
        headers=admin_headers,
        json={
            "name": "Relief Org",
            "slug": "relief-org",
            "organization_type": "medical",
            "primary_region_id": reg_id,
        },
    )
    assert org_res.status_code == 201
    org_id = org_res.json()["id"]

    assert (
        len(
            client.get(
                "/api/v1/organizations?organization_type=medical", headers=admin_headers
            ).json()["items"]
        )
        == 1
    )
    assert client.get(f"/api/v1/organizations/{org_id}", headers=admin_headers).status_code == 200

    org_upd = client.patch(
        f"/api/v1/organizations/{org_id}",
        headers=admin_headers,
        json={"expected_version": 1, "verification_status": "verified"},
    )
    assert org_upd.status_code == 200
    assert org_upd.json()["verification_status"] == "verified"
    assert org_upd.json()["verified_at"] is not None
    assert org_upd.json()["verified_by_id"] == str(admin_user.id)

    mem_res = client.post(
        "/api/v1/memberships",
        headers=admin_headers,
        json={
            "user_id": user_id,
            "organization_id": org_id,
            "region_id": reg_id,
            "org_role": "coordinator",
            "status": "invited",
        },
    )
    assert mem_res.status_code == 201
    mem_id = mem_res.json()["id"]

    assert (
        len(
            client.get(
                f"/api/v1/memberships?organization_id={org_id}", headers=admin_headers
            ).json()["items"]
        )
        == 1
    )
    assert client.get(f"/api/v1/memberships/{mem_id}", headers=admin_headers).status_code == 200
    mem_upd = client.patch(
        f"/api/v1/memberships/{mem_id}",
        headers=admin_headers,
        json={"status": "active"},
    )
    assert mem_upd.status_code == 200
    assert mem_upd.json()["joined_at"] is not None

    sg_res = client.post(
        "/api/v1/scope-grants",
        headers=admin_headers,
        json={
            "subject_user_id": user_id,
            "resource_type": "region",
            "resource_id": reg_id,
            "permission": "coordinate",
        },
    )
    assert sg_res.status_code == 201
    sg_id = sg_res.json()["id"]

    assert (
        len(
            client.get("/api/v1/scope-grants?active_only=true", headers=admin_headers).json()[
                "items"
            ]
        )
        == 1
    )
    assert client.get(f"/api/v1/scope-grants/{sg_id}", headers=admin_headers).status_code == 200
    rev_res = client.post(f"/api/v1/scope-grants/{sg_id}/revoke", headers=admin_headers)
    assert rev_res.status_code == 200
    assert rev_res.json()["revoked_at"] is not None
    assert (
        client.post(f"/api/v1/scope-grants/{sg_id}/revoke", headers=admin_headers).status_code
        == 409
    )
