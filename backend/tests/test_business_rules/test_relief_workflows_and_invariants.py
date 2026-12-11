"""Business rule and accounting invariant tests aligned with GAITH architecture."""

from datetime import date, datetime, timedelta, timezone
import os
import uuid

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import BusinessRuleError, ConflictError
from app.models import (
    AuditEvent,
    Conflict,
    InventoryMovement,
    Lot,
    LotBalance,
    MessageEvent,
    Need,
    Pledge,
    PledgeGroup,
    RescueEvidence,
    StatusIntent,
)
from app.models.enums import (
    ConflictResolutionStatus,
    ConflictType,
    CustodyDisposition,
    ItemCondition,
    LotEligibilityStatus,
    MessageDisposition,
    MessageKind,
    MissionStatus,
    MissionType,
    NeedFulfillmentStatus,
    NeedPriority,
    NeedVerificationStatus,
    PledgeStatus,
    VerificationStatus,
)
from app.schemas import (
    AllocationCreate,
    AllocationCustodyDisposition,
    AllocationQuantityAction,
    AssignmentCreate,
    AssignmentRespond,
    ConflictDecision,
    DeliveryCreate,
    DeliveryLineConfirm,
    DeliveryLineCreate,
    DeliveryReview,
    LotUpdate,
    MissionActionRequest,
    NeedRevisionCreate,
    PublicPledgeCreate,
    ReceiptCreate,
    RescueEvidenceReview,
    TransferActionRequest,
    TransferCreate,
    TransferLineActionInput,
    TransferLineCreate,
)
from app.models.enums import AssignmentStatus, DeliveryReviewStatus
from app.services import (
    deliveries as delivery_service,
    donations as donation_service,
    inventory as inventory_service,
    missions as mission_service,
    needs as need_service,
    offline as offline_service,
    transfers as transfer_service,
    volunteers as volunteer_service,
)
from tests.factories import (
    make_collection_point,
    make_device_with_credential,
    make_incident,
    make_item,
    make_mission,
    make_qualified_volunteer,
    make_receipt_and_balance,
    make_region,
    make_sos_request_with_event,
    make_stock_location,
    make_user,
    make_verified_need,
    make_verified_org,
)


