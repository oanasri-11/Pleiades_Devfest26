"""Report intake, review, and incident-link routes (operational non-restricted views)."""

import uuid

from fastapi import APIRouter, status

from app.crud import report as report_crud
from app.models.enums import NeedCategory, NeedPriority, ReportSourceType, VerificationStatus
from app.routes.deps import DBSession, Pagination, build_page
from app.schemas.common import Page
from app.schemas.report import (
    ReportCreate,
    ReportIncidentLinkCreate,
    ReportIncidentLinkRead,
    ReportOperationalRead,
    ReportReview,
)
from app.services import reports as report_service

router = APIRouter(tags=["reports"])


@router.post("/reports", response_model=ReportOperationalRead, status_code=status.HTTP_201_CREATED)
def create_report(payload: ReportCreate, db: DBSession) -> ReportOperationalRead:
    return ReportOperationalRead.model_validate(report_crud.create_report(db, payload))


@router.get("/reports", response_model=Page[ReportOperationalRead])
def list_reports(
    db: DBSession,
    page: Pagination,
    incident_id: uuid.UUID | None = None,
    region_id: uuid.UUID | None = None,
    verification_status: VerificationStatus | None = None,
    source_type: ReportSourceType | None = None,
    reported_category: NeedCategory | None = None,
    reported_urgency: NeedPriority | None = None,
) -> Page[ReportOperationalRead]:
    items, next_cursor = report_crud.list_reports(
        db,
        incident_id=incident_id,
        region_id=region_id,
        verification_status=verification_status,
        source_type=source_type,
        reported_category=reported_category,
        reported_urgency=reported_urgency,
        cursor=page.cursor,
        limit=page.limit,
    )
    return build_page(items, next_cursor, ReportOperationalRead)


@router.get("/reports/{report_id}", response_model=ReportOperationalRead)
def get_report(report_id: uuid.UUID, db: DBSession) -> ReportOperationalRead:
    return ReportOperationalRead.model_validate(report_crud.get_report(db, report_id))


@router.post("/reports/{report_id}/review", response_model=ReportOperationalRead)
def review_report(
    report_id: uuid.UUID,
    payload: ReportReview,
    db: DBSession,
) -> ReportOperationalRead:
    return ReportOperationalRead.model_validate(
        report_service.review_report(db, report_id, payload)
    )


@router.post(
    "/reports/{report_id}/incident-links",
    response_model=ReportIncidentLinkRead,
    status_code=status.HTTP_201_CREATED,
)
def relink_report(
    report_id: uuid.UUID,
    payload: ReportIncidentLinkCreate,
    db: DBSession,
) -> ReportIncidentLinkRead:
    return ReportIncidentLinkRead.model_validate(
        report_service.relink_report(db, report_id, payload)
    )


@router.get("/reports/{report_id}/incident-links", response_model=Page[ReportIncidentLinkRead])
def list_report_incident_links(
    report_id: uuid.UUID,
    db: DBSession,
    page: Pagination,
) -> Page[ReportIncidentLinkRead]:
    items, next_cursor = report_crud.list_report_incident_links(
        db, report_id, cursor=page.cursor, limit=page.limit
    )
    return build_page(items, next_cursor, ReportIncidentLinkRead)
