"""CRUD operations for Report and ReportIncidentLink."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.crud.base import create_record, get_or_404, paginate
from app.models.beneficiary import Beneficiary
from app.models.enums import NeedCategory, NeedPriority, ReportSourceType, VerificationStatus
from app.models.geography import Incident, Region
from app.models.report import Report, ReportIncidentLink
from app.schemas.report import ReportCreate


def create_report(
    db: Session,
    payload: ReportCreate,
    *,
    submitted_by_user_id: uuid.UUID | None = None,
    submitted_by_organization_id: uuid.UUID | None = None,
) -> Report:
    get_or_404(db, Incident, payload.incident_id, "Incident")
    get_or_404(db, Region, payload.region_id, "Region")
    if payload.beneficiary_id is not None:
        get_or_404(db, Beneficiary, payload.beneficiary_id, "Beneficiary")
    data = payload.model_dump()
    if submitted_by_user_id is not None:
        data["submitted_by_user_id"] = submitted_by_user_id
    if submitted_by_organization_id is not None:
        data["submitted_by_organization_id"] = submitted_by_organization_id
    return create_record(db, Report, data)


def get_report(db: Session, report_id: uuid.UUID) -> Report:
    return get_or_404(db, Report, report_id, "Report")


def list_reports(
    db: Session,
    *,
    incident_id: uuid.UUID | None = None,
    region_id: uuid.UUID | None = None,
    verification_status: VerificationStatus | None = None,
    source_type: ReportSourceType | None = None,
    reported_category: NeedCategory | None = None,
    reported_urgency: NeedPriority | None = None,
    extra_filter=None,
    cursor: str | None = None,
    limit: int = 50,
) -> tuple[list[Report], str | None]:
    stmt = select(Report)
    if incident_id is not None:
        stmt = stmt.where(Report.incident_id == incident_id)
    if region_id is not None:
        stmt = stmt.where(Report.region_id == region_id)
    if verification_status is not None:
        stmt = stmt.where(Report.verification_status == verification_status)
    if source_type is not None:
        stmt = stmt.where(Report.source_type == source_type)
    if reported_category is not None:
        stmt = stmt.where(Report.reported_category == reported_category)
    if reported_urgency is not None:
        stmt = stmt.where(Report.reported_urgency == reported_urgency)
    if extra_filter is not None:
        stmt = stmt.where(extra_filter)
    return paginate(db, stmt, Report.id, cursor=cursor, limit=limit)


def list_report_incident_links(
    db: Session,
    report_id: uuid.UUID,
    *,
    cursor: str | None = None,
    limit: int = 50,
) -> tuple[list[ReportIncidentLink], str | None]:
    get_report(db, report_id)
    stmt = select(ReportIncidentLink).where(ReportIncidentLink.report_id == report_id)
    return paginate(db, stmt, ReportIncidentLink.id, cursor=cursor, limit=limit)
