"""Volunteer Pydantic v2 schemas."""

from datetime import date, datetime
import uuid

from pydantic import BaseModel, Field

from app.models.enums import (
    CredentialVerificationStatus,
    MissionAssignmentStatus,
    SkillProficiencyLevel,
    SkillVerificationStatus,
    VolunteerAvailabilityStatus,
)
from app.schemas.common import PhoneStr, TimestampedReadSchema


class VolunteerProfileBase(BaseModel):
    availability_status: VolunteerAvailabilityStatus = VolunteerAvailabilityStatus.AVAILABLE
    base_region_id: uuid.UUID | None = None
    emergency_contact_name: str | None = Field(default=None, max_length=200)
    emergency_contact_phone: PhoneStr | None = None
    has_transport: bool = False
    notes: str | None = Field(default=None, max_length=5000)


class VolunteerProfileCreate(VolunteerProfileBase):
    user_id: uuid.UUID


class VolunteerProfileUpdate(BaseModel):
    availability_status: VolunteerAvailabilityStatus | None = None
    base_region_id: uuid.UUID | None = None
    emergency_contact_name: str | None = Field(default=None, max_length=200)
    emergency_contact_phone: PhoneStr | None = None
    has_transport: bool | None = None
    notes: str | None = Field(default=None, max_length=5000)


class VolunteerProfileRead(VolunteerProfileBase, TimestampedReadSchema):
    user_id: uuid.UUID


class SkillBase(BaseModel):
    code: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=120)
    category: str | None = Field(default=None, max_length=80)
    description: str | None = Field(default=None, max_length=2000)


class SkillCreate(SkillBase):
    pass


class SkillUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    category: str | None = Field(default=None, max_length=80)
    description: str | None = Field(default=None, max_length=2000)


class SkillRead(SkillBase, TimestampedReadSchema):
    id: uuid.UUID


class VolunteerSkillBase(BaseModel):
    volunteer_user_id: uuid.UUID
    skill_id: uuid.UUID
    proficiency_level: SkillProficiencyLevel = SkillProficiencyLevel.INTERMEDIATE
    notes: str | None = Field(default=None, max_length=2000)


class VolunteerSkillCreate(VolunteerSkillBase):
    pass


class VolunteerSkillUpdate(BaseModel):
    proficiency_level: SkillProficiencyLevel | None = None
    verification_status: SkillVerificationStatus | None = None
    verified_by_id: uuid.UUID | None = None
    verified_at: datetime | None = None
    notes: str | None = Field(default=None, max_length=2000)


class VolunteerSkillRead(VolunteerSkillBase, TimestampedReadSchema):
    verification_status: SkillVerificationStatus
    verified_by_id: uuid.UUID | None = None
    verified_at: datetime | None = None


class CredentialBase(BaseModel):
    volunteer_user_id: uuid.UUID
    credential_type: str = Field(min_length=1, max_length=100)
    title: str = Field(min_length=1, max_length=200)
    credential_number: str | None = Field(default=None, max_length=120)
    issuing_authority: str = Field(min_length=1, max_length=255)
    issued_at: date | None = None
    expires_at: date | None = None


class CredentialCreate(CredentialBase):
    pass


class CredentialUpdate(BaseModel):
    expires_at: date | None = None
    verification_status: CredentialVerificationStatus | None = None
    verified_by_id: uuid.UUID | None = None
    verified_at: datetime | None = None


class CredentialRead(CredentialBase, TimestampedReadSchema):
    id: uuid.UUID
    verification_status: CredentialVerificationStatus
    verified_by_id: uuid.UUID | None = None
    verified_at: datetime | None = None


class MissionAssignmentBase(BaseModel):
    mission_id: uuid.UUID
    volunteer_user_id: uuid.UUID
    role_in_mission: str | None = Field(default=None, max_length=100)
    notes: str | None = Field(default=None, max_length=2000)


class MissionAssignmentCreate(MissionAssignmentBase):
    status: MissionAssignmentStatus = MissionAssignmentStatus.ASSIGNED
    assigned_by_id: uuid.UUID | None = None
    assigned_at: datetime | None = None


class MissionAssignmentUpdate(BaseModel):
    role_in_mission: str | None = Field(default=None, max_length=100)
    status: MissionAssignmentStatus | None = None
    accepted_at: datetime | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    notes: str | None = Field(default=None, max_length=2000)


class MissionAssignmentRead(MissionAssignmentBase, TimestampedReadSchema):
    id: uuid.UUID
    status: MissionAssignmentStatus
    assigned_by_id: uuid.UUID | None = None
    assigned_at: datetime
    accepted_at: datetime | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
