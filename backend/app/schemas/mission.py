"""Mission and service outcome Pydantic v2 schemas."""

from datetime import datetime
from typing import Literal
import uuid

from pydantic import Field, field_validator

from app.models.enums import (
    MissionStatus,
    MissionType,
    VerificationStatus,
    VolunteerAvailabilityStatus,
)
from app.schemas.common import (
    ORMReadSchema,
    RowVersionInt,
    StrictInputSchema,
    TimestampedReadSchema,
)


class MissionCreate(StrictInputSchema):
    incident_id: uuid.UUID
    organization_id: uuid.UUID
    region_id: uuid.UUID
    lead_user_id: uuid.UUID | None = None
    title: str = Field(min_length=1, max_length=255)
    code: str | None = Field(default=None, min_length=1, max_length=64)
    mission_type: MissionType
    emergency_service_scope: str | None = Field(default=None, min_length=1, max_length=120)
    status: MissionStatus = MissionStatus.OPEN
    deadline_at: datetime | None = None
    description: str | None = Field(default=None, max_length=10000)


class MissionUpdate(StrictInputSchema):
    expected_version: RowVersionInt
    title: str | None = Field(default=None, min_length=1, max_length=255)
    status: MissionStatus | None = None
    lead_user_id: uuid.UUID | None = None
    deadline_at: datetime | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    description: str | None = Field(default=None, max_length=10000)


class MissionActionRequest(StrictInputSchema):
    action: Literal["start", "complete", "fail", "cancel"]
    expected_version: RowVersionInt
    reason: str | None = Field(default=None, max_length=2000)


class MissionCandidateRead(ORMReadSchema):
    user_id: uuid.UUID
    availability_status: VolunteerAvailabilityStatus
    approx_region_id: uuid.UUID | None = None
    refreshed_at: datetime
    verified_qualification_count: int


class MissionRead(TimestampedReadSchema):
    id: uuid.UUID
    incident_id: uuid.UUID
    organization_id: uuid.UUID
    region_id: uuid.UUID
    lead_user_id: uuid.UUID | None = None
    title: str
    code: str | None = None
    mission_type: MissionType
    emergency_service_scope: str | None = None
    status: MissionStatus
    deadline_at: datetime | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    description: str | None = None
    row_version: RowVersionInt


class ServiceOutcomeCreate(StrictInputSchema):
    mission_id: uuid.UUID | None = None
    sos_request_id: uuid.UUID | None = None
    evidence_type: str = Field(min_length=1, max_length=64)
    evidence_ref: str | None = Field(default=None, max_length=255)
    reason: str | None = Field(default=None, max_length=2000)


class ServiceOutcomeReview(StrictInputSchema):
    review_status: VerificationStatus
    reason: str | None = Field(default=None, max_length=2000)

    @field_validator("review_status")
    @classmethod
    def validate_terminal_decision(cls, value: VerificationStatus) -> VerificationStatus:
        if value not in (VerificationStatus.VERIFIED, VerificationStatus.REJECTED):
            raise ValueError("review_status must be 'verified' or 'rejected'")
        return value


class ServiceOutcomeRead(TimestampedReadSchema):
    id: uuid.UUID
    incident_id: uuid.UUID
    mission_id: uuid.UUID | None = None
    sos_request_id: uuid.UUID | None = None
    confirmed_by_id: uuid.UUID | None = None
    evidence_type: str
    evidence_ref: str | None = None
    review_status: VerificationStatus
    reason: str | None = None
    confirmed_at: datetime
