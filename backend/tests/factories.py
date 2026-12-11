"""Reusable synthetic test data factories for GAITH models and workflows."""

from datetime import date, datetime, timedelta, timezone
import os
import uuid

from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models import (
    Availability,
    CollectionPoint,
    DeviceCredential,
    DeviceIdentity,
    Incident,
    InventoryMovement,
    Item,
    Lot,
    LotBalance,
    Membership,
    MessageEvent,
    Mission,
    Need,
    Organization,
    Qualification,
    Region,
    Receipt,
    Role,
    ScopeGrant,
    Skill,
    SOSRequest,
    StockLocation,
    User,
    UserRole,
)
from app.models.enums import (
    CollectionPointStatus,
    CredentialVerificationStatus,
    DeviceRole,
    IncidentSeverity,
    InventoryMovementType,
    ItemCategory,
    ItemCondition,
    KeyPurpose,
    LotEligibilityStatus,
    MembershipRole,
    MembershipStatus,
    MessageDisposition,
    MessageKind,
    MissionType,
    NeedCategory,
    NeedFulfillmentStatus,
    NeedPriority,
    NeedSubjectType,
    NeedVerificationStatus,
    OrganizationType,
    OrganizationVerificationStatus,
    ScopeResourceType,
    SOSLifecycleStatus,
    VolunteerAvailabilityStatus,
)


def make_region(db: Session, *, name: str = "Synthetic Sector", code: str | None = None) -> Region:
    region = Region(
        name=name,
        code=code or f"REG-{uuid.uuid4().hex[:6]}",
        level_type="sector",
        timezone="UTC",
    )
    db.add(region)
    db.flush()
    return region


def make_verified_org(
    db: Session,
    *,
    region: Region | None = None,
    name: str = "Synthetic Relief Org",
    verified: bool = True,
) -> Organization:
    org = Organization(
        name=name,
        slug=f"org-{uuid.uuid4().hex[:8]}",
        organization_type=OrganizationType.NGO,
        verification_status=(
            OrganizationVerificationStatus.VERIFIED
            if verified
            else OrganizationVerificationStatus.PENDING
        ),
        is_active=True,
        primary_region_id=region.id if region else None,
    )
    db.add(org)
    db.flush()
    return org


def make_user(db: Session, *, email: str | None = None, is_active: bool = True) -> User:
    user = User(
        email=email or f"user-{uuid.uuid4().hex[:8]}@example.org",
        phone=f"+21355{uuid.uuid4().int % 10000000:07d}",
        full_name="Synthetic Staff",
        password_hash=hash_password("synthetic-pass-123"),
        is_active=is_active,
        is_verified=True,
    )
    db.add(user)
    db.flush()
    return user


def make_item(
    db: Session,
    *,
    name: str = "Synthetic Blanket",
    category: ItemCategory = ItemCategory.BLANKETS_SUPPLIES,
    unit: str = "unit",
) -> Item:
    item = Item(
        sku=f"SKU-{uuid.uuid4().hex[:8]}",
        name=name,
        category=category,
        canonical_unit=unit,
        is_active=True,
    )
    db.add(item)
    db.flush()
    return item


def make_stock_location(
    db: Session,
    org: Organization,
    region: Region,
    *,
    name: str = "Central Hub",
) -> StockLocation:
    loc = StockLocation(
        name=name,
        code=f"LOC-{uuid.uuid4().hex[:6]}",
        organization_id=org.id,
        region_id=region.id,
        is_active=True,
    )
    db.add(loc)
    db.flush()
    return loc


def make_collection_point(
    db: Session,
    org: Organization,
    region: Region,
    *,
    stock_location: StockLocation | None = None,
    max_capacity_units: int | None = None,
    is_verified: bool = True,
) -> CollectionPoint:
    cp = CollectionPoint(
        name=f"CP-{uuid.uuid4().hex[:6]}",
        organization_id=org.id,
        region_id=region.id,
        stock_location_id=stock_location.id if stock_location else None,
        public_address="Public Plaza 1",
        handling_instructions="Deliver 08:00-18:00 UTC",
        max_capacity_units=max_capacity_units,
        is_verified=is_verified,
        status=CollectionPointStatus.ACTIVE,
    )
    db.add(cp)
    db.flush()
    return cp


def make_incident(
    db: Session,
    region: Region,
    *,
    org: Organization | None = None,
    title: str = "Synthetic Incident",
) -> Incident:
    inc = Incident(
        title=title,
        code=f"INC-{uuid.uuid4().hex[:6]}",
        hazard_type="flood",
        severity=IncidentSeverity.HIGH,
        region_id=region.id,
        owner_organization_id=org.id if org else None,
        started_at=datetime.now(timezone.utc),
    )
    db.add(inc)
    db.flush()
    return inc


