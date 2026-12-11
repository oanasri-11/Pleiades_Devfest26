"""Transactional service commands for Report review and incident relinking."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import BusinessRuleError, ConflictError, NotFoundError
from app.crud.base import check_version, get_or_404, transaction
from app.database.base import utc_now
from app.models.enums import VerificationStatus
from app.models.geography import Incident
from app.models.report import Report, ReportIncidentLink
from app.schemas.report import ReportIncidentLinkCreate, ReportReview
from app.services.audit import record_audit


def review_report(
    db: Session,
    report_id: uuid.UUID,
    payload: ReportReview,
    *,
    verified_by_id: uuid.UUID | None = None,
) -> Report:
    """Verify or reject a report that is currently in 'reported' status."""
    with transaction(db):
        report = db.scalars(select(Report).where(Report.id == report_id).with_for_update()).first()
        if report is None:
            raise NotFoundError("Report")
        if report.verification_status != VerificationStatus.REPORTED:
            raise ConflictError(
                code="INVALID_STATE",
                detail="Only reports in 'reported' status can be reviewed",
            )
        check_version(report, payload.expected_version)
        report.verification_status = payload.verification_status
        report.verified_at = utc_now()
        if verified_by_id is not None:
            report.verified_by_id = verified_by_id
        report.review_reason = payload.review_reason
        record_audit(
            db,
            action="report.review",
            change_code=f"REPORT_{payload.verification_status.value.upper()}",
            entity_domain="report",
            entity_id=report.id,
            reason=payload.review_reason,
            organization_id=report.submitted_by_organization_id,
            actor_user_id=verified_by_id,
        )
    db.refresh(report)
    return report


def relink_report(
    db: Session,
    report_id: uuid.UUID,
    payload: ReportIncidentLinkCreate,
    *,
    linked_by_id: uuid.UUID | None = None,
) -> ReportIncidentLink:
    """Reassign a report to a different Incident while recording an immutable link entry."""
    with transaction(db):
        report = db.scalars(select(Report).where(Report.id == report_id).with_for_update()).first()
        if report is None:
            raise NotFoundError("Report")
        get_or_404(db, Incident, payload.new_incident_id, "Incident")
        if report.incident_id == payload.new_incident_id:
            raise BusinessRuleError(
                code="SAME_INCIDENT",
                detail="Report is already linked to the target incident",
            )
        link = ReportIncidentLink(
            report_id=report.id,
            previous_incident_id=report.incident_id,
            new_incident_id=payload.new_incident_id,
            linked_by_id=linked_by_id,
            reason=payload.reason,
        )
        report.incident_id = payload.new_incident_id
        report.row_version += 1
        db.add(link)
        db.flush()
        record_audit(
            db,
            action="report.relink",
            change_code="REPORT_INCIDENT_RELINKED",
            entity_domain="report",
            entity_id=report.id,
            reason=payload.reason,
            organization_id=report.submitted_by_organization_id,
            actor_user_id=linked_by_id,
        )
    db.refresh(link)
    return link