def test_architecture_donation_to_delivery_vertical_slice(db_session: Session) -> None:
    """Verify the 00-architecture.md 'Donation to delivery' 100-blanket scenario end to end."""
    region = make_region(db_session)
    org = make_verified_org(db_session, region=region)
    item = make_item(db_session, name="Blanket")
    loc = make_stock_location(db_session, org, region)
    cp = make_collection_point(db_session, org, region, stock_location=loc)
    inc = make_incident(db_session, region, org=org)
    vol, _, _ = make_qualified_volunteer(db_session, region)

    # 1. Verify need for 100 blankets, allocate 40 eligible units
    need = make_verified_need(db_session, inc, region, item, required_quantity=100)
    _, _, bal_40 = make_receipt_and_balance(db_session, cp, loc, item, quantity=40)
    mission = make_mission(db_session, inc, org, region)
    db_session.commit()

    alloc1 = inventory_service.reserve_allocation(
        db_session,
        mission.id,
        AllocationCreate(need_id=need.id, lot_balance_id=bal_40.id, quantity=40),
    )
    assert need_service.uncovered_quantity(db_session.get(Need, need.id)) == 60

    # 2. Donor sees aggregate shortage and pledges 60 units
    offers = donation_service.public_offers(db_session, region_id=region.id, item_id=item.id)
    assert len(offers) == 1
    assert offers[0].quantity_band == "50-199"
    pledged = donation_service.create_public_pledge(
        db_session,
        PublicPledgeCreate(
            offer_ref=offers[0].offer_ref,
            collection_point_id=cp.id,
            quantity=60,
        ),
    )
    assert pledged.accepted_quantity == 60
    assert need_service.uncovered_quantity(db_session.get(Need, need.id)) == 0

    # 3. Receive 50 physically -> reduces pledge to 10 remaining, allocates 50 to mission
    receipt = donation_service.process_receipt(
        db_session,
        ReceiptCreate(
            collection_point_id=cp.id,
            pledge_group_id=pledged.pledge_id,
            handoff_reference="HO-SLICE-50",
            item_id=item.id,
            received_quantity=50,
            batch_code="B-50",
        ),
    )
    assert receipt.unassigned_quantity == 0
    bal_50 = db_session.scalars(
        select(LotBalance).join(Lot, LotBalance.lot_id == Lot.id).where(Lot.source_receipt_id == receipt.id)
    ).one()
    alloc2 = inventory_service.reserve_allocation(
        db_session,
        mission.id,
        AllocationCreate(need_id=need.id, lot_balance_id=bal_50.id, quantity=50),
    )

    # 4. Remaining 10 pledge units expire -> 10 uncovered reopens
    pg = db_session.get(PledgeGroup, pledged.pledge_id)
    pg.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
    db_session.commit()

    expired_count = donation_service.expire_due_pledges(db_session)
    db_session.commit()
    assert expired_count == 1
    assert need_service.uncovered_quantity(db_session.get(Need, need.id)) == 10

    # 5. Assign qualified volunteer, accept, start mission, dispatch 90, report & confirm 90
    asgn = volunteer_service.offer_assignment(
        db_session, mission.id, AssignmentCreate(user_id=vol.id)
    )
    volunteer_service.respond_assignment(
        db_session,
        asgn.id,
        AssignmentRespond(expected_version=1, status=AssignmentStatus.ACCEPTED),
    )
    mission_service.perform_mission_action(
        db_session, mission.id, MissionActionRequest(action="start", expected_version=3)
    )
    inventory_service.dispatch_allocation(
        db_session, alloc1.id, AllocationQuantityAction(reason="Dispatch 40")
    )
    inventory_service.dispatch_allocation(
        db_session, alloc2.id, AllocationQuantityAction(reason="Dispatch 50")
    )

    dlv = delivery_service.create_delivery(
        db_session,
        mission.id,
        DeliveryCreate(
            assignment_id=asgn.id,
            client_observation_id="obs-slice-90",
            handoff_reference="HO-SLICE-90",
            evidence_type="signed_receipt",
            lines=[
                DeliveryLineCreate(allocation_id=alloc1.id, reported_quantity=40),
                DeliveryLineCreate(allocation_id=alloc2.id, reported_quantity=50),
            ],
        ),
    )
    verified = delivery_service.review_delivery(
        db_session,
        dlv.id,
        DeliveryReview(
            expected_version=1,
            review_status=DeliveryReviewStatus.VERIFIED,
            lines=[
                DeliveryLineConfirm(allocation_id=alloc1.id, quantity=40),
                DeliveryLineConfirm(allocation_id=alloc2.id, quantity=50),
            ],
            reason="Verified 90 handed off",
        ),
    )
    assert verified.review_status == DeliveryReviewStatus.VERIFIED

    final_need = db_session.get(Need, need.id)
    assert final_need.confirmed_quantity == 90
    assert final_need.allocated_quantity == 0
    assert final_need.pledged_quantity == 0
    assert final_need.fulfillment_status == NeedFulfillmentStatus.PARTIAL
    assert need_service.uncovered_quantity(final_need) == 10


