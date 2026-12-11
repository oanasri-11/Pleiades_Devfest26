"""GAITH offline read/projection, rescue evidence review, and conflict resolution routes.

Offline peer/gateway transport, batch packet ingestion, status pulling, CBOR encoding,
and libsodium cryptographic verification remain explicitly deferred per project scope.
These endpoints expose authenticated online dashboard projections and human review decisions only.
"""

import uuid

from fastapi import APIRouter, status
from sqlalchemy import or_

from app.core.authz import ORG_CASE_READ_ROLES, ORG_OPS_WRITE_ROLES, AuthContext
from app.core.errors import ForbiddenError, NotFoundError
from app.crud import device as device_crud
from app.crud import geography as geo_crud
from app.crud import offline as offline_crud
from app.models.device import DeviceIdentity
from app.models.enums import (
    ConflictResolutionStatus,
    ConflictType,
    SOSLifecycleStatus,
    ScopeResourceType,
    VerificationStatus,
)
from app.models.geography import Incident
from app.models.offline import Conflict, RescueEvidence, SOSRequest, SyncBatch
from app.routes.deps import CurrentAuth, DBSession, IdempotencyKey, Pagination, build_page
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
from app.services.idempotency import execute_idempotent

router = APIRouter(tags=["offline"])


def _sos_scope_filter(auth: AuthContext):
    if auth.is_platform_admin:
        return None
    org_ids = auth.org_ids(ORG_CASE_READ_ROLES) | auth.grant_ids(ScopeResourceType.ORGANIZATION)
    grant_inc_ids = auth.grant_ids(ScopeResourceType.INCIDENT) | auth.assigned_incident_ids
    reg_ids = set(auth.granted_regions())
    for m in auth.memberships:
        if m.org_role in ORG_CASE_READ_ROLES:
            reg_ids.update(auth.covered_regions(m.region_id))
    clauses = []
    if org_ids:
        clauses.append(SOSRequest.incident.has(Incident.owner_organization_id.in_(org_ids)))
    if grant_inc_ids:
        clauses.append(SOSRequest.incident_id.in_(grant_inc_ids))
    if reg_ids:
        clauses.append(SOSRequest.region_id.in_(reg_ids))
    return or_(*clauses) if clauses else SOSRequest.id.is_(None)


def _can_access_sos(db, auth: AuthContext, sos: SOSRequest, *, write: bool = False) -> bool:
    if auth.is_platform_admin:
        return True
    if sos.incident_id is not None:
        inc = geo_crud.get_incident(db, sos.incident_id)
        if write:
            return auth.can_write_incident(inc)
        if auth.can_read_incident(inc):
            return True
    roles = ORG_OPS_WRITE_ROLES if write else ORG_CASE_READ_ROLES
    if sos.region_id is not None and any(
        m.org_role in roles and sos.region_id in auth.covered_regions(m.region_id)
        for m in auth.memberships
    ):
        return True
    return not write and auth.has_grant(ScopeResourceType.REGION, sos.region_id)


@router.get("/offline/sos-requests", response_model=Page[SOSRequestRead])
def list_sos_requests(
    db: DBSession,
    page: Pagination,
    auth: CurrentAuth,
    incident_id: uuid.UUID | None = None,
    region_id: uuid.UUID | None = None,
    lifecycle_status: SOSLifecycleStatus | None = None,
) -> Page[SOSRequestRead]:
    auth.require_any_operational_role(
        ORG_CASE_READ_ROLES,
        grant_types=(ScopeResourceType.INCIDENT, ScopeResourceType.REGION, ScopeResourceType.ORGANIZATION),
        allow_platform_admin=True,
    )
    items, next_cursor = offline_crud.list_sos_requests(
        db,
        incident_id=incident_id,
        region_id=region_id,
        lifecycle_status=lifecycle_status,
        extra_filter=_sos_scope_filter(auth),
        cursor=page.cursor,
        limit=page.limit,
    )
    return build_page(items, next_cursor, SOSRequestRead)


@router.get("/offline/sos-requests/{sos_id}", response_model=SOSRequestRead)
def get_sos_request(sos_id: uuid.UUID, db: DBSession, auth: CurrentAuth) -> SOSRequestRead:
    sos = offline_crud.get_sos_request(db, sos_id)
    if not _can_access_sos(db, auth, sos):
        raise NotFoundError("SOSRequest")
    return SOSRequestRead.model_validate(sos)


