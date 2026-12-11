"""Read-only audit event routes."""

import uuid

from fastapi import APIRouter

from app.core.authz import ORG_ADMIN_ROLES
from app.core.errors import ForbiddenError, NotFoundError
from app.crud import audit as audit_crud
from app.models.audit import AuditEvent
from app.routes.deps import CurrentAuth, DBSession, Pagination, build_page
from app.schemas.audit import AuditEventRead
from app.schemas.common import Page

router = APIRouter(tags=["audit"])


@router.get("/audit-events", response_model=Page[AuditEventRead])
def list_audit_events(
    db: DBSession,
    page: Pagination,
    auth: CurrentAuth,
    organization_id: uuid.UUID | None = None,
    entity_domain: str | None = None,
    entity_id: str | None = None,
    operation_id: uuid.UUID | None = None,
) -> Page[AuditEventRead]:
    extra_filter = None
    if not auth.is_platform_admin:
        admin_orgs = auth.org_ids(ORG_ADMIN_ROLES)
        if not admin_orgs:
            raise ForbiddenError("Administrator permission required to read audit logs")
        if organization_id is not None and organization_id not in admin_orgs:
            raise ForbiddenError("Not authorized to view audit logs for the specified organization")
        extra_filter = AuditEvent.organization_id.in_(admin_orgs)
    items, next_cursor = audit_crud.list_audit_events(
        db,
        organization_id=organization_id,
        entity_domain=entity_domain,
        entity_id=entity_id,
        operation_id=operation_id,
        extra_filter=extra_filter,
        cursor=page.cursor,
        limit=page.limit,
    )
    return build_page(items, next_cursor, AuditEventRead)


@router.get("/audit-events/{event_id}", response_model=AuditEventRead)
def get_audit_event(event_id: uuid.UUID, db: DBSession, auth: CurrentAuth) -> AuditEventRead:
    if not auth.is_platform_admin:
        admin_orgs = auth.org_ids(ORG_ADMIN_ROLES)
        if not admin_orgs:
            raise ForbiddenError("Administrator permission required to read audit logs")
        event = audit_crud.get_audit_event(db, event_id)
        if event.organization_id not in admin_orgs:
            raise NotFoundError("AuditEvent")
        return AuditEventRead.model_validate(event)
    return AuditEventRead.model_validate(audit_crud.get_audit_event(db, event_id))
