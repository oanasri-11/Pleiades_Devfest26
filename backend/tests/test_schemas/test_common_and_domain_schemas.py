"""Pydantic v2 schema validation, strict input, and sensitive field exclusion tests."""

from datetime import date, datetime, timedelta, timezone
import os
import uuid

import pytest
from pydantic import ValidationError

from app.models.enums import (
    AssignmentStatus,
    BeneficiaryType,
    ConflictResolutionStatus,
    CustodyDisposition,
    DeliveryReviewStatus,
    DeviceRole,
    IdentityLinkType,
    ItemCategory,
    KeyPurpose,
    NeedCategory,
    NeedPriority,
    NeedSubjectType,
    NeedVerificationStatus,
    ObserverType,
    OrganizationType,
    VerificationStatus,
)
from app.schemas import (
    AllocationCreate,
    AssessmentCreate,
    AssignmentRespond,
    BeneficiaryCreate,
    BeneficiarySummaryRead,
    BeneficiaryUpdate,
    ConflictDecision,
    DeliveryReview,
    DeviceCredentialCreate,
    DeviceIdentityRead,
    FeedbackRead,
    IdentityLinkCreate,
    MessageEventRead,
    NeedCreate,
    NeedRevisionCreate,
    OfflineBatchUpload,
    OrganizationCreate,
    PledgeGroupRead,
    PublicPledgeCreate,
    QualificationCreate,
    RegionCreate,
    ReportCreate,
    ReportOperationalRead,
    ReportReview,
    RescueEvidenceReview,
    ServiceOutcomeReview,
    StatusIntentRead,
    StockAdjustmentCreate,
    TransferCreate,
    TransferLineCreate,
    UserCreate,
    UserRead,
)
from tests.factories import (
    make_device_with_credential,
    make_incident,
    make_region,
    make_sos_request_with_event,
    make_user,
    make_verified_org,
)


def test_strict_extra_forbid_and_primitive_validation() -> None:
    # Unknown fields forbidden
    with pytest.raises(ValidationError):
        RegionCreate(name="Sector", level_type="sector", unknown_field="nope")

    with pytest.raises(ValidationError):
        OrganizationCreate(
            name="Org",
            slug="Invalid Slug!",  # slug regex fails
            organization_type=OrganizationType.NGO,
        )

    # Empty string rejected
    with pytest.raises(ValidationError):
        UserCreate(email="a@example.org", full_name="", password="valid-password-123")

    # Invalid UUID rejected
    with pytest.raises(ValidationError):
        NeedCreate(
            incident_id="not-a-uuid",
            region_id=uuid.uuid4(),
            subject_type=NeedSubjectType.INCIDENT,
            service_scope="rescue",
            category=NeedCategory.RESCUE,
        )


def test_regression_strict_base64url_and_hex_decoding() -> None:
    # Regression: non-base64url chars like '@@@=' must be rejected, not silently stripped
    with pytest.raises(ValidationError):
        OfflineBatchUpload(
            version=1,
            batch_id=uuid.uuid4(),
            items=[{"packet": "@@@="}],
        )

    with pytest.raises(ValidationError):
        DeviceCredentialCreate(
            device_id=uuid.uuid4(),
            key_id="00" * 15,  # wrong byte length (15 instead of 16)
            purpose=KeyPurpose.SIGNING,
            algorithm="Ed25519",
            public_key_bytes=b"\x01" * 32,
            valid_from=datetime.now(timezone.utc),
            valid_until=datetime.now(timezone.utc) + timedelta(days=1),
        )


def test_regression_date_and_datetime_range_validators() -> None:
    now = datetime.now(timezone.utc)

    # Mixed naive + aware datetimes and inverted window must raise ValidationError cleanly
    with pytest.raises(ValidationError):
        DeviceCredentialCreate(
            device_id=uuid.uuid4(),
            key_id="ab" * 16,
            purpose=KeyPurpose.SIGNING,
            algorithm="Ed25519",
            public_key_bytes=b"\x01" * 32,
            valid_from=now,
            valid_until=(now - timedelta(hours=1)).replace(tzinfo=None),
        )

    with pytest.raises(ValidationError):
        AssessmentCreate(
            region_id=uuid.uuid4(),
            observer_type=ObserverType.USER,
            observed_at=now,
            period_start=now,
            period_end=now - timedelta(minutes=5),
            summary="Inverted period",
        )

    with pytest.raises(ValidationError):
        QualificationCreate(
            user_id=uuid.uuid4(),
            skill_id=uuid.uuid4(),
            credential_title="EMT",
            issuing_authority="Board",
            valid_from=date.today(),
            valid_until=date.today() - timedelta(days=1),
        )


