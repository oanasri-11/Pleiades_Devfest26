"""CRUD operations for Need and NeedRevision."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.crud.base import get_or_404, paginate
from app.models.enums import (
    NeedCategory,
    NeedFulfillmentStatus,
    NeedPriority,
    NeedVerificationStatus,
)
from app.models.need import Need, NeedRevision


def get_need(db: Session, need_id: uuid.UUID) -> Need:
    return get_or_404(db, Need, need_id, "Need")


def list_needs(
    db: Session,
    *,
    incident_id: uuid.UUID | None = None,
    region_id: uuid.UUID | None = None,
    item_id: uuid.UUID | None = None,
    category: NeedCategory | None = None,
    priority: NeedPriority | None = None,
    verification_status: NeedVerificationStatus | None = None,
    fulfillment_status: NeedFulfillmentStatus | None = None,
    reconciliation_hold: bool | None = None,
    extra_filter=None,
    cursor: str | None = None,
    limit: int = 50,
) -> tuple[list[Need], str | None]:
    stmt = select(Need)
    if incident_id is not None:
        stmt = stmt.where(Need.incident_id == incident_id)
    if region_id is not None:
        stmt = stmt.where(Need.region_id == region_id)
    if item_id is not None:
        stmt = stmt.where(Need.item_id == item_id)
    if category is not None:
        stmt = stmt.where(Need.category == category)
    if priority is not None:
        stmt = stmt.where(Need.priority == priority)
    if verification_status is not None:
        stmt = stmt.where(Need.verification_status == verification_status)
    if fulfillment_status is not None:
        stmt = stmt.where(Need.fulfillment_status == fulfillment_status)
    if reconciliation_hold is not None:
        stmt = stmt.where(Need.reconciliation_hold == reconciliation_hold)
    if extra_filter is not None:
        stmt = stmt.where(extra_filter)
    return paginate(db, stmt, Need.id, cursor=cursor, limit=limit)


def list_need_revisions(
    db: Session,
    need_id: uuid.UUID,
    *,
    cursor: str | None = None,
    limit: int = 50,
) -> tuple[list[NeedRevision], str | None]:
    get_need(db, need_id)
    stmt = select(NeedRevision).where(NeedRevision.need_id == need_id)
    return paginate(db, stmt, NeedRevision.id, cursor=cursor, limit=limit)
