"""Volunteer, qualification, availability, and assignment Pydantic v2 schemas."""

from datetime import date, datetime
from typing import Any
import uuid

from pydantic import Field, field_validator, model_validator

from app.models.enums import (
    AssignmentStatus,
    CredentialVerificationStatus,
    VolunteerAvailabilityStatus,
)
from app.schemas.common import (
    ORMReadSchema,
    RowVersionInt,
    StrictInputSchema,
    TimestampedReadSchema,
)


class SkillCreate(StrictInputSchema):
    code: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=120)
    category: str | None = Field(default=None, max_length=80)
    description: str | None = Field(default=None, max_length=2000)


class SkillUpdate(StrictInputSchema):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    category: str | None = Field(default=None, max_length=80)
    description: str | None = Field(default=None, max_length=2000)


class SkillRead(TimestampedReadSchema):
    id: uuid.UUID
    code: str
    name: str
    category: str | None = None
    description: str | None = None


class QualificationCreate(StrictInputSchema):
    user_id: uuid.UUID
    skill_id: uuid.UUID
    credential_title: str = Field(min_length=1, max_length=200)
    credential_number: str | None = Field(default=None, max_length=120)
    issuing_authority: str = Field(min_length=1, max_length=255)
    issued_at: date | None = None
    valid_from: date | None = None
    valid_until: date | None = None

    @model_validator(mode="after")
    def validate_validity_dates(self) -> "QualificationCreate":
        if (
            self.valid_from is not None
            and self.valid_until is not None
            and self.valid_until < self.valid_from
        ):
            raise ValueError("valid_until must not be earlier than valid_from")
        return self


class QualificationUpdate(StrictInputSchema):
    valid_until: date | None = None
    verification_status: CredentialVerificationStatus | None = None


class QualificationRead(TimestampedReadSchema):
    id: uuid.UUID
    user_id: uuid.UUID
    skill_id: uuid.UUID
    credential_title: str
    credential_number: str | None = None
    issuing_authority: str
    issued_at: date | None = None
    valid_from: date | None = None
    valid_until: date | None = None

    @model_validator(mode="after")
    def validate_validity_dates(self) -> "QualificationCreate":
        if (
            self.valid_from is not None
            and self.valid_until is not None
            and self.valid_until < self.valid_from
        ):
            raise ValueError("valid_until must not be earlier than valid_from")
        return self
    verification_status: CredentialVerificationStatus
    verified_by_id: uuid.UUID | None = None
    verified_at: datetime | None = None


class AvailabilityUpsert(StrictInputSchema):
    availability_status: VolunteerAvailabilityStatus = VolunteerAvailabilityStatus.AVAILABLE
    approx_region_id: uuid.UUID | None = None
    work_area_label: str | None = Field(default=None, max_length=200)
    has_transport: bool = False
    access_constraints: str | None = Field(default=None, max_length=2000)
    notes: str | None = Field(default=None, max_length=2000)


class AvailabilityRead(ORMReadSchema):
    user_id: uuid.UUID
    availability_status: VolunteerAvailabilityStatus
    approx_region_id: uuid.UUID | None = None
    work_area_label: str | None = None
    has_transport: bool
    access_constraints: str | None = None
    refreshed_at: datetime
    notes: str | None = None
    updated_at: datetime


class AssignmentCreate(StrictInputSchema):
    user_id: uuid.UUID
    role_in_mission: str | None = Field(default=None, max_length=100)
    notes: str | None = Field(default=None, max_length=2000)


class AssignmentRespond(StrictInputSchema):
    expected_version: RowVersionInt
    status: AssignmentStatus
    notes: str | None = Field(default=None, max_length=2000)

    @field_validator("status")
    @classmethod
    def validate_response_status(cls, value: AssignmentStatus) -> AssignmentStatus:
        if value not in (AssignmentStatus.ACCEPTED, AssignmentStatus.DECLINED):
            raise ValueError("status must be 'accepted' or 'declined'")
        return value


class AssignmentRevoke(StrictInputSchema):
    expected_version: RowVersionInt
    reason: str | None = Field(default=None, max_length=2000)


class AssignmentRead(TimestampedReadSchema):
    id: uuid.UUID
    mission_id: uuid.UUID
    user_id: uuid.UUID
    role_in_mission: str | None = None
    status: AssignmentStatus
    offered_by_id: uuid.UUID | None = None
    offered_at: datetime
    responded_at: datetime | None = None
    qualification_snapshot: dict[str, Any] | None = None
    row_version: RowVersionInt
    notes: str | None = None
