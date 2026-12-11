"""Offline device, public key, and certificate Pydantic v2 schemas."""

from datetime import datetime
import uuid

from pydantic import BaseModel, Field

from app.models.enums import DeviceStatus, DeviceType, KeyPurpose
from app.schemas.common import BinaryPayload, TimestampedReadSchema


class DeviceBase(BaseModel):
    device_identifier: str = Field(min_length=1, max_length=128)
    user_id: uuid.UUID | None = None
    organization_id: uuid.UUID | None = None
    device_type: DeviceType = DeviceType.OTHER
    display_name: str | None = Field(default=None, max_length=120)
    is_anonymous: bool = True


class DeviceCreate(DeviceBase):
    pass


class DeviceUpdate(BaseModel):
    user_id: uuid.UUID | None = None
    organization_id: uuid.UUID | None = None
    display_name: str | None = Field(default=None, max_length=120)
    status: DeviceStatus | None = None
    is_anonymous: bool | None = None
    last_seen_at: datetime | None = None


class DeviceRead(DeviceBase, TimestampedReadSchema):
    id: uuid.UUID
    status: DeviceStatus
    last_seen_at: datetime | None = None


class CryptographicKeyBase(BaseModel):
    device_id: uuid.UUID
    key_identifier: str = Field(min_length=1, max_length=128)
    purpose: KeyPurpose
    algorithm: str = Field(min_length=1, max_length=64)
    public_key_bytes: BinaryPayload
    valid_from: datetime
    valid_until: datetime | None = None


class CryptographicKeyCreate(CryptographicKeyBase):
    pass


class CryptographicKeyUpdate(BaseModel):
    valid_until: datetime | None = None
    is_revoked: bool | None = None
    revoked_at: datetime | None = None
    revocation_reason: str | None = Field(default=None, max_length=255)


class CryptographicKeyRead(CryptographicKeyBase, TimestampedReadSchema):
    id: uuid.UUID
    is_revoked: bool
    revoked_at: datetime | None = None
    revocation_reason: str | None = None


class DeviceCertificateBase(BaseModel):
    device_id: uuid.UUID
    organization_id: uuid.UUID | None = None
    serial_number: str = Field(min_length=1, max_length=128)
    issuer_name: str = Field(min_length=1, max_length=255)
    issuer_key_id: uuid.UUID | None = None
    subject_key_id: uuid.UUID
    can_transport_relay: bool = False
    can_decrypt_rescue: bool = False
    allowed_actions: list[str] = Field(default_factory=list)
    valid_from: datetime
    valid_until: datetime


class DeviceCertificateCreate(DeviceCertificateBase):
    pass


class DeviceCertificateUpdate(BaseModel):
    is_revoked: bool | None = None
    revoked_at: datetime | None = None
    revocation_reason: str | None = Field(default=None, max_length=255)


class DeviceCertificateRead(DeviceCertificateBase, TimestampedReadSchema):
    id: uuid.UUID
    is_revoked: bool
    revoked_at: datetime | None = None
    revocation_reason: str | None = None
