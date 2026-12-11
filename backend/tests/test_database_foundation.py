"""Verification tests for GAITH database foundation, ORM models, migrations, and schemas."""

from collections.abc import Generator
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
import sys
import uuid

import pytest
from pydantic import ValidationError
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import settings
from app.database import Base, create_configured_engine, get_db
import app.models  # noqa: F401
from app.models import (
    Assessment,
    AuditEvent,
    CollectionPoint,
    Conflict,
    Credential,
    CryptographicKey,
    Delivery,
    DeliveryItem,
    Device,
    DeviceCertificate,
    DonationCampaign,
    DonationReceipt,
    EventRecipient,
    Household,
    HouseholdMember,
    IdentityLink,
    Incident,
    InventoryMovement,
    Item,
    Membership,
    MessageEvent,
    Mission,
    MissionAssignment,
    MissionNeed,
    Need,
    NeedEvent,
    Organization,
    Person,
    Pledge,
    Region,
    RelayReceipt,
    Reservation,
    Role,
    SOSRequest,
    Skill,
    StockLocation,
    StockLot,
    SyncBatch,
    SyncEvent,
    Tombstone,
    Transfer,
    TransferItem,
    Unit,
    User,
    UserRole,
    VolunteerProfile,
    VolunteerSkill,
)
from app.models.enums import (
    ConflictType,
    DeviceType,
    IncidentSeverity,
    InventoryMovementType,
    ItemCategory,
    KeyPurpose,
    MembershipRole,
    MessageEventType,
    MissionType,
    NeedCategory,
    NeedEventType,
    NeedPriority,
    ObserverType,
    OrganizationType,
    RelayReceiptState,
    SyncEventProcessingStatus,
    TombstoneReasonCode,
    UnitCategory,
)
from app.schemas import (
    CryptographicKeyRead,
    DeviceCertificateRead,
    IdentityLinkCreate,
    MessageEventCreate,
    MessageEventRead,
    NeedCreate,
    NeedRead,
    PersonRead,
    SOSRequestRead,
    TransferCreate,
    UserCreate,
    UserRead,
)

EXPECTED_DOMAIN_TABLES = {
    "users",
    "roles",
    "user_roles",
    "organizations",
    "memberships",
    "regions",
    "incidents",
    "assessments",
    "persons",
    "households",
    "household_members",
    "identity_links",
    "units",
    "needs",
    "need_events",
    "collection_points",
    "donation_campaigns",
    "pledges",
    "donation_receipts",
    "items",
    "stock_locations",
    "stock_lots",
    "inventory_movements",
    "reservations",
    "transfers",
    "transfer_items",
    "missions",
    "mission_needs",
    "volunteer_profiles",
    "skills",
    "volunteer_skills",
    "credentials",
    "mission_assignments",
    "deliveries",
    "delivery_items",
    "audit_events",
    "devices",
    "cryptographic_keys",
    "device_certificates",
    "sos_requests",
    "message_events",
    "event_recipients",
    "relay_receipts",
    "tombstones",
    "sync_batches",
    "sync_events",
    "conflicts",
}


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    """Provide an isolated in-memory SQLite session with foreign keys enabled."""
    engine = create_configured_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(
        bind=engine,
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,
    )
    session = TestingSession()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


def test_migrated_database_schema_and_constraints() -> None:
    """Confirm migrated gaith.db contains all expected tables, FKs, and unique constraints."""
    db_path = BACKEND_DIR / "gaith.db"
    assert db_path.exists(), f"Expected migrated database at {db_path}"

    engine = create_configured_engine(settings.resolved_database_url)
    try:
        inspector = inspect(engine)
        table_names = set(inspector.get_table_names())
        assert "alembic_version" in table_names
        assert EXPECTED_DOMAIN_TABLES.issubset(table_names)

        # Verify key foreign keys exist on migrated tables
        membership_fks = {fk["referred_table"] for fk in inspector.get_foreign_keys("memberships")}
        assert {"users", "organizations"}.issubset(membership_fks)

        message_event_fks = {
            fk["referred_table"] for fk in inspector.get_foreign_keys("message_events")
        }
        assert {"sos_requests", "devices", "cryptographic_keys"}.issubset(message_event_fks)

        # Verify important unique constraints / unique indexes
        role_uniques = {
            tuple(idx["column_names"])
            for idx in inspector.get_indexes("roles")
            if idx["unique"]
        }
        assert ("name",) in role_uniques

        membership_uniques = {
            tuple(uc["column_names"]) for uc in inspector.get_unique_constraints("memberships")
        }
        assert ("user_id", "organization_id") in membership_uniques

        cert_uniques = {
            tuple(idx["column_names"])
            for idx in inspector.get_indexes("device_certificates")
            if idx["unique"]
        }
        assert ("serial_number",) in cert_uniques

        event_uniques = {
            tuple(idx["column_names"])
            for idx in inspector.get_indexes("message_events")
            if idx["unique"]
        }
        assert ("event_id",) in event_uniques

        sync_uniques = {
            tuple(uc["column_names"]) for uc in inspector.get_unique_constraints("sync_events")
        }
        assert ("sync_batch_id", "external_event_id") in sync_uniques
    finally:
        engine.dispose()


