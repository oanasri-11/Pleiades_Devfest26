"""Needs and need-revision routes."""

import uuid

from fastapi import APIRouter, status
from sqlalchemy import or_

from app.core.authz import ORG_CASE_READ_ROLES, ORG_OPS_WRITE_ROLES, AuthContext
from app.core.errors import ForbiddenError, NotFoundError
from app.crud import beneficiary as beneficiary_crud
from app.crud import geography as geo_crud
from app.crud import need as need_crud
from app.crud import report as report_crud
from app.models.enums import (
    NeedCategory,
    NeedFulfillmentStatus,
    NeedPriority,
    NeedVerificationStatus,
    ScopeResourceType,
)
from app.models.geography import Incident
from app.models.need import Need
from app.routes.deps import CurrentAuth, DBSession, IdempotencyKey, Pagination, build_page
from app.schemas.common import Page
from app.schemas.need import NeedCreate, NeedRead, NeedRevisionCreate, NeedRevisionRead
from app.services import needs as need_service
from app.services.idempotency import execute_idempotent

router = APIRouter(tags=["needs"])


def _need_list_filter(auth: AuthContext):
    org_ids = auth.org_ids(ORG_CASE_READ_ROLES) | auth.grant_ids(ScopeResourceType.ORGANIZATION)
    grant_inc_ids = auth.grant_ids(ScopeResourceType.INCIDENT) | auth.assigned_incident_ids
    grant_reg_ids = auth.granted_regions()
    clauses = []
    if org_ids:
        clauses.append(Need.owner_organization_id.in_(org_ids))
        clauses.append(Need.incident.has(Incident.owner_organization_id.in_(org_ids)))
    if grant_inc_ids:
        clauses.append(Need.incident_id.in_(grant_inc_ids))
    if grant_reg_ids:
        clauses.append(Need.region_id.in_(grant_reg_ids))
    return or_(*clauses) if clauses else Need.id.is_(None)


@router.post("/needs", response_model=NeedRead, status_code=status.HTTP_201_CREATED)
def create_need(
    payload: NeedCreate,
    db: DBSession,
    auth: CurrentAuth,
    idempotency_key: IdempotencyKey = None,
):
    auth.require_any_operational_role(
        ORG_OPS_WRITE_ROLES,
        grant_types=(ScopeResourceType.INCIDENT, ScopeResourceType.ORGANIZATION),
        detail="Operational role required to create needs",
    )
    inc = geo_crud.get_incident(db, payload.incident_id)
    if not auth.can_read_incident(inc):
        raise NotFoundError("Incident")
    if not auth.can_write_incident(inc):
        raise ForbiddenError("Not authorized to create needs for this incident")

    requested_org_id = payload.owner_organization_id or inc.owner_organization_id
    target_org_id = auth.resolve_target_organization_id(
        requested_org_id,
        roles=ORG_OPS_WRITE_ROLES,
        region_id=payload.region_id,
    )
    if payload.subject_beneficiary_id is not None:
        ben = beneficiary_crud.get_beneficiary(db, payload.subject_beneficiary_id)
        if not auth.can_read_beneficiary(ben):
            raise NotFoundError("Beneficiary")
    if payload.source_report_id is not None:
        rep = report_crud.get_report(db, payload.source_report_id)
        if not auth.can_read_report(db, rep):
            raise NotFoundError("Report")
    if payload.assessment_id is not None:
        ass = geo_crud.get_assessment(db, payload.assessment_id)
        if not auth.can_read_assessment(db, ass):
            raise NotFoundError("Assessment")

    return execute_idempotent(
        db,
        principal_scope=f"user:{auth.user.id}",
        action="POST /needs",
        idempotency_key=idempotency_key,
        request_payload=payload.model_dump(mode="json"),
        status_code=status.HTTP_201_CREATED,
        response_model=NeedRead,
        fn=lambda: need_service.create_need(
            db,
            payload,
            owner_user_id=auth.user.id,
            owner_organization_id=target_org_id,
        ),
    )


@router.get("/needs", response_model=Page[NeedRead])
def list_needs(
    db: DBSession,
    page: Pagination,
    auth: CurrentAuth,
    incident_id: uuid.UUID | None = None,
    region_id: uuid.UUID | None = None,
    item_id: uuid.UUID | None = None,
    category: NeedCategory | None = None,
    priority: NeedPriority | None = None,
    verification_status: NeedVerificationStatus | None = None,
    fulfillment_status: NeedFulfillmentStatus | None = None,
    reconciliation_hold: bool | None = None,
) -> Page[NeedRead]:
    auth.require_any_operational_role(
        ORG_CASE_READ_ROLES,
        grant_types=(ScopeResourceType.INCIDENT, ScopeResourceType.REGION, ScopeResourceType.ORGANIZATION),
        detail="Operational case role required to list needs",
    )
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
        extra_filter=_need_list_filter(auth),
        cursor=page.cursor,
        limit=page.limit,
    )
    return build_page(items, next_cursor, NeedRead)


@router.get("/needs/{need_id}", response_model=NeedRead)
def get_need(need_id: uuid.UUID, db: DBSession, auth: CurrentAuth) -> NeedRead:
    need = need_crud.get_need(db, need_id)
    if not auth.can_read_need(db, need):
        raise NotFoundError("Need")
    return NeedRead.model_validate(need)


@router.post(
    "/needs/{need_id}/revisions",
    response_model=NeedRevisionRead,
    status_code=status.HTTP_201_CREATED,
)
def add_need_revision(
    need_id: uuid.UUID,
    payload: NeedRevisionCreate,
    db: DBSession,
    auth: CurrentAuth,
    idempotency_key: IdempotencyKey = None,
):
    need = need_crud.get_need(db, need_id)
    if not auth.can_read_need(db, need):
        raise NotFoundError("Need")
    if not auth.can_write_need(db, need):
        raise ForbiddenError("Not authorized to verify or revise this need")
    return execute_idempotent(
        db,
        principal_scope=f"user:{auth.user.id}",
        action="POST /needs/{id}/revisions",
        idempotency_key=idempotency_key,
        request_payload={"need_id": str(need_id), **payload.model_dump(mode="json")},
        status_code=status.HTTP_201_CREATED,
        response_model=NeedRevisionRead,
        fn=lambda: need_service.add_revision(
            db, need_id, payload, actor_user_id=auth.user.id
        ),
    )


@router.get("/needs/{need_id}/revisions", response_model=Page[NeedRevisionRead])
def list_need_revisions(
    need_id: uuid.UUID,
    db: DBSession,
    page: Pagination,
    auth: CurrentAuth,
) -> Page[NeedRevisionRead]:
    need = need_crud.get_need(db, need_id)
    if not auth.can_read_need(db, need):
        raise NotFoundError("Need")
    items, next_cursor = need_crud.list_need_revisions(
        db, need_id, cursor=page.cursor, limit=page.limit
    )
    return build_page(items, next_cursor, NeedRevisionRead)
