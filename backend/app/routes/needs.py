"""Needs and need-revision routes."""

import uuid

from fastapi import APIRouter, status

from app.crud import need as need_crud
from app.models.enums import (
    NeedCategory,
    NeedFulfillmentStatus,
    NeedPriority,
    NeedVerificationStatus,
)
from app.routes.deps import DBSession, Pagination, build_page
from app.schemas.common import Page
from app.schemas.need import NeedCreate, NeedRead, NeedRevisionCreate, NeedRevisionRead
from app.services import needs as need_service

router = APIRouter(tags=["needs"])


@router.post("/needs", response_model=NeedRead, status_code=status.HTTP_201_CREATED)
def create_need(payload: NeedCreate, db: DBSession) -> NeedRead:
    return NeedRead.model_validate(need_service.create_need(db, payload))


@router.get("/needs", response_model=Page[NeedRead])
def list_needs(
    db: DBSession,
    page: Pagination,
    incident_id: uuid.UUID | None = None,
    region_id: uuid.UUID | None = None,
    item_id: uuid.UUID | None = None,
    category: NeedCategory | None = None,
    priority: NeedPriority | None = None,
    verification_status: NeedVerificationStatus | None = None,
    fulfillment_status: NeedFulfillmentStatus | None = None,
    reconciliation_hold: bool | None = None,
) -> Page[NeedRead]:
    items, next_cursor = need_crud.list_needs(
        db,
        incident_id=incident_id,
        region_id=region_id,
        item_id=item_id,
        category=category,
        priority=priority,
        verification_status=verification_status,
        fulfillment_status=fulfillment_status,
        reconciliation_hold=reconciliation_hold,
        cursor=page.cursor,
        limit=page.limit,
    )
    return build_page(items, next_cursor, NeedRead)


@router.get("/needs/{need_id}", response_model=NeedRead)
def get_need(need_id: uuid.UUID, db: DBSession) -> NeedRead:
    return NeedRead.model_validate(need_crud.get_need(db, need_id))


@router.post(
    "/needs/{need_id}/revisions",
    response_model=NeedRevisionRead,
    status_code=status.HTTP_201_CREATED,
)
def add_need_revision(
    need_id: uuid.UUID,
    payload: NeedRevisionCreate,
    db: DBSession,
) -> NeedRevisionRead:
    return NeedRevisionRead.model_validate(need_service.add_revision(db, need_id, payload))


@router.get("/needs/{need_id}/revisions", response_model=Page[NeedRevisionRead])
def list_need_revisions(
    need_id: uuid.UUID,
    db: DBSession,
    page: Pagination,
) -> Page[NeedRevisionRead]:
    items, next_cursor = need_crud.list_need_revisions(
        db, need_id, cursor=page.cursor, limit=page.limit
    )
    return build_page(items, next_cursor, NeedRevisionRead)
