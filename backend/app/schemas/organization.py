"""Organization Pydantic v2 schemas: Organization and Membership."""

from datetime import datetime
import uuid

from pydantic import BaseModel, EmailStr, Field

from app.models.enums import (
    MembershipRole,
    MembershipStatus,
    OrganizationType,
    OrganizationVerificationStatus,
)
from app.schemas.common import PhoneStr, TimestampedReadSchema


class OrganizationBase(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    slug: str = Field(min_length=1, max_length=120, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    organization_type: OrganizationType
    contact_email: EmailStr | None = None
    contact_phone: PhoneStr | None = None
    description: str | None = Field(default=None, max_length=5000)
    primary_region_id: uuid.UUID | None = None


class OrganizationCreate(OrganizationBase):
    pass


class OrganizationUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    organization_type: OrganizationType | None = None
    verification_status: OrganizationVerificationStatus | None = None
    contact_email: EmailStr | None = None
    contact_phone: PhoneStr | None = None
    description: str | None = Field(default=None, max_length=5000)
    primary_region_id: uuid.UUID | None = None


class OrganizationRead(OrganizationBase, TimestampedReadSchema):
    id: uuid.UUID
    verification_status: OrganizationVerificationStatus
    verified_at: datetime | None = None
    verified_by_id: uuid.UUID | None = None


class MembershipBase(BaseModel):
    user_id: uuid.UUID
    organization_id: uuid.UUID
    org_role: MembershipRole = MembershipRole.MEMBER


class MembershipCreate(MembershipBase):
    status: MembershipStatus = MembershipStatus.INVITED
    invited_by_id: uuid.UUID | None = None


class MembershipUpdate(BaseModel):
    org_role: MembershipRole | None = None
    status: MembershipStatus | None = None
    joined_at: datetime | None = None


class MembershipRead(MembershipBase, TimestampedReadSchema):
    id: uuid.UUID
    status: MembershipStatus
    joined_at: datetime | None = None
    invited_by_id: uuid.UUID | None = None
