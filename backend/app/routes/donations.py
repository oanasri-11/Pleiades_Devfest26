"""Operational collection point, pledge group, and receipt routes."""

import uuid

from fastapi import APIRouter, status
from sqlalchemy import or_

from app.core.authz import (
    ORG_ADMIN_ROLES,
    ORG_CASE_READ_ROLES,
    ORG_OPS_WRITE_ROLES,
    ORG_STOCK_WRITE_ROLES,
    AuthContext,
)
from app.core.errors import ForbiddenError, NotFoundError
from app.crud import donation as donation_crud
from app.models.donation import CollectionPoint, PledgeGroup, Receipt
from app.models.enums import CollectionPointStatus, PledgeStatus, ScopeResourceType
from app.routes.deps import CurrentAuth, DBSession, IdempotencyKey, Pagination, build_page
from app.schemas.common import Page
from app.schemas.donation import (
    CollectionPointCreate,
    CollectionPointRead,
    CollectionPointUpdate,
    PledgeGroupRead,
    ReceiptRead,
)
from app.services.idempotency import execute_idempotent

router = APIRouter(tags=["donations"])


def _cp_scope_filter(auth: AuthContext):
    org_ids = auth.org_ids(ORG_CASE_READ_ROLES) | auth.grant_ids(ScopeResourceType.ORGANIZATION)
    grant_reg_ids = auth.granted_regions()
    clauses = []
    if org_ids:
        clauses.append(CollectionPoint.organization_id.in_(org_ids))
    if grant_reg_ids:
        clauses.append(CollectionPoint.region_id.in_(grant_reg_ids))
    return or_(*clauses) if clauses else CollectionPoint.id.is_(None)


def _can_read_cp(auth: AuthContext, cp: CollectionPoint) -> bool:
    if auth.has_org_role(cp.organization_id, ORG_CASE_READ_ROLES, region_id=cp.region_id):
        return True
    if auth.has_grant(ScopeResourceType.ORGANIZATION, cp.organization_id):
        return True
    if auth.has_grant(ScopeResourceType.REGION, cp.region_id):
        return True
    return False


@router.post(
    "/collection-points",
    response_model=CollectionPointRead,
    status_code=status.HTTP_201_CREATED,
)
def create_collection_point(
    payload: CollectionPointCreate,
    db: DBSession,
    auth: CurrentAuth,
    idempotency_key: IdempotencyKey = None,
):
    auth.resolve_target_organization_id(
        payload.organization_id,
        roles=ORG_OPS_WRITE_ROLES,
        region_id=payload.region_id,
    )
    return execute_idempotent(
        db,
        principal_scope=f"user:{auth.user.id}",
        action="POST /collection-points",
        idempotency_key=idempotency_key,
        request_payload=payload.model_dump(mode="json"),
        status_code=status.HTTP_201_CREATED,
        response_model=CollectionPointRead,
        fn=lambda: donation_crud.create_collection_point(db, payload),
    )


@router.get("/collection-points", response_model=Page[CollectionPointRead])
def list_collection_points(
    db: DBSession,
    page: Pagination,
    auth: CurrentAuth,
    organization_id: uuid.UUID | None = None,
    region_id: uuid.UUID | None = None,
    collection_point_status: CollectionPointStatus | None = None,
    is_verified: bool | None = None,
) -> Page[CollectionPointRead]:
    auth.require_any_operational_role(
        ORG_CASE_READ_ROLES,
        grant_types=(ScopeResourceType.ORGANIZATION, ScopeResourceType.REGION),
    )
    auth.validate_org_query_filter(organization_id, roles=ORG_CASE_READ_ROLES)
    items, next_cursor = donation_crud.list_collection_points(
        db,
        organization_id=organization_id,
        region_id=region_id,
        status=collection_point_status,
        is_verified=is_verified,
        extra_filter=_cp_scope_filter(auth),
        cursor=page.cursor,
        limit=page.limit,
    )
    return build_page(items, next_cursor, CollectionPointRead)


@router.get("/collection-points/{collection_point_id}", response_model=CollectionPointRead)
def get_collection_point(
    collection_point_id: uuid.UUID,
    db: DBSession,
    auth: CurrentAuth,
) -> CollectionPointRead:
    cp = donation_crud.get_collection_point(db, collection_point_id)
    if not _can_read_cp(auth, cp):
        raise NotFoundError("CollectionPoint")
    return CollectionPointRead.model_validate(cp)


