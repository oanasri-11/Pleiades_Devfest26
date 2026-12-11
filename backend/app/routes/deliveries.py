"""Delivery review and feedback routes (restricted feedback narrative omitted)."""

import uuid

from fastapi import APIRouter, status
from sqlalchemy import or_

from app.core.authz import (
    ORG_CASE_READ_ROLES,
    ORG_OPS_WRITE_ROLES,
    ORG_REPORT_CREATE_ROLES,
    ORG_VOLUNTEER_ROLES,
    VERIFY_GRANT_PERMISSIONS,
    WRITE_GRANT_PERMISSIONS,
    AuthContext,
)
from app.core.errors import ForbiddenError, NotFoundError
from app.crud import delivery as delivery_crud
from app.crud import geography as geo_crud
from app.crud import mission as mission_crud
from app.models.delivery import Delivery, Feedback
from app.models.enums import DeliveryReviewStatus, ScopeResourceType
from app.models.geography import Incident
from app.models.mission import Mission
from app.routes.deps import CurrentAuth, DBSession, IdempotencyKey, Pagination, build_page
from app.schemas.common import Page
from app.schemas.delivery import DeliveryRead, DeliveryReview, FeedbackCreate, FeedbackRead
from app.services import deliveries as delivery_service
from app.services.idempotency import execute_idempotent

router = APIRouter(tags=["deliveries"])


def _delivery_scope_filter(auth: AuthContext):
    org_ids = auth.org_ids(ORG_CASE_READ_ROLES) | auth.grant_ids(ScopeResourceType.ORGANIZATION)
    grant_missions = auth.grant_ids(ScopeResourceType.MISSION) | auth.assigned_mission_ids
    clauses = []
    if org_ids:
        clauses.append(Delivery.mission.has(Mission.organization_id.in_(org_ids)))
    if grant_missions:
        clauses.append(Delivery.mission_id.in_(grant_missions))
    return or_(*clauses) if clauses else Delivery.id.is_(None)


def _feedback_scope_filter(auth: AuthContext):
    org_ids = auth.org_ids(ORG_CASE_READ_ROLES) | auth.grant_ids(ScopeResourceType.ORGANIZATION)
    grant_inc_ids = auth.grant_ids(ScopeResourceType.INCIDENT) | auth.assigned_incident_ids
    clauses = [Feedback.submitted_by_user_id == auth.user.id]
    if org_ids:
        clauses.append(Feedback.incident.has(Incident.owner_organization_id.in_(org_ids)))
    if grant_inc_ids:
        clauses.append(Feedback.incident_id.in_(grant_inc_ids))
    return or_(*clauses)


@router.get("/deliveries", response_model=Page[DeliveryRead])
def list_deliveries(
    db: DBSession,
    page: Pagination,
    auth: CurrentAuth,
    mission_id: uuid.UUID | None = None,
    review_status: DeliveryReviewStatus | None = None,
) -> Page[DeliveryRead]:
    auth.require_any_operational_role(
        ORG_CASE_READ_ROLES | ORG_VOLUNTEER_ROLES,
        grant_types=(ScopeResourceType.ORGANIZATION, ScopeResourceType.MISSION),
    )
    items, next_cursor = delivery_crud.list_deliveries(
        db,
        mission_id=mission_id,
        review_status=review_status,
        extra_filter=_delivery_scope_filter(auth),
        cursor=page.cursor,
        limit=page.limit,
    )
    return build_page(items, next_cursor, DeliveryRead)


@router.get("/deliveries/{delivery_id}", response_model=DeliveryRead)
def get_delivery(delivery_id: uuid.UUID, db: DBSession, auth: CurrentAuth) -> DeliveryRead:
    dlv = delivery_crud.get_delivery(db, delivery_id)
    mission = mission_crud.get_mission(db, dlv.mission_id)
    if not auth.can_read_mission(db, mission):
        raise NotFoundError("Delivery")
    return DeliveryRead.model_validate(dlv)


