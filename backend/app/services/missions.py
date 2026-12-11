"""Transactional service commands for Mission lifecycle, candidates, and ServiceOutcomes."""

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import BusinessRuleError, ConflictError, NotFoundError
from app.crud.base import check_version, get_or_404, transaction
from app.database.base import utc_now
from app.models.enums import (
    AllocationStatus,
    AssignmentStatus,
    CredentialVerificationStatus,
    InventoryMovementType,
    MissionStatus,
    MissionType,
    VerificationStatus,
    VolunteerAvailabilityStatus,
)
from app.models.geography import Incident
from app.models.identity import User
from app.models.inventory import Allocation, InventoryMovement, LotBalance
from app.models.mission import Mission, ServiceOutcome
from app.models.need import Need
from app.models.offline import SOSRequest
from app.models.volunteer import Assignment, Availability, Qualification
from app.schemas.mission import (
    MissionActionRequest,
    MissionCandidateRead,
    ServiceOutcomeCreate,
    ServiceOutcomeReview,
)
from app.services.audit import record_audit
from app.services.needs import recompute_reconciliation_hold


def _release_unreleased_allocations(
    db: Session,
    mission: Mission,
    allocations: list[Allocation],
    *,
    reason: str,
    op_id: uuid.UUID,
) -> None:
    now = utc_now()
    releasable_allocs = [
        a
        for a in allocations
        if a.reserved_quantity - a.dispatched_quantity - a.released_quantity > 0
    ]
    if not releasable_allocs:
        return
    need_ids = sorted({a.need_id for a in releasable_allocs})
    bal_ids = sorted({a.lot_balance_id for a in releasable_allocs})
    needs = {
        n.id: n
        for n in db.scalars(
            select(Need).where(Need.id.in_(need_ids)).order_by(Need.id.asc()).with_for_update()
        ).all()
    }
    balances = {
        b.id: b
        for b in db.scalars(
            select(LotBalance)
            .where(LotBalance.id.in_(bal_ids))
            .order_by(LotBalance.id.asc())
            .with_for_update()
        ).all()
    }

    for idx, alloc in enumerate(releasable_allocs, start=1):
        qty = alloc.reserved_quantity - alloc.dispatched_quantity - alloc.released_quantity
        bal = balances[alloc.lot_balance_id]
        need = needs[alloc.need_id]
        bal.reserved = max(0, bal.reserved - qty)
        bal.row_version += 1
        need.allocated_quantity = max(0, need.allocated_quantity - qty)
        alloc.released_quantity += qty
        alloc.row_version += 1
        if alloc.dispatched_quantity == 0:
            alloc.status = AllocationStatus.RELEASED
        recompute_reconciliation_hold(db, need)
        db.add(
            InventoryMovement(
                lot_id=bal.lot_id,
                location_id=bal.location_id,
                movement_type=InventoryMovementType.RELEASE,
                quantity=-qty,
                source_custody=f"reserved:mission:{mission.id}",
                destination_custody=f"warehouse:{bal.location_id}",
                operation_id=op_id,
                line_number=idx,
                allocation_id=alloc.id,
                reason=reason,
                occurred_at=now,
            )
        )


