"""Organization, membership, and scope-grant routes."""

import uuid

from fastapi import APIRouter, status
from sqlalchemy import or_

from app.core.authz import ORG_ADMIN_ROLES, ORG_COORD_ROLES, AuthContext
from app.core.errors import ForbiddenError, NotFoundError
from app.crud import organization as org_crud
from app.models.enums import (
    MembershipRole,
    MembershipStatus,
    OrganizationType,
    OrganizationVerificationStatus,
    ScopeResourceType,
)
from app.models.geography import Incident
from app.models.inventory import StockLocation
from app.models.mission import Mission
from app.models.organization import Membership, Organization, ScopeGrant
from app.models.report import Report
from app.routes.deps import CurrentAuth, DBSession, IdempotencyKey, Pagination, build_page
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
from app.services.idempotency import execute_idempotent

router = APIRouter(tags=["organizations"])


def _can_manage_scope_target(
    db,
    auth: AuthContext,
    resource_type: ScopeResourceType,
    resource_id: uuid.UUID,
) -> bool:
    if auth.is_platform_admin:
        return True
    if resource_type == ScopeResourceType.ORGANIZATION:
        return auth.has_org_any_role(resource_id, ORG_ADMIN_ROLES)
    if resource_type == ScopeResourceType.REGION:
        return any(
            m.org_role in ORG_ADMIN_ROLES and resource_id in auth.covered_regions(m.region_id)
            for m in auth.memberships
        )
    if resource_type == ScopeResourceType.INCIDENT:
        inc = db.get(Incident, resource_id)
        return inc is not None and auth.has_org_role(
            inc.owner_organization_id, ORG_COORD_ROLES, region_id=inc.region_id
        )
    if resource_type == ScopeResourceType.STOCK_LOCATION:
        loc = db.get(StockLocation, resource_id)
        return loc is not None and auth.has_org_role(
            loc.organization_id,
            ORG_ADMIN_ROLES | frozenset({MembershipRole.OPERATOR}),
            region_id=loc.region_id,
        )
    if resource_type == ScopeResourceType.MISSION:
        mission = db.get(Mission, resource_id)
        return mission is not None and auth.has_org_role(
            mission.organization_id, ORG_COORD_ROLES, region_id=mission.region_id
        )
    if resource_type == ScopeResourceType.REPORT:
        rep = db.get(Report, resource_id)
        return rep is not None and auth.has_org_role(
            rep.submitted_by_organization_id, ORG_COORD_ROLES, region_id=rep.region_id
        )
    return False


@router.post(
    "/organizations",
    response_model=OrganizationRead,
    status_code=status.HTTP_201_CREATED,
)
def create_organization(
    payload: OrganizationCreate,
    db: DBSession,
    auth: CurrentAuth,
    idempotency_key: IdempotencyKey = None,
):
    auth.require_platform_admin("Administrator role required to create organizations")
    return execute_idempotent(
        db,
        principal_scope=f"user:{auth.user.id}",
        action="POST /organizations",
        idempotency_key=idempotency_key,
        request_payload=payload.model_dump(mode="json"),
        status_code=status.HTTP_201_CREATED,
        response_model=OrganizationRead,
        fn=lambda: org_crud.create_organization(db, payload),
    )


@router.get("/organizations", response_model=Page[OrganizationRead])
def list_organizations(
    db: DBSession,
    page: Pagination,
    auth: CurrentAuth,
    organization_type: OrganizationType | None = None,
    verification_status: OrganizationVerificationStatus | None = None,
    is_active: bool | None = None,
) -> Page[OrganizationRead]:
    extra_filter = None
    if not auth.is_platform_admin:
        visible_ids = auth.org_ids() | auth.grant_ids(ScopeResourceType.ORGANIZATION)
        extra_filter = Organization.id.in_(visible_ids) if visible_ids else Organization.id.is_(None)
    items, next_cursor = org_crud.list_organizations(
        db,
        organization_type=organization_type,
        verification_status=verification_status,
        is_active=is_active,
        extra_filter=extra_filter,
        cursor=page.cursor,
        limit=page.limit,
    )
    return build_page(items, next_cursor, OrganizationRead)


@router.get("/organizations/{organization_id}", response_model=OrganizationRead)
def get_organization(
    organization_id: uuid.UUID,
    db: DBSession,
    auth: CurrentAuth,
) -> OrganizationRead:
    if not auth.is_platform_admin:
        visible_ids = auth.org_ids() | auth.grant_ids(ScopeResourceType.ORGANIZATION)
        if organization_id not in visible_ids:
            raise NotFoundError("Organization")
    return OrganizationRead.model_validate(org_crud.get_organization(db, organization_id))


