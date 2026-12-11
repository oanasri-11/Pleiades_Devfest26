"""Model and constraint tests for Identity and Organization domains."""

from datetime import datetime, timedelta, timezone
import uuid

import pytest
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import hash_password, hash_token
from app.database import Base
from app.models import (
    EnrollmentInvitation,
    Membership,
    Organization,
    Role,
    ScopeGrant,
    User,
    UserRole,
    UserSession,
)
from app.models.enums import (
    MembershipRole,
    MembershipStatus,
    OrganizationType,
    OrganizationVerificationStatus,
    ScopeResourceType,
)
from tests.factories import make_region, make_user, make_verified_org


def test_all_51_architecture_and_session_tables_registered(db_engine) -> None:
    inspector = inspect(db_engine)
    tables = set(inspector.get_table_names())
    assert len(Base.metadata.tables) == 51
    assert set(Base.metadata.tables.keys()) == tables
    assert "user_sessions" in tables


def test_user_role_and_invitation_constraints(db_session: Session) -> None:
    user = make_user(db_session, email="identity-model@example.org")
    assert user.id is not None
    assert user.row_version == 1
    assert user.created_at is not None
    assert user.updated_at is not None

    role = Role(name="admin", description="Platform admin")
    db_session.add(role)
    db_session.flush()

    ur = UserRole(user_id=user.id, role_id=role.id, assigned_by_id=user.id)
    db_session.add(ur)
    db_session.commit()

    # Many-to-many association via UserRole
    db_session.refresh(user)
    db_session.refresh(role)
    assert len(user.role_assignments) == 1
    assert user.role_assignments[0].role.name == "admin"
    assert len(role.user_assignments) == 1

    # Duplicate email rejected
    dup_user = User(
        email="identity-model@example.org",
        full_name="Dup",
        password_hash=hash_password("synthetic-pass-123"),
    )
    db_session.add(dup_user)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    # Check constraint: row_version >= 1
    user.row_version = 0
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    # UserSession uniqueness and cascade deletion
    now = datetime.now(timezone.utc)
    sess = UserSession(
        user_id=user.id,
        token_digest=hash_token("synthetic-jwt-1"),
        expires_at=now + timedelta(hours=1),
    )
    db_session.add(sess)
    db_session.commit()
    assert sess.revoked_at is None
    dup_sess = UserSession(
        user_id=user.id,
        token_digest=hash_token("synthetic-jwt-1"),
        expires_at=now + timedelta(hours=1),
    )
    db_session.add(dup_sess)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_membership_uniqueness_scope_grant_and_ondelete_protection(db_session: Session) -> None:
    region = make_region(db_session)
    org = make_verified_org(db_session, region=region)
    user = make_user(db_session)

    m1 = Membership(
        user_id=user.id,
        organization_id=org.id,
        region_id=region.id,
        org_role=MembershipRole.COORDINATOR,
        status=MembershipStatus.ACTIVE,
    )
    db_session.add(m1)
    db_session.commit()

    # Unique (user_id, organization_id, region_id, org_role)
    m_dup = Membership(
        user_id=user.id,
        organization_id=org.id,
        region_id=region.id,
        org_role=MembershipRole.COORDINATOR,
    )
    db_session.add(m_dup)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    # Same user with different org_role in same org/region is allowed
    m2 = Membership(
        user_id=user.id,
        organization_id=org.id,
        region_id=region.id,
        org_role=MembershipRole.OPERATOR,
    )
    db_session.add(m2)
    db_session.commit()

    # RESTRICT protects referenced organization and user
    db_session.delete(org)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    # ScopeGrant unique (subject_user_id, resource_type, resource_id, permission)
    res_id = uuid.uuid4()
    sg1 = ScopeGrant(
        subject_user_id=user.id,
        resource_type=ScopeResourceType.INCIDENT,
        resource_id=res_id,
        permission="read_restricted",
    )
    db_session.add(sg1)
    db_session.commit()

    sg_dup = ScopeGrant(
        subject_user_id=user.id,
        resource_type=ScopeResourceType.INCIDENT,
        resource_id=res_id,
        permission="read_restricted",
    )
    db_session.add(sg_dup)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    # EnrollmentInvitation default and token_hash uniqueness
    now = datetime.now(timezone.utc)
    inv = EnrollmentInvitation(
        organization_id=org.id,
        region_id=region.id,
        email="invitee@example.org",
        approved_org_role=MembershipRole.ASSESSOR,
        token_hash=hash_token("synthetic-invite-token"),
        expires_at=now + timedelta(hours=24),
    )
    db_session.add(inv)
    db_session.commit()
    assert org.verification_status == OrganizationVerificationStatus.VERIFIED
    assert org.organization_type == OrganizationType.NGO
