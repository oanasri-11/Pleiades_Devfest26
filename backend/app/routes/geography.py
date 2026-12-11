"""Geography, incident, assessment, and service outcome routes."""

import uuid

from fastapi import APIRouter, Response, status
from sqlalchemy import and_, or_

from app.core.authz import (
    ORG_ASSESS_WRITE_ROLES,
    ORG_CASE_READ_ROLES,
    ORG_OPS_WRITE_ROLES,
    ORG_REPORT_CREATE_ROLES,
    AuthContext,
)
from app.core.errors import ForbiddenError, NotFoundError
from app.crud import geography as geo_crud
from app.crud import mission as mission_crud
from app.crud.base import transaction
from app.models.enums import (
    IncidentSeverity,
    IncidentStatus,
    MembershipRole,
    ScopeResourceType,
    VerificationStatus,
)
from app.models.geography import Assessment, Incident
from app.routes.deps import CurrentAuth, DBSession, IdempotencyKey, Pagination, build_page
from app.schemas.common import Page
from app.schemas.geography import (
    AssessmentCreate,
    AssessmentRead,
    AssessmentRestrictedRead,
    AssessmentUpdate,
    IncidentCreate,
    IncidentRead,
    IncidentUpdate,
    RegionCreate,
    RegionRead,
    RegionUpdate,
)
from app.schemas.mission import ServiceOutcomeCreate, ServiceOutcomeRead, ServiceOutcomeReview
from app.services import missions as mission_service
from app.services.audit import record_audit
from app.services.idempotency import execute_idempotent

router = APIRouter(tags=["geography"])


def _incident_list_filter(auth: AuthContext):
    org_ids = auth.org_ids(ORG_CASE_READ_ROLES) | auth.grant_ids(ScopeResourceType.ORGANIZATION)
    grant_inc_ids = auth.grant_ids(ScopeResourceType.INCIDENT) | auth.assigned_incident_ids
    grant_reg_ids = auth.granted_regions()
    clauses = []
    if org_ids:
        clauses.append(Incident.owner_organization_id.in_(org_ids))
    for m in auth.memberships:
        if m.org_role == MembershipRole.REPORTER:
            clauses.append(
                and_(
                    Incident.owner_organization_id == m.organization_id,
                    Incident.region_id.in_(auth.covered_regions(m.region_id)),
                )
            )
    if grant_inc_ids:
        clauses.append(Incident.id.in_(grant_inc_ids))
    if grant_reg_ids:
        clauses.append(Incident.region_id.in_(grant_reg_ids))
    return or_(*clauses) if clauses else Incident.id.is_(None)


def _assessment_list_filter(auth: AuthContext):
    org_ids = auth.org_ids(ORG_CASE_READ_ROLES) | auth.grant_ids(ScopeResourceType.ORGANIZATION)
    grant_inc_ids = auth.grant_ids(ScopeResourceType.INCIDENT) | auth.assigned_incident_ids
    grant_reg_ids = auth.granted_regions()
    clauses = [Assessment.observer_user_id == auth.user.id]
    if org_ids:
        clauses.append(Assessment.observer_organization_id.in_(org_ids))
    if grant_inc_ids:
        clauses.append(Assessment.incident_id.in_(grant_inc_ids))
    if grant_reg_ids:
        clauses.append(Assessment.region_id.in_(grant_reg_ids))
    return or_(*clauses)


@router.post("/regions", response_model=RegionRead, status_code=status.HTTP_201_CREATED)
def create_region(
    payload: RegionCreate,
    db: DBSession,
    auth: CurrentAuth,
    idempotency_key: IdempotencyKey = None,
):
    auth.require_platform_admin("Administrator role required to create regions")
    return execute_idempotent(
        db,
        principal_scope=f"user:{auth.user.id}",
        action="POST /regions",
        idempotency_key=idempotency_key,
        request_payload=payload.model_dump(mode="json"),
        status_code=status.HTTP_201_CREATED,
        response_model=RegionRead,
        fn=lambda: geo_crud.create_region(db, payload),
    )


@router.get("/regions", response_model=Page[RegionRead])
def list_regions(
    db: DBSession,
    page: Pagination,
    _auth: CurrentAuth,
    parent_id: uuid.UUID | None = None,
    level_type: str | None = None,
) -> Page[RegionRead]:
    items, next_cursor = geo_crud.list_regions(
        db,
        parent_id=parent_id,
        level_type=level_type,
        cursor=page.cursor,
        limit=page.limit,
    )
    return build_page(items, next_cursor, RegionRead)


