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
    actor_user_id: uuid.UUID | None = None,
) -> AuditEvent:
    """Append an AuditEvent to the current uncommitted transaction."""
    resolved_actor = actor_user_id if actor_user_id is not None else db.info.get("actor_user_id")
    event = AuditEvent(
        actor_user_id=resolved_actor,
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