@router.patch("/organizations/{organization_id}", response_model=OrganizationRead)
def update_organization(
    organization_id: uuid.UUID,
    payload: OrganizationUpdate,
    db: DBSession,
    auth: CurrentAuth,
    idempotency_key: IdempotencyKey = None,
):
    if not auth.is_platform_admin:
        visible_ids = auth.org_ids() | auth.grant_ids(ScopeResourceType.ORGANIZATION)
        if organization_id not in visible_ids:
            raise NotFoundError("Organization")
        if not auth.has_org_any_role(organization_id, ORG_ADMIN_ROLES):
            raise ForbiddenError("Organization administrator permission required")
        if payload.verification_status is not None:
            raise ForbiddenError(
                "Organizations cannot self-verify or change their verification status"
            )
    return execute_idempotent(
        db,
        principal_scope=f"user:{auth.user.id}",
        action="PATCH /organizations/{id}",
        idempotency_key=idempotency_key,
        request_payload={
            "organization_id": str(organization_id),
            **payload.model_dump(mode="json", exclude_unset=True),
        },
        status_code=status.HTTP_200_OK,
        response_model=OrganizationRead,
        fn=lambda: org_crud.update_organization(
            db,
            organization_id,
            payload,
            verified_by_id=auth.user.id if auth.is_platform_admin else None,
        ),
    )


@router.post("/memberships", response_model=MembershipRead, status_code=status.HTTP_201_CREATED)
def create_membership(
    payload: MembershipCreate,
    db: DBSession,
    auth: CurrentAuth,
    idempotency_key: IdempotencyKey = None,
):
    auth.require_org_admin_or_platform(payload.organization_id)
    if payload.org_role == MembershipRole.OWNER and not auth.is_platform_admin:
        if not auth.has_org_any_role(payload.organization_id, frozenset({MembershipRole.OWNER})):
            raise ForbiddenError("Only an organization owner or administrator may assign owner role")
    return execute_idempotent(
        db,
        principal_scope=f"user:{auth.user.id}",
        action="POST /memberships",
        idempotency_key=idempotency_key,
        request_payload=payload.model_dump(mode="json"),
        status_code=status.HTTP_201_CREATED,
        response_model=MembershipRead,
        fn=lambda: org_crud.create_membership(
            db, payload, invited_by_id=auth.user.id
        ),
    )


@router.get("/memberships", response_model=Page[MembershipRead])
def list_memberships(
    db: DBSession,
    page: Pagination,
    auth: CurrentAuth,
    user_id: uuid.UUID | None = None,
    organization_id: uuid.UUID | None = None,
    region_id: uuid.UUID | None = None,
    org_role: MembershipRole | None = None,
    membership_status: MembershipStatus | None = None,
) -> Page[MembershipRead]:
    extra_filter = None
    if not auth.is_platform_admin:
        admin_org_ids = auth.org_ids(ORG_ADMIN_ROLES)
        if organization_id is not None and organization_id not in admin_org_ids:
            if user_id != auth.user.id:
                raise ForbiddenError("Not authorized to view memberships for this organization")
        if admin_org_ids:
            extra_filter = or_(
                Membership.organization_id.in_(admin_org_ids),
                Membership.user_id == auth.user.id,
            )
        else:
            extra_filter = Membership.user_id == auth.user.id
    items, next_cursor = org_crud.list_memberships(
        db,
        user_id=user_id,
        organization_id=organization_id,
        region_id=region_id,
        org_role=org_role,
        status=membership_status,
        extra_filter=extra_filter,
        cursor=page.cursor,
        limit=page.limit,
    )
    return build_page(items, next_cursor, MembershipRead)


@router.get("/memberships/{membership_id}", response_model=MembershipRead)
def get_membership(membership_id: uuid.UUID, db: DBSession, auth: CurrentAuth) -> MembershipRead:
    m = org_crud.get_membership(db, membership_id)
    if not auth.is_platform_admin and m.user_id != auth.user.id:
        if not auth.has_org_any_role(m.organization_id, ORG_ADMIN_ROLES):
            raise NotFoundError("Membership")
    return MembershipRead.model_validate(m)


