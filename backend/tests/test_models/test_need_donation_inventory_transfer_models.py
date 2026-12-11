"""Model and constraint tests for Need, Donation, Inventory, and Transfer domains."""

from datetime import datetime, timedelta, timezone
import uuid

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import hash_token
from app.models import (
    Allocation,
    InventoryMovement,
    LotBalance,
    Need,
    NeedRevision,
    Pledge,
    PledgeGroup,
    Receipt,
    StockLocation,
    Transfer,
    TransferLine,
)
from app.models.enums import (
    InventoryMovementType,
    NeedCategory,
    NeedPriority,
    NeedSubjectType,
    NeedVerificationStatus,
)
from tests.factories import (
    make_collection_point,
    make_incident,
    make_item,
    make_mission,
    make_receipt_and_balance,
    make_region,
    make_stock_location,
    make_verified_need,
    make_verified_org,
)


def test_need_and_need_revision_constraints(db_session: Session) -> None:
    region = make_region(db_session)
    inc = make_incident(db_session, region)
    item = make_item(db_session)
    db_session.commit()

    # Beneficiary subject type requires subject_beneficiary_id
    bad_need = Need(
        incident_id=inc.id,
        region_id=region.id,
        subject_type=NeedSubjectType.BENEFICIARY,
        subject_beneficiary_id=None,
        item_id=item.id,
        category=NeedCategory.WATER,
    )
    db_session.add(bad_need)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    # Neither item_id nor service_scope fails check constraint
    bad_target = Need(
        incident_id=inc.id,
        region_id=region.id,
        subject_type=NeedSubjectType.INCIDENT,
        category=NeedCategory.OTHER,
    )
    db_session.add(bad_target)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    need = make_verified_need(db_session, inc, region, item, required_quantity=100)
    rev1 = NeedRevision(
        need_id=need.id,
        revision_number=1,
        previous_version=1,
        target_quantity=100,
        priority=NeedPriority.URGENT,
        verification_status=NeedVerificationStatus.VERIFIED,
        rationale="Initial verification",
    )
    db_session.add(rev1)
    db_session.commit()

    # Duplicate revision_number for same need rejected
    rev_dup = NeedRevision(
        need_id=need.id,
        revision_number=1,
        previous_version=2,
        target_quantity=80,
        priority=NeedPriority.URGENT,
        verification_status=NeedVerificationStatus.VERIFIED,
        rationale="Duplicate rev number",
    )
    db_session.add(rev_dup)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_donation_and_lot_balance_and_movement_constraints(db_session: Session) -> None:
    region = make_region(db_session)
    org = make_verified_org(db_session, region=region)
    item = make_item(db_session)
    loc = make_stock_location(db_session, org, region)
    cp = make_collection_point(db_session, org, region, stock_location=loc)
    inc = make_incident(db_session, region, org=org)
    need = make_verified_need(db_session, inc, region, item)

    now = datetime.now(timezone.utc)
    pg = PledgeGroup(
        collection_point_id=cp.id,
        item_id=item.id,
        management_token_hash=hash_token("tok-1"),
        drop_off_ref="DO-TEST1",
        expires_at=now + timedelta(hours=24),
    )
    db_session.add(pg)
    db_session.flush()

    pledge = Pledge(pledge_group_id=pg.id, need_id=need.id, pledged_quantity=30)
    db_session.add(pledge)
    db_session.flush()

    # Receipt unique (collection_point_id, handoff_reference)
    r1 = Receipt(
        collection_point_id=cp.id,
        pledge_group_id=pg.id,
        pledge_id=pledge.id,
        handoff_reference="HAND-001",
        item_id=item.id,
        received_quantity=20,
        unassigned_quantity=0,
    )
    db_session.add(r1)
    db_session.commit()

    r_dup = Receipt(
        collection_point_id=cp.id,
        handoff_reference="HAND-001",
        item_id=item.id,
        received_quantity=5,
        unassigned_quantity=5,
    )
    db_session.add(r_dup)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    _, lot, bal = make_receipt_and_balance(db_session, cp, loc, item, quantity=40)
    db_session.commit()
    # reserved <= on_hand check constraint
    bal.reserved = 50
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    # InventoryMovement unique (operation_id, line_number) & non-zero quantity check
    op_id = uuid.uuid4()
    m1 = InventoryMovement(
        lot_id=lot.id,
        location_id=loc.id,
        movement_type=InventoryMovementType.ADJUSTMENT,
        quantity=5,
        operation_id=op_id,
        line_number=1,
        reason="Count fix",
    )
    db_session.add(m1)
    db_session.commit()

    m_dup = InventoryMovement(
        lot_id=lot.id,
        location_id=loc.id,
        movement_type=InventoryMovementType.ADJUSTMENT,
        quantity=5,
        operation_id=op_id,
        line_number=1,
        reason="Dup op/line",
    )
    db_session.add(m_dup)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    # Zero quantity rejected
    m_zero = InventoryMovement(
        lot_id=lot.id,
        location_id=loc.id,
        movement_type=InventoryMovementType.ADJUSTMENT,
        quantity=0,
        operation_id=uuid.uuid4(),
        line_number=1,
        reason="Zero",
    )
    db_session.add(m_zero)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_transfer_composite_fk_and_line_constraints(db_session: Session) -> None:
    region = make_region(db_session)
    org1 = make_verified_org(db_session, region=region, name="Org 1")
    org2 = make_verified_org(db_session, region=region, name="Org 2")
    loc1 = make_stock_location(db_session, org1, region, name="Loc 1")
    loc2 = make_stock_location(db_session, org2, region, name="Loc 2")
    cp = make_collection_point(db_session, org1, region, stock_location=loc1)
    item = make_item(db_session)
    _, lot, bal = make_receipt_and_balance(db_session, cp, loc1, item, quantity=30)
    db_session.commit()

    # Composite FK rejects mismatched (location_id, organization_id)
    bad_transfer = Transfer(
        origin_organization_id=org2.id,
        origin_location_id=loc1.id,
        destination_organization_id=org2.id,
        destination_location_id=loc2.id,
    )
    db_session.add(bad_transfer)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    # Same origin and destination rejected
    same_loc = Transfer(
        origin_organization_id=org1.id,
        origin_location_id=loc1.id,
        destination_organization_id=org1.id,
        destination_location_id=loc1.id,
    )
    db_session.add(same_loc)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    transfer = Transfer(
        origin_organization_id=org1.id,
        origin_location_id=loc1.id,
        destination_organization_id=org2.id,
        destination_location_id=loc2.id,
    )
    db_session.add(transfer)
    db_session.commit()

    # Line quantity bounds check: reserved <= requested
    bad_line = TransferLine(
        transfer_id=transfer.id,
        lot_id=lot.id,
        source_lot_balance_id=bal.id,
        requested_quantity=10,
        reserved_quantity=15,
    )
    db_session.add(bad_line)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    line = TransferLine(
        transfer_id=transfer.id,
        lot_id=lot.id,
        source_lot_balance_id=bal.id,
        requested_quantity=10,
    )
    db_session.add(line)
    db_session.commit()
    db_session.refresh(transfer)
    assert len(transfer.lines) == 1

    # Allocation positive check
    inc = make_incident(db_session, region, org=org1)
    need = make_verified_need(db_session, inc, region, item)
    mission = make_mission(db_session, inc, org1, region)
    bad_alloc = Allocation(
        mission_id=mission.id,
        need_id=need.id,
        lot_balance_id=bal.id,
        reserved_quantity=0,
    )
    db_session.add(bad_alloc)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()