def test_get_db_session_lifecycle() -> None:
    """Confirm get_db() opens and closes a working SQLAlchemy session."""
    gen = get_db()
    session = next(gen)
    try:
        fk_status = session.execute(text("PRAGMA foreign_keys")).scalar_one()
        assert fk_status == 1
        version = session.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
        assert isinstance(version, str) and len(version) > 0
    finally:
        gen.close()


def test_foreign_key_enforcement_and_check_constraints(db_session: Session) -> None:
    """Verify SQLite foreign-key enforcement and domain CHECK constraints."""
    now = datetime.now(timezone.utc)

    # Foreign key enforcement
    orphan_incident = Incident(
        title="Orphan Incident",
        incident_type="flood",
        severity=IncidentSeverity.HIGH,
        primary_region_id=uuid.uuid4(),
        started_at=now,
    )
    db_session.add(orphan_incident)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    # Check constraint: Need with is_quantity_known=False cannot specify quantity_needed
    region = Region(name="Synthetic Sector", code="SYN-01", level_type="sector")
    db_session.add(region)
    db_session.flush()

    invalid_need = Need(
        region_id=region.id,
        category=NeedCategory.WATER,
        title="Invalid Quantity Need",
        priority=NeedPriority.HIGH,
        is_quantity_known=False,
        quantity_needed=Decimal("10"),
    )
    db_session.add(invalid_need)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    # Check constraint: IdentityLink cannot link a person to themselves
    person = Person(full_name="Synthetic Beneficiary")
    db_session.add(person)
    db_session.flush()

    self_link = IdentityLink(source_person_id=person.id, target_person_id=person.id)
    db_session.add(self_link)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_end_to_end_synthetic_orm_and_pydantic_roundtrip(db_session: Session) -> None:
    """Persist synthetic records across all domains and validate Pydantic serialization."""
    now = datetime.now(timezone.utc)

    # A. Identity & Organizations
    user = User(
        email="coord.synthetic@example.org",
        phone="+213555000001",
        full_name="Synthetic Coordinator",
        password_hash="$2b$12$synthetic_hash_not_real",
    )
    role = Role(name="coordinator", description="Regional relief coordinator")
    region = Region(name="Sector Alpha", code="SEC-A", level_type="sector")
    db_session.add_all([user, role, region])
    db_session.flush()

    db_session.add(UserRole(user_id=user.id, role_id=role.id, assigned_by_id=user.id))
    org = Organization(
        name="Synthetic Relief Org",
        slug="synthetic-relief-org",
        organization_type=OrganizationType.NGO,
        primary_region_id=region.id,
    )
    db_session.add(org)
    db_session.flush()
    db_session.add(
        Membership(
            user_id=user.id,
            organization_id=org.id,
            org_role=MembershipRole.COORDINATOR,
        )
    )

    # B. Geography & Incidents
    incident = Incident(
        title="Synthetic Flood Response",
        code="INC-SYN-001",
        incident_type="flood",
        severity=IncidentSeverity.HIGH,
        primary_region_id=region.id,
        started_at=now,
        created_by_id=user.id,
    )
    db_session.add(incident)
    db_session.flush()

    assessment = Assessment(
        incident_id=incident.id,
        region_id=region.id,
        observer_type=ObserverType.USER,
        observer_user_id=user.id,
        observed_at=now,
        summary="Synthetic assessment summary.",
    )
    db_session.add(assessment)

    # C. Persons & Households (Person without User)
    person = Person(
        full_name="Anonymous Beneficiary A",
        primary_region_id=region.id,
        national_id_hash="synthetic_sha256_placeholder",
    )
    household = Household(label="Household Synthetic-1", region_id=region.id, declared_size=4)
    db_session.add_all([person, household])
    db_session.flush()
    db_session.add(HouseholdMember(household_id=household.id, person_id=person.id))

    # D. Needs & Units (Unknown quantity)
    unit = Unit(code="box", name="Box", symbol="box", category=UnitCategory.PACK)
    db_session.add(unit)
    db_session.flush()

    need = Need(
        region_id=region.id,
        incident_id=incident.id,
        unit_id=unit.id,
        category=NeedCategory.MEDICAL,
        title="Emergency First Aid Kits",
        priority=NeedPriority.CRITICAL,
        is_quantity_known=False,
        quantity_needed=None,
    )
    db_session.add(need)
    db_session.flush()
    db_session.add(
        NeedEvent(
            need_id=need.id,
            event_type=NeedEventType.CREATED,
            new_verification_status=need.verification_status,
            new_fulfillment_status=need.fulfillment_status,
            actor_user_id=user.id,
        )
    )

    # E & F. Donations & Inventory
    item = Item(sku="MED-KIT-01", name="First Aid Kit", category=ItemCategory.MEDICAL, default_unit_id=unit.id)
    stock_loc = StockLocation(name="Central Hub", code="HUB-01", region_id=region.id, organization_id=org.id)
    db_session.add_all([item, stock_loc])
    db_session.flush()

    cp = CollectionPoint(
        name="North Drop-off",
        organization_id=org.id,
        region_id=region.id,
        stock_location_id=stock_loc.id,
    )
    campaign = DonationCampaign(title="Medical Drive", organization_id=org.id, target_need_id=need.id)
    db_session.add_all([cp, campaign])
    db_session.flush()

    pledge = Pledge(
        campaign_id=campaign.id,
        need_id=need.id,
        collection_point_id=cp.id,
        is_anonymous=True,
        item_id=item.id,
        unit_id=unit.id,
        pledged_quantity=Decimal("50.0000"),
    )
    db_session.add(pledge)
    db_session.flush()

    receipt = DonationReceipt(
        pledge_id=pledge.id,
        collection_point_id=cp.id,
        is_anonymous=True,
        item_id=item.id,
        unit_id=unit.id,
        received_quantity=Decimal("20.0000"),
        received_by_id=user.id,
    )
    db_session.add(receipt)
    db_session.flush()

    lot = StockLot(
        item_id=item.id,
        stock_location_id=stock_loc.id,
        unit_id=unit.id,
        lot_number="LOT-SYN-01",
        source_receipt_id=receipt.id,
    )
    db_session.add(lot)
    db_session.flush()

    movement = InventoryMovement(
        stock_lot_id=lot.id,
        stock_location_id=stock_loc.id,
        movement_type=InventoryMovementType.RECEIPT,
        quantity_delta=Decimal("20.0000"),
        unit_id=unit.id,
        donation_receipt_id=receipt.id,
        recorded_by_id=user.id,
    )
    db_session.add(movement)

    # G. Missions & Volunteers
    mission = Mission(
        title="Sector Alpha Medical Dispatch",
        code="MSN-SYN-01",
        mission_type=MissionType.MEDICAL,
        organization_id=org.id,
        incident_id=incident.id,
        region_id=region.id,
        lead_user_id=user.id,
    )
    volunteer = VolunteerProfile(user_id=user.id, base_region_id=region.id)
    skill = Skill(code="first_aid", name="First Aid")
    db_session.add_all([mission, volunteer, skill])
    db_session.flush()

    db_session.add(MissionNeed(mission_id=mission.id, need_id=need.id, unit_id=unit.id, target_quantity=Decimal("20")))
    db_session.add(VolunteerSkill(volunteer_user_id=volunteer.user_id, skill_id=skill.id))
    db_session.add(
        Credential(
            volunteer_user_id=volunteer.user_id,
            credential_type="medical_license",
            title="Synthetic EMT Certificate",
            issuing_authority="Synthetic Medical Board",
        )
    )
    db_session.add(MissionAssignment(mission_id=mission.id, volunteer_user_id=volunteer.user_id))
    db_session.add(
        Reservation(
            stock_lot_id=lot.id,
            need_id=need.id,
            mission_id=mission.id,
            unit_id=unit.id,
            reserved_quantity=Decimal("10.0000"),
        )
    )

    hub_b = StockLocation(name="Field Depot B", code="HUB-02", region_id=region.id, organization_id=org.id)
    db_session.add(hub_b)
    db_session.flush()
    transfer = Transfer(source_location_id=stock_loc.id, destination_location_id=hub_b.id)
    db_session.add(transfer)
    db_session.flush()
    db_session.add(
        TransferItem(
            transfer_id=transfer.id,
            item_id=item.id,
            source_stock_lot_id=lot.id,
            unit_id=unit.id,
            requested_quantity=Decimal("5.0000"),
        )
    )

    # H. Deliveries & Audit
    delivery = Delivery(mission_id=mission.id, household_id=household.id, need_id=need.id, region_id=region.id)
    db_session.add(delivery)
    db_session.flush()
    db_session.add(
        DeliveryItem(
            delivery_id=delivery.id,
            item_id=item.id,
            stock_lot_id=lot.id,
            unit_id=unit.id,
            quantity=Decimal("2.0000"),
        )
    )
    db_session.add(
        AuditEvent(
            actor_user_id=user.id,
            organization_id=org.id,
            action="delivery.created",
            entity_domain="delivery",
            entity_id=str(delivery.id),
        )
    )

    # I. Offline GAITH Communication (anonymous device + public keys + encrypted binary payload)
    anon_device = Device(device_identifier="dev-anon-001", device_type=DeviceType.MOBILE_ANDROID, is_anonymous=True)
    rescue_device = Device(device_identifier="dev-rescue-001", device_type=DeviceType.FIELD_TERMINAL, is_anonymous=False, organization_id=org.id)
    db_session.add_all([anon_device, rescue_device])
    db_session.flush()

    sign_key = CryptographicKey(
        device_id=anon_device.id,
        key_identifier="key-sign-001",
        purpose=KeyPurpose.SIGNING,
        algorithm="Ed25519",
        public_key_bytes=b"\x01\x02\x03\x04public_sign_key",
        valid_from=now,
    )
    enc_key = CryptographicKey(
        device_id=rescue_device.id,
        key_identifier="key-enc-001",
        purpose=KeyPurpose.ENCRYPTION,
        algorithm="X25519",
        public_key_bytes=b"\x05\x06\x07\x08public_enc_key",
        valid_from=now,
    )
    db_session.add_all([sign_key, enc_key])
    db_session.flush()

    cert = DeviceCertificate(
        device_id=rescue_device.id,
        organization_id=org.id,
        serial_number="CERT-SYN-0001",
        issuer_name="GAITH Synthetic Root",
        subject_key_id=enc_key.id,
        can_transport_relay=True,
        can_decrypt_rescue=True,
        allowed_actions=["relay", "rescue_decrypt"],
        valid_from=now,
        valid_until=now,
    )
    sos = SOSRequest(
        request_key="sos-syn-0001",
        origin_device_id=anon_device.id,
        first_originated_at=now,
        last_event_at=now,
    )
    db_session.add_all([cert, sos])
    db_session.flush()

    msg = MessageEvent(
        event_id="evt-syn-0001",
        sos_request_id=sos.id,
        event_type=MessageEventType.SOS_CREATE,
        revision=1,
        issuer_device_id=anon_device.id,
        signing_key_id=sign_key.id,
        protocol_version="1.0",
        encrypted_payload=b"\xaa\xbb\xcc\xffciphertext",
        payload_nonce=b"\x11\x22\x33\x44",
        signature=b"\xde\xad\xbe\xef",
        originated_at=now,
    )
    db_session.add(msg)
    db_session.flush()

    db_session.add(
        EventRecipient(
            message_event_id=msg.id,
            recipient_key_id=enc_key.id,
            encrypted_key_envelope=b"\x99\x88\x77\x66",
            key_wrap_algorithm="X25519-HKDF-AESGCM",
        )
    )
    db_session.add(
        RelayReceipt(
            message_event_id=msg.id,
            relay_device_id=rescue_device.id,
            receipt_state=RelayReceiptState.GATEWAY_QUEUED,
            hop_count=2,
            recorded_at=now,
        )
    )
    batch = SyncBatch(gateway_device_id=rescue_device.id, batch_reference="BATCH-SYN-001", total_events=1, accepted_events=1)
    db_session.add(batch)
    db_session.flush()

    sync_evt = SyncEvent(
        sync_batch_id=batch.id,
        external_event_id="evt-syn-0001",
        message_event_id=msg.id,
        processing_status=SyncEventProcessingStatus.ACCEPTED,
    )
    db_session.add(sync_evt)
    db_session.flush()

    db_session.add(
        Tombstone(
            sos_request_id=sos.id,
            terminal_event_id=msg.id,
            authorized_by_device_id=rescue_device.id,
            authorized_by_certificate_id=cert.id,
            terminal_revision=1,
            reason_code=TombstoneReasonCode.RESCUED,
            terminated_at=now,
        )
    )
    db_session.add(
        Conflict(
            sos_request_id=sos.id,
            existing_event_id=msg.id,
            sync_event_id=sync_evt.id,
            conflict_type=ConflictType.REVISION_DIVERGENCE,
        )
    )
    db_session.commit()

    # Validate Pydantic Read serialization & internal field exclusion
    user_read = UserRead.model_validate(user)
    assert "password_hash" not in user_read.model_dump()
    assert user_read.email == "coord.synthetic@example.org"

    person_read = PersonRead.model_validate(person)
    assert "national_id_hash" not in person_read.model_dump()

    need_read = NeedRead.model_validate(need)
    assert need_read.is_quantity_known is False
    assert need_read.quantity_needed is None

    key_read = CryptographicKeyRead.model_validate(sign_key)
    assert key_read.public_key_bytes == b"\x01\x02\x03\x04public_sign_key"
    assert isinstance(key_read.model_dump(mode="json")["public_key_bytes"], str)

    cert_read = DeviceCertificateRead.model_validate(cert)
    assert cert_read.can_transport_relay is True
    assert cert_read.can_decrypt_rescue is True

    sos_read = SOSRequestRead.model_validate(sos)
    assert sos_read.request_key == "sos-syn-0001"

    msg_read = MessageEventRead.model_validate(msg)
    assert msg_read.encrypted_payload == b"\xaa\xbb\xcc\xffciphertext"
    assert len(msg_read.recipients) == 1
    assert isinstance(msg_read.model_dump_json(), str)