@router.get("/offline/sos-requests/{sos_id}/events", response_model=Page[MessageEventRead])
def list_sos_events(
    sos_id: uuid.UUID,
    db: DBSession,
    page: Pagination,
    auth: CurrentAuth,
) -> Page[MessageEventRead]:
    sos = offline_crud.get_sos_request(db, sos_id)
    if not _can_access_sos(db, auth, sos):
        raise NotFoundError("SOSRequest")
    items, next_cursor = offline_crud.list_sos_events(
        db, sos_id, cursor=page.cursor, limit=page.limit
    )
    return build_page(items, next_cursor, MessageEventRead)


@router.get("/offline/sos-requests/{sos_id}/status-intents", response_model=Page[StatusIntentRead])
def list_sos_status_intents(
    sos_id: uuid.UUID,
    db: DBSession,
    page: Pagination,
    auth: CurrentAuth,
) -> Page[StatusIntentRead]:
    sos = offline_crud.get_sos_request(db, sos_id)
    if not _can_access_sos(db, auth, sos):
        raise NotFoundError("SOSRequest")
    items, next_cursor = offline_crud.list_sos_status_intents(
        db, sos_id, cursor=page.cursor, limit=page.limit
    )
    return build_page(items, next_cursor, StatusIntentRead)


@router.get("/offline/sync-batches", response_model=Page[SyncBatchRead])
def list_sync_batches(
    db: DBSession,
    page: Pagination,
    auth: CurrentAuth,
    gateway_device_id: uuid.UUID | None = None,
) -> Page[SyncBatchRead]:
    auth.require_any_operational_role(
        ORG_CASE_READ_ROLES,
        grant_types=(ScopeResourceType.ORGANIZATION,),
        allow_platform_admin=True,
    )
    extra_filter = None
    if not auth.is_platform_admin:
        org_ids = auth.org_ids(ORG_CASE_READ_ROLES) | auth.grant_ids(ScopeResourceType.ORGANIZATION)
        extra_filter = (
            SyncBatch.gateway_device.has(DeviceIdentity.organization_id.in_(org_ids))
            if org_ids
            else SyncBatch.id.is_(None)
        )
    items, next_cursor = offline_crud.list_sync_batches(
        db,
        gateway_device_id=gateway_device_id,
        extra_filter=extra_filter,
        cursor=page.cursor,
        limit=page.limit,
    )
    return build_page(items, next_cursor, SyncBatchRead)


@router.get("/offline/sync-batches/{batch_id}", response_model=SyncBatchRead)
def get_sync_batch(batch_id: uuid.UUID, db: DBSession, auth: CurrentAuth) -> SyncBatchRead:
    batch = offline_crud.get_sync_batch(db, batch_id)
    if not auth.is_platform_admin:
        if batch.gateway_device_id is None:
            raise NotFoundError("SyncBatch")
        dev = device_crud.get_device(db, batch.gateway_device_id)
        if not auth.has_org_any_role(dev.organization_id, ORG_CASE_READ_ROLES):
            raise NotFoundError("SyncBatch")
    return SyncBatchRead.model_validate(batch)


@router.get("/offline/rescue-evidence", response_model=Page[RescueEvidenceRead])
def list_rescue_evidence(
    db: DBSession,
    page: Pagination,
    auth: CurrentAuth,
    sos_request_id: uuid.UUID | None = None,
    review_status: VerificationStatus | None = None,
) -> Page[RescueEvidenceRead]:
    auth.require_any_operational_role(
        ORG_CASE_READ_ROLES,
        grant_types=(ScopeResourceType.INCIDENT, ScopeResourceType.REGION, ScopeResourceType.ORGANIZATION),
        allow_platform_admin=True,
    )
    sos_filter = _sos_scope_filter(auth)
    extra_filter = RescueEvidence.sos_request.has(sos_filter) if sos_filter is not None else None
    items, next_cursor = offline_crud.list_rescue_evidence(
        db,
        sos_request_id=sos_request_id,
        review_status=review_status,
        extra_filter=extra_filter,
        cursor=page.cursor,
        limit=page.limit,
    )
    return build_page(items, next_cursor, RescueEvidenceRead)