def perform_mission_action(
    db: Session,
    mission_id: uuid.UUID,
    payload: MissionActionRequest,
) -> Mission:
    """Execute start, complete, fail, or cancel transitions on a Mission."""
    now = utc_now()
    with transaction(db):
        mission = db.scalars(
            select(Mission).where(Mission.id == mission_id).with_for_update()
        ).first()
        if mission is None:
            raise NotFoundError("Mission")
        check_version(mission, payload.expected_version)

        assignments = list(
            db.scalars(
                select(Assignment)
                .where(Assignment.mission_id == mission.id)
                .order_by(Assignment.id.asc())
                .with_for_update()
            ).all()
        )
        allocations = list(
            db.scalars(
                select(Allocation)
                .where(Allocation.mission_id == mission.id)
                .order_by(Allocation.id.asc())
                .with_for_update()
            ).all()
        )
        op_id = uuid.uuid4()

        if payload.action == "start":
            allowed = {MissionStatus.RESERVED, MissionStatus.ASSIGNED}
            if mission.mission_type != MissionType.COMMODITY:
                allowed.add(MissionStatus.OPEN)
            if mission.status not in allowed:
                raise ConflictError(
                    code="INVALID_STATE",
                    detail=f"Cannot start mission in '{mission.status.value}' status",
                )
            if assignments and not any(a.status == AssignmentStatus.ACCEPTED for a in assignments):
                raise ConflictError(
                    code="ASSIGNMENT_NOT_ACCEPTED",
                    detail="Mission with assignments requires at least one accepted assignment to start",
                )
            if mission.mission_type == MissionType.COMMODITY:
                has_ready_stock = any(
                    (a.reserved_quantity - a.released_quantity) > 0 for a in allocations
                )
                if not has_ready_stock:
                    raise ConflictError(
                        code="NO_ACTIVE_ALLOCATION",
                        detail="Commodity mission requires at least one active allocation before starting",
                    )
            mission.status = MissionStatus.IN_PROGRESS
            if mission.started_at is None:
                mission.started_at = now

        elif payload.action == "complete":
            if mission.status != MissionStatus.IN_PROGRESS:
                raise ConflictError(
                    code="INVALID_STATE",
                    detail="Only in-progress missions can be completed",
                )
            for alloc in allocations:
                outstanding = (
                    alloc.dispatched_quantity
                    - alloc.confirmed_quantity
                    - alloc.returned_quantity
                    - alloc.lost_quantity
                )
                if outstanding > 0:
                    raise ConflictError(
                        code="OUTSTANDING_CUSTODY",
                        detail="All dispatched mission custody must be confirmed, returned, or marked lost before completion",
                    )
            _release_unreleased_allocations(
                db,
                mission,
                allocations,
                reason=payload.reason or f"Release unused stock on mission {mission.id} completion",
                op_id=op_id,
            )
            for assignment in assignments:
                if assignment.status == AssignmentStatus.ACCEPTED:
                    assignment.status = AssignmentStatus.COMPLETED
                    assignment.row_version += 1
            mission.status = MissionStatus.COMPLETED
            mission.completed_at = now

        elif payload.action == "fail":
            if mission.status in (
                MissionStatus.COMPLETED,
                MissionStatus.FAILED,
                MissionStatus.CANCELLED,
            ):
                raise ConflictError(
                    code="INVALID_STATE",
                    detail=f"Mission is already terminal ('{mission.status.value}')",
                )
            if not payload.reason:
                raise BusinessRuleError(
                    code="REASON_REQUIRED",
                    detail="reason is required when failing a mission",
                )
            _release_unreleased_allocations(
                db,
                mission,
                allocations,
                reason=payload.reason,
                op_id=op_id,
            )
            mission.status = MissionStatus.FAILED
            mission.completed_at = now

        elif payload.action == "cancel":
            if mission.status not in (
                MissionStatus.OPEN,
                MissionStatus.RESERVED,
                MissionStatus.ASSIGNED,
            ):
                raise ConflictError(
                    code="INVALID_STATE",
                    detail=f"Cannot cancel mission in '{mission.status.value}' status",
                )
            if any(a.dispatched_quantity > 0 for a in allocations):
                raise ConflictError(
                    code="DISPATCHED_STOCK_PRESENT",
                    detail="Cannot cancel a mission with dispatched custody; reconcile or fail instead",
                )
            _release_unreleased_allocations(
                db,
                mission,
                allocations,
                reason=payload.reason or f"Cancel mission {mission.id}",
                op_id=op_id,
            )
            for assignment in assignments:
                if assignment.status in (AssignmentStatus.OFFERED, AssignmentStatus.ACCEPTED):
                    assignment.status = AssignmentStatus.REVOKED
                    assignment.row_version += 1
            mission.status = MissionStatus.CANCELLED
            mission.completed_at = now

        record_audit(
            db,
            action=f"mission.{payload.action}",
            change_code=f"MISSION_{payload.action.upper()}",
            entity_domain="mission",
            entity_id=mission.id,
            reason=payload.reason,
            operation_id=op_id,
            organization_id=mission.organization_id,
        )
    db.refresh(mission)
    return mission


