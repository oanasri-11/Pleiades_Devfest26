"""Report intake, restricted views, review, and incident-link routes."""

import uuid

from fastapi import APIRouter, status
from sqlalchemy import or_

from app.core.authz import (
    ORG_CASE_READ_ROLES,
    ORG_OPS_WRITE_ROLES,
    ORG_REPORT_CREATE_ROLES,
    AuthContext,
)
from app.core.errors import ForbiddenError, NotFoundError
from app.crud import beneficiary as beneficiary_crud
from app.crud import geography as geo_crud
from app.crud import report as report_crud
from app.crud.base import transaction
from app.models.enums import (
    NeedCategory,
    NeedPriority,
    ReportSourceType,
    ScopeResourceType,
    VerificationStatus,
)
from app.models.geography import Incident
from app.models.report import Report
from app.routes.deps import CurrentAuth, DBSession, IdempotencyKey, Pagination, build_page
from app.schemas.common import Page
from app.schemas.report import (
    ReportCreate,
    ReportIncidentLinkCreate,
    ReportIncidentLinkRead,
    ReportOperationalRead,
    ReportRestrictedRead,
    ReportReview,
)
from app.services import reports as report_service
from app.services.audit import record_audit
from app.services.idempotency import execute_idempotent

router = APIRouter(tags=["reports"])


def _report_list_filter(db, auth: AuthContext):
    clauses = [Report.submitted_by_user_id == auth.user.id]
    org_ids = auth.org_ids(ORG_CASE_READ_ROLES) | auth.grant_ids(ScopeResourceType.ORGANIZATION)
    grant_inc_ids = auth.grant_ids(ScopeResourceType.INCIDENT) | auth.assigned_incident_ids
    grant_rep_ids = auth.grant_ids(ScopeResourceType.REPORT)
    grant_reg_ids = auth.granted_regions()
    if org_ids:
        clauses.append(Report.submitted_by_organization_id.in_(org_ids))
        clauses.append(Report.incident.has(Incident.owner_organization_id.in_(org_ids)))
    if grant_inc_ids:
        clauses.append(Report.incident_id.in_(grant_inc_ids))
    if grant_rep_ids:
        clauses.append(Report.id.in_(grant_rep_ids))
    if grant_reg_ids:
        clauses.append(Report.region_id.in_(grant_reg_ids))
    return or_(*clauses)


@router.post("/reports", response_model=ReportOperationalRead, status_code=status.HTTP_201_CREATED)
def create_report(
    payload: ReportCreate,
    db: DBSession,
    auth: CurrentAuth,
    idempotency_key: IdempotencyKey = None,
):
    auth.require_any_operational_role(
        ORG_REPORT_CREATE_ROLES,
        grant_types=(ScopeResourceType.INCIDENT, ScopeResourceType.REGION),
        detail="Organization reporter or operational role required to submit reports",
    )
    inc = geo_crud.get_incident(db, payload.incident_id)
    # Caller must have access to the target incident's org/region (including REPORTER in owning org)
    if inc.owner_organization_id is not None:
        can_report_on_inc = (
            auth.has_org_role(
                inc.owner_organization_id, ORG_REPORT_CREATE_ROLES, region_id=payload.region_id
            )
            or auth.can_read_incident(inc)
        )
    else:
        can_report_on_inc = True
    if not can_report_on_inc:
        raise NotFoundError("Incident")

    submit_org_id = auth.resolve_target_organization_id(
        inc.owner_organization_id
        if inc.owner_organization_id is not None
        and auth.has_org_role(inc.owner_organization_id, ORG_REPORT_CREATE_ROLES, region_id=payload.region_id)
        else None,
        roles=ORG_REPORT_CREATE_ROLES,
        region_id=payload.region_id,
    )
    if payload.beneficiary_id is not None:
        ben = beneficiary_crud.get_beneficiary(db, payload.beneficiary_id)
        if not auth.can_read_beneficiary(ben):
            raise NotFoundError("Beneficiary")

    return execute_idempotent(
        db,
        principal_scope=f"user:{auth.user.id}",
        action="POST /reports",
        idempotency_key=idempotency_key,
        request_payload=payload.model_dump(mode="json"),
        status_code=status.HTTP_201_CREATED,
        response_model=ReportOperationalRead,
        fn=lambda: report_crud.create_report(
            db,
            payload,
            submitted_by_user_id=auth.user.id,
            submitted_by_organization_id=submit_org_id,
        ),
    )