@router.patch("/collection-points/{collection_point_id}", response_model=CollectionPointRead)
def update_collection_point(
    collection_point_id: uuid.UUID,
    payload: CollectionPointUpdate,
    db: DBSession,
    auth: CurrentAuth,
    idempotency_key: IdempotencyKey = None,
):
    cp = donation_crud.get_collection_point(db, collection_point_id)
    if not auth.is_platform_admin and not _can_read_cp(auth, cp):
        raise NotFoundError("CollectionPoint")
    is_org_ops = auth.has_org_role(
        cp.organization_id, ORG_OPS_WRITE_ROLES, region_id=cp.region_id
    )
    if not (auth.is_platform_admin or is_org_ops):
        raise ForbiddenError("Operational or administrator role required to update collection points")
    if payload.is_verified is not None and not (
        auth.is_platform_admin or auth.has_org_any_role(cp.organization_id, ORG_ADMIN_ROLES)
    ):
        raise ForbiddenError("Only platform or organization administrators may verify collection points")
    return execute_idempotent(
        db,
        principal_scope=f"user:{auth.user.id}",
        action="PATCH /collection-points/{id}",
        idempotency_key=idempotency_key,
        request_payload={
            "collection_point_id": str(collection_point_id),
            **payload.model_dump(mode="json", exclude_unset=True),
        },
        status_code=status.HTTP_200_OK,
        response_model=CollectionPointRead,
        fn=lambda: donation_crud.update_collection_point(db, collection_point_id, payload),
    )


@router.get(
    "/collection-points/{collection_point_id}/drop-offs/{drop_off_ref}",
    response_model=PledgeGroupRead,
)
def lookup_drop_off(
    collection_point_id: uuid.UUID,
    drop_off_ref: str,
    db: DBSession,
    auth: CurrentAuth,
) -> PledgeGroupRead:
    cp = donation_crud.get_collection_point(db, collection_point_id)
    if not _can_read_cp(auth, cp):
        raise NotFoundError("CollectionPoint")
    return PledgeGroupRead.model_validate(
        donation_crud.get_pledge_group_by_drop_off(db, collection_point_id, drop_off_ref)
    )


@router.get("/pledge-groups", response_model=Page[PledgeGroupRead])
def list_pledge_groups(
    db: DBSession,
    page: Pagination,
    auth: CurrentAuth,
    collection_point_id: uuid.UUID | None = None,
    item_id: uuid.UUID | None = None,
    pledge_status: PledgeStatus | None = None,
) -> Page[PledgeGroupRead]:
    auth.require_any_operational_role(
        ORG_CASE_READ_ROLES,
        grant_types=(ScopeResourceType.ORGANIZATION, ScopeResourceType.REGION),
    )
    extra_filter = PledgeGroup.collection_point.has(_cp_scope_filter(auth))
    items, next_cursor = donation_crud.list_pledge_groups(
        db,
        collection_point_id=collection_point_id,
        item_id=item_id,
        status=pledge_status,
        extra_filter=extra_filter,
        cursor=page.cursor,
        limit=page.limit,
    )
    return build_page(items, next_cursor, PledgeGroupRead)


@router.get("/pledge-groups/{group_id}", response_model=PledgeGroupRead)
def get_pledge_group(group_id: uuid.UUID, db: DBSession, auth: CurrentAuth) -> PledgeGroupRead:
    group = donation_crud.get_pledge_group(db, group_id)
    cp = donation_crud.get_collection_point(db, group.collection_point_id)
    if not _can_read_cp(auth, cp):
        raise NotFoundError("PledgeGroup")
    return PledgeGroupRead.model_validate(group)


@router.get("/receipts", response_model=Page[ReceiptRead])
def list_receipts(
    db: DBSession,
    page: Pagination,
    auth: CurrentAuth,
    collection_point_id: uuid.UUID | None = None,
    pledge_group_id: uuid.UUID | None = None,
    item_id: uuid.UUID | None = None,
) -> Page[ReceiptRead]:
    auth.require_any_operational_role(
        ORG_CASE_READ_ROLES,
        grant_types=(ScopeResourceType.ORGANIZATION, ScopeResourceType.REGION),
    )
    extra_filter = Receipt.collection_point.has(_cp_scope_filter(auth))
    items, next_cursor = donation_crud.list_receipts(
        db,
        collection_point_id=collection_point_id,
        pledge_group_id=pledge_group_id,
        item_id=item_id,
        extra_filter=extra_filter,
        cursor=page.cursor,
        limit=page.limit,
    )
    return build_page(items, next_cursor, ReceiptRead)


@router.get("/receipts/{receipt_id}", response_model=ReceiptRead)
def get_receipt(receipt_id: uuid.UUID, db: DBSession, auth: CurrentAuth) -> ReceiptRead:
    receipt = donation_crud.get_receipt(db, receipt_id)
    cp = donation_crud.get_collection_point(db, receipt.collection_point_id)
    if not _can_read_cp(auth, cp):
        raise NotFoundError("Receipt")
    return ReceiptRead.model_validate(receipt)
