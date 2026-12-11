"""Transactional service commands for stock adjustments, lots, and mission allocations."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import BusinessRuleError, ConflictError, NotFoundError
from app.crud.base import apply_update, check_version, get_or_404, transaction
from app.database.base import utc_now
from app.models.enums import (
    AllocationStatus,
    CustodyDisposition,
    InventoryMovementType,
    ItemCondition,
    LotEligibilityStatus,
    MissionStatus,
    NeedFulfillmentStatus,
    NeedVerificationStatus,
)
from app.models.inventory import Allocation, InventoryMovement, Lot, LotBalance
from app.models.mission import Mission
from app.models.need import Need
from app.schemas.inventory import (
    AllocationCreate,
    AllocationCustodyDisposition,
    AllocationQuantityAction,
    LotUpdate,
    StockAdjustmentCreate,
)
from app.services.audit import record_audit
from app.services.needs import recompute_reconciliation_hold, uncovered_quantity


def _ensure_lot_eligible(lot: Lot) -> None:
    if lot.eligibility_status != LotEligibilityStatus.ELIGIBLE:
        raise ConflictError(
            code="LOT_INELIGIBLE",
            detail=f"Lot is not eligible (status={lot.eligibility_status.value})",
        )
    if lot.expiry_date is not None and lot.expiry_date < utc_now().date():
        raise ConflictError(
            code="LOT_EXPIRED",
            detail="Lot has passed its expiry date",
        )


def adjust_stock(
    db: Session,
    payload: StockAdjustmentCreate,
    *,
    recorded_by_id: uuid.UUID | None = None,
) -> LotBalance:
    """Apply a positive or negative on-hand adjustment and record an InventoryMovement."""
    now = utc_now()
    with transaction(db):
        balance = db.scalars(
            select(LotBalance)
            .where(LotBalance.id == payload.lot_balance_id)
            .with_for_update()
        ).first()
        if balance is None:
            raise NotFoundError("LotBalance")

        new_on_hand = balance.on_hand + payload.quantity_delta
        if new_on_hand < 0 or new_on_hand < balance.reserved:
            raise BusinessRuleError(
                code="INSUFFICIENT_STOCK",
                detail="Adjustment would leave on_hand negative or below reserved stock",
            )

        balance.on_hand = new_on_hand
        balance.row_version += 1

        op_id = uuid.uuid4()
        if payload.quantity_delta > 0:
            src, dst = "adjustment", f"warehouse:{balance.location_id}"
        else:
            src, dst = f"warehouse:{balance.location_id}", "adjustment"

        db.add(
            InventoryMovement(
                lot_id=balance.lot_id,
                location_id=balance.location_id,
                movement_type=InventoryMovementType.ADJUSTMENT,
                quantity=payload.quantity_delta,
                source_custody=src,
                destination_custody=dst,
                operation_id=op_id,
                line_number=1,
                recorded_by_id=recorded_by_id,
                reason=payload.reason,
                occurred_at=now,
            )
        )
        record_audit(
            db,
            action="stock.adjust",
            change_code="STOCK_ADJUSTED",
            entity_domain="inventory",
            entity_id=balance.id,
            reason=payload.reason,
            operation_id=op_id,
            organization_id=balance.organization_id,
        )
    db.refresh(balance)
    return balance


def update_lot(db: Session, lot_id: uuid.UUID, payload: LotUpdate) -> Lot:
    """Update lot metadata and flag or clear reconciliation holds on affected needs."""
    with transaction(db):
        lot = db.scalars(select(Lot).where(Lot.id == lot_id).with_for_update()).first()
        if lot is None:
            raise NotFoundError("Lot")
        data = payload.model_dump(exclude_unset=True)
        apply_update(lot, data)

        today = utc_now().date()
        is_expired_date = lot.expiry_date is not None and lot.expiry_date < today
        is_unsafe_cond = lot.condition in (
            ItemCondition.DAMAGED,
            ItemCondition.QUARANTINED,
            ItemCondition.EXPIRED,
        )
        if (is_expired_date or is_unsafe_cond) and data.get(
            "eligibility_status"
        ) == LotEligibilityStatus.ELIGIBLE:
            raise BusinessRuleError(
                code="LOT_INELIGIBLE_STATE",
                detail="Expired or unsafe lot cannot be marked eligible",
            )
        if (
            is_expired_date
            and "eligibility_status" not in data
            and lot.eligibility_status == LotEligibilityStatus.ELIGIBLE
        ):
            lot.eligibility_status = LotEligibilityStatus.EXPIRED
        elif (
            is_unsafe_cond
            and "eligibility_status" not in data
            and lot.eligibility_status == LotEligibilityStatus.ELIGIBLE
        ):
            lot.eligibility_status = (
                LotEligibilityStatus.EXPIRED
                if lot.condition == ItemCondition.EXPIRED
                else LotEligibilityStatus.QUARANTINED
            )

        balance_ids = list(
            db.scalars(select(LotBalance.id).where(LotBalance.lot_id == lot.id)).all()
        )
        if balance_ids:
            affected_need_ids = sorted(
                set(
                    db.scalars(
                        select(Allocation.need_id).where(
                            Allocation.lot_balance_id.in_(balance_ids),
                            Allocation.status.in_(
                                [
                                    AllocationStatus.RESERVED,
                                    AllocationStatus.DISPATCHED,
                                    AllocationStatus.PARTIALLY_CONFIRMED,
                                ]
                            ),
                        )
                    ).all()
                )
            )
            if affected_need_ids:
                needs = list(
                    db.scalars(
                        select(Need)
                        .where(Need.id.in_(affected_need_ids))
                        .order_by(Need.id.asc())
                        .with_for_update()
                    ).all()
                )
                for need in needs:
                    recompute_reconciliation_hold(db, need)

        record_audit(
            db,
            action="lot.update",
            change_code="LOT_UPDATED",
            entity_domain="inventory",
            entity_id=lot.id,
        )
    db.refresh(lot)
    return lot


def reserve_allocation(
    db: Session,
    mission_id: uuid.UUID,
    payload: AllocationCreate,
    *,
    allocated_by_id: uuid.UUID | None = None,
) -> Allocation:
    """Reserve eligible lot stock for a mission and need in one atomic transaction."""
    now = utc_now()
    with transaction(db):
        need = db.scalars(
            select(Need).where(Need.id == payload.need_id).with_for_update()
        ).first()
        if need is None:
            raise NotFoundError("Need")

        mission = db.scalars(
            select(Mission).where(Mission.id == mission_id).with_for_update()
        ).first()
        if mission is None:
            raise NotFoundError("Mission")

        balance = db.scalars(
            select(LotBalance)
            .where(LotBalance.id == payload.lot_balance_id)
            .with_for_update()
        ).first()
        if balance is None:
            raise NotFoundError("LotBalance")

        lot = get_or_404(db, Lot, balance.lot_id, "Lot")

        if mission.status not in (
            MissionStatus.OPEN,
            MissionStatus.RESERVED,
            MissionStatus.ASSIGNED,
        ):
            raise ConflictError(
                code="INVALID_STATE",
                detail=f"Cannot allocate stock to mission in '{mission.status.value}' status",
            )
        if need.incident_id != mission.incident_id:
            raise BusinessRuleError(
                code="INCIDENT_MISMATCH",
                detail="Need and Mission must belong to the same incident",
            )
        if need.verification_status != NeedVerificationStatus.VERIFIED:
            raise ConflictError(
                code="NEED_NOT_VERIFIED",
                detail="Only verified needs can receive stock allocations",
            )
        if need.reconciliation_hold:
            raise ConflictError(
                code="RECONCILIATION_HOLD",
                detail="Need is under reconciliation hold and cannot accept new allocations",
            )
        if need.fulfillment_status in (
            NeedFulfillmentStatus.FULFILLED,
            NeedFulfillmentStatus.CANCELLED,
        ):
            raise ConflictError(
                code="NEED_CLOSED",
                detail=f"Need is already '{need.fulfillment_status.value}'",
            )
        if need.item_id is None:
            raise BusinessRuleError(
                code="SERVICE_NEED_NO_STOCK",
                detail="Service-scoped needs cannot reserve physical inventory",
            )
        if lot.item_id != need.item_id:
            raise BusinessRuleError(
                code="ITEM_MISMATCH",
                detail="Lot item does not match need item",
            )
        _ensure_lot_eligible(lot)

        available = balance.on_hand - balance.reserved
        if available < payload.quantity:
            raise ConflictError(
                code="INSUFFICIENT_STOCK",
                detail="Available lot balance is insufficient for requested reservation",
            )

        uncovered = uncovered_quantity(need)
        if uncovered is not None and payload.quantity > uncovered:
            raise ConflictError(
                code="EXCEEDS_UNCOVERED_NEED",
                detail="Requested allocation exceeds uncovered need quantity",
            )

        balance.reserved += payload.quantity
        balance.row_version += 1
        need.allocated_quantity += payload.quantity
        if mission.status == MissionStatus.OPEN:
            mission.status = MissionStatus.RESERVED
            mission.row_version += 1

        allocation = Allocation(
            mission_id=mission.id,
            need_id=need.id,
            lot_balance_id=balance.id,
            reserved_quantity=payload.quantity,
            status=AllocationStatus.RESERVED,
            allocated_by_id=allocated_by_id,
        )
        db.add(allocation)
        db.flush()

        op_id = uuid.uuid4()
        db.add(
            InventoryMovement(
                lot_id=lot.id,
                location_id=balance.location_id,
                movement_type=InventoryMovementType.RESERVE,
                quantity=payload.quantity,
                source_custody=f"warehouse:{balance.location_id}",
                destination_custody=f"reserved:mission:{mission.id}",
                operation_id=op_id,
                line_number=1,
                allocation_id=allocation.id,
                recorded_by_id=allocated_by_id,
                reason=f"Reserve allocation for mission {mission.id}",
                occurred_at=now,
            )
        )
        record_audit(
            db,
            action="allocation.reserve",
            change_code="ALLOCATION_RESERVED",
            entity_domain="inventory",
            entity_id=allocation.id,
            operation_id=op_id,
            organization_id=balance.organization_id,
        )
    db.refresh(allocation)
    return allocation


def release_allocation(
    db: Session,
    allocation_id: uuid.UUID,
    payload: AllocationQuantityAction,
    *,
    recorded_by_id: uuid.UUID | None = None,
) -> Allocation:
    """Release undispatched reserved units on an allocation back to warehouse availability."""
    now = utc_now()
    with transaction(db):
        prelim = get_or_404(db, Allocation, allocation_id, "Allocation")
        need = db.scalars(select(Need).where(Need.id == prelim.need_id).with_for_update()).first()
        allocation = db.scalars(
            select(Allocation).where(Allocation.id == allocation_id).with_for_update()
        ).first()
        balance = db.scalars(
            select(LotBalance).where(LotBalance.id == prelim.lot_balance_id).with_for_update()
        ).first()
        if need is None or allocation is None or balance is None:
            raise NotFoundError("Allocation")

        if payload.expected_version is not None:
            check_version(allocation, payload.expected_version)
        else:
            allocation.row_version += 1

        releasable = (
            allocation.reserved_quantity
            - allocation.dispatched_quantity
            - allocation.released_quantity
        )
        qty = payload.quantity if payload.quantity is not None else releasable
        if qty <= 0 or qty > releasable:
            raise ConflictError(
                code="INVALID_QUANTITY",
                detail="Requested release quantity exceeds unreleased reservation",
            )

        balance.reserved = max(0, balance.reserved - qty)
        balance.row_version += 1
        need.allocated_quantity = max(0, need.allocated_quantity - qty)
        allocation.released_quantity += qty
        if (
            allocation.dispatched_quantity == 0
            and allocation.released_quantity >= allocation.reserved_quantity
        ):
            allocation.status = AllocationStatus.RELEASED
        recompute_reconciliation_hold(db, need)

        op_id = uuid.uuid4()
        db.add(
            InventoryMovement(
                lot_id=balance.lot_id,
                location_id=balance.location_id,
                movement_type=InventoryMovementType.RELEASE,
                quantity=-qty,
                source_custody=f"reserved:mission:{allocation.mission_id}",
                destination_custody=f"warehouse:{balance.location_id}",
                operation_id=op_id,
                line_number=1,
                allocation_id=allocation.id,
                recorded_by_id=recorded_by_id,
                reason=payload.reason,
                occurred_at=now,
            )
        )
        record_audit(
            db,
            action="allocation.release",
            change_code="ALLOCATION_RELEASED",
            entity_domain="inventory",
            entity_id=allocation.id,
            reason=payload.reason,
            operation_id=op_id,
            organization_id=balance.organization_id,
        )
    db.refresh(allocation)
    return allocation


def dispatch_allocation(
    db: Session,
    allocation_id: uuid.UUID,
    payload: AllocationQuantityAction,
    *,
    recorded_by_id: uuid.UUID | None = None,
) -> Allocation:
    """Issue reserved stock from warehouse into mission custody."""
    now = utc_now()
    with transaction(db):
        prelim = get_or_404(db, Allocation, allocation_id, "Allocation")
        mission = db.scalars(
            select(Mission).where(Mission.id == prelim.mission_id).with_for_update()
        ).first()
        allocation = db.scalars(
            select(Allocation).where(Allocation.id == allocation_id).with_for_update()
        ).first()
        balance = db.scalars(
            select(LotBalance).where(LotBalance.id == prelim.lot_balance_id).with_for_update()
        ).first()
        if mission is None or allocation is None or balance is None:
            raise NotFoundError("Allocation")

        if mission.status not in (
            MissionStatus.RESERVED,
            MissionStatus.ASSIGNED,
            MissionStatus.IN_PROGRESS,
        ):
            raise ConflictError(
                code="INVALID_STATE",
                detail=f"Cannot dispatch allocation when mission is '{mission.status.value}'",
            )

        lot = get_or_404(db, Lot, balance.lot_id, "Lot")
        _ensure_lot_eligible(lot)

        if payload.expected_version is not None:
            check_version(allocation, payload.expected_version)
        else:
            allocation.row_version += 1

        dispatchable = (
            allocation.reserved_quantity
            - allocation.dispatched_quantity
            - allocation.released_quantity
        )
        qty = payload.quantity if payload.quantity is not None else dispatchable
        if qty <= 0 or qty > dispatchable:
            raise ConflictError(
                code="INVALID_QUANTITY",
                detail="Requested dispatch quantity exceeds dispatchable reservation",
            )
        if balance.on_hand < qty or balance.reserved < qty:
            raise ConflictError(
                code="INSUFFICIENT_STOCK",
                detail="Warehouse balance cannot cover requested dispatch",
            )

        balance.on_hand -= qty
        balance.reserved -= qty
        balance.row_version += 1
        allocation.dispatched_quantity += qty
        if allocation.status == AllocationStatus.RESERVED:
            allocation.status = AllocationStatus.DISPATCHED

        op_id = uuid.uuid4()
        db.add(
            InventoryMovement(
                lot_id=balance.lot_id,
                location_id=balance.location_id,
                movement_type=InventoryMovementType.ISSUE,
                quantity=-qty,
                source_custody=f"reserved:mission:{mission.id}",
                destination_custody=f"mission:{mission.id}",
                operation_id=op_id,
                line_number=1,
                allocation_id=allocation.id,
                recorded_by_id=recorded_by_id,
                reason=payload.reason,
                occurred_at=now,
            )
        )
        record_audit(
            db,
            action="allocation.dispatch",
            change_code="ALLOCATION_DISPATCHED",
            entity_domain="inventory",
            entity_id=allocation.id,
            reason=payload.reason,
            operation_id=op_id,
            organization_id=balance.organization_id,
        )
    db.refresh(allocation)
    return allocation


def dispose_allocation_custody(
    db: Session,
    allocation_id: uuid.UUID,
    payload: AllocationCustodyDisposition,
    *,
    recorded_by_id: uuid.UUID | None = None,
) -> Allocation:
    """Account for returned or lost dispatched mission custody and release need commitment."""
    now = utc_now()
    with transaction(db):
        prelim = get_or_404(db, Allocation, allocation_id, "Allocation")
        need = db.scalars(select(Need).where(Need.id == prelim.need_id).with_for_update()).first()
        allocation = db.scalars(
            select(Allocation).where(Allocation.id == allocation_id).with_for_update()
        ).first()
        balance = db.scalars(
            select(LotBalance).where(LotBalance.id == prelim.lot_balance_id).with_for_update()
        ).first()
        if need is None or allocation is None or balance is None:
            raise NotFoundError("Allocation")

        if payload.expected_version is not None:
            check_version(allocation, payload.expected_version)
        else:
            allocation.row_version += 1

        outstanding = (
            allocation.dispatched_quantity
            - allocation.confirmed_quantity
            - allocation.returned_quantity
            - allocation.lost_quantity
        )
        if payload.quantity > outstanding:
            raise ConflictError(
                code="EXCEEDS_OUTSTANDING_CUSTODY",
                detail="Disposition quantity exceeds outstanding dispatched mission custody",
            )

        op_id = uuid.uuid4()
        if payload.disposition == CustodyDisposition.RETURNED:
            allocation.returned_quantity += payload.quantity
            balance.on_hand += payload.quantity
            balance.row_version += 1
            db.add(
                InventoryMovement(
                    lot_id=balance.lot_id,
                    location_id=balance.location_id,
                    movement_type=InventoryMovementType.RETURN,
                    quantity=payload.quantity,
                    source_custody=f"mission:{allocation.mission_id}",
                    destination_custody=f"warehouse:{balance.location_id}",
                    operation_id=op_id,
                    line_number=1,
                    allocation_id=allocation.id,
                    recorded_by_id=recorded_by_id,
                    reason=payload.reason,
                    occurred_at=now,
                )
            )
        else:
            allocation.lost_quantity += payload.quantity
            db.add(
                InventoryMovement(
                    lot_id=balance.lot_id,
                    location_id=balance.location_id,
                    movement_type=InventoryMovementType.LOSS,
                    quantity=payload.quantity,
                    source_custody=f"mission:{allocation.mission_id}",
                    destination_custody="loss",
                    operation_id=op_id,
                    line_number=1,
                    allocation_id=allocation.id,
                    recorded_by_id=recorded_by_id,
                    reason=payload.reason,
                    occurred_at=now,
                )
            )

        need.allocated_quantity = max(0, need.allocated_quantity - payload.quantity)
        accounted = (
            allocation.confirmed_quantity
            + allocation.returned_quantity
            + allocation.lost_quantity
        )
        if (
            accounted >= allocation.dispatched_quantity
            and allocation.dispatched_quantity + allocation.released_quantity
            >= allocation.reserved_quantity
        ):
            allocation.status = (
                AllocationStatus.CONFIRMED
                if allocation.confirmed_quantity > 0
                else AllocationStatus.RELEASED
            )
        recompute_reconciliation_hold(db, need)

        record_audit(
            db,
            action=f"allocation.custody_{payload.disposition.value}",
            change_code=f"ALLOCATION_CUSTODY_{payload.disposition.value.upper()}",
            entity_domain="inventory",
            entity_id=allocation.id,
            reason=payload.reason,
            operation_id=op_id,
            organization_id=balance.organization_id,
        )
    db.refresh(allocation)
    return allocation
