"""Identity Pydantic v2 schemas: User, Role, UserRole, and EnrollmentInvitation."""

from datetime import datetime
from typing import Literal
import uuid

from pydantic import EmailStr, Field

from app.models.enums import MembershipRole
from app.schemas.common import (
    ORMReadSchema,
    PhoneStr,
    RowVersionInt,
    StrictInputSchema,
    TimestampedReadSchema,
)


class UserCreate(StrictInputSchema):
    email: EmailStr
    phone: PhoneStr | None = None
    full_name: str = Field(min_length=1, max_length=200)
    password: str = Field(min_length=8, max_length=72)


class UserUpdate(StrictInputSchema):
    expected_version: RowVersionInt
    phone: PhoneStr | None = None
    full_name: str | None = Field(default=None, min_length=1, max_length=200)
    is_active: bool | None = None


class UserRead(TimestampedReadSchema):
    id: uuid.UUID
    email: EmailStr
    phone: PhoneStr | None = None
    full_name: str
    is_active: bool
    is_verified: bool
    last_login_at: datetime | None = None
    row_version: RowVersionInt


class RoleCreate(StrictInputSchema):
    name: str = Field(min_length=1, max_length=64)
    description: str | None = Field(default=None, max_length=500)


class RoleUpdate(StrictInputSchema):
    name: str | None = Field(default=None, min_length=1, max_length=64)
    description: str | None = Field(default=None, max_length=500)


class RoleRead(TimestampedReadSchema):
    id: uuid.UUID
    name: str
    description: str | None = None


class UserRoleCreate(StrictInputSchema):
    role_id: uuid.UUID


class UserRoleRead(ORMReadSchema):
    user_id: uuid.UUID
    role_id: uuid.UUID
    assigned_by_id: uuid.UUID | None = None
    assigned_at: datetime
    role: RoleRead | None = None


class EnrollmentInvitationCreate(StrictInputSchema):
    organization_id: uuid.UUID
    region_id: uuid.UUID | None = None
    email: EmailStr
    approved_global_role: str | None = Field(default=None, max_length=64)
    approved_org_role: MembershipRole
    expires_at: datetime


class EnrollmentInvitationRead(ORMReadSchema):
    id: uuid.UUID
    organization_id: uuid.UUID
    region_id: uuid.UUID | None = None
    email: EmailStr
    approved_global_role: str | None = None
    approved_org_role: MembershipRole
    expires_at: datetime
    consumed_at: datetime | None = None
    created_at: datetime


class EnrollmentInvitationCreated(EnrollmentInvitationRead):
    """Returned once upon invitation creation with the plaintext single-use token."""

    token: str


class EnrollRequest(StrictInputSchema):
    """Single-use invitation enrollment request matching POST /session/enroll."""

    token: str = Field(min_length=1, max_length=256)
    password: str = Field(min_length=8, max_length=72)
    full_name: str = Field(min_length=1, max_length=200)
    phone: PhoneStr | None = None


class LoginRequest(StrictInputSchema):
    """Email/password authentication request for POST /session/login."""

    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class LoginResponse(ORMReadSchema):
    """Authenticated bearer token session response."""

    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_at: datetime
    session_id: uuid.UUID
    user: UserRead
