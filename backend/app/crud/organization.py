"""CRUD operations for Organization, Membership, and ScopeGrant."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import ConflictError
from app.crud.base import create_record, get_or_404, paginate, transaction, update_record
from app.database.base import utc_now
from app.models.enums import (
    MembershipRole,
    MembershipStatus,
    OrganizationType,
    OrganizationVerificationStatus,
    ScopeResourceType,
)
from app.models.geography import Region
from app.models.identity import User
from app.models.organization import Membership, Organization, ScopeGrant
from app.schemas.organization import (
    MembershipCreate,
    MembershipUpdate,
    OrganizationCreate,
    OrganizationUpdate,
    ScopeGrantCreate,
)


def create_organization(db: Session, payload: OrganizationCreate) -> Organization:
    if payload.primary_region_id is not None:
        get_or_404(db, Region, payload.primary_region_id, "Region")
    return create_record(db, Organization, payload.model_dump())


def get_organization(db: Session, org_id: uuid.UUID) -> Organization:
    return get_or_404(db, Organization, org_id, "Organization")


def list_organizations(
    db: Session,
    *,
    organization_type: OrganizationType | None = None,
    verification_status: OrganizationVerificationStatus | None = None,
    is_active: bool | None = None,
    extra_filter=None,
    cursor: str | None = None,
    limit: int = 50,
) -> tuple[list[Organization], str | None]:
    stmt = select(Organization)
    if organization_type is not None:
        stmt = stmt.where(Organization.organization_type == organization_type)
    if verification_status is not None:
        stmt = stmt.where(Organization.verification_status == verification_status)
    if is_active is not None:
        stmt = stmt.where(Organization.is_active == is_active)
    if extra_filter is not None:
        stmt = stmt.where(extra_filter)
    return paginate(db, stmt, Organization.id, cursor=cursor, limit=limit)


def update_organization(
    db: Session,
    org_id: uuid.UUID,
    payload: OrganizationUpdate,
    *,
    verified_by_id: uuid.UUID | None = None,
) -> Organization:
    org = get_organization(db, org_id)
    data = payload.model_dump(exclude_unset=True, exclude={"expected_version"})
    if data.get("primary_region_id") is not None:
        get_or_404(db, Region, data["primary_region_id"], "Region")
    if data.get("verification_status") == OrganizationVerificationStatus.VERIFIED:
        if org.verified_at is None:
            data["verified_at"] = utc_now()
        if verified_by_id is not None:
            data["verified_by_id"] = verified_by_id
    return update_record(db, org, data, expected_version=payload.expected_version)


def create_membership(
    db: Session,
    payload: MembershipCreate,
    *,
    invited_by_id: uuid.UUID | None = None,
) -> Membership:
    get_or_404(db, User, payload.user_id, "User")
    get_or_404(db, Organization, payload.organization_id, "Organization")
    get_or_404(db, Region, payload.region_id, "Region")
    data = payload.model_dump()
    if invited_by_id is not None:
        data["invited_by_id"] = invited_by_id
    if payload.status == MembershipStatus.ACTIVE:
        data["joined_at"] = utc_now()
    return create_record(db, Membership, data)


def get_membership(db: Session, membership_id: uuid.UUID) -> Membership:
    return get_or_404(db, Membership, membership_id, "Membership")


def list_memberships(
    db: Session,
    *,
    user_id: uuid.UUID | None = None,
    organization_id: uuid.UUID | None = None,
    region_id: uuid.UUID | None = None,
    org_role: MembershipRole | None = None,
    status: MembershipStatus | None = None,
    extra_filter=None,
    cursor: str | None = None,
    limit: int = 50,
) -> tuple[list[Membership], str | None]:
    stmt = select(Membership)
    if user_id is not None:
        stmt = stmt.where(Membership.user_id == user_id)
    if organization_id is not None:
        stmt = stmt.where(Membership.organization_id == organization_id)
    if region_id is not None:
        stmt = stmt.where(Membership.region_id == region_id)
    if org_role is not None:
        stmt = stmt.where(Membership.org_role == org_role)
    if status is not None:
        stmt = stmt.where(Membership.status == status)
    if extra_filter is not None:
        stmt = stmt.where(extra_filter)
    return paginate(db, stmt, Membership.id, cursor=cursor, limit=limit)


def update_membership(
    db: Session,
    membership_id: uuid.UUID,
    payload: MembershipUpdate,
) -> Membership:
    membership = get_membership(db, membership_id)
    data = payload.model_dump(exclude_unset=True)
    if (
        data.get("status") == MembershipStatus.ACTIVE
        and membership.joined_at is None
        and "joined_at" not in data
    ):
        data["joined_at"] = utc_now()
    return update_record(db, membership, data)


def create_scope_grant(
    db: Session,
    payload: ScopeGrantCreate,
    *,
    granted_by_id: uuid.UUID | None = None,
) -> ScopeGrant:
    get_or_404(db, User, payload.subject_user_id, "User")
    data = payload.model_dump()
    if granted_by_id is not None:
        data["granted_by_id"] = granted_by_id
    return create_record(db, ScopeGrant, data)


def get_scope_grant(db: Session, grant_id: uuid.UUID) -> ScopeGrant:
    return get_or_404(db, ScopeGrant, grant_id, "ScopeGrant")


def list_scope_grants(
    db: Session,
    *,
    subject_user_id: uuid.UUID | None = None,
    resource_type: ScopeResourceType | None = None,
    resource_id: uuid.UUID | None = None,
    active_only: bool = False,
    extra_filter=None,
    cursor: str | None = None,
    limit: int = 50,
) -> tuple[list[ScopeGrant], str | None]:
    stmt = select(ScopeGrant)
    if subject_user_id is not None:
        stmt = stmt.where(ScopeGrant.subject_user_id == subject_user_id)
    if resource_type is not None:
        stmt = stmt.where(ScopeGrant.resource_type == resource_type)
    if resource_id is not None:
        stmt = stmt.where(ScopeGrant.resource_id == resource_id)
    if active_only:
        stmt = stmt.where(ScopeGrant.revoked_at.is_(None))
    if extra_filter is not None:
        stmt = stmt.where(extra_filter)
    return paginate(db, stmt, ScopeGrant.id, cursor=cursor, limit=limit)


def revoke_scope_grant(db: Session, grant_id: uuid.UUID) -> ScopeGrant:
    grant = get_scope_grant(db, grant_id)
    if grant.revoked_at is not None:
        raise ConflictError(code="ALREADY_REVOKED", detail="Scope grant is already revoked")
    with transaction(db):
        grant.revoked_at = utc_now()
    db.refresh(grant)
    return grant
