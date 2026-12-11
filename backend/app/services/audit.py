"""Shared audit event recording helper used by transactional domain services."""

import uuid

from sqlalchemy.orm import Session

from app.models.audit import AuditEvent


def record_audit(
    db: Session,
    *,
    action: str,
    change_code: str,
    entity_domain: str,
    entity_id: str | uuid.UUID | None = None,
    reason: str | None = None,
    operation_id: uuid.UUID | None = None,
    organization_id: uuid.UUID | None = None,
) -> AuditEvent:
    """Append an AuditEvent to the current uncommitted transaction."""
    event = AuditEvent(
        operation_id=operation_id or uuid.uuid4(),
        organization_id=organization_id,
        action=action,
        change_code=change_code,
        entity_domain=entity_domain,
        entity_id=str(entity_id) if entity_id is not None else None,
        reason=reason,
    )
    db.add(event)
    return event
