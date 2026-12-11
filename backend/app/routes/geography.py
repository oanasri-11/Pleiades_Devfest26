"""Geography, incident, assessment, and service outcome routes."""

import uuid

from fastapi import APIRouter, Response, status

from app.crud import geography as geo_crud
from app.crud import mission as mission_crud
from app.models.enums import IncidentSeverity, IncidentStatus, VerificationStatus
from app.routes.deps import DBSession, Pagination, build_page
from app.schemas.common import Page
from app.schemas.geography import (
    AssessmentCreate,
    AssessmentRead,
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

router = APIRouter(tags=["geography"])


@router.post("/regions", response_model=RegionRead, status_code=status.HTTP_201_CREATED)
def create_region(payload: RegionCreate, db: DBSession) -> RegionRead:
    return RegionRead.model_validate(geo_crud.create_region(db, payload))


@router.get("/regions", response_model=Page[RegionRead])
def list_regions(
    db: DBSession,
    page: Pagination,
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
def get_region(region_id: uuid.UUID, db: DBSession) -> RegionRead:
    return RegionRead.model_validate(geo_crud.get_region(db, region_id))


@router.patch("/regions/{region_id}", response_model=RegionRead)
def update_region(region_id: uuid.UUID, payload: RegionUpdate, db: DBSession) -> RegionRead:
    return RegionRead.model_validate(geo_crud.update_region(db, region_id, payload))


@router.delete("/regions/{region_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_region(region_id: uuid.UUID, db: DBSession) -> Response:
    geo_crud.delete_region(db, region_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/incidents", response_model=IncidentRead, status_code=status.HTTP_201_CREATED)
def create_incident(payload: IncidentCreate, db: DBSession) -> IncidentRead:
    return IncidentRead.model_validate(geo_crud.create_incident(db, payload))


@router.get("/incidents", response_model=Page[IncidentRead])
def list_incidents(
    db: DBSession,
    page: Pagination,
    region_id: uuid.UUID | None = None,
    incident_status: IncidentStatus | None = None,
    severity: IncidentSeverity | None = None,
) -> Page[IncidentRead]:
    items, next_cursor = geo_crud.list_incidents(
        db,
        region_id=region_id,
        status=incident_status,
        severity=severity,
        cursor=page.cursor,
        limit=page.limit,
    )
    return build_page(items, next_cursor, IncidentRead)


@router.get("/incidents/{incident_id}", response_model=IncidentRead)
def get_incident(incident_id: uuid.UUID, db: DBSession) -> IncidentRead:
    return IncidentRead.model_validate(geo_crud.get_incident(db, incident_id))


@router.patch("/incidents/{incident_id}", response_model=IncidentRead)
def update_incident(
    incident_id: uuid.UUID,
    payload: IncidentUpdate,
    db: DBSession,
) -> IncidentRead:
    return IncidentRead.model_validate(geo_crud.update_incident(db, incident_id, payload))


@router.post("/assessments", response_model=AssessmentRead, status_code=status.HTTP_201_CREATED)
def create_assessment(payload: AssessmentCreate, db: DBSession) -> AssessmentRead:
    return AssessmentRead.model_validate(geo_crud.create_assessment(db, payload))


@router.get("/assessments", response_model=Page[AssessmentRead])
def list_assessments(
    db: DBSession,
    page: Pagination,
    incident_id: uuid.UUID | None = None,
    region_id: uuid.UUID | None = None,
    verification_status: VerificationStatus | None = None,
) -> Page[AssessmentRead]:
    items, next_cursor = geo_crud.list_assessments(
        db,
        incident_id=incident_id,
        region_id=region_id,
        verification_status=verification_status,
        cursor=page.cursor,
        limit=page.limit,
    )
    return build_page(items, next_cursor, AssessmentRead)


@router.get("/assessments/{assessment_id}", response_model=AssessmentRead)
def get_assessment(assessment_id: uuid.UUID, db: DBSession) -> AssessmentRead:
    return AssessmentRead.model_validate(geo_crud.get_assessment(db, assessment_id))


@router.patch("/assessments/{assessment_id}", response_model=AssessmentRead)
def update_assessment(
    assessment_id: uuid.UUID,
    payload: AssessmentUpdate,
    db: DBSession,
) -> AssessmentRead:
    return AssessmentRead.model_validate(geo_crud.update_assessment(db, assessment_id, payload))


@router.post(
    "/incidents/{incident_id}/outcome",
    response_model=ServiceOutcomeRead,
    status_code=status.HTTP_201_CREATED,
)
def create_service_outcome(
    incident_id: uuid.UUID,
    payload: ServiceOutcomeCreate,
    db: DBSession,
) -> ServiceOutcomeRead:
    return ServiceOutcomeRead.model_validate(
        mission_service.create_service_outcome(db, incident_id, payload)
    )


@router.get("/incidents/{incident_id}/outcomes", response_model=Page[ServiceOutcomeRead])
def list_incident_outcomes(
    incident_id: uuid.UUID,
    db: DBSession,
    page: Pagination,
) -> Page[ServiceOutcomeRead]:
    items, next_cursor = mission_crud.list_incident_outcomes(
        db, incident_id, cursor=page.cursor, limit=page.limit
    )
    return build_page(items, next_cursor, ServiceOutcomeRead)


@router.post("/service-outcomes/{outcome_id}/review", response_model=ServiceOutcomeRead)
def review_service_outcome(
    outcome_id: uuid.UUID,
    payload: ServiceOutcomeReview,
    db: DBSession,
) -> ServiceOutcomeRead:
    return ServiceOutcomeRead.model_validate(
        mission_service.review_service_outcome(db, outcome_id, payload)
    )
