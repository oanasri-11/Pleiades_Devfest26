"""Read-only CRUD operations for AuditEvent."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.crud.base import get_or_404, paginate
from app.models.audit import AuditEvent


def get_audit_event(db: Session, event_id: uuid.UUID) -> AuditEvent:
    return get_or_404(db, AuditEvent, event_id, "AuditEvent")


def list_audit_events(
    db: Session,
    *,
    organization_id: uuid.UUID | None = None,
    entity_domain: str | None = None,
    entity_id: str | None = None,
    operation_id: uuid.UUID | None = None,
    extra_filter=None,
    cursor: str | None = None,
    limit: int = 50,
) -> tuple[list[AuditEvent], str | None]:
    stmt = select(AuditEvent)
    if organization_id is not None:
        stmt = stmt.where(AuditEvent.organization_id == organization_id)
    if entity_domain is not None:
        stmt = stmt.where(AuditEvent.entity_domain == entity_domain)
    if entity_id is not None:
        stmt = stmt.where(AuditEvent.entity_id == entity_id)
    if operation_id is not None:
        stmt = stmt.where(AuditEvent.operation_id == operation_id)
    if extra_filter is not None:
        stmt = stmt.where(extra_filter)
    return paginate(db, stmt, AuditEvent.id, cursor=cursor, limit=limit)
