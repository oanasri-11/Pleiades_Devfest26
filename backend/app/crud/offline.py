"""Read/list CRUD operations for GAITH offline entities."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.errors import NotFoundError
from app.crud.base import get_or_404, paginate
from app.models.enums import (
    ConflictResolutionStatus,
    ConflictType,
    SOSLifecycleStatus,
    VerificationStatus,
)
from app.models.offline import (
    Conflict,
    MessageEvent,
    RescueEvidence,
    SOSRequest,
    StatusIntent,
    SyncBatch,
)


def get_sos_request(db: Session, sos_id: uuid.UUID) -> SOSRequest:
    return get_or_404(db, SOSRequest, sos_id, "SOSRequest")


def list_sos_requests(
    db: Session,
    *,
    incident_id: uuid.UUID | None = None,
    region_id: uuid.UUID | None = None,
    lifecycle_status: SOSLifecycleStatus | None = None,
    extra_filter=None,
    cursor: str | None = None,
    limit: int = 50,
) -> tuple[list[SOSRequest], str | None]:
    stmt = select(SOSRequest)
    if incident_id is not None:
        stmt = stmt.where(SOSRequest.incident_id == incident_id)
    if region_id is not None:
        stmt = stmt.where(SOSRequest.region_id == region_id)
    if lifecycle_status is not None:
        stmt = stmt.where(SOSRequest.lifecycle_status == lifecycle_status)
    if extra_filter is not None:
        stmt = stmt.where(extra_filter)
    return paginate(db, stmt, SOSRequest.id, cursor=cursor, limit=limit)


def list_sos_events(
    db: Session,
    sos_id: uuid.UUID,
    *,
    cursor: str | None = None,
    limit: int = 50,
) -> tuple[list[MessageEvent], str | None]:
    get_sos_request(db, sos_id)
    stmt = select(MessageEvent).where(MessageEvent.sos_request_uuid == sos_id)
    return paginate(db, stmt, MessageEvent.event_id, cursor=cursor, limit=limit)


def list_sos_status_intents(
    db: Session,
    sos_id: uuid.UUID,
    *,
    cursor: str | None = None,
    limit: int = 50,
) -> tuple[list[StatusIntent], str | None]:
    get_sos_request(db, sos_id)
    stmt = select(StatusIntent).where(StatusIntent.sos_request_id == sos_id)
    return paginate(db, stmt, StatusIntent.id, cursor=cursor, limit=limit)


def get_sync_batch(db: Session, batch_pk: uuid.UUID) -> SyncBatch:
    stmt = (
        select(SyncBatch)
        .options(selectinload(SyncBatch.items))
        .where(SyncBatch.id == batch_pk)
    )
    batch = db.scalars(stmt).first()
    if batch is None:
        raise NotFoundError("SyncBatch")
    return batch


def list_sync_batches(
    db: Session,
    *,
    gateway_device_id: uuid.UUID | None = None,
    extra_filter=None,
    cursor: str | None = None,
    limit: int = 50,
) -> tuple[list[SyncBatch], str | None]:
    stmt = select(SyncBatch).options(selectinload(SyncBatch.items))
    if gateway_device_id is not None:
        stmt = stmt.where(SyncBatch.gateway_device_id == gateway_device_id)
    if extra_filter is not None:
        stmt = stmt.where(extra_filter)
    return paginate(db, stmt, SyncBatch.id, cursor=cursor, limit=limit)


def get_rescue_evidence(db: Session, evidence_id: uuid.UUID) -> RescueEvidence:
    return get_or_404(db, RescueEvidence, evidence_id, "RescueEvidence")


def list_rescue_evidence(
    db: Session,
    *,
    sos_request_id: uuid.UUID | None = None,
    review_status: VerificationStatus | None = None,
    extra_filter=None,
    cursor: str | None = None,
    limit: int = 50,
) -> tuple[list[RescueEvidence], str | None]:
    stmt = select(RescueEvidence)
    if sos_request_id is not None:
        stmt = stmt.where(RescueEvidence.sos_request_id == sos_request_id)
    if review_status is not None:
        stmt = stmt.where(RescueEvidence.review_status == review_status)
    if extra_filter is not None:
        stmt = stmt.where(extra_filter)
    return paginate(db, stmt, RescueEvidence.id, cursor=cursor, limit=limit)


def get_conflict(db: Session, conflict_id: uuid.UUID) -> Conflict:
    return get_or_404(db, Conflict, conflict_id, "Conflict")


def list_conflicts(
    db: Session,
    *,
    sos_request_id: uuid.UUID | None = None,
    conflict_type: ConflictType | None = None,
    resolution_status: ConflictResolutionStatus | None = None,
    extra_filter=None,
    cursor: str | None = None,
    limit: int = 50,
) -> tuple[list[Conflict], str | None]:
    stmt = select(Conflict)
    if sos_request_id is not None:
        stmt = stmt.where(Conflict.sos_request_id == sos_request_id)
    if conflict_type is not None:
        stmt = stmt.where(Conflict.conflict_type == conflict_type)
    if resolution_status is not None:
        stmt = stmt.where(Conflict.resolution_status == resolution_status)
    if extra_filter is not None:
        stmt = stmt.where(extra_filter)
    return paginate(db, stmt, Conflict.id, cursor=cursor, limit=limit)