def test_regression_reconciliation_hold_trigger_and_resolution(db_session: Session) -> None:
    """Verify reconciliation_hold blocks offers/allocations and clears when resolved."""
    region = make_region(db_session)
    org = make_verified_org(db_session, region=region)
    item = make_item(db_session)
    loc = make_stock_location(db_session, org, region)
    cp = make_collection_point(db_session, org, region, stock_location=loc)
    inc = make_incident(db_session, region, org=org)
    need = make_verified_need(db_session, inc, region, item, required_quantity=50)
    _, lot, bal = make_receipt_and_balance(db_session, cp, loc, item, quantity=40)
    mission = make_mission(db_session, inc, org, region)
    db_session.commit()

    alloc = inventory_service.reserve_allocation(
        db_session, mission.id, AllocationCreate(need_id=need.id, lot_balance_id=bal.id, quantity=30)
    )

    # Lowering target below allocated (20 < 30) triggers reconciliation_hold
    need_service.add_revision(
        db_session,
        need.id,
        NeedRevisionCreate(
            expected_version=1,
            target_quantity=20,
            priority=NeedPriority.URGENT,
            verification_status=NeedVerificationStatus.VERIFIED,
            rationale="Revised lower",
        ),
    )
    assert db_session.get(Need, need.id).reconciliation_hold is True
    assert donation_service.public_offers(db_session, region_id=region.id) == []

    # Releasing 10 units brings allocated (20) <= target (20) and clears reconciliation_hold
    inventory_service.release_allocation(
        db_session,
        alloc.id,
        AllocationQuantityAction(expected_version=1, quantity=10, reason="Align to revised target"),
    )
    assert db_session.get(Need, need.id).reconciliation_hold is False

    # Marking allocated lot DAMAGED puts need back on hold and auto-quarantines lot
    updated_lot = inventory_service.update_lot(
        db_session, lot.id, LotUpdate(condition=ItemCondition.DAMAGED)
    )
    assert updated_lot.eligibility_status == LotEligibilityStatus.QUARANTINED
    assert db_session.get(Need, need.id).reconciliation_hold is True

    # Cannot mark a damaged lot eligible
    with pytest.raises(BusinessRuleError) as exc_lot:
        inventory_service.update_lot(
            db_session, lot.id, LotUpdate(eligibility_status=LotEligibilityStatus.ELIGIBLE)
        )
    assert exc_lot.value.code == "LOT_INELIGIBLE_STATE"

    # Restoring condition & eligibility clears reconciliation_hold
    inventory_service.update_lot(
        db_session,
        lot.id,
        LotUpdate(condition=ItemCondition.GOOD, eligibility_status=LotEligibilityStatus.ELIGIBLE),
    )
    assert db_session.get(Need, need.id).reconciliation_hold is False


def test_regression_collection_point_capacity_and_suppression(db_session: Session) -> None:
    region = make_region(db_session)
    org = make_verified_org(db_session, region=region)
    item = make_item(db_session)
    loc = make_stock_location(db_session, org, region)
    cp = make_collection_point(db_session, org, region, stock_location=loc, max_capacity_units=25)
    inc = make_incident(db_session, region, org=org)

    # Small bucket (< 10 units) is suppressed from public offers
    need_small = make_verified_need(db_session, inc, region, item, required_quantity=8)
    db_session.commit()
    assert donation_service.public_offers(db_session, region_id=region.id) == []

    # Raising to 50 publishes offer, but pledge > cp.max_capacity_units (25) is rejected with 409
    need_service.add_revision(
        db_session,
        need_small.id,
        NeedRevisionCreate(
            expected_version=1,
            target_quantity=50,
            priority=NeedPriority.URGENT,
            verification_status=NeedVerificationStatus.VERIFIED,
            rationale="Larger demand",
        ),
    )
    offers = donation_service.public_offers(db_session, region_id=region.id)
    assert len(offers) == 1

    with pytest.raises(ConflictError) as exc_cap:
        donation_service.create_public_pledge(
            db_session,
            PublicPledgeCreate(
                offer_ref=offers[0].offer_ref,
                collection_point_id=cp.id,
                quantity=30,
            ),
        )
    assert exc_cap.value.code == "CAPACITY_EXCEEDED"

    # Public statistics suppresses counts < PUBLIC_MIN_COUNT (5)
    stats = donation_service.public_statistics(db_session)
    assert len(stats) == 1
    assert stats[0].verified_open is None