@router.get("/offline/rescue-evidence/{evidence_id}", response_model=RescueEvidenceRead)
def get_rescue_evidence(evidence_id: uuid.UUID, db: DBSession, auth: CurrentAuth) -> RescueEvidenceRead:
    ev = offline_crud.get_rescue_evidence(db, evidence_id)
    sos = offline_crud.get_sos_request(db, ev.sos_request_id)
    if not _can_access_sos(db, auth, sos):
        raise NotFoundError("RescueEvidence")
    return RescueEvidenceRead.model_validate(ev)


@router.post("/offline/rescue-evidence/{evidence_id}/review", response_model=RescueEvidenceRead)
def review_rescue_evidence(
    evidence_id: uuid.UUID,
    payload: RescueEvidenceReview,
    db: DBSession,
    auth: CurrentAuth,
    idempotency_key: IdempotencyKey = None,
):
    ev = offline_crud.get_rescue_evidence(db, evidence_id)
    sos = offline_crud.get_sos_request(db, ev.sos_request_id)
    if not _can_access_sos(db, auth, sos):
        raise NotFoundError("RescueEvidence")
    if not _can_access_sos(db, auth, sos, write=True):
        raise ForbiddenError("Operational coordinator or operator role required to review rescue evidence")
    return execute_idempotent(
        db,
        principal_scope=f"user:{auth.user.id}",
        action="POST /offline/rescue-evidence/{id}/review",
        idempotency_key=idempotency_key,
        request_payload={"evidence_id": str(evidence_id), **payload.model_dump(mode="json")},
        status_code=status.HTTP_200_OK,
        response_model=RescueEvidenceRead,
        fn=lambda: offline_service.review_rescue_evidence(
            db, evidence_id, payload, reviewed_by_id=auth.user.id
        ),
    )


@router.get("/conflicts", response_model=Page[ConflictRead])
def list_conflicts(
    db: DBSession,
    page: Pagination,
    auth: CurrentAuth,
    sos_request_id: uuid.UUID | None = None,
    conflict_type: ConflictType | None = None,
    resolution_status: ConflictResolutionStatus | None = None,
) -> Page[ConflictRead]:
    auth.require_any_operational_role(
        ORG_CASE_READ_ROLES,
        grant_types=(ScopeResourceType.INCIDENT, ScopeResourceType.REGION, ScopeResourceType.ORGANIZATION),
        allow_platform_admin=True,
    )
    sos_filter = _sos_scope_filter(auth)
    extra_filter = Conflict.sos_request.has(sos_filter) if sos_filter is not None else None
    items, next_cursor = offline_crud.list_conflicts(
        db,
        sos_request_id=sos_request_id,
        conflict_type=conflict_type,
        resolution_status=resolution_status,
        extra_filter=extra_filter,
        cursor=page.cursor,
        limit=page.limit,
    )
    return build_page(items, next_cursor, ConflictRead)


@router.get("/conflicts/{conflict_id}", response_model=ConflictRead)
def get_conflict(conflict_id: uuid.UUID, db: DBSession, auth: CurrentAuth) -> ConflictRead:
    conflict = offline_crud.get_conflict(db, conflict_id)
    sos = offline_crud.get_sos_request(db, conflict.sos_request_id)
    if not _can_access_sos(db, auth, sos):
        raise NotFoundError("Conflict")
    return ConflictRead.model_validate(conflict)


@router.post("/conflicts/{conflict_id}/decisions", response_model=ConflictRead)
def decide_conflict(
    conflict_id: uuid.UUID,
    payload: ConflictDecision,
    db: DBSession,
    auth: CurrentAuth,
    idempotency_key: IdempotencyKey = None,
):
    conflict = offline_crud.get_conflict(db, conflict_id)
    sos = offline_crud.get_sos_request(db, conflict.sos_request_id)
    if not _can_access_sos(db, auth, sos):
        raise NotFoundError("Conflict")
    if not _can_access_sos(db, auth, sos, write=True):
        raise ForbiddenError("Operational coordinator or operator role required to decide conflicts")
    return execute_idempotent(
        db,
        principal_scope=f"user:{auth.user.id}",
        action="POST /conflicts/{id}/decisions",
        idempotency_key=idempotency_key,
        request_payload={"conflict_id": str(conflict_id), **payload.model_dump(mode="json")},
        status_code=status.HTTP_200_OK,
        response_model=ConflictRead,
        fn=lambda: offline_service.decide_conflict(
            db, conflict_id, payload, resolved_by_id=auth.user.id
        ),
    )
