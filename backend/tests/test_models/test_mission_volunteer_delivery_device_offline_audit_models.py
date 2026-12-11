"""Model and constraint tests for Mission, Volunteer, Delivery, Device, Offline, and Audit."""

from datetime import datetime, timedelta, timezone
import os
import uuid

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import (
    AuditEvent,
    Conflict,
    Delivery,
    DeliveryLine,
    EventRecipient,
    Feedback,
    IdempotencyRecord,
    MessageEvent,
    Mission,
    RescueEvidence,
    ServiceOutcome,
    StatusGrant,
    StatusIntent,
    SyncBatch,
    SyncBatchItem,
)
from app.models.enums import (
    ConflictType,
    DeviceRole,
    MessageDisposition,
    MessageKind,
    MissionStatus,
    MissionType,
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
    make_verified_need,
    make_verified_org,
)


def test_mission_service_scope_partial_unique_index(db_session: Session) -> None:
    region = make_region(db_session)
    org = make_verified_org(db_session, region=region)
    inc = make_incident(db_session, region, org=org)

    m1 = make_mission(
        db_session,
        inc,
        org,
        region,
        mission_type=MissionType.RESCUE,
        service_scope="sector-a-rescue",
    )
    db_session.commit()
    assert m1.status == MissionStatus.OPEN

    # Second active mission with identical (incident_id, emergency_service_scope) blocked
    m_dup = Mission(
        incident_id=inc.id,
        organization_id=org.id,
        region_id=region.id,
        title="Duplicate active service",
        mission_type=MissionType.RESCUE,
        emergency_service_scope="sector-a-rescue",
        status=MissionStatus.RESERVED,
    )
    db_session.add(m_dup)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    # Terminal mission does NOT block creating a new active one for same scope
    m1.status = MissionStatus.COMPLETED
    db_session.flush()
    m2 = make_mission(
        db_session,
        inc,
        org,
        region,
        mission_type=MissionType.RESCUE,
        service_scope="sector-a-rescue",
    )
    assert m2.id != m1.id

    outcome = ServiceOutcome(
        incident_id=inc.id,
        mission_id=m1.id,
        evidence_type="responder_log",
        reason="Rescued 2 people",
    )
    db_session.add(outcome)
    db_session.commit()


