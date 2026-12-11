"""GAITH offline read/projection, rescue evidence review, and conflict resolution routes."""

import uuid

from fastapi import APIRouter

from app.crud import offline as offline_crud
from app.models.enums import (
    ConflictResolutionStatus,
    ConflictType,
    SOSLifecycleStatus,
    VerificationStatus,
)
from app.routes.deps import DBSession, Pagination, build_page
from app.schemas.common import Page
from app.schemas.offline import (
    ConflictDecision,
    ConflictRead,
    MessageEventRead,
    RescueEvidenceRead,
    RescueEvidenceReview,
    SOSRequestRead,
    StatusIntentRead,
    SyncBatchRead,
)
from app.services import offline as offline_service

router = APIRouter(tags=["offline"])


@router.get("/offline/sos-requests", response_model=Page[SOSRequestRead])
def list_sos_requests(
    db: DBSession,
    page: Pagination,
    incident_id: uuid.UUID | None = None,
    region_id: uuid.UUID | None = None,
    lifecycle_status: SOSLifecycleStatus | None = None,
) -> Page[SOSRequestRead]:
    items, next_cursor = offline_crud.list_sos_requests(
        db,
        incident_id=incident_id,
        region_id=region_id,
        lifecycle_status=lifecycle_status,
        cursor=page.cursor,
        limit=page.limit,
    )
    return build_page(items, next_cursor, SOSRequestRead)


@router.get("/offline/sos-requests/{sos_id}", response_model=SOSRequestRead)
def get_sos_request(sos_id: uuid.UUID, db: DBSession) -> SOSRequestRead:
    return SOSRequestRead.model_validate(offline_crud.get_sos_request(db, sos_id))


@router.get("/offline/sos-requests/{sos_id}/events", response_model=Page[MessageEventRead])
def list_sos_events(
    sos_id: uuid.UUID,
    db: DBSession,
    page: Pagination,
) -> Page[MessageEventRead]:
    items, next_cursor = offline_crud.list_sos_events(
        db, sos_id, cursor=page.cursor, limit=page.limit
    )
    return build_page(items, next_cursor, MessageEventRead)


@router.get("/offline/sos-requests/{sos_id}/status-intents", response_model=Page[StatusIntentRead])
def list_sos_status_intents(
    sos_id: uuid.UUID,
    db: DBSession,
    page: Pagination,
) -> Page[StatusIntentRead]:
    items, next_cursor = offline_crud.list_sos_status_intents(
        db, sos_id, cursor=page.cursor, limit=page.limit
    )
    return build_page(items, next_cursor, StatusIntentRead)


@router.get("/offline/sync-batches", response_model=Page[SyncBatchRead])
def list_sync_batches(
    db: DBSession,
    page: Pagination,
    gateway_device_id: uuid.UUID | None = None,
) -> Page[SyncBatchRead]:
    items, next_cursor = offline_crud.list_sync_batches(
        db,
        gateway_device_id=gateway_device_id,
        cursor=page.cursor,
        limit=page.limit,
    )
    return build_page(items, next_cursor, SyncBatchRead)


@router.get("/offline/sync-batches/{batch_id}", response_model=SyncBatchRead)
def get_sync_batch(batch_id: uuid.UUID, db: DBSession) -> SyncBatchRead:
    return SyncBatchRead.model_validate(offline_crud.get_sync_batch(db, batch_id))


@router.get("/offline/rescue-evidence", response_model=Page[RescueEvidenceRead])
def list_rescue_evidence(
    db: DBSession,
    page: Pagination,
    sos_request_id: uuid.UUID | None = None,
    review_status: VerificationStatus | None = None,
) -> Page[RescueEvidenceRead]:
    items, next_cursor = offline_crud.list_rescue_evidence(
        db,
        sos_request_id=sos_request_id,
        review_status=review_status,
        cursor=page.cursor,
        limit=page.limit,
    )
    return build_page(items, next_cursor, RescueEvidenceRead)


@router.post("/offline/rescue-evidence/{evidence_id}/review", response_model=RescueEvidenceRead)
def review_rescue_evidence(
    evidence_id: uuid.UUID,
    payload: RescueEvidenceReview,
    db: DBSession,
) -> RescueEvidenceRead:
    return RescueEvidenceRead.model_validate(
        offline_service.review_rescue_evidence(db, evidence_id, payload)
    )


@router.get("/conflicts", response_model=Page[ConflictRead])
def list_conflicts(
    db: DBSession,
    page: Pagination,
    sos_request_id: uuid.UUID | None = None,
    conflict_type: ConflictType | None = None,
    resolution_status: ConflictResolutionStatus | None = None,
) -> Page[ConflictRead]:
    items, next_cursor = offline_crud.list_conflicts(
        db,
        sos_request_id=sos_request_id,
        conflict_type=conflict_type,
        resolution_status=resolution_status,
        cursor=page.cursor,
        limit=page.limit,
    )
    return build_page(items, next_cursor, ConflictRead)


@router.get("/conflicts/{conflict_id}", response_model=ConflictRead)
def get_conflict(conflict_id: uuid.UUID, db: DBSession) -> ConflictRead:
    return ConflictRead.model_validate(offline_crud.get_conflict(db, conflict_id))


@router.post("/conflicts/{conflict_id}/decisions", response_model=ConflictRead)
def decide_conflict(
    conflict_id: uuid.UUID,
    payload: ConflictDecision,
    db: DBSession,
) -> ConflictRead:
    return ConflictRead.model_validate(
        offline_service.decide_conflict(db, conflict_id, payload)
    )
