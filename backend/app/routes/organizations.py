"""Organization, membership, and scope-grant routes."""

import uuid

from fastapi import APIRouter, status

from app.crud import organization as org_crud
from app.models.enums import (
    MembershipRole,
    MembershipStatus,
    OrganizationType,
    OrganizationVerificationStatus,
    ScopeResourceType,
)
from app.routes.deps import DBSession, Pagination, build_page
from app.schemas.common import Page
from app.schemas.organization import (
    MembershipCreate,
    MembershipRead,
    MembershipUpdate,
    OrganizationCreate,
    OrganizationRead,
    OrganizationUpdate,
    ScopeGrantCreate,
    ScopeGrantRead,
)

router = APIRouter(tags=["organizations"])


@router.post(
    "/organizations",
    response_model=OrganizationRead,
    status_code=status.HTTP_201_CREATED,
)
def create_organization(payload: OrganizationCreate, db: DBSession) -> OrganizationRead:
    return OrganizationRead.model_validate(org_crud.create_organization(db, payload))


@router.get("/organizations", response_model=Page[OrganizationRead])
def list_organizations(
    db: DBSession,
    page: Pagination,
    organization_type: OrganizationType | None = None,
    verification_status: OrganizationVerificationStatus | None = None,
    is_active: bool | None = None,
) -> Page[OrganizationRead]:
    items, next_cursor = org_crud.list_organizations(
        db,
        organization_type=organization_type,
        verification_status=verification_status,
        is_active=is_active,
        cursor=page.cursor,
        limit=page.limit,
    )
    return build_page(items, next_cursor, OrganizationRead)


@router.get("/organizations/{organization_id}", response_model=OrganizationRead)
def get_organization(organization_id: uuid.UUID, db: DBSession) -> OrganizationRead:
    return OrganizationRead.model_validate(org_crud.get_organization(db, organization_id))


@router.patch("/organizations/{organization_id}", response_model=OrganizationRead)
def update_organization(
    organization_id: uuid.UUID,
    payload: OrganizationUpdate,
    db: DBSession,
) -> OrganizationRead:
    return OrganizationRead.model_validate(
        org_crud.update_organization(db, organization_id, payload)
    )


@router.post("/memberships", response_model=MembershipRead, status_code=status.HTTP_201_CREATED)
def create_membership(payload: MembershipCreate, db: DBSession) -> MembershipRead:
    return MembershipRead.model_validate(org_crud.create_membership(db, payload))


@router.get("/memberships", response_model=Page[MembershipRead])
def list_memberships(
    db: DBSession,
    page: Pagination,
    user_id: uuid.UUID | None = None,
    organization_id: uuid.UUID | None = None,
    region_id: uuid.UUID | None = None,
    org_role: MembershipRole | None = None,
    membership_status: MembershipStatus | None = None,
) -> Page[MembershipRead]:
    items, next_cursor = org_crud.list_memberships(
        db,
        user_id=user_id,
        organization_id=organization_id,
        region_id=region_id,
        org_role=org_role,
        status=membership_status,
        cursor=page.cursor,
        limit=page.limit,
    )
    return build_page(items, next_cursor, MembershipRead)


@router.get("/memberships/{membership_id}", response_model=MembershipRead)
def get_membership(membership_id: uuid.UUID, db: DBSession) -> MembershipRead:
    return MembershipRead.model_validate(org_crud.get_membership(db, membership_id))


@router.patch("/memberships/{membership_id}", response_model=MembershipRead)
def update_membership(
    membership_id: uuid.UUID,
    payload: MembershipUpdate,
    db: DBSession,
) -> MembershipRead:
    return MembershipRead.model_validate(org_crud.update_membership(db, membership_id, payload))


@router.post("/scope-grants", response_model=ScopeGrantRead, status_code=status.HTTP_201_CREATED)
def create_scope_grant(payload: ScopeGrantCreate, db: DBSession) -> ScopeGrantRead:
    return ScopeGrantRead.model_validate(org_crud.create_scope_grant(db, payload))


@router.get("/scope-grants", response_model=Page[ScopeGrantRead])
def list_scope_grants(
    db: DBSession,
    page: Pagination,
    subject_user_id: uuid.UUID | None = None,
    resource_type: ScopeResourceType | None = None,
    resource_id: uuid.UUID | None = None,
    active_only: bool = False,
) -> Page[ScopeGrantRead]:
    items, next_cursor = org_crud.list_scope_grants(
        db,
        subject_user_id=subject_user_id,
        resource_type=resource_type,
        resource_id=resource_id,
        active_only=active_only,
        cursor=page.cursor,
        limit=page.limit,
    )
    return build_page(items, next_cursor, ScopeGrantRead)


@router.get("/scope-grants/{grant_id}", response_model=ScopeGrantRead)
def get_scope_grant(grant_id: uuid.UUID, db: DBSession) -> ScopeGrantRead:
    return ScopeGrantRead.model_validate(org_crud.get_scope_grant(db, grant_id))


@router.post("/scope-grants/{grant_id}/revoke", response_model=ScopeGrantRead)
def revoke_scope_grant(grant_id: uuid.UUID, db: DBSession) -> ScopeGrantRead:
    return ScopeGrantRead.model_validate(org_crud.revoke_scope_grant(db, grant_id))
