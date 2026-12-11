"""Transactional service commands for Delivery submission and verification."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.errors import BusinessRuleError, ConflictError, NotFoundError
from app.crud.base import check_version, get_or_404, transaction
from app.database.base import utc_now
from app.models.delivery import Delivery, DeliveryLine
from app.models.enums import (
    AllocationStatus,
    AssignmentStatus,
    DeliveryReviewStatus,
    InventoryMovementType,
    MissionStatus,
)
from app.models.inventory import Allocation, InventoryMovement, LotBalance
from app.models.mission import Mission
from app.models.need import Need
from app.models.volunteer import Assignment
from app.schemas.delivery import DeliveryCreate, DeliveryReview
from app.services.audit import record_audit
from app.services.needs import recompute_fulfillment, recompute_reconciliation_hold


def _outstanding_custody(alloc: Allocation) -> int:
    return (
        alloc.dispatched_quantity
        - alloc.confirmed_quantity
        - alloc.returned_quantity
        - alloc.lost_quantity
    )


def create_delivery(
    db: Session,
    mission_id: uuid.UUID,
    payload: DeliveryCreate,
    *,
    reported_by_id: uuid.UUID | None = None,
) -> Delivery:
    """Submit a field delivery report against dispatched allocations of an in-progress mission."""
    with transaction(db):
        mission = db.scalars(
            select(Mission).where(Mission.id == mission_id).with_for_update()
        ).first()
        if mission is None:
            raise NotFoundError("Mission")
        if mission.status != MissionStatus.IN_PROGRESS:
            raise ConflictError(
                code="INVALID_STATE",
                detail="Deliveries can only be submitted for missions in 'in_progress' status",
            )

        resolved_reporter_id: uuid.UUID | None = reported_by_id
        if payload.assignment_id is not None:
            assignment = get_or_404(db, Assignment, payload.assignment_id, "Assignment")
            if assignment.mission_id != mission.id:
                raise BusinessRuleError(
                    code="ASSIGNMENT_MISMATCH",
                    detail="Assignment does not belong to the specified mission",
                )
            if assignment.status != AssignmentStatus.ACCEPTED:
                raise ConflictError(
                    code="ASSIGNMENT_NOT_ACCEPTED",
                    detail="Delivery assignment must be accepted",
                )
            resolved_reporter_id = assignment.user_id
        else:
            existing_obs = db.scalars(
                select(Delivery.id).where(
                    Delivery.mission_id == mission.id,
                    Delivery.client_observation_id == payload.client_observation_id,
                )
            ).first()
            if existing_obs is not None:
                raise ConflictError(
                    code="DUPLICATE_OBSERVATION",
                    detail="Delivery client_observation_id already exists for this mission",
                )

        alloc_ids = [line.allocation_id for line in payload.lines]
        if len(set(alloc_ids)) != len(alloc_ids):
            raise BusinessRuleError(
                code="DUPLICATE_ALLOCATION",
                detail="Duplicate allocation_id in delivery lines",
            )

        allocs = {
            a.id: a
            for a in db.scalars(
                select(Allocation)
                .where(Allocation.id.in_(sorted(alloc_ids)))
                .order_by(Allocation.id.asc())
                .with_for_update()
            ).all()
        }
        if len(allocs) != len(alloc_ids):
            raise NotFoundError("Allocation")

        for line in payload.lines:
            alloc = allocs[line.allocation_id]
            if alloc.mission_id != mission.id:
                raise BusinessRuleError(
                    code="ALLOCATION_MISMATCH",
                    detail="Allocation does not belong to the specified mission",
                )
            if line.reported_quantity > _outstanding_custody(alloc):
                raise ConflictError(
                    code="EXCEEDS_OUTSTANDING_CUSTODY",
                    detail="Reported delivery quantity exceeds outstanding dispatched custody",
                )

        delivery = Delivery(
            mission_id=mission.id,
            assignment_id=payload.assignment_id,
            reported_by_id=resolved_reporter_id,
            client_observation_id=payload.client_observation_id,
            handoff_reference=payload.handoff_reference,
            evidence_type=payload.evidence_type,
            evidence_ref=payload.evidence_ref,
            delivered_at=payload.delivered_at,
            review_status=DeliveryReviewStatus.REPORTED,
        )
        db.add(delivery)
        db.flush()

        for line in payload.lines:
            db.add(
                DeliveryLine(
                    delivery_id=delivery.id,
                    allocation_id=line.allocation_id,
                    reported_quantity=line.reported_quantity,
                    notes=line.notes,
                )
            )

        record_audit(
            db,
            action="delivery.report",
            change_code="DELIVERY_REPORTED",
            entity_domain="delivery",
            entity_id=delivery.id,
            organization_id=mission.organization_id,
        )

    return db.scalars(
        select(Delivery).options(selectinload(Delivery.lines)).where(Delivery.id == delivery.id)
    ).one()


def review_delivery(
    db: Session,
    delivery_id: uuid.UUID,
    payload: DeliveryReview,
    *,
    reviewed_by_id: uuid.UUID | None = None,
) -> Delivery:
    """Confirm or reject a reported delivery, updating Need, Allocation, and Custody Ledger on confirmation."""
    now = utc_now()
    with transaction(db):
        delivery = db.scalars(
            select(Delivery).where(Delivery.id == delivery_id).with_for_update()
        ).first()
        if delivery is None:
            raise NotFoundError("Delivery")
        if delivery.review_status != DeliveryReviewStatus.REPORTED:
            raise ConflictError(
                code="INVALID_STATE",
                detail="Only deliveries in 'reported' status can be reviewed",
            )
        check_version(delivery, payload.expected_version)

        mission = db.scalars(
            select(Mission).where(Mission.id == delivery.mission_id).with_for_update()
        ).first()
        if mission is None:
            raise NotFoundError("Mission")

        op_id = uuid.uuid4()
        if payload.review_status == DeliveryReviewStatus.REJECTED:
            delivery.review_status = DeliveryReviewStatus.REJECTED
            delivery.reviewed_by_id = reviewed_by_id
            delivery.reviewed_at = now
            delivery.review_reason = payload.reason
            record_audit(
                db,
                action="delivery.reject",
                change_code="DELIVERY_REJECTED",
                entity_domain="delivery",
                entity_id=delivery.id,
                reason=payload.reason,
                operation_id=op_id,
                organization_id=mission.organization_id,
                actor_user_id=reviewed_by_id,
            )
        else:
            if not payload.lines:
                raise BusinessRuleError(
                    code="LINES_REQUIRED",
                    detail="Confirmed line quantities are required when verifying a delivery",
                )
            dlines = list(
                db.scalars(
                    select(DeliveryLine)
                    .where(DeliveryLine.delivery_id == delivery.id)
                    .order_by(DeliveryLine.id.asc())
                    .with_for_update()
                ).all()
            )
            dlines_by_alloc = {dl.allocation_id: dl for dl in dlines}

            confirm_map: dict[uuid.UUID, int] = {}
            for item in payload.lines:
                if item.allocation_id in confirm_map:
                    raise BusinessRuleError(
                        code="DUPLICATE_ALLOCATION",
                        detail="Duplicate allocation_id in delivery confirmation",
                    )
                if item.allocation_id not in dlines_by_alloc:
                    raise BusinessRuleError(
                        code="ALLOCATION_NOT_IN_DELIVERY",
                        detail="Confirmed allocation_id is not part of this delivery",
                    )
                confirm_map[item.allocation_id] = item.quantity

            if sum(confirm_map.values()) <= 0:
                raise BusinessRuleError(
                    code="ZERO_CONFIRMATION",
                    detail="Verified delivery must confirm at least 1 unit across lines",
                )

            alloc_ids = sorted(confirm_map.keys())
            allocs = {
                a.id: a
                for a in db.scalars(
                    select(Allocation)
                    .where(Allocation.id.in_(alloc_ids))
                    .order_by(Allocation.id.asc())
                    .with_for_update()
                ).all()
            }
            need_ids = sorted({a.need_id for a in allocs.values()})
            needs = {
                n.id: n
                for n in db.scalars(
                    select(Need)
                    .where(Need.id.in_(need_ids))
                    .order_by(Need.id.asc())
                    .with_for_update()
                ).all()
            }
            bal_ids = sorted({a.lot_balance_id for a in allocs.values()})
            balances = {
                b.id: b
                for b in db.scalars(
                    select(LotBalance)
                    .where(LotBalance.id.in_(bal_ids))
                    .order_by(LotBalance.id.asc())
                ).all()
            }

            line_num = 1
            for alloc_id in alloc_ids:
                qty = confirm_map[alloc_id]
                dline = dlines_by_alloc[alloc_id]
                alloc = allocs[alloc_id]
                if qty > dline.reported_quantity:
                    raise BusinessRuleError(
                        code="EXCEEDS_REPORTED",
                        detail="Confirmed quantity cannot exceed reported quantity",
                    )
                if qty > _outstanding_custody(alloc):
                    raise ConflictError(
                        code="EXCEEDS_OUTSTANDING_CUSTODY",
                        detail="Confirmed quantity exceeds outstanding dispatched custody",
                    )
                dline.confirmed_quantity = qty
                if qty > 0:
                    alloc.confirmed_quantity += qty
                    alloc.row_version += 1
                    accounted = (
                        alloc.confirmed_quantity + alloc.returned_quantity + alloc.lost_quantity
                    )
                    if (
                        accounted >= alloc.dispatched_quantity
                        and alloc.dispatched_quantity + alloc.released_quantity
                        >= alloc.reserved_quantity
                    ):
                        alloc.status = AllocationStatus.CONFIRMED
                    else:
                        alloc.status = AllocationStatus.PARTIALLY_CONFIRMED

                    need = needs[alloc.need_id]
                    need.confirmed_quantity += qty
                    need.allocated_quantity = max(0, need.allocated_quantity - qty)
                    recompute_reconciliation_hold(db, need)
                    recompute_fulfillment(need)

                    bal = balances[alloc.lot_balance_id]
                    db.add(
                        InventoryMovement(
                            lot_id=bal.lot_id,
                            location_id=bal.location_id,
                            movement_type=InventoryMovementType.CONFIRM_DELIVERY,
                            quantity=qty,
                            source_custody=f"mission:{mission.id}",
                            destination_custody="beneficiary",
                            operation_id=op_id,
                            line_number=line_num,
                            allocation_id=alloc.id,
                            delivery_id=delivery.id,
                            recorded_by_id=reviewed_by_id,
                            reason=payload.reason,
                            occurred_at=now,
                        )
                    )
                    line_num += 1

            delivery.review_status = DeliveryReviewStatus.VERIFIED
            delivery.reviewed_by_id = reviewed_by_id
            delivery.reviewed_at = now
            delivery.review_reason = payload.reason
            record_audit(
                db,
                action="delivery.verify",
                change_code="DELIVERY_VERIFIED",
                entity_domain="delivery",
                entity_id=delivery.id,
                reason=payload.reason,
                operation_id=op_id,
                organization_id=mission.organization_id,
                actor_user_id=reviewed_by_id,
            )

    return db.scalars(
        select(Delivery).options(selectinload(Delivery.lines)).where(Delivery.id == delivery_id)
    ).one()