@router.get("/reports", response_model=Page[ReportOperationalRead])
def list_reports(
    db: DBSession,
    page: Pagination,
    auth: CurrentAuth,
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
        extra_filter=_report_list_filter(db, auth),
        cursor=page.cursor,
        limit=page.limit,
    )
    return build_page(items, next_cursor, ReportOperationalRead)


@router.get("/reports/{report_id}", response_model=ReportOperationalRead)
def get_report(report_id: uuid.UUID, db: DBSession, auth: CurrentAuth) -> ReportOperationalRead:
    rep = report_crud.get_report(db, report_id)
    if not auth.can_read_report(db, rep):
        raise NotFoundError("Report")
    return ReportOperationalRead.model_validate(rep)


@router.get("/reports/{report_id}/restricted", response_model=ReportRestrictedRead)
def get_report_restricted(
    report_id: uuid.UUID,
    db: DBSession,
    auth: CurrentAuth,
) -> ReportRestrictedRead:
    rep = report_crud.get_report(db, report_id)
    if not auth.can_read_report(db, rep):
        if auth.is_platform_admin:
            raise ForbiddenError("Separate purpose-scope grant required for restricted report details")
        raise NotFoundError("Report")
    if not auth.can_read_restricted_report(db, rep):
        raise ForbiddenError("Restricted responder, verifier, or read_restricted grant required")
    result = ReportRestrictedRead.model_validate(rep)
    with transaction(db):
        record_audit(
            db,
            action="report.read_restricted",
            change_code="RESTRICTED_REPORT_READ",
            entity_domain="report",
            entity_id=rep.id,
            organization_id=rep.submitted_by_organization_id,
            actor_user_id=auth.user.id,
        )
    return result


@router.post("/reports/{report_id}/review", response_model=ReportOperationalRead)
def review_report(
    report_id: uuid.UUID,
    payload: ReportReview,
    db: DBSession,
    auth: CurrentAuth,
    idempotency_key: IdempotencyKey = None,
):
    rep = report_crud.get_report(db, report_id)
    if not auth.can_read_report(db, rep):
        raise NotFoundError("Report")
    if not auth.can_verify_report(db, rep):
        raise ForbiddenError("Scoped verifier permission required to review reports")
    if rep.submitted_by_user_id == auth.user.id:
        raise ForbiddenError(
            code="SELF_APPROVAL_FORBIDDEN",
            detail="Reporters cannot verify or reject their own submitted report",
        )
    return execute_idempotent(
        db,
        principal_scope=f"user:{auth.user.id}",
        action="POST /reports/{id}/review",
        idempotency_key=idempotency_key,
        request_payload={"report_id": str(report_id), **payload.model_dump(mode="json")},
        status_code=status.HTTP_200_OK,
        response_model=ReportOperationalRead,
        fn=lambda: report_service.review_report(
            db, report_id, payload, verified_by_id=auth.user.id
        ),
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
    auth: CurrentAuth,
    idempotency_key: IdempotencyKey = None,
):
    rep = report_crud.get_report(db, report_id)
    if not auth.can_read_report(db, rep):
        raise NotFoundError("Report")
    if not auth.can_verify_report(db, rep):
        raise ForbiddenError("Coordinator or operator permission required to relink reports")
    new_inc = geo_crud.get_incident(db, payload.new_incident_id)
    if not auth.can_read_incident(new_inc):
        raise NotFoundError("Incident")
    if not auth.can_write_incident(new_inc):
        raise ForbiddenError("Operational write permission required on target incident")
    return execute_idempotent(
        db,
        principal_scope=f"user:{auth.user.id}",
        action="POST /reports/{id}/incident-links",
        idempotency_key=idempotency_key,
        request_payload={"report_id": str(report_id), **payload.model_dump(mode="json")},
        status_code=status.HTTP_201_CREATED,
        response_model=ReportIncidentLinkRead,
        fn=lambda: report_service.relink_report(
            db, report_id, payload, linked_by_id=auth.user.id
        ),
    )


@router.get("/reports/{report_id}/incident-links", response_model=Page[ReportIncidentLinkRead])
def list_report_incident_links(
    report_id: uuid.UUID,
    db: DBSession,
    page: Pagination,
    auth: CurrentAuth,
) -> Page[ReportIncidentLinkRead]:
    rep = report_crud.get_report(db, report_id)
    if not auth.can_read_report(db, rep):
        raise NotFoundError("Report")
    items, next_cursor = report_crud.list_report_incident_links(
        db, report_id, cursor=page.cursor, limit=page.limit
    )
    return build_page(items, next_cursor, ReportIncidentLinkRead)