def mission_candidates(db: Session, mission_id: uuid.UUID) -> list[MissionCandidateRead]:
    """Return eligible available volunteer candidates for a mission without PII."""
    mission = get_or_404(db, Mission, mission_id, "Mission")
    today = utc_now().date()

    excluded_user_ids = select(Assignment.user_id).where(
        Assignment.mission_id == mission_id,
        Assignment.status.in_(
            [AssignmentStatus.OFFERED, AssignmentStatus.ACCEPTED, AssignmentStatus.COMPLETED]
        ),
    )

    qual_subq = (
        select(
            Qualification.user_id,
            func.count(Qualification.id).label("qual_count"),
        )
        .where(
            Qualification.verification_status == CredentialVerificationStatus.VERIFIED,
            (Qualification.valid_from.is_(None) | (Qualification.valid_from <= today)),
            (Qualification.valid_until.is_(None) | (Qualification.valid_until >= today)),
        )
        .group_by(Qualification.user_id)
        .subquery()
    )

    stmt = (
        select(Availability, qual_subq.c.qual_count)
        .join(User, Availability.user_id == User.id)
        .join(qual_subq, Availability.user_id == qual_subq.c.user_id)
        .where(
            User.is_active.is_(True),
            Availability.availability_status == VolunteerAvailabilityStatus.AVAILABLE,
            Availability.approx_region_id == mission.region_id,
            Availability.user_id.not_in(excluded_user_ids),
        )
        .order_by(Availability.refreshed_at.desc(), Availability.user_id.asc())
        .limit(50)
    )

    rows = db.execute(stmt).all()
    return [
        MissionCandidateRead(
            user_id=avail.user_id,
            availability_status=avail.availability_status,
            approx_region_id=avail.approx_region_id,
            refreshed_at=avail.refreshed_at,
            verified_qualification_count=int(qual_count),
        )
        for avail, qual_count in rows
    ]


def create_service_outcome(
    db: Session,
    incident_id: uuid.UUID,
    payload: ServiceOutcomeCreate,
    *,
    confirmed_by_id: uuid.UUID | None = None,
) -> ServiceOutcome:
    """Create a service/rescue outcome linked to an Incident."""
    inc = get_or_404(db, Incident, incident_id, "Incident")
    org_id: uuid.UUID | None = inc.owner_organization_id
    if payload.mission_id is not None:
        mission = get_or_404(db, Mission, payload.mission_id, "Mission")
        if mission.incident_id != incident_id:
            raise BusinessRuleError(
                code="INCIDENT_MISMATCH",
                detail="Mission does not belong to the specified incident",
            )
        org_id = mission.organization_id
    if payload.sos_request_id is not None:
        get_or_404(db, SOSRequest, payload.sos_request_id, "SOSRequest")

    outcome = ServiceOutcome(
        incident_id=incident_id,
        confirmed_by_id=confirmed_by_id,
        **payload.model_dump(),
    )
    with transaction(db):
        db.add(outcome)
        db.flush()
        record_audit(
            db,
            action="service_outcome.create",
            change_code="SERVICE_OUTCOME_RECORDED",
            entity_domain="mission",
            entity_id=outcome.id,
            reason=payload.reason,
            organization_id=org_id,
            actor_user_id=confirmed_by_id,
        )
    db.refresh(outcome)
    return outcome


def review_service_outcome(
    db: Session,
    outcome_id: uuid.UUID,
    payload: ServiceOutcomeReview,
    *,
    reviewer_id: uuid.UUID | None = None,
) -> ServiceOutcome:
    """Verify or reject a ServiceOutcome currently in 'reported' status."""
    with transaction(db):
        outcome = db.scalars(
            select(ServiceOutcome).where(ServiceOutcome.id == outcome_id).with_for_update()
        ).first()
        if outcome is None:
            raise NotFoundError("ServiceOutcome")
        if outcome.review_status != VerificationStatus.REPORTED:
            raise ConflictError(
                code="INVALID_STATE",
                detail="Only reported service outcomes can be reviewed",
            )
        outcome.review_status = payload.review_status
        if payload.reason is not None:
            outcome.reason = payload.reason
        if reviewer_id is not None:
            outcome.confirmed_by_id = reviewer_id
        outcome.confirmed_at = utc_now()
        record_audit(
            db,
            action="service_outcome.review",
            change_code=f"SERVICE_OUTCOME_{payload.review_status.value.upper()}",
            entity_domain="mission",
            entity_id=outcome.id,
            reason=payload.reason,
            actor_user_id=reviewer_id,
        )
    db.refresh(outcome)
    return outcome
