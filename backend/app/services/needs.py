"""Transactional service commands for Need creation, revisions, and demand accounting."""

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import BusinessRuleError, NotFoundError
from app.crud.base import check_version, get_or_404, transaction
from app.database.base import utc_now
from app.models.beneficiary import Beneficiary
from app.models.enums import (
    AllocationStatus,
    LotEligibilityStatus,
    NeedFulfillmentStatus,
    NeedSubjectType,
    NeedVerificationStatus,
)
from app.models.geography import Assessment, Incident, Region
from app.models.identity import User
from app.models.inventory import Allocation, Item, Lot, LotBalance
from app.models.need import Need, NeedRevision
from app.models.organization import Organization
from app.models.report import Report
from app.schemas.need import NeedCreate, NeedRevisionCreate
from app.services.audit import record_audit


def uncovered_quantity(need: Need) -> int | None:
    """Return uncovered units for a numeric need, or None when required_quantity is unknown."""
    if need.required_quantity is None:
        return None
    actual_remaining = max(0, need.required_quantity - need.confirmed_quantity)
    return max(0, actual_remaining - need.allocated_quantity - need.pledged_quantity)


def recompute_fulfillment(need: Need) -> None:
    """Update Need.fulfillment_status from verification status and confirmed/required quantities."""
    if need.fulfillment_status == NeedFulfillmentStatus.CANCELLED:
        return
    if need.verification_status != NeedVerificationStatus.VERIFIED:
        need.fulfillment_status = NeedFulfillmentStatus.OPEN
        return
    if need.required_quantity is None:
        need.fulfillment_status = (
            NeedFulfillmentStatus.PARTIAL
            if need.confirmed_quantity > 0
            else NeedFulfillmentStatus.OPEN
        )
        return
    if need.confirmed_quantity >= need.required_quantity:
        need.fulfillment_status = NeedFulfillmentStatus.FULFILLED
    elif need.confirmed_quantity > 0:
        need.fulfillment_status = NeedFulfillmentStatus.PARTIAL
    else:
        need.fulfillment_status = NeedFulfillmentStatus.OPEN


def recompute_reconciliation_hold(db: Session, need: Need) -> None:
    """Recompute Need.reconciliation_hold from commitment totals, status, and active lot eligibility."""
    db.flush()
    over_target = (
        need.required_quantity is not None
        and (
            need.confirmed_quantity + need.allocated_quantity + need.pledged_quantity
            > need.required_quantity
        )
    )
    rejected_with_commitments = (
        need.verification_status == NeedVerificationStatus.REJECTED
        and (need.allocated_quantity > 0 or need.pledged_quantity > 0)
    )
    today = utc_now().date()
    ineligible_alloc_id = db.scalars(
        select(Allocation.id)
        .join(LotBalance, Allocation.lot_balance_id == LotBalance.id)
        .join(Lot, LotBalance.lot_id == Lot.id)
        .where(
            Allocation.need_id == need.id,
            Allocation.status.in_(
                [
                    AllocationStatus.RESERVED,
                    AllocationStatus.DISPATCHED,
                    AllocationStatus.PARTIALLY_CONFIRMED,
                ]
            ),
            (
                (Lot.eligibility_status != LotEligibilityStatus.ELIGIBLE)
                | (Lot.expiry_date.is_not(None) & (Lot.expiry_date < today))
            ),
        )
        .limit(1)
    ).first()
    need.reconciliation_hold = bool(
        over_target or rejected_with_commitments or ineligible_alloc_id is not None
    )


def create_need(
    db: Session,
    payload: NeedCreate,
    *,
    owner_user_id: uuid.UUID | None = None,
    owner_organization_id: uuid.UUID | None = None,
) -> Need:
    """Create a Need after validating incident, region, subject, report, and item links."""
    get_or_404(db, Incident, payload.incident_id, "Incident")
    get_or_404(db, Region, payload.region_id, "Region")
    if payload.subject_type != NeedSubjectType.BENEFICIARY and payload.subject_beneficiary_id is not None:
        raise BusinessRuleError(
            code="INVALID_SUBJECT",
            detail="subject_beneficiary_id may only be set when subject_type is 'beneficiary'",
        )
    if payload.subject_beneficiary_id is not None:
        get_or_404(db, Beneficiary, payload.subject_beneficiary_id, "Beneficiary")
    if payload.source_report_id is not None:
        report = get_or_404(db, Report, payload.source_report_id, "Report")
        if report.incident_id != payload.incident_id:
            raise BusinessRuleError(
                code="REPORT_INCIDENT_MISMATCH",
                detail="source_report_id does not belong to the specified incident",
            )
    if payload.assessment_id is not None:
        get_or_404(db, Assessment, payload.assessment_id, "Assessment")
    if payload.item_id is not None:
        get_or_404(db, Item, payload.item_id, "Item")
    data = payload.model_dump()
    if owner_user_id is not None and data.get("owner_user_id") is None:
        data["owner_user_id"] = owner_user_id
    if owner_organization_id is not None:
        data["owner_organization_id"] = owner_organization_id
    if data.get("owner_user_id") is not None:
        get_or_404(db, User, data["owner_user_id"], "User")
    if data.get("owner_organization_id") is not None:
        get_or_404(db, Organization, data["owner_organization_id"], "Organization")

    need = Need(**data)
    with transaction(db):
        db.add(need)
        db.flush()
        record_audit(
            db,
            action="need.create",
            change_code="NEED_CREATED",
            entity_domain="need",
            entity_id=need.id,
            organization_id=need.owner_organization_id,
            actor_user_id=owner_user_id,
        )
    db.refresh(need)
    return need


def add_revision(
    db: Session,
    need_id: uuid.UUID,
    payload: NeedRevisionCreate,
    *,
    actor_user_id: uuid.UUID | None = None,
) -> NeedRevision:
    """Append a NeedRevision and atomically reconcile Need state and hold flags."""
    with transaction(db):
        need = db.scalars(select(Need).where(Need.id == need_id).with_for_update()).first()
        if need is None:
            raise NotFoundError("Need")

        previous_version = need.row_version
        check_version(need, payload.expected_version)

        max_rev = (
            db.scalar(
                select(func.max(NeedRevision.revision_number)).where(
                    NeedRevision.need_id == need_id
                )
            )
            or 0
        )

        need.required_quantity = payload.target_quantity
        need.priority = payload.priority
        need.verification_status = payload.verification_status
        need.override_reason = payload.rationale

        if payload.verification_status == NeedVerificationStatus.VERIFIED:
            if need.verified_at is None:
                need.verified_at = utc_now()
            if actor_user_id is not None:
                need.verified_by_id = actor_user_id

        recompute_reconciliation_hold(db, need)
        recompute_fulfillment(need)

        revision = NeedRevision(
            need_id=need.id,
            revision_number=max_rev + 1,
            previous_version=previous_version,
            target_quantity=payload.target_quantity,
            priority=payload.priority,
            verification_status=payload.verification_status,
            rationale=payload.rationale,
            actor_user_id=actor_user_id,
        )
        db.add(revision)
        db.flush()
        record_audit(
            db,
            action="need.revise",
            change_code="NEED_REVISED",
            entity_domain="need",
            entity_id=need.id,
            reason=payload.rationale,
            organization_id=need.owner_organization_id,
            actor_user_id=actor_user_id,
        )
    db.refresh(revision)
    return revision
