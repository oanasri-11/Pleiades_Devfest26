"""Identity Pydantic v2 schemas: User, Role, and UserRole."""

from datetime import datetime
import uuid

from pydantic import BaseModel, EmailStr, Field

from app.schemas.common import ORMReadSchema, PhoneStr, TimestampedReadSchema


class UserBase(BaseModel):
    email: EmailStr | None = None
    phone: PhoneStr | None = None
    full_name: str = Field(min_length=1, max_length=200)


class UserCreate(UserBase):
    password: str | None = Field(default=None, min_length=8, max_length=128)


class UserUpdate(BaseModel):
    email: EmailStr | None = None
    phone: PhoneStr | None = None
    full_name: str | None = Field(default=None, min_length=1, max_length=200)
    is_active: bool | None = None


class UserRead(UserBase, TimestampedReadSchema):
    id: uuid.UUID
    is_active: bool
    is_verified: bool
    last_login_at: datetime | None = None


class RoleBase(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    description: str | None = Field(default=None, max_length=500)


class RoleCreate(RoleBase):
    pass


class RoleUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=64)
    description: str | None = Field(default=None, max_length=500)


class RoleRead(RoleBase, TimestampedReadSchema):
    id: uuid.UUID


class UserRoleCreate(BaseModel):
    user_id: uuid.UUID
    role_id: uuid.UUID
    assigned_by_id: uuid.UUID | None = None


class UserRoleRead(ORMReadSchema):
    user_id: uuid.UUID
    role_id: uuid.UUID
    assigned_by_id: uuid.UUID | None = None
    assigned_at: datetime
    role: RoleRead | None = None