def make_verified_need(
    db: Session,
    incident: Incident,
    region: Region,
    item: Item | None = None,
    *,
    required_quantity: int | None = 100,
    priority: NeedPriority = NeedPriority.URGENT,
    verified: bool = True,
) -> Need:
    need = Need(
        incident_id=incident.id,
        region_id=region.id,
        subject_type=NeedSubjectType.INCIDENT,
        item_id=item.id if item else None,
        service_scope="rescue" if item is None else None,
        category=NeedCategory.BLANKETS_SUPPLIES if item else NeedCategory.RESCUE,
        priority=priority,
        verification_status=(
            NeedVerificationStatus.VERIFIED if verified else NeedVerificationStatus.REPORTED
        ),
        fulfillment_status=NeedFulfillmentStatus.OPEN,
        required_quantity=required_quantity,
    )
    db.add(need)
    db.flush()
    return need


def make_receipt_and_balance(
    db: Session,
    cp: CollectionPoint,
    location: StockLocation,
    item: Item,
    *,
    quantity: int = 50,
    expiry_date: date | None = None,
    eligibility: LotEligibilityStatus = LotEligibilityStatus.ELIGIBLE,
) -> tuple[Receipt, Lot, LotBalance]:
    now = datetime.now(timezone.utc)
    receipt = Receipt(
        collection_point_id=cp.id,
        handoff_reference=f"REF-{uuid.uuid4().hex[:8]}",
        item_id=item.id,
        received_quantity=quantity,
        unassigned_quantity=quantity,
        condition=ItemCondition.GOOD,
        received_at=now,
    )
    db.add(receipt)
    db.flush()

    lot = Lot(
        item_id=item.id,
        batch_code=f"BATCH-{uuid.uuid4().hex[:6]}",
        source_receipt_id=receipt.id,
        expiry_date=expiry_date,
        condition=ItemCondition.GOOD,
        eligibility_status=eligibility,
        received_at=now,
    )
    db.add(lot)
    db.flush()

    balance = LotBalance(
        lot_id=lot.id,
        location_id=location.id,
        organization_id=location.organization_id,
        on_hand=quantity,
        reserved=0,
    )
    db.add(balance)
    db.flush()

    db.add(
        InventoryMovement(
            lot_id=lot.id,
            location_id=location.id,
            movement_type=InventoryMovementType.RECEIPT,
            quantity=quantity,
            source_custody="donor",
            destination_custody=f"warehouse:{location.id}",
            operation_id=uuid.uuid4(),
            line_number=1,
            receipt_id=receipt.id,
            reason="Synthetic test stock receipt",
            occurred_at=now,
        )
    )
    db.flush()
    return receipt, lot, balance


def make_qualified_volunteer(
    db: Session,
    region: Region,
    *,
    qualified: bool = True,
    available: bool = True,
) -> tuple[User, Skill, Qualification | None]:
    user = make_user(db)
    skill = Skill(code=f"skill_{uuid.uuid4().hex[:6]}", name=f"Skill {uuid.uuid4().hex[:6]}")
    db.add(skill)
    db.flush()

    avail = Availability(
        user_id=user.id,
        availability_status=(
            VolunteerAvailabilityStatus.AVAILABLE
            if available
            else VolunteerAvailabilityStatus.UNAVAILABLE
        ),
        approx_region_id=region.id,
        refreshed_at=datetime.now(timezone.utc),
    )
    db.add(avail)

    qual = None
    if qualified:
        qual = Qualification(
            user_id=user.id,
            skill_id=skill.id,
            credential_title="Field Certification",
            issuing_authority="Synthetic Board",
            valid_from=date.today() - timedelta(days=30),
            valid_until=date.today() + timedelta(days=365),
            verification_status=CredentialVerificationStatus.VERIFIED,
        )
        db.add(qual)
    db.flush()
    return user, skill, qual


def make_mission(
    db: Session,
    incident: Incident,
    org: Organization,
    region: Region,
    *,
    mission_type: MissionType = MissionType.COMMODITY,
    service_scope: str | None = None,
) -> Mission:
    mission = Mission(
        incident_id=incident.id,
        organization_id=org.id,
        region_id=region.id,
        title="Synthetic Relief Mission",
        code=f"MSN-{uuid.uuid4().hex[:6]}",
        mission_type=mission_type,
        emergency_service_scope=service_scope,
    )
    db.add(mission)
    db.flush()
    return mission


