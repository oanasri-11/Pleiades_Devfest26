"""Device identity and credential Pydantic v2 schemas."""

from datetime import datetime
import uuid

from pydantic import Field, model_validator

from app.database.base import ensure_aware
from app.models.enums import DeviceRole, KeyPurpose
from app.schemas.common import (
    Base64UrlBytes,
    HexBytes16,
    StrictInputSchema,
    TimestampedReadSchema,
)


class DeviceIdentityCreate(StrictInputSchema):
    device_identifier: str = Field(min_length=1, max_length=128)
    enrollment_handle: str | None = Field(default=None, min_length=1, max_length=128)
    device_role: DeviceRole
    organization_id: uuid.UUID | None = None
    region_id: uuid.UUID | None = None
    user_id: uuid.UUID | None = None
    is_active: bool = True


class DeviceIdentityUpdate(StrictInputSchema):
    organization_id: uuid.UUID | None = None
    region_id: uuid.UUID | None = None
    user_id: uuid.UUID | None = None
    is_active: bool | None = None
    last_seen_at: datetime | None = None


class DeviceIdentityRead(TimestampedReadSchema):
    id: uuid.UUID
    device_identifier: str
    enrollment_handle: str | None = None
    device_role: DeviceRole
    organization_id: uuid.UUID | None = None
    region_id: uuid.UUID | None = None
    user_id: uuid.UUID | None = None
    is_active: bool
    last_seen_at: datetime | None = None


class DeviceCredentialCreate(StrictInputSchema):
    device_id: uuid.UUID
    key_id: HexBytes16
    purpose: KeyPurpose
    algorithm: str = Field(min_length=1, max_length=64)
    public_key_bytes: Base64UrlBytes = Field(min_length=32, max_length=32)
    organization_id: uuid.UUID | None = None
    region_id: uuid.UUID | None = None
    allowed_actions: list[str] = Field(default_factory=list)
    can_transport_relay: bool = False
    can_decrypt_rescue: bool = False
    directory_version: int = Field(default=1, ge=1)
    valid_from: datetime
    valid_until: datetime

    @model_validator(mode="after")
    def validate_validity_window(self) -> "DeviceCredentialCreate":
        if ensure_aware(self.valid_until) <= ensure_aware(self.valid_from):
            raise ValueError("valid_until must be after valid_from")
        return self


class DeviceCredentialRevoke(StrictInputSchema):
    is_revoked: bool = True
    revoked_at: datetime | None = None
    revocation_reason: str = Field(min_length=1, max_length=255)


class DeviceCredentialRead(TimestampedReadSchema):
    id: uuid.UUID
    device_id: uuid.UUID
    key_id: HexBytes16
    purpose: KeyPurpose
    algorithm: str
    public_key_bytes: Base64UrlBytes
    organization_id: uuid.UUID | None = None
    region_id: uuid.UUID | None = None
    allowed_actions: list[str]
    can_transport_relay: bool
    can_decrypt_rescue: bool
    directory_version: int
    valid_from: datetime
    valid_until: datetime
    is_revoked: bool
    revoked_at: datetime | None = None
    revocation_reason: str | None = None