def test_transfer_discrepancy_reconcile_and_cancel_preserve_need_demand(db_session: Session) -> None:
    region = make_region(db_session)
    org1 = make_verified_org(db_session, region=region, name="Origin Org")
    org2 = make_verified_org(db_session, region=region, name="Dest Org")
    loc1 = make_stock_location(db_session, org1, region, name="Origin Hub")
    loc2 = make_stock_location(db_session, org2, region, name="Dest Hub")
    cp = make_collection_point(db_session, org1, region, stock_location=loc1)
    item = make_item(db_session)
    inc = make_incident(db_session, region, org=org1)
    need = make_verified_need(db_session, inc, region, item, required_quantity=50)
    _, _, bal1 = make_receipt_and_balance(db_session, cp, loc1, item, quantity=30)
    db_session.commit()

    tr = transfer_service.create_transfer(
        db_session,
        TransferCreate(
            destination_location_id=loc2.id,
            reason="Cross-org rebalance",
            lines=[TransferLineCreate(source_lot_balance_id=bal1.id, quantity=20)],
        ),
    )
    line_id = tr.lines[0].id

    transfer_service.perform_transfer_action(
        db_session, tr.id, TransferActionRequest(action="accept", expected_version=1, side="origin")
    )
    transfer_service.perform_transfer_action(
        db_session,
        tr.id,
        TransferActionRequest(action="accept", expected_version=2, side="destination"),
    )
    transfer_service.perform_transfer_action(
        db_session, tr.id, TransferActionRequest(action="reserve", expected_version=3)
    )
    transfer_service.perform_transfer_action(
        db_session, tr.id, TransferActionRequest(action="dispatch", expected_version=4)
    )

    # Short receipt (15 of 20) triggers DISCREPANCY
    tr_disc = transfer_service.perform_transfer_action(
        db_session,
        tr.id,
        TransferActionRequest(
            action="receive",
            expected_version=5,
            lines=[TransferLineActionInput(line_id=line_id, quantity=15)],
            reason="5 missing on arrival",
        ),
    )
    assert tr_disc.status.value == "discrepancy"

    # Reconcile 3 returned to origin + 2 lost -> closes transfer as RECEIVED
    tr_rec = transfer_service.perform_transfer_action(
        db_session,
        tr.id,
        TransferActionRequest(
            action="reconcile",
            expected_version=6,
            lines=[
                TransferLineActionInput(
                    line_id=line_id, quantity=3, disposition_type=CustodyDisposition.RETURNED
                ),
                TransferLineActionInput(
                    line_id=line_id, quantity=2, disposition_type=CustodyDisposition.LOST
                ),
            ],
            reason="3 returned to origin truck, 2 damaged in transit",
        ),
    )
    assert tr_rec.status.value == "received"
    assert db_session.get(LotBalance, bal1.id).on_hand == 13  # 30 - 20 + 3 returned
    # Transfers never satisfy need demand
    assert db_session.get(Need, need.id).confirmed_quantity == 0


