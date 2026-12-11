"""Read-only audit event routes."""

import uuid

from fastapi import APIRouter

from app.crud import audit as audit_crud
from app.routes.deps import DBSession, Pagination, build_page
from app.schemas.audit import AuditEventRead
from app.schemas.common import Page

router = APIRouter(tags=["audit"])


@router.get("/audit-events", response_model=Page[AuditEventRead])
def list_audit_events(
    db: DBSession,
    page: Pagination,
    organization_id: uuid.UUID | None = None,
    entity_domain: str | None = None,
    entity_id: str | None = None,
    operation_id: uuid.UUID | None = None,
) -> Page[AuditEventRead]:
    items, next_cursor = audit_crud.list_audit_events(
        db,
        organization_id=organization_id,
        entity_domain=entity_domain,
        entity_id=entity_id,
        operation_id=operation_id,
        cursor=page.cursor,
        limit=page.limit,
    )
    return build_page(items, next_cursor, AuditEventRead)


@router.get("/audit-events/{event_id}", response_model=AuditEventRead)
def get_audit_event(event_id: uuid.UUID, db: DBSession) -> AuditEventRead:
    return AuditEventRead.model_validate(audit_crud.get_audit_event(db, event_id))