def test_domain_schema_business_validators() -> None:
    with pytest.raises(ValidationError):
        NeedCreate(
            incident_id=uuid.uuid4(),
            region_id=uuid.uuid4(),
            subject_type=NeedSubjectType.BENEFICIARY,
            subject_beneficiary_id=None,
            service_scope="medical",
            category=NeedCategory.MEDICAL,
        )

    with pytest.raises(ValidationError):
        NeedCreate(
            incident_id=uuid.uuid4(),
            region_id=uuid.uuid4(),
            subject_type=NeedSubjectType.INCIDENT,
            item_id=None,
            service_scope=None,
            category=NeedCategory.OTHER,
        )

    # NeedRevisionCreate requires target_quantity key (even if None)
    with pytest.raises(ValidationError):
        NeedRevisionCreate(
            expected_version=1,
            priority=NeedPriority.URGENT,
            verification_status=NeedVerificationStatus.VERIFIED,
            rationale="Missing target_quantity key",
        )
    nr = NeedRevisionCreate(
        expected_version=1,
        target_quantity=None,
        priority=NeedPriority.URGENT,
        verification_status=NeedVerificationStatus.VERIFIED,
        rationale="Service need verified",
    )
    assert nr.target_quantity is None

    # Terminal status validators
    with pytest.raises(ValidationError):
        ReportReview(expected_version=1, verification_status=VerificationStatus.REPORTED)
    with pytest.raises(ValidationError):
        ServiceOutcomeReview(review_status=VerificationStatus.REPORTED)
    with pytest.raises(ValidationError):
        RescueEvidenceReview(review_status=VerificationStatus.REPORTED)
    with pytest.raises(ValidationError):
        DeliveryReview(
            expected_version=1,
            review_status=DeliveryReviewStatus.REPORTED,
            reason="Invalid",
        )
    with pytest.raises(ValidationError):
        AssignmentRespond(expected_version=1, status=AssignmentStatus.OFFERED)
    with pytest.raises(ValidationError):
        ConflictDecision(
            resolution_status=ConflictResolutionStatus.OPEN,
            resolution_notes="Invalid",
        )

    # Stock adjustment non-zero and PublicPledge positive & bounded
    with pytest.raises(ValidationError):
        StockAdjustmentCreate(lot_balance_id=uuid.uuid4(), quantity_delta=0, reason="Zero")
    with pytest.raises(ValidationError):
        PublicPledgeCreate(offer_ref="abc", collection_point_id=uuid.uuid4(), quantity=0)
    with pytest.raises(ValidationError):
        PublicPledgeCreate(offer_ref="abc", collection_point_id=uuid.uuid4(), quantity=100001)

    # IdentityLink validators
    uid = uuid.uuid4()
    with pytest.raises(ValidationError):
        IdentityLinkCreate(
            source_beneficiary_id=uid,
            target_beneficiary_id=uid,
            link_type=IdentityLinkType.CANDIDATE,
            reason="Same",
        )
    with pytest.raises(ValidationError):
        IdentityLinkCreate(
            source_beneficiary_id=uuid.uuid4(),
            target_beneficiary_id=uuid.uuid4(),
            link_type=IdentityLinkType.REVERSAL,
            reverses_link_id=None,
            reason="Missing target",
        )


def test_partial_update_exclude_unset_and_sensitive_field_exclusion(db_session) -> None:
    upd = BeneficiaryUpdate(expected_version=1, full_name="Updated Name")
    dumped = upd.model_dump(exclude_unset=True, exclude={"expected_version"})
    assert dumped == {"full_name": "Updated Name"}

    region = make_region(db_session)
    org = make_verified_org(db_session, region=region)
    user = make_user(db_session)
    user_dump = UserRead.model_validate(user).model_dump()
    assert "password_hash" not in user_dump

    inc = make_incident(db_session, region, org=org)
    sos, evt = make_sos_request_with_event(db_session, incident=inc, region=region)
    msg_dump = MessageEventRead.model_validate(evt).model_dump()
    assert "raw_packet" not in msg_dump
    assert "recipients" not in msg_dump

    from app.models import Beneficiary, Feedback, PledgeGroup, Report, StatusIntent
    from app.models.enums import ReportSourceType

    ben = Beneficiary(
        beneficiary_type=BeneficiaryType.INDIVIDUAL,
        full_name="Secret Name",
        contact_phone="+213555000999",
        location_description="Exact Street 9",
        vulnerability_notes="Medical notes",
        qr_reference="QR-SECRET",
    )
    db_session.add(ben)
    db_session.flush()
    ben_dump = BeneficiarySummaryRead.model_validate(ben).model_dump()
    for secret in ("full_name", "contact_phone", "location_description", "vulnerability_notes", "qr_reference"):
        assert secret not in ben_dump

    rep = Report(
        incident_id=inc.id,
        region_id=region.id,
        source_type=ReportSourceType.FIELD_STAFF,
        reported_category=NeedCategory.FOOD,
        reported_urgency=NeedPriority.URGENT,
        location_text="Secret alley",
        notes="Private distress note",
        observed_at=datetime.now(timezone.utc),
    )
    db_session.add(rep)
    db_session.flush()
    rep_dump = ReportOperationalRead.model_validate(rep).model_dump()
    for restricted in ("location_text", "latitude", "longitude", "notes"):
        assert restricted not in rep_dump

    fb = Feedback(incident_id=inc.id, narrative="Restricted narrative")
    db_session.add(fb)
    db_session.flush()
    assert "narrative" not in FeedbackRead.model_validate(fb).model_dump()

    intent = StatusIntent(
        sos_request_id=sos.id,
        event_id=os.urandom(16),
        request_id=sos.request_id,
        stream_position=1,
        base_revision=1,
        issuer_id=os.urandom(16),
        issuer_seq=1,
        status_code=2,
        signed_packet=b"signed-bytes",
    )
    db_session.add(intent)
    db_session.flush()
    assert "signed_packet" not in StatusIntentRead.model_validate(intent).model_dump()