@router.post("/deliveries/{delivery_id}/review", response_model=DeliveryRead)
def review_delivery(
    delivery_id: uuid.UUID,
    payload: DeliveryReview,
    db: DBSession,
    auth: CurrentAuth,
    idempotency_key: IdempotencyKey = None,
):
    dlv = delivery_crud.get_delivery(db, delivery_id)
    mission = mission_crud.get_mission(db, dlv.mission_id)
    if not auth.can_read_mission(db, mission):
        raise NotFoundError("Delivery")

    can_verify = (
        auth.has_org_role(mission.organization_id, ORG_OPS_WRITE_ROLES, region_id=mission.region_id)
        or auth.has_grant(ScopeResourceType.MISSION, mission.id, VERIFY_GRANT_PERMISSIONS | WRITE_GRANT_PERMISSIONS)
        or auth.has_grant(ScopeResourceType.INCIDENT, mission.incident_id, VERIFY_GRANT_PERMISSIONS | WRITE_GRANT_PERMISSIONS)
    )
    if not can_verify:
        raise ForbiddenError("Authorized confirmer role required to review deliveries")
    if dlv.reported_by_id == auth.user.id:
        raise ForbiddenError(
            code="SELF_APPROVAL_FORBIDDEN",
            detail="Delivery submitter cannot confirm or reject their own delivery",
        )
    return execute_idempotent(
        db,
        principal_scope=f"user:{auth.user.id}",
        action="POST /deliveries/{id}/review",
        idempotency_key=idempotency_key,
        request_payload={"delivery_id": str(delivery_id), **payload.model_dump(mode="json")},
        status_code=status.HTTP_200_OK,
        response_model=DeliveryRead,
        fn=lambda: delivery_service.review_delivery(
            db, delivery_id, payload, reviewed_by_id=auth.user.id
        ),
    )


@router.post("/feedback", response_model=FeedbackRead, status_code=status.HTTP_201_CREATED)
def create_feedback(
    payload: FeedbackCreate,
    db: DBSession,
    auth: CurrentAuth,
    idempotency_key: IdempotencyKey = None,
):
    auth.require_any_operational_role(
        ORG_REPORT_CREATE_ROLES | ORG_VOLUNTEER_ROLES,
        grant_types=(ScopeResourceType.INCIDENT, ScopeResourceType.MISSION, ScopeResourceType.ORGANIZATION),
    )
    inc = geo_crud.get_incident(db, payload.incident_id)
    if inc.owner_organization_id is not None and not (
        auth.can_read_incident(inc)
        or auth.has_org_role(inc.owner_organization_id, ORG_REPORT_CREATE_ROLES, region_id=inc.region_id)
    ):
        raise NotFoundError("Incident")
    if payload.mission_id is not None:
        mission = mission_crud.get_mission(db, payload.mission_id)
        if not auth.can_read_mission(db, mission):
            raise NotFoundError("Mission")
    return execute_idempotent(
        db,
        principal_scope=f"user:{auth.user.id}",
        action="POST /feedback",
        idempotency_key=idempotency_key,
        request_payload=payload.model_dump(mode="json"),
        status_code=status.HTTP_201_CREATED,
        response_model=FeedbackRead,
        fn=lambda: delivery_crud.create_feedback(
            db, payload, submitted_by_user_id=auth.user.id
        ),
    )


@router.get("/feedback", response_model=Page[FeedbackRead])
def list_feedback(
    db: DBSession,
    page: Pagination,
    auth: CurrentAuth,
    incident_id: uuid.UUID | None = None,
    mission_id: uuid.UUID | None = None,
) -> Page[FeedbackRead]:
    items, next_cursor = delivery_crud.list_feedback(
        db,
        incident_id=incident_id,
        mission_id=mission_id,
        extra_filter=_feedback_scope_filter(auth),
        cursor=page.cursor,
        limit=page.limit,
    )
    return build_page(items, next_cursor, FeedbackRead)


@router.get("/feedback/{feedback_id}", response_model=FeedbackRead)
def get_feedback(feedback_id: uuid.UUID, db: DBSession, auth: CurrentAuth) -> FeedbackRead:
    fb = delivery_crud.get_feedback(db, feedback_id)
    if fb.submitted_by_user_id != auth.user.id:
        inc = geo_crud.get_incident(db, fb.incident_id)
        if not auth.can_read_incident(inc):
            raise NotFoundError("Feedback")
    return FeedbackRead.model_validate(fb)