@router.patch("/memberships/{membership_id}", response_model=MembershipRead)
def update_membership(
    membership_id: uuid.UUID,
    payload: MembershipUpdate,
    db: DBSession,
    auth: CurrentAuth,
    idempotency_key: IdempotencyKey = None,
):
    m = org_crud.get_membership(db, membership_id)
    if not auth.is_platform_admin:
        if m.organization_id not in auth.org_ids():
            raise NotFoundError("Membership")
        if not auth.has_org_any_role(m.organization_id, ORG_ADMIN_ROLES):
            raise ForbiddenError("Organization administrator permission required")
        if payload.org_role == MembershipRole.OWNER and not auth.has_org_any_role(
            m.organization_id, frozenset({MembershipRole.OWNER})
        ):
            raise ForbiddenError("Only an organization owner or administrator may grant owner role")
        if m.user_id == auth.user.id and payload.org_role is not None:
            raise ForbiddenError("Cannot escalate or alter your own membership role")
    return execute_idempotent(
        db,
        principal_scope=f"user:{auth.user.id}",
        action="PATCH /memberships/{id}",
        idempotency_key=idempotency_key,
        request_payload={
            "membership_id": str(membership_id),
            **payload.model_dump(mode="json", exclude_unset=True),
        },
        status_code=status.HTTP_200_OK,
        response_model=MembershipRead,
        fn=lambda: org_crud.update_membership(db, membership_id, payload),
    )


@router.post("/scope-grants", response_model=ScopeGrantRead, status_code=status.HTTP_201_CREATED)
def create_scope_grant(
    payload: ScopeGrantCreate,
    db: DBSession,
    auth: CurrentAuth,
    idempotency_key: IdempotencyKey = None,
):
    if not _can_manage_scope_target(db, auth, payload.resource_type, payload.resource_id):
        raise ForbiddenError("Not authorized to grant access to this resource")
    return execute_idempotent(
        db,
        principal_scope=f"user:{auth.user.id}",
        action="POST /scope-grants",
        idempotency_key=idempotency_key,
        request_payload=payload.model_dump(mode="json"),
        status_code=status.HTTP_201_CREATED,
        response_model=ScopeGrantRead,
        fn=lambda: org_crud.create_scope_grant(
            db, payload, granted_by_id=auth.user.id
        ),
    )


@router.get("/scope-grants", response_model=Page[ScopeGrantRead])
def list_scope_grants(
    db: DBSession,
    page: Pagination,
    auth: CurrentAuth,
    subject_user_id: uuid.UUID | None = None,
    resource_type: ScopeResourceType | None = None,
    resource_id: uuid.UUID | None = None,
    active_only: bool = False,
) -> Page[ScopeGrantRead]:
    extra_filter = None
    if not auth.is_platform_admin:
        # Non-admins see grants for themselves or grants they granted or targeting their orgs
        org_ids = auth.org_ids(ORG_COORD_ROLES)
        clauses = [
            ScopeGrant.subject_user_id == auth.user.id,
            ScopeGrant.granted_by_id == auth.user.id,
        ]
        if org_ids:
            clauses.append(
                (ScopeGrant.resource_type == ScopeResourceType.ORGANIZATION)
                & ScopeGrant.resource_id.in_(org_ids)
            )
        extra_filter = or_(*clauses)
    items, next_cursor = org_crud.list_scope_grants(
        db,
        subject_user_id=subject_user_id,
        resource_type=resource_type,
        resource_id=resource_id,
        active_only=active_only,
        extra_filter=extra_filter,
        cursor=page.cursor,
        limit=page.limit,
    )
    return build_page(items, next_cursor, ScopeGrantRead)


@router.get("/scope-grants/{grant_id}", response_model=ScopeGrantRead)
def get_scope_grant(grant_id: uuid.UUID, db: DBSession, auth: CurrentAuth) -> ScopeGrantRead:
    grant = org_crud.get_scope_grant(db, grant_id)
    if (
        not auth.is_platform_admin
        and grant.subject_user_id != auth.user.id
        and grant.granted_by_id != auth.user.id
        and not _can_manage_scope_target(db, auth, grant.resource_type, grant.resource_id)
    ):
        raise NotFoundError("ScopeGrant")
    return ScopeGrantRead.model_validate(grant)


@router.post("/scope-grants/{grant_id}/revoke", response_model=ScopeGrantRead)
def revoke_scope_grant(
    grant_id: uuid.UUID,
    db: DBSession,
    auth: CurrentAuth,
    idempotency_key: IdempotencyKey = None,
):
    grant = org_crud.get_scope_grant(db, grant_id)
    if not _can_manage_scope_target(db, auth, grant.resource_type, grant.resource_id):
        if grant.subject_user_id == auth.user.id or grant.granted_by_id == auth.user.id:
            raise ForbiddenError("Not authorized to revoke this scope grant")
        raise NotFoundError("ScopeGrant")
    return execute_idempotent(
        db,
        principal_scope=f"user:{auth.user.id}",
        action="POST /scope-grants/{id}/revoke",
        idempotency_key=idempotency_key,
        request_payload={"grant_id": str(grant_id)},
        status_code=status.HTTP_200_OK,
        response_model=ScopeGrantRead,
        fn=lambda: org_crud.revoke_scope_grant(db, grant_id),
    )