def make_device_with_credential(
    db: Session,
    org: Organization,
    region: Region,
    *,
    role: DeviceRole = DeviceRole.RESCUE,
) -> tuple[DeviceIdentity, DeviceCredential]:
    now = datetime.now(timezone.utc)
    device = DeviceIdentity(
        device_identifier=f"dev-{uuid.uuid4().hex[:8]}",
        enrollment_handle=f"enr-{uuid.uuid4().hex[:8]}",
        device_role=role,
        organization_id=org.id,
        region_id=region.id,
        is_active=True,
    )
    db.add(device)
    db.flush()

    cred = DeviceCredential(
        device_id=device.id,
        key_id=os.urandom(16),
        purpose=KeyPurpose.SIGNING,
        algorithm="Ed25519",
        public_key_bytes=os.urandom(32),
        organization_id=org.id,
        region_id=region.id,
        allowed_actions=["ack", "rescue_evidence"],
        can_transport_relay=True,
        can_decrypt_rescue=True,
        valid_from=now - timedelta(days=1),
        valid_until=now + timedelta(days=30),
    )
    db.add(cred)
    db.flush()
    return device, cred


def make_sos_request_with_event(
    db: Session,
    *,
    incident: Incident | None = None,
    region: Region | None = None,
) -> tuple[SOSRequest, MessageEvent]:
    now = datetime.now(timezone.utc)
    req_id = os.urandom(16)
    sos = SOSRequest(
        request_id=req_id,
        origin_pubkey=os.urandom(32),
        incident_id=incident.id if incident else None,
        region_id=region.id if region else None,
        lifecycle_status=SOSLifecycleStatus.OPEN,
        first_originated_at=now,
        last_event_at=now,
    )
    db.add(sos)
    db.flush()

    evt = MessageEvent(
        event_id=os.urandom(16),
        sos_request_uuid=sos.id,
        request_id=req_id,
        kind=MessageKind.SOS,
        revision=1,
        digest=os.urandom(32),
        priority=2,
        issued_at=now,
        ttl_seconds=86400,
        hop_limit=4,
        signer_bytes=os.urandom(32),
        raw_packet=b"synthetic-opaque-cbor-packet",
        disposition=MessageDisposition.ACCEPTED,
    )
    db.add(evt)
    db.flush()
    return sos, evt


def make_role(db: Session, name: str, *, description: str | None = None) -> Role:
    role = db.query(Role).filter(Role.name == name).first()
    if role is None:
        role = Role(name=name, description=description or f"Global role {name}")
        db.add(role)
        db.flush()
    return role


def assign_global_role(db: Session, user: User, role_name: str) -> UserRole:
    role = make_role(db, role_name)
    ur = UserRole(user_id=user.id, role_id=role.id)
    db.add(ur)
    db.flush()
    return ur


def make_membership(
    db: Session,
    user: User,
    org: Organization,
    region: Region,
    *,
    role: MembershipRole = MembershipRole.OPERATOR,
    status: MembershipStatus = MembershipStatus.ACTIVE,
) -> Membership:
    mem = Membership(
        user_id=user.id,
        organization_id=org.id,
        region_id=region.id,
        org_role=role,
        status=status,
        joined_at=datetime.now(timezone.utc) if status == MembershipStatus.ACTIVE else None,
    )
    db.add(mem)
    db.flush()
    return mem


def make_scope_grant(
    db: Session,
    user: User,
    resource_type: ScopeResourceType,
    resource_id: uuid.UUID,
    permission: str,
    *,
    expires_at: datetime | None = None,
) -> ScopeGrant:
    grant = ScopeGrant(
        subject_user_id=user.id,
        resource_type=resource_type,
        resource_id=resource_id,
        permission=permission,
        expires_at=expires_at,
    )
    db.add(grant)
    db.flush()
    return grant


def login_headers(
    client,
    email: str,
    password: str = "synthetic-pass-123",
) -> dict[str, str]:
    res = client.post("/api/v1/session/login", json={"email": email, "password": password})
    assert res.status_code == 200, f"Login failed for {email}: {res.text}"
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def create_authed_user(
    db: Session,
    client,
    *,
    email: str | None = None,
    global_roles: tuple[str, ...] = (),
    memberships: tuple[tuple[Organization, Region, MembershipRole], ...] = (),
    is_active: bool = True,
) -> tuple[User, dict[str, str]]:
    user = make_user(db, email=email, is_active=is_active)
    for role_name in global_roles:
        assign_global_role(db, user, role_name)
    for org, region, role in memberships:
        make_membership(db, user, org, region, role=role)
    db.commit()
    headers = login_headers(client, user.email) if is_active else {}
    return user, headers
