"""Operational collection point, pledge group, and receipt routes."""

import uuid

from fastapi import APIRouter, status

from app.crud import donation as donation_crud
from app.models.enums import CollectionPointStatus, PledgeStatus
from app.routes.deps import DBSession, Pagination, build_page
from app.schemas.common import Page
from app.schemas.donation import (
    CollectionPointCreate,
    CollectionPointRead,
    CollectionPointUpdate,
    PledgeGroupRead,
    ReceiptRead,
)

router = APIRouter(tags=["donations"])


@router.post(
    "/collection-points",
    response_model=CollectionPointRead,
    status_code=status.HTTP_201_CREATED,
)
def create_collection_point(
    payload: CollectionPointCreate,
    db: DBSession,
) -> CollectionPointRead:
    return CollectionPointRead.model_validate(donation_crud.create_collection_point(db, payload))


@router.get("/collection-points", response_model=Page[CollectionPointRead])
def list_collection_points(
    db: DBSession,
    page: Pagination,
    organization_id: uuid.UUID | None = None,
    region_id: uuid.UUID | None = None,
    collection_point_status: CollectionPointStatus | None = None,
    is_verified: bool | None = None,
) -> Page[CollectionPointRead]:
    items, next_cursor = donation_crud.list_collection_points(
        db,
        organization_id=organization_id,
        region_id=region_id,
        status=collection_point_status,
        is_verified=is_verified,
        cursor=page.cursor,
        limit=page.limit,
    )
    return build_page(items, next_cursor, CollectionPointRead)


@router.get("/collection-points/{collection_point_id}", response_model=CollectionPointRead)
def get_collection_point(
    collection_point_id: uuid.UUID,
    db: DBSession,
) -> CollectionPointRead:
    return CollectionPointRead.model_validate(
        donation_crud.get_collection_point(db, collection_point_id)
    )


@router.patch("/collection-points/{collection_point_id}", response_model=CollectionPointRead)
def update_collection_point(
    collection_point_id: uuid.UUID,
    payload: CollectionPointUpdate,
    db: DBSession,
) -> CollectionPointRead:
    return CollectionPointRead.model_validate(
        donation_crud.update_collection_point(db, collection_point_id, payload)
    )


@router.get(
    "/collection-points/{collection_point_id}/drop-offs/{drop_off_ref}",
    response_model=PledgeGroupRead,
)
def lookup_drop_off(
    collection_point_id: uuid.UUID,
    drop_off_ref: str,
    db: DBSession,
) -> PledgeGroupRead:
    return PledgeGroupRead.model_validate(
        donation_crud.get_pledge_group_by_drop_off(db, collection_point_id, drop_off_ref)
    )


@router.get("/pledge-groups", response_model=Page[PledgeGroupRead])
def list_pledge_groups(
    db: DBSession,
    page: Pagination,
    collection_point_id: uuid.UUID | None = None,
    item_id: uuid.UUID | None = None,
    pledge_status: PledgeStatus | None = None,
) -> Page[PledgeGroupRead]:
    items, next_cursor = donation_crud.list_pledge_groups(
        db,
        collection_point_id=collection_point_id,
        item_id=item_id,
        status=pledge_status,
        cursor=page.cursor,
        limit=page.limit,
    )
    return build_page(items, next_cursor, PledgeGroupRead)


@router.get("/pledge-groups/{group_id}", response_model=PledgeGroupRead)
def get_pledge_group(group_id: uuid.UUID, db: DBSession) -> PledgeGroupRead:
    return PledgeGroupRead.model_validate(donation_crud.get_pledge_group(db, group_id))


@router.get("/receipts", response_model=Page[ReceiptRead])
def list_receipts(
    db: DBSession,
    page: Pagination,
    collection_point_id: uuid.UUID | None = None,
    pledge_group_id: uuid.UUID | None = None,
    item_id: uuid.UUID | None = None,
) -> Page[ReceiptRead]:
    items, next_cursor = donation_crud.list_receipts(
        db,
        collection_point_id=collection_point_id,
        pledge_group_id=pledge_group_id,
        item_id=item_id,
        cursor=page.cursor,
        limit=page.limit,
    )
    return build_page(items, next_cursor, ReceiptRead)


@router.get("/receipts/{receipt_id}", response_model=ReceiptRead)
def get_receipt(receipt_id: uuid.UUID, db: DBSession) -> ReceiptRead:
    return ReceiptRead.model_validate(donation_crud.get_receipt(db, receipt_id))
