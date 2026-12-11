"""Offline device, public key, and certificate ORM models."""

from datetime import datetime
from typing import TYPE_CHECKING
import uuid

from sqlalchemy import Boolean, DateTime, ForeignKey, JSON, LargeBinary, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import DeviceStatus, DeviceType, KeyPurpose, sa_enum

if TYPE_CHECKING:
    from app.models.identity import User
    from app.models.organization import Organization


class Device(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Physical or logical device participating in GAITH offline communication.

    May exist anonymously without a registered user account.
    """

    __tablename__ = "devices"

    device_identifier: Mapped[str] = mapped_column(
        String(128),
        unique=True,
        index=True,
        nullable=False,
    )
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    organization_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    device_type: Mapped[DeviceType] = mapped_column(
        sa_enum(DeviceType, name="device_type"),
        default=DeviceType.OTHER,
        nullable=False,
    )
    display_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    status: Mapped[DeviceStatus] = mapped_column(
        sa_enum(DeviceStatus, name="device_status"),
        default=DeviceStatus.ACTIVE,
        index=True,
        nullable=False,
    )
    is_anonymous: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    user: Mapped["User | None"] = relationship(
        back_populates="devices",
        foreign_keys=[user_id],
    )
    organization: Mapped["Organization | None"] = relationship(
        foreign_keys=[organization_id],
    )
    keys: Mapped[list["CryptographicKey"]] = relationship(
        back_populates="device",
    )
    certificates: Mapped[list["DeviceCertificate"]] = relationship(
        back_populates="device",
    )


class CryptographicKey(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Public cryptographic key belonging to a device.

    Stores public key material only; private keys must never be persisted.
    Separates signing and encryption key purposes.
    """

    __tablename__ = "cryptographic_keys"

    device_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("devices.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    key_identifier: Mapped[str] = mapped_column(
        String(128),
        unique=True,
        index=True,
        nullable=False,
    )
    purpose: Mapped[KeyPurpose] = mapped_column(
        sa_enum(KeyPurpose, name="key_purpose"),
        index=True,
        nullable=False,
    )
    algorithm: Mapped[str] = mapped_column(String(64), nullable=False)
    public_key_bytes: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    valid_from: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    valid_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    is_revoked: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revocation_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)

    device: Mapped["Device"] = relationship(
        back_populates="keys",
        foreign_keys=[device_id],
    )


class DeviceCertificate(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Authorization certificate scoped to a device and optional organization.

    Explicitly separates transport/relay permissions from rescue/decryption
    authority.
    """

    __tablename__ = "device_certificates"

    device_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("devices.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    organization_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="RESTRICT"),
        index=True,
        nullable=True,
    )
    serial_number: Mapped[str] = mapped_column(
        String(128),
        unique=True,
        index=True,
        nullable=False,
    )
    issuer_name: Mapped[str] = mapped_column(String(255), nullable=False)
    issuer_key_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("cryptographic_keys.id", ondelete="SET NULL"),
        nullable=True,
    )
    subject_key_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("cryptographic_keys.id", ondelete="RESTRICT"),
        nullable=False,
    )
    can_transport_relay: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    can_decrypt_rescue: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    allowed_actions: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    valid_from: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    valid_until: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    is_revoked: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revocation_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)

    device: Mapped["Device"] = relationship(
        back_populates="certificates",
        foreign_keys=[device_id],
    )
    organization: Mapped["Organization | None"] = relationship(
        foreign_keys=[organization_id],
    )
    issuer_key: Mapped["CryptographicKey | None"] = relationship(
        foreign_keys=[issuer_key_id],
    )
    subject_key: Mapped["CryptographicKey"] = relationship(
        foreign_keys=[subject_key_id],
    )
