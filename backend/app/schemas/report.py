"""Report Pydantic v2 schemas: Report and ReportIncidentLink."""

from datetime import datetime
import uuid

from pydantic import Field, field_validator

from app.models.enums import (
    NeedCategory,
    NeedPriority,
    ReportSourceType,
    SourceConfidence,
    VerificationStatus,
)
from app.schemas.common import (
    Latitude,
    Longitude,
    NonNegativeInt,
    ORMReadSchema,
    RowVersionInt,
    StrictInputSchema,
    TimestampedReadSchema,
)


class ReportCreate(StrictInputSchema):
    incident_id: uuid.UUID
    region_id: uuid.UUID
    beneficiary_id: uuid.UUID | None = None
    source_type: ReportSourceType
    reported_category: NeedCategory
    reported_urgency: NeedPriority
    reported_quantity: NonNegativeInt | None = None
    location_text: str | None = Field(default=None, max_length=200)
    latitude: Latitude | None = None
    longitude: Longitude | None = None
    location_accuracy_m: NonNegativeInt | None = None
    location_fix_at: datetime | None = None
    notes: str | None = Field(default=None, max_length=5000)
    source_confidence: SourceConfidence | None = None
    observed_at: datetime


class ReportReview(StrictInputSchema):
    expected_version: RowVersionInt
    verification_status: VerificationStatus
    review_reason: str | None = Field(default=None, max_length=2000)

    @field_validator("verification_status")
    @classmethod
    def validate_terminal_decision(cls, value: VerificationStatus) -> VerificationStatus:
        if value not in (VerificationStatus.VERIFIED, VerificationStatus.REJECTED):
            raise ValueError("verification_status must be 'verified' or 'rejected'")
        return value


class ReportOperationalRead(TimestampedReadSchema):
    """Operational report view without restricted site coordinates or personal notes."""

    id: uuid.UUID
    incident_id: uuid.UUID
    region_id: uuid.UUID
    beneficiary_id: uuid.UUID | None = None
    sos_request_id: uuid.UUID | None = None
    source_type: ReportSourceType
    submitted_by_user_id: uuid.UUID | None = None
    submitted_by_organization_id: uuid.UUID | None = None
    reported_category: NeedCategory
    reported_urgency: NeedPriority
    reported_quantity: NonNegativeInt | None = None
    source_confidence: SourceConfidence | None = None
    verification_status: VerificationStatus
    verified_by_id: uuid.UUID | None = None
    verified_at: datetime | None = None
    review_reason: str | None = None
    observed_at: datetime
    recorded_at: datetime
    row_version: RowVersionInt


class ReportRestrictedRead(ReportOperationalRead):
    """Restricted report view exposing exact site details for scoped responders/verifiers."""

    location_text: str | None = None
    latitude: Latitude | None = None
    longitude: Longitude | None = None
    location_accuracy_m: NonNegativeInt | None = None
    location_fix_at: datetime | None = None
    notes: str | None = None


class ReportIncidentLinkCreate(StrictInputSchema):
    new_incident_id: uuid.UUID
    reason: str | None = Field(default=None, max_length=2000)


class ReportIncidentLinkRead(ORMReadSchema):
    id: uuid.UUID
    report_id: uuid.UUID
    previous_incident_id: uuid.UUID | None = None
    new_incident_id: uuid.UUID
    linked_by_id: uuid.UUID | None = None
    reason: str | None = None
    linked_at: datetime
