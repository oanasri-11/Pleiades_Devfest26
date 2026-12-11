"""Organization and scope-grant Pydantic v2 schemas."""

from datetime import datetime
import uuid

from pydantic import EmailStr, Field

from app.models.enums import (
    MembershipRole,
    MembershipStatus,
    OrganizationType,
    OrganizationVerificationStatus,
    ScopeResourceType,
)
from app.schemas.common import (
    ORMReadSchema,
    PhoneStr,
    RowVersionInt,
    StrictInputSchema,
    TimestampedReadSchema,
)


class OrganizationCreate(StrictInputSchema):
    name: str = Field(min_length=1, max_length=255)
    slug: str = Field(min_length=1, max_length=120, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    organization_type: OrganizationType
    contact_email: EmailStr | None = None
    contact_phone: PhoneStr | None = None
    description: str | None = Field(default=None, max_length=5000)
    primary_region_id: uuid.UUID | None = None


class OrganizationUpdate(StrictInputSchema):
    expected_version: RowVersionInt
    name: str | None = Field(default=None, min_length=1, max_length=255)
    organization_type: OrganizationType | None = None
    verification_status: OrganizationVerificationStatus | None = None
    is_active: bool | None = None
    contact_email: EmailStr | None = None
    contact_phone: PhoneStr | None = None
    description: str | None = Field(default=None, max_length=5000)
    primary_region_id: uuid.UUID | None = None


class OrganizationRead(TimestampedReadSchema):
    id: uuid.UUID
    name: str
    slug: str
    organization_type: OrganizationType
    verification_status: OrganizationVerificationStatus
    is_active: bool
    verified_at: datetime | None = None
    verified_by_id: uuid.UUID | None = None
    contact_email: EmailStr | None = None
    contact_phone: PhoneStr | None = None
    description: str | None = None
    primary_region_id: uuid.UUID | None = None
    row_version: RowVersionInt


class MembershipCreate(StrictInputSchema):
    user_id: uuid.UUID
    organization_id: uuid.UUID
    region_id: uuid.UUID
    org_role: MembershipRole = MembershipRole.MEMBER
    status: MembershipStatus = MembershipStatus.INVITED
    invited_by_id: uuid.UUID | None = None


class MembershipUpdate(StrictInputSchema):
    org_role: MembershipRole | None = None
    status: MembershipStatus | None = None
    joined_at: datetime | None = None


class MembershipRead(TimestampedReadSchema):
    id: uuid.UUID
    user_id: uuid.UUID
    organization_id: uuid.UUID
    region_id: uuid.UUID
    org_role: MembershipRole
    status: MembershipStatus
    joined_at: datetime | None = None
    invited_by_id: uuid.UUID | None = None


class ScopeGrantCreate(StrictInputSchema):
    subject_user_id: uuid.UUID
    resource_type: ScopeResourceType
    resource_id: uuid.UUID
    permission: str = Field(min_length=1, max_length=64)
    expires_at: datetime | None = None


class ScopeGrantRead(ORMReadSchema):
    id: uuid.UUID
    subject_user_id: uuid.UUID
    resource_type: ScopeResourceType
    resource_id: uuid.UUID
    permission: str
    granted_by_id: uuid.UUID | None = None
    expires_at: datetime | None = None
    revoked_at: datetime | None = None
    created_at: datetime