def test_volunteer_delivery_and_feedback_models(db_session: Session) -> None:
    region = make_region(db_session)
    org = make_verified_org(db_session, region=region)
    user, _, _ = make_qualified_volunteer(db_session, region)
    inc = make_incident(db_session, region, org=org)
    item = make_item(db_session)
    loc = make_stock_location(db_session, org, region)
    cp = make_collection_point(db_session, org, region, stock_location=loc)
    _, _, bal = make_receipt_and_balance(db_session, cp, loc, item, quantity=20)
    need = make_verified_need(db_session, inc, region, item, required_quantity=20)
    mission = make_mission(db_session, inc, org, region)

    from app.models import Allocation, Assignment

    assign = Assignment(mission_id=mission.id, user_id=user.id)
    alloc = Allocation(
        mission_id=mission.id,
        need_id=need.id,
        lot_balance_id=bal.id,
        reserved_quantity=10,
        dispatched_quantity=10,
    )
    db_session.add_all([assign, alloc])
    db_session.flush()

    delivery = Delivery(
        mission_id=mission.id,
        assignment_id=assign.id,
        reported_by_id=user.id,
        client_observation_id="obs-1",
        handoff_reference="DLV-1",
        evidence_type="signed_receipt",
    )
    db_session.add(delivery)
    db_session.flush()

    dline = DeliveryLine(delivery_id=delivery.id, allocation_id=alloc.id, reported_quantity=10)
    fb = Feedback(
        incident_id=inc.id,
        mission_id=mission.id,
        delivery_id=delivery.id,
        submitted_by_user_id=user.id,
        narrative="Restricted beneficiary feedback narrative",
    )
    db_session.add_all([dline, fb])
    db_session.commit()

    # Duplicate (mission_id, handoff_reference) blocked
    d_dup = Delivery(
        mission_id=mission.id,
        reported_by_id=user.id,
        client_observation_id="obs-2",
        handoff_reference="DLV-1",
        evidence_type="signed_receipt",
    )
    db_session.add(d_dup)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_offline_protocol_and_audit_constraints(db_session: Session) -> None:
    region = make_region(db_session)
    org = make_verified_org(db_session, region=region)
    device, cred = make_device_with_credential(db_session, org, region, role=DeviceRole.GATEWAY_AND_RESCUE)
    inc = make_incident(db_session, region, org=org)
    sos, evt = make_sos_request_with_event(db_session, incident=inc, region=region)
    db_session.commit()
    now = datetime.now(timezone.utc)

    # Duplicate (request_id, revision) for SOS/UPDATE/CANCEL blocked by partial unique index
    dup_rev_evt = MessageEvent(
        event_id=os.urandom(16),
        sos_request_uuid=sos.id,
        request_id=sos.request_id,
        kind=MessageKind.UPDATE,
        revision=1,
        digest=os.urandom(32),
        priority=1,
        issued_at=now,
        ttl_seconds=3600,
        hop_limit=4,
        signer_bytes=os.urandom(32),
        raw_packet=b"dup-rev",
        disposition=MessageDisposition.CONFLICT,
    )
    db_session.add(dup_rev_evt)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    # ALERT may have NULL request_id, while non-ALERT requires request_id
    alert_evt = MessageEvent(
        event_id=os.urandom(16),
        request_id=None,
        kind=MessageKind.ALERT,
        revision=0,
        digest=os.urandom(32),
        priority=2,
        issued_at=now,
        ttl_seconds=3600,
        hop_limit=4,
        signer_bytes=os.urandom(32),
        raw_packet=b"alert-packet",
        disposition=MessageDisposition.ACCEPTED,
    )
    db_session.add(alert_evt)
    db_session.commit()

    bad_sos = MessageEvent(
        event_id=os.urandom(16),
        request_id=None,
        kind=MessageKind.SOS,
        revision=1,
        digest=os.urandom(32),
        priority=2,
        issued_at=now,
        ttl_seconds=3600,
        hop_limit=4,
        signer_bytes=os.urandom(32),
        raw_packet=b"bad-sos",
        disposition=MessageDisposition.REJECTED,
    )
    db_session.add(bad_sos)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    # ACK requires issuer_id and issuer_seq
    bad_ack = MessageEvent(
        event_id=os.urandom(16),
        request_id=sos.request_id,
        kind=MessageKind.ACK,
        revision=1,
        issuer_id=None,
        issuer_seq=None,
        digest=os.urandom(32),
        priority=1,
        issued_at=now,
        ttl_seconds=3600,
        hop_limit=4,
        signer_bytes=os.urandom(32),
        raw_packet=b"bad-ack",
        disposition=MessageDisposition.REJECTED,
    )
    db_session.add(bad_ack)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    # EventRecipient, StatusIntent, StatusGrant, RescueEvidence, SyncBatch, SyncBatchItem, Conflict, AuditEvent, IdempotencyRecord
    rec = EventRecipient(
        message_event_id=evt.event_id,
        recipient_key_id=cred.key_id,
        sealed_key=os.urandom(80),
    )
    intent = StatusIntent(
        sos_request_id=sos.id,
        event_id=os.urandom(16),
        request_id=sos.request_id,
        stream_position=1,
        base_revision=1,
        issuer_id=os.urandom(16),
        issuer_seq=1,
        status_code=2,
        detail=0,
    )
    grant = StatusGrant(
        sos_request_id=sos.id,
        device_id=device.id,
        grant_hash="h" * 64,
        expires_at=now + timedelta(days=2),
    )
    ev = RescueEvidence(
        sos_request_id=sos.id,
        message_event_id=evt.event_id,
        rescue_device_id=device.id,
        operation_key="rescue-op-1",
        evidence_type="triage_note",
    )
    batch = SyncBatch(
        batch_id=uuid.uuid4(),
        gateway_device_id=device.id,
        item_count=1,
        accepted_count=1,
    )
    db_session.add_all([rec, intent, grant, ev, batch])
    db_session.flush()

    b_item = SyncBatchItem(
        sync_batch_id=batch.id,
        item_index=0,
        message_event_id=evt.event_id,
        disposition=MessageDisposition.ACCEPTED,
    )
    conflict = Conflict(
        sos_request_id=sos.id,
        existing_event_id=evt.event_id,
        conflict_type=ConflictType.REVISION_COLLISION,
    )
    audit = AuditEvent(
        operation_id=uuid.uuid4(),
        organization_id=org.id,
        action="offline.sync",
        change_code="SYNC_ACCEPTED",
        entity_domain="offline",
        entity_id=str(sos.id),
    )
    idem = IdempotencyRecord(
        principal_scope="org:1",
        action="test",
        idempotency_key="k1",
        request_digest="d" * 64,
        response_status=201,
    )
    db_session.add_all([b_item, conflict, audit, idem])
    db_session.commit()

    # RESTRICT prevents deleting SOSRequest that has MessageEvent/StatusIntent
    db_session.delete(sos)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()