def test_pydantic_schema_input_validation() -> None:
    """Verify Pydantic input schema validators enforce domain rules."""
    # Valid UserCreate
    uc = UserCreate(email="helper@example.org", full_name="Helper", password="synthetic-password-123")
    assert uc.email == "helper@example.org"

    # NeedCreate requires scope
    with pytest.raises(ValidationError):
        NeedCreate(category=NeedCategory.FOOD, title="Missing Scope")

    # NeedCreate enforces quantity consistency
    with pytest.raises(ValidationError):
        NeedCreate(
            region_id=uuid.uuid4(),
            category=NeedCategory.FOOD,
            title="Known without qty",
            is_quantity_known=True,
            quantity_needed=None,
        )

    # IdentityLinkCreate rejects identical person IDs
    same_id = uuid.uuid4()
    with pytest.raises(ValidationError):
        IdentityLinkCreate(source_person_id=same_id, target_person_id=same_id)

    # TransferCreate rejects identical locations
    with pytest.raises(ValidationError):
        TransferCreate(source_location_id=same_id, destination_location_id=same_id)

    # MessageEventCreate accepts base64-encoded ciphertext and signature
    evt = MessageEventCreate(
        event_id="evt-json-1",
        sos_request_id=uuid.uuid4(),
        event_type=MessageEventType.SOS_CREATE,
        revision=1,
        issuer_device_id=uuid.uuid4(),
        signing_key_id=uuid.uuid4(),
        protocol_version="1.0",
        encrypted_payload="AQIDBA==",
        signature="AQIDBA==",
        originated_at=datetime.now(timezone.utc),
    )
    assert evt.encrypted_payload == b"\x01\x02\x03\x04"