@router.get("/regions/{region_id}", response_model=RegionRead)
def get_region(region_id: uuid.UUID, db: DBSession, _auth: CurrentAuth) -> RegionRead:
    return RegionRead.model_validate(geo_crud.get_region(db, region_id))


@router.patch("/regions/{region_id}", response_model=RegionRead)
def update_region(
    region_id: uuid.UUID,
    payload: RegionUpdate,
    db: DBSession,
    auth: CurrentAuth,
    idempotency_key: IdempotencyKey = None,
):
    auth.require_platform_admin("Administrator role required to update regions")
    return execute_idempotent(
        db,
        principal_scope=f"user:{auth.user.id}",
        action="PATCH /regions/{id}",
        idempotency_key=idempotency_key,
        request_payload={"region_id": str(region_id), **payload.model_dump(mode="json", exclude_unset=True)},
        status_code=status.HTTP_200_OK,
        response_model=RegionRead,
        fn=lambda: geo_crud.update_region(db, region_id, payload),
    )


@router.delete("/regions/{region_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_region(region_id: uuid.UUID, db: DBSession, auth: CurrentAuth) -> Response:
    auth.require_platform_admin("Administrator role required to delete regions")
    geo_crud.delete_region(db, region_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/incidents", response_model=IncidentRead, status_code=status.HTTP_201_CREATED)
def create_incident(
    payload: IncidentCreate,
    db: DBSession,
    auth: CurrentAuth,
    idempotency_key: IdempotencyKey = None,
):
    target_org_id = auth.resolve_target_organization_id(
        payload.owner_organization_id,
        roles=ORG_OPS_WRITE_ROLES,
        region_id=payload.region_id,
    )
    return execute_idempotent(
        db,
        principal_scope=f"user:{auth.user.id}",
        action="POST /incidents",
        idempotency_key=idempotency_key,
        request_payload=payload.model_dump(mode="json"),
        status_code=status.HTTP_201_CREATED,
        response_model=IncidentRead,
        fn=lambda: geo_crud.create_incident(
            db,
            payload,
            owner_user_id=auth.user.id,
            owner_organization_id=target_org_id,
        ),
    )


@router.get("/incidents", response_model=Page[IncidentRead])
def list_incidents(
    db: DBSession,
    page: Pagination,
    auth: CurrentAuth,
    region_id: uuid.UUID | None = None,
    incident_status: IncidentStatus | None = None,
    severity: IncidentSeverity | None = None,
) -> Page[IncidentRead]:
    if not (
        any(m.org_role in (ORG_CASE_READ_ROLES | ORG_REPORT_CREATE_ROLES) for m in auth.memberships)
        or auth.scope_grants
        or auth.assigned_incident_ids
    ):
        raise ForbiddenError("Not authorized to access incidents")
    items, next_cursor = geo_crud.list_incidents(
        db,
        region_id=region_id,
        status=incident_status,
        severity=severity,
        extra_filter=_incident_list_filter(auth),
        cursor=page.cursor,
        limit=page.limit,
    )
    return build_page(items, next_cursor, IncidentRead)


@router.get("/incidents/{incident_id}", response_model=IncidentRead)
def get_incident(incident_id: uuid.UUID, db: DBSession, auth: CurrentAuth) -> IncidentRead:
    inc = geo_crud.get_incident(db, incident_id)
    if not auth.can_read_incident(inc):
        raise NotFoundError("Incident")
    return IncidentRead.model_validate(inc)


@router.patch("/incidents/{incident_id}", response_model=IncidentRead)
def update_incident(
    incident_id: uuid.UUID,
    payload: IncidentUpdate,
    db: DBSession,
    auth: CurrentAuth,
    idempotency_key: IdempotencyKey = None,
):
    inc = geo_crud.get_incident(db, incident_id)
    if not auth.can_read_incident(inc):
        raise NotFoundError("Incident")
    if not auth.can_write_incident(inc):
        raise ForbiddenError("Operational write permission required to update incidents")
    if payload.owner_organization_id is not None:
        auth.resolve_target_organization_id(
            payload.owner_organization_id,
            roles=ORG_OPS_WRITE_ROLES,
            region_id=inc.region_id,
        )
    return execute_idempotent(
        db,
        principal_scope=f"user:{auth.user.id}",
        action="PATCH /incidents/{id}",
        idempotency_key=idempotency_key,
        request_payload={
            "incident_id": str(incident_id),
            **payload.model_dump(mode="json", exclude_unset=True),
        },
        status_code=status.HTTP_200_OK,
        response_model=IncidentRead,
        fn=lambda: geo_crud.update_incident(db, incident_id, payload),
    )


@router.post("/assessments", response_model=AssessmentRead, status_code=status.HTTP_201_CREATED)
def create_assessment(
    payload: AssessmentCreate,
    db: DBSession,
    auth: CurrentAuth,
    idempotency_key: IdempotencyKey = None,
):
    target_org_id = auth.resolve_target_organization_id(
        payload.observer_organization_id,
        roles=ORG_ASSESS_WRITE_ROLES,
        region_id=payload.region_id,
    )
    if payload.observer_user_id is not None and payload.observer_user_id != auth.user.id:
        raise ForbiddenError("Cannot forge observer_user_id for another user")
    if payload.incident_id is not None:
        inc = geo_crud.get_incident(db, payload.incident_id)
        if not auth.can_read_incident(inc):
            raise NotFoundError("Incident")
    return execute_idempotent(
        db,
        principal_scope=f"user:{auth.user.id}",
        action="POST /assessments",
        idempotency_key=idempotency_key,
        request_payload=payload.model_dump(mode="json"),
        status_code=status.HTTP_201_CREATED,
        response_model=AssessmentRead,
        fn=lambda: geo_crud.create_assessment(
            db,
            payload,
            observer_user_id=auth.user.id,
            observer_organization_id=target_org_id,
        ),
    )


@router.get("/assessments", response_model=Page[AssessmentRead])
def list_assessments(
    db: DBSession,
    page: Pagination,
    auth: CurrentAuth,
    incident_id: uuid.UUID | None = None,
    region_id: uuid.UUID | None = None,
    verification_status: VerificationStatus | None = None,
) -> Page[AssessmentRead]:
    items, next_cursor = geo_crud.list_assessments(
        db,
        incident_id=incident_id,
        region_id=region_id,
        verification_status=verification_status,
        extra_filter=_assessment_list_filter(auth),
        cursor=page.cursor,
        limit=page.limit,
    )
    return build_page(items, next_cursor, AssessmentRead)


@router.get("/assessments/{assessment_id}", response_model=AssessmentRead)
def get_assessment(assessment_id: uuid.UUID, db: DBSession, auth: CurrentAuth) -> AssessmentRead:
    ass = geo_crud.get_assessment(db, assessment_id)
    if not auth.can_read_assessment(db, ass):
        raise NotFoundError("Assessment")
    return AssessmentRead.model_validate(ass)


@router.get("/assessments/{assessment_id}/restricted", response_model=AssessmentRestrictedRead)
def get_assessment_restricted(
    assessment_id: uuid.UUID,
    db: DBSession,
    auth: CurrentAuth,
) -> AssessmentRestrictedRead:
    ass = geo_crud.get_assessment(db, assessment_id)
    if not auth.can_read_assessment(db, ass):
        if auth.is_platform_admin:
            raise ForbiddenError("Separate purpose-scope grant required for restricted assessment details")
        raise NotFoundError("Assessment")
    if not auth.can_read_restricted_assessment(db, ass):
        raise ForbiddenError("Restricted case permission required for assessment coordinates")
    result = AssessmentRestrictedRead.model_validate(ass)
    with transaction(db):
        record_audit(
            db,
            action="assessment.read_restricted",
            change_code="RESTRICTED_ASSESSMENT_READ",
            entity_domain="geography",
            entity_id=ass.id,
            organization_id=ass.observer_organization_id,
            actor_user_id=auth.user.id,
        )
    return result


@router.patch("/assessments/{assessment_id}", response_model=AssessmentRead)
def update_assessment(
    assessment_id: uuid.UUID,
    payload: AssessmentUpdate,
    db: DBSession,
    auth: CurrentAuth,
    idempotency_key: IdempotencyKey = None,
):
    ass = geo_crud.get_assessment(db, assessment_id)
    if not auth.can_read_assessment(db, ass):
        raise NotFoundError("Assessment")
    verifying = payload.verification_status in (
        VerificationStatus.VERIFIED,
        VerificationStatus.REJECTED,
    )
    if not auth.can_write_assessment(db, ass, verifying=verifying):
        raise ForbiddenError("Not authorized to update or verify this assessment")
    if verifying and ass.observer_user_id == auth.user.id:
        raise ForbiddenError(
            code="SELF_APPROVAL_FORBIDDEN",
            detail="Assessors cannot verify or reject their own assessment",
        )
    return execute_idempotent(
        db,
        principal_scope=f"user:{auth.user.id}",
        action="PATCH /assessments/{id}",
        idempotency_key=idempotency_key,
        request_payload={
            "assessment_id": str(assessment_id),
            **payload.model_dump(mode="json", exclude_unset=True),
        },
        status_code=status.HTTP_200_OK,
        response_model=AssessmentRead,
        fn=lambda: geo_crud.update_assessment(
            db,
            assessment_id,
            payload,
            verified_by_id=auth.user.id if verifying else None,
        ),
    )


@router.post(
    "/incidents/{incident_id}/outcome",
    response_model=ServiceOutcomeRead,
    status_code=status.HTTP_201_CREATED,
)
def create_service_outcome(
    incident_id: uuid.UUID,
    payload: ServiceOutcomeCreate,
    db: DBSession,
    auth: CurrentAuth,
    idempotency_key: IdempotencyKey = None,
):
    inc = geo_crud.get_incident(db, incident_id)
    if not auth.can_read_incident(inc):
        raise NotFoundError("Incident")
    if not auth.can_write_incident(inc):
        raise ForbiddenError("Not authorized to record service outcomes for this incident")
    return execute_idempotent(
        db,
        principal_scope=f"user:{auth.user.id}",
        action="POST /incidents/{id}/outcome",
        idempotency_key=idempotency_key,
        request_payload={"incident_id": str(incident_id), **payload.model_dump(mode="json")},
        status_code=status.HTTP_201_CREATED,
        response_model=ServiceOutcomeRead,
        fn=lambda: mission_service.create_service_outcome(
            db, incident_id, payload, confirmed_by_id=auth.user.id
        ),
    )


@router.get("/incidents/{incident_id}/outcomes", response_model=Page[ServiceOutcomeRead])
def list_incident_outcomes(
    incident_id: uuid.UUID,
    db: DBSession,
    page: Pagination,
    auth: CurrentAuth,
) -> Page[ServiceOutcomeRead]:
    inc = geo_crud.get_incident(db, incident_id)
    if not auth.can_read_incident(inc):
        raise NotFoundError("Incident")
    items, next_cursor = mission_crud.list_incident_outcomes(
        db, incident_id, cursor=page.cursor, limit=page.limit
    )
    return build_page(items, next_cursor, ServiceOutcomeRead)


@router.post("/service-outcomes/{outcome_id}/review", response_model=ServiceOutcomeRead)
def review_service_outcome(
    outcome_id: uuid.UUID,
    payload: ServiceOutcomeReview,
    db: DBSession,
    auth: CurrentAuth,
    idempotency_key: IdempotencyKey = None,
):
    outcome = mission_crud.get_service_outcome(db, outcome_id)
    inc = geo_crud.get_incident(db, outcome.incident_id)
    if not auth.can_read_incident(inc):
        raise NotFoundError("ServiceOutcome")
    if not auth.can_write_incident(inc):
        raise ForbiddenError("Not authorized to review this service outcome")
    if outcome.confirmed_by_id == auth.user.id:
        raise ForbiddenError(
            code="SELF_APPROVAL_FORBIDDEN",
            detail="Cannot verify or reject your own reported service outcome",
        )
    return execute_idempotent(
        db,
        principal_scope=f"user:{auth.user.id}",
        action="POST /service-outcomes/{id}/review",
        idempotency_key=idempotency_key,
        request_payload={"outcome_id": str(outcome_id), **payload.model_dump(mode="json")},
        status_code=status.HTTP_200_OK,
        response_model=ServiceOutcomeRead,
        fn=lambda: mission_service.review_service_outcome(
            db, outcome_id, payload, reviewer_id=auth.user.id
        ),
    )
