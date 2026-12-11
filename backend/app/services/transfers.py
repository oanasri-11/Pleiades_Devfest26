"""Transactional service commands for inter-location stock transfers."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.errors import BusinessRuleError, ConflictError, NotFoundError
from app.crud.base import check_version, get_or_404, transaction
from app.database.base import utc_now
from app.models.enums import (
    CustodyDisposition,
    InventoryMovementType,
    TransferStatus,
)
from app.models.inventory import InventoryMovement, Lot, LotBalance, StockLocation
from app.models.transfer import Transfer, TransferLine
from app.schemas.transfer import TransferActionRequest, TransferCreate
from app.services.audit import record_audit
from app.services.inventory import _ensure_lot_eligible


def create_transfer(
    db: Session,
    payload: TransferCreate,
    *,
    proposed_by_id: uuid.UUID | None = None,
) -> Transfer:
    """Propose a multi-line transfer from a single origin stock location to a destination location."""
    with transaction(db):
        dest_loc = get_or_404(db, StockLocation, payload.destination_location_id, "DestinationLocation")
        if not dest_loc.is_active:
            raise BusinessRuleError(
                code="LOCATION_INACTIVE",
                detail="Destination stock location is not active",
            )

        balance_ids = [line.source_lot_balance_id for line in payload.lines]
        if len(set(balance_ids)) != len(balance_ids):
            raise BusinessRuleError(
                code="DUPLICATE_BALANCE_LINE",
                detail="Duplicate source_lot_balance_id in transfer lines",
            )

        balances = {
            b.id: b
            for b in db.scalars(
                select(LotBalance)
                .where(LotBalance.id.in_(sorted(balance_ids)))
                .order_by(LotBalance.id.asc())
                .with_for_update()
            ).all()
        }
        if len(balances) != len(balance_ids):
            raise NotFoundError("LotBalance")

        origin_location_ids = {b.location_id for b in balances.values()}
        if len(origin_location_ids) != 1:
            raise BusinessRuleError(
                code="MULTIPLE_ORIGIN_LOCATIONS",
                detail="All lines in a transfer must originate from the same stock location",
            )
        origin_location_id = next(iter(origin_location_ids))
        if origin_location_id == dest_loc.id:
            raise BusinessRuleError(
                code="SAME_LOCATION",
                detail="Origin and destination stock locations must differ",
            )
        origin_loc = get_or_404(db, StockLocation, origin_location_id, "OriginLocation")
        if not origin_loc.is_active:
            raise BusinessRuleError(
                code="LOCATION_INACTIVE",
                detail="Origin stock location is not active",
            )

        for b in balances.values():
            lot = get_or_404(db, Lot, b.lot_id, "Lot")
            _ensure_lot_eligible(lot)

        transfer = Transfer(
            origin_organization_id=origin_loc.organization_id,
            origin_location_id=origin_loc.id,
            destination_organization_id=dest_loc.organization_id,
            destination_location_id=dest_loc.id,
            status=TransferStatus.PROPOSED,
            proposed_by_id=proposed_by_id,
            reason=payload.reason,
        )
        db.add(transfer)
        db.flush()

        for line_in in payload.lines:
            bal = balances[line_in.source_lot_balance_id]
            db.add(
                TransferLine(
                    transfer_id=transfer.id,
                    lot_id=bal.lot_id,
                    source_lot_balance_id=bal.id,
                    requested_quantity=line_in.quantity,
                )
            )

        record_audit(
            db,
            action="transfer.propose",
            change_code="TRANSFER_PROPOSED",
            entity_domain="transfer",
            entity_id=transfer.id,
            reason=payload.reason,
            organization_id=origin_loc.organization_id,
        )

    return db.scalars(
        select(Transfer).options(selectinload(Transfer.lines)).where(Transfer.id == transfer.id)
    ).one()


def perform_transfer_action(
    db: Session,
    transfer_id: uuid.UUID,
    payload: TransferActionRequest,
    *,
    actor_user_id: uuid.UUID | None = None,
) -> Transfer:
    """Execute a lifecycle transition on a Transfer and its TransferLines."""
    now = utc_now()
    with transaction(db):
        transfer = db.scalars(
            select(Transfer)
            .where(Transfer.id == transfer_id)
            .with_for_update()
        ).first()
        if transfer is None:
            raise NotFoundError("Transfer")
        check_version(transfer, payload.expected_version)

        lines = list(
            db.scalars(
                select(TransferLine)
                .where(TransferLine.transfer_id == transfer.id)
                .order_by(TransferLine.id.asc())
                .with_for_update()
            ).all()
        )
        lines_by_id = {line.id: line for line in lines}
        op_id = uuid.uuid4()

        if payload.action == "accept":
            if transfer.status not in (TransferStatus.PROPOSED, TransferStatus.ACCEPTED):
                raise ConflictError(
                    code="INVALID_STATE",
                    detail=f"Cannot accept transfer in '{transfer.status.value}' status",
                )
            if payload.side not in ("origin", "destination"):
                raise BusinessRuleError(
                    code="SIDE_REQUIRED",
                    detail="side must be 'origin' or 'destination' for accept",
                )
            if payload.side == "origin":
                if transfer.origin_accepted_at is not None:
                    raise ConflictError(code="ALREADY_ACCEPTED", detail="Origin already accepted")
                transfer.origin_accepted_at = now
                if actor_user_id is not None:
                    transfer.origin_accepted_by_id = actor_user_id
            else:
                if transfer.destination_accepted_at is not None:
                    raise ConflictError(
                        code="ALREADY_ACCEPTED", detail="Destination already accepted"
                    )
                transfer.destination_accepted_at = now
                if actor_user_id is not None:
                    transfer.destination_accepted_by_id = actor_user_id
            if (
                transfer.origin_accepted_at is not None
                and transfer.destination_accepted_at is not None
            ):
                transfer.status = TransferStatus.ACCEPTED

        elif payload.action == "reserve":
            if transfer.status != TransferStatus.ACCEPTED:
                raise ConflictError(
                    code="INVALID_STATE",
                    detail="Transfer must be accepted by both sides before reservation",
                )
            src_ids = sorted({line.source_lot_balance_id for line in lines})
            balances = {
                b.id: b
                for b in db.scalars(
                    select(LotBalance)
                    .where(LotBalance.id.in_(src_ids))
                    .order_by(LotBalance.id.asc())
                    .with_for_update()
                ).all()
            }
            for idx, line in enumerate(lines, start=1):
                bal = balances[line.source_lot_balance_id]
                lot = get_or_404(db, Lot, bal.lot_id, "Lot")
                _ensure_lot_eligible(lot)
                available = bal.on_hand - bal.reserved
                if available < line.requested_quantity:
                    raise ConflictError(
                        code="INSUFFICIENT_STOCK",
                        detail="Insufficient available stock to reserve transfer line",
                    )
                bal.reserved += line.requested_quantity
                bal.row_version += 1
                line.reserved_quantity = line.requested_quantity
                db.add(
                    InventoryMovement(
                        lot_id=line.lot_id,
                        location_id=bal.location_id,
                        movement_type=InventoryMovementType.RESERVE,
                        quantity=line.requested_quantity,
                        source_custody=f"warehouse:{bal.location_id}",
                        destination_custody=f"reserved:transfer:{transfer.id}",
                        operation_id=op_id,
                        line_number=idx,
                        transfer_line_id=line.id,
                        recorded_by_id=actor_user_id,
                        reason=payload.reason or f"Reserve for transfer {transfer.id}",
                        occurred_at=now,
                    )
                )
            transfer.status = TransferStatus.RESERVED

        elif payload.action == "dispatch":
            if transfer.status != TransferStatus.RESERVED:
                raise ConflictError(
                    code="INVALID_STATE",
                    detail="Transfer must be reserved before dispatch",
                )
            src_ids = sorted({line.source_lot_balance_id for line in lines})
            balances = {
                b.id: b
                for b in db.scalars(
                    select(LotBalance)
                    .where(LotBalance.id.in_(src_ids))
                    .order_by(LotBalance.id.asc())
                    .with_for_update()
                ).all()
            }
            for idx, line in enumerate(lines, start=1):
                bal = balances[line.source_lot_balance_id]
                lot = get_or_404(db, Lot, bal.lot_id, "Lot")
                _ensure_lot_eligible(lot)
                qty = line.reserved_quantity
                if bal.on_hand < qty or bal.reserved < qty:
                    raise ConflictError(
                        code="INSUFFICIENT_STOCK",
                        detail="Balance cannot cover transfer dispatch",
                    )
                bal.on_hand -= qty
                bal.reserved -= qty
                bal.row_version += 1
                line.dispatched_quantity = qty
                db.add(
                    InventoryMovement(
                        lot_id=line.lot_id,
                        location_id=bal.location_id,
                        movement_type=InventoryMovementType.TRANSFER_OUT,
                        quantity=-qty,
                        source_custody=f"reserved:transfer:{transfer.id}",
                        destination_custody=f"transit:{line.id}",
                        operation_id=op_id,
                        line_number=idx,
                        transfer_line_id=line.id,
                        recorded_by_id=actor_user_id,
                        reason=payload.reason or f"Dispatch transfer {transfer.id}",
                        occurred_at=now,
                    )
                )
            transfer.status = TransferStatus.DISPATCHED
            transfer.dispatched_at = now

        elif payload.action == "receive":
            if transfer.status != TransferStatus.DISPATCHED:
                raise ConflictError(
                    code="INVALID_STATE",
                    detail="Transfer must be dispatched before receipt",
                )
            if not payload.lines:
                raise BusinessRuleError(
                    code="LINES_REQUIRED",
                    detail="Every transfer line must be accounted for on receive",
                )
            input_by_id = {item.line_id: item for item in payload.lines}
            if len(input_by_id) != len(payload.lines) or set(input_by_id) != set(lines_by_id):
                raise BusinessRuleError(
                    code="LINE_SET_MISMATCH",
                    detail="Receive lines must match all lines on the transfer without duplicates",
                )

            has_discrepancy = False
            for item in payload.lines:
                line = lines_by_id[item.line_id]
                if item.quantity > line.dispatched_quantity:
                    raise BusinessRuleError(
                        code="EXCEEDS_DISPATCHED",
                        detail="Received quantity cannot exceed dispatched quantity",
                    )
                if item.quantity < line.dispatched_quantity:
                    has_discrepancy = True

            if has_discrepancy and not payload.reason:
                raise BusinessRuleError(
                    code="DISCREPANCY_REASON_REQUIRED",
                    detail="reason is required when received quantities differ from dispatched",
                )

            line_num = 1
            for line in lines:
                qty = input_by_id[line.id].quantity
                dest_bal = db.scalars(
                    select(LotBalance)
                    .where(
                        LotBalance.lot_id == line.lot_id,
                        LotBalance.location_id == transfer.destination_location_id,
                    )
                    .with_for_update()
                ).first()
                if dest_bal is None:
                    dest_bal = LotBalance(
                        lot_id=line.lot_id,
                        location_id=transfer.destination_location_id,
                        organization_id=transfer.destination_organization_id,
                        on_hand=0,
                        reserved=0,
                    )
                    db.add(dest_bal)
                    db.flush()

                if qty > 0:
                    dest_bal.on_hand += qty
                    dest_bal.row_version += 1
                    db.add(
                        InventoryMovement(
                            lot_id=line.lot_id,
                            location_id=transfer.destination_location_id,
                            movement_type=InventoryMovementType.TRANSFER_IN,
                            quantity=qty,
                            source_custody=f"transit:{line.id}",
                            destination_custody=f"warehouse:{transfer.destination_location_id}",
                            operation_id=op_id,
                            line_number=line_num,
                            transfer_line_id=line.id,
                            recorded_by_id=actor_user_id,
                            reason=payload.reason or f"Receive transfer {transfer.id}",
                            occurred_at=now,
                        )
                    )
                    line_num += 1

                line.received_quantity = qty
                line.destination_lot_balance_id = dest_bal.id
                if qty < line.dispatched_quantity:
                    line.discrepancy_reason = payload.reason

            transfer.received_at = now
            transfer.status = (
                TransferStatus.DISCREPANCY if has_discrepancy else TransferStatus.RECEIVED
            )

        elif payload.action == "reconcile":
            if transfer.status != TransferStatus.DISCREPANCY:
                raise ConflictError(
                    code="INVALID_STATE",
                    detail="Only transfers in 'discrepancy' status can be reconciled",
                )
            if not payload.lines or not payload.reason:
                raise BusinessRuleError(
                    code="RECONCILE_DETAILS_REQUIRED",
                    detail="lines and reason are required to reconcile transfer discrepancies",
                )
            src_ids = sorted({line.source_lot_balance_id for line in lines})
            src_balances = {
                b.id: b
                for b in db.scalars(
                    select(LotBalance)
                    .where(LotBalance.id.in_(src_ids))
                    .order_by(LotBalance.id.asc())
                    .with_for_update()
                ).all()
            }
            for idx, item in enumerate(payload.lines, start=1):
                line = lines_by_id.get(item.line_id)
                if line is None:
                    raise NotFoundError("TransferLine")
                if item.disposition_type is None or item.quantity <= 0:
                    raise BusinessRuleError(
                        code="DISPOSITION_REQUIRED",
                        detail="Each reconcile line requires disposition_type and positive quantity",
                    )
                outstanding = (
                    line.dispatched_quantity
                    - line.received_quantity
                    - line.disposition_quantity
                )
                if item.quantity > outstanding:
                    raise ConflictError(
                        code="EXCEEDS_OUTSTANDING_CUSTODY",
                        detail="Reconciliation quantity exceeds remaining in-transit discrepancy",
                    )
                src_bal = src_balances[line.source_lot_balance_id]
                if item.disposition_type == CustodyDisposition.RETURNED:
                    src_bal.on_hand += item.quantity
                    src_bal.row_version += 1
                    db.add(
                        InventoryMovement(
                            lot_id=line.lot_id,
                            location_id=transfer.origin_location_id,
                            movement_type=InventoryMovementType.RETURN,
                            quantity=item.quantity,
                            source_custody=f"transit:{line.id}",
                            destination_custody=f"warehouse:{transfer.origin_location_id}",
                            operation_id=op_id,
                            line_number=idx,
                            transfer_line_id=line.id,
                            reason=payload.reason,
                            occurred_at=now,
                        )
                    )
                else:
                    db.add(
                        InventoryMovement(
                            lot_id=line.lot_id,
                            location_id=transfer.origin_location_id,
                            movement_type=InventoryMovementType.LOSS,
                            quantity=item.quantity,
                            source_custody=f"transit:{line.id}",
                            destination_custody="loss",
                            operation_id=op_id,
                            line_number=idx,
                            transfer_line_id=line.id,
                            reason=payload.reason,
                            occurred_at=now,
                        )
                    )
                line.disposition_quantity += item.quantity
                line.disposition_type = item.disposition_type
                line.discrepancy_reason = payload.reason

            if all(
                l.received_quantity + l.disposition_quantity >= l.dispatched_quantity
                for l in lines
            ):
                transfer.status = TransferStatus.RECEIVED

        elif payload.action == "cancel":
            if transfer.status not in (
                TransferStatus.PROPOSED,
                TransferStatus.ACCEPTED,
                TransferStatus.RESERVED,
            ):
                raise ConflictError(
                    code="INVALID_STATE",
                    detail=f"Cannot cancel transfer in '{transfer.status.value}' status",
                )
            if transfer.status == TransferStatus.RESERVED:
                src_ids = sorted({line.source_lot_balance_id for line in lines})
                balances = {
                    b.id: b
                    for b in db.scalars(
                        select(LotBalance)
                        .where(LotBalance.id.in_(src_ids))
                        .order_by(LotBalance.id.asc())
                        .with_for_update()
                    ).all()
                }
                line_num = 1
                for line in lines:
                    qty = line.reserved_quantity
                    if qty <= 0:
                        continue
                    bal = balances[line.source_lot_balance_id]
                    bal.reserved = max(0, bal.reserved - qty)
                    bal.row_version += 1
                    line.reserved_quantity = 0
                    db.add(
                        InventoryMovement(
                            lot_id=line.lot_id,
                            location_id=bal.location_id,
                            movement_type=InventoryMovementType.RELEASE,
                            quantity=-qty,
                            source_custody=f"reserved:transfer:{transfer.id}",
                            destination_custody=f"warehouse:{bal.location_id}",
                            operation_id=op_id,
                            line_number=line_num,
                            transfer_line_id=line.id,
                            reason=payload.reason or f"Cancel transfer {transfer.id}",
                            occurred_at=now,
                        )
                    )
                    line_num += 1
            transfer.status = TransferStatus.CANCELLED
            transfer.cancelled_at = now
            if payload.reason:
                transfer.reason = payload.reason

        record_audit(
            db,
            action=f"transfer.{payload.action}",
            change_code=f"TRANSFER_{payload.action.upper()}",
            entity_domain="transfer",
            entity_id=transfer.id,
            reason=payload.reason,
            operation_id=op_id,
            organization_id=transfer.origin_organization_id,
        )

    return db.scalars(
        select(Transfer).options(selectinload(Transfer.lines)).where(Transfer.id == transfer_id)
    ).one()