def test_regression_volunteer_gates_mission_guards_and_delivery_dedup(db_session: Session) -> None:
    region = make_region(db_session)
    org = make_verified_org(db_session, region=region)
    inc = make_incident(db_session, region, org=org)
    item = make_item(db_session)
    loc = make_stock_location(db_session, org, region)
    cp = make_collection_point(db_session, org, region, stock_location=loc)
    _, _, bal = make_receipt_and_balance(db_session, cp, loc, item, quantity=20)
    need = make_verified_need(db_session, inc, region, item, required_quantity=20)
    mission = make_mission(db_session, inc, org, region, mission_type=MissionType.COMMODITY)

    # Unqualified volunteer (has availability, NO verified qualification)
    unqual_user, _, _ = make_qualified_volunteer(db_session, region, qualified=False, available=True)
    qual_user, _, _ = make_qualified_volunteer(db_session, region, qualified=True, available=True)
    db_session.commit()

    # Commodity mission in OPEN status cannot start without allocations/assignment
    with pytest.raises(ConflictError) as exc_no_alloc:
        mission_service.perform_mission_action(
            db_session, mission.id, MissionActionRequest(action="start", expected_version=1)
        )
    assert exc_no_alloc.value.code == "INVALID_STATE"

    # Unqualified volunteer rejected on assignment accept (regression)
    asgn_unqual = volunteer_service.offer_assignment(
        db_session, mission.id, AssignmentCreate(user_id=unqual_user.id)
    )
    with pytest.raises(BusinessRuleError) as exc_unqual:
        volunteer_service.respond_assignment(
            db_session,
            asgn_unqual.id,
            AssignmentRespond(expected_version=1, status=AssignmentStatus.ACCEPTED),
        )
    assert exc_unqual.value.code == "VOLUNTEER_UNQUALIFIED"

    # Qualified volunteer accepts and allocation reserves stock -> start succeeds
    asgn_qual = volunteer_service.offer_assignment(
        db_session, mission.id, AssignmentCreate(user_id=qual_user.id)
    )
    volunteer_service.respond_assignment(
        db_session,
        asgn_qual.id,
        AssignmentRespond(expected_version=1, status=AssignmentStatus.ACCEPTED),
    )
    alloc = inventory_service.reserve_allocation(
        db_session, mission.id, AllocationCreate(need_id=need.id, lot_balance_id=bal.id, quantity=10)
    )
    mission_service.perform_mission_action(
        db_session, mission.id, MissionActionRequest(action="start", expected_version=2)
    )
    inventory_service.dispatch_allocation(
        db_session, alloc.id, AllocationQuantityAction(reason="Out for delivery")
    )

    # Cannot complete mission while dispatched custody is outstanding
    with pytest.raises(ConflictError) as exc_cust:
        mission_service.perform_mission_action(
            db_session, mission.id, MissionActionRequest(action="complete", expected_version=3)
        )
    assert exc_cust.value.code == "OUTSTANDING_CUSTODY"

    # Duplicate client_observation_id rejected even when assignment_id/reported_by_id is NULL (regression)
    dlv = delivery_service.create_delivery(
        db_session,
        mission.id,
        DeliveryCreate(
            client_observation_id="obs-null-actor-1",
            handoff_reference="HO-NULL-1",
            evidence_type="photo_log",
            lines=[DeliveryLineCreate(allocation_id=alloc.id, reported_quantity=10)],
        ),
    )
    with pytest.raises(ConflictError) as exc_dup_obs:
        delivery_service.create_delivery(
            db_session,
            mission.id,
            DeliveryCreate(
                client_observation_id="obs-null-actor-1",
                handoff_reference="HO-NULL-2",
                evidence_type="photo_log",
                lines=[DeliveryLineCreate(allocation_id=alloc.id, reported_quantity=10)],
            ),
        )
    assert exc_dup_obs.value.code == "DUPLICATE_OBSERVATION"

    # Rejected delivery leaves need confirmed_quantity at 0 and custody intact
    delivery_service.review_delivery(
        db_session,
        dlv.id,
        DeliveryReview(
            expected_version=1,
            review_status=DeliveryReviewStatus.REJECTED,
            reason="Blurry evidence",
        ),
    )
    assert db_session.get(Need, need.id).confirmed_quantity == 0


def test_offline_rescue_evidence_and_conflict_do_not_mutate_stock(db_session: Session) -> None:
    region = make_region(db_session)
    org = make_verified_org(db_session, region=region)
    device, _ = make_device_with_credential(db_session, org, region)
    inc = make_incident(db_session, region, org=org)
    sos, evt = make_sos_request_with_event(db_session, incident=inc, region=region)

    ev = RescueEvidence(
        sos_request_id=sos.id,
        message_event_id=evt.event_id,
        rescue_device_id=device.id,
        operation_key="resc-op-unique",
        evidence_type="rescue_done",
    )
    conflict = Conflict(
        sos_request_id=sos.id,
        existing_event_id=evt.event_id,
        conflict_type=ConflictType.COMPETING_LOCAL_CLAIM,
    )
    db_session.add_all([ev, conflict])
    db_session.commit()

    # Duplicate rescue operation_key blocked at DB level
    db_session.add(
        RescueEvidence(
            sos_request_id=sos.id,
            message_event_id=evt.event_id,
            rescue_device_id=device.id,
            operation_key="resc-op-unique",
            evidence_type="rescue_done",
        )
    )
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    reviewed = offline_service.review_rescue_evidence(
        db_session, ev.id, RescueEvidenceReview(review_status=VerificationStatus.VERIFIED)
    )
    assert reviewed.review_status == VerificationStatus.VERIFIED
    # Reviewing local rescue evidence never creates InventoryMovement rows
    assert db_session.scalars(select(InventoryMovement)).all() == []

    decided = offline_service.decide_conflict(
        db_session,
        conflict.id,
        ConflictDecision(
            resolution_status=ConflictResolutionStatus.CONFIRMED,
            resolution_notes="Confirmed primary responder claim",
        ),
    )
    assert decided.resolution_status == ConflictResolutionStatus.CONFIRMED
    assert len(db_session.scalars(select(AuditEvent)).all()) >= 2
