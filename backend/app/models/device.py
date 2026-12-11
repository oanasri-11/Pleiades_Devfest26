"""Device identity and credential ORM models: DeviceIdentity and DeviceCredential."""

from datetime import datetime
from typing import TYPE_CHECKING
import uuid

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, JSON, LargeBinary, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import DeviceRole, KeyPurpose, sa_enum

if TYPE_CHECKING:
    from app.models.geography import Region
    from app.models.identity import User
    from app.models.organization import Organization


class DeviceIdentity(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Enrolled or anonymous device identity kept distinct from human accounts and memberships."""

    __tablename__ = "device_identities"

    device_identifier: Mapped[str] = mapped_column(
        String(128),
        unique=True,
        index=True,
        nullable=False,
    )
    enrollment_handle: Mapped[str | None] = mapped_column(
        String(128),
        unique=True,
        index=True,
        nullable=True,
    )
    device_role: Mapped[DeviceRole] = mapped_column(
        sa_enum(DeviceRole, name="device_role"),
        index=True,
        nullable=False,
    )
    organization_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="RESTRICT"),
        index=True,
        nullable=True,
    )
    region_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("regions.id", ondelete="RESTRICT"),
        index=True,
        nullable=True,
    )
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True, nullable=False)
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    organization: Mapped["Organization | None"] = relationship(
        foreign_keys=[organization_id],
    )
    region: Mapped["Region | None"] = relationship(
        foreign_keys=[region_id],
    )
    user: Mapped["User | None"] = relationship(
        back_populates="devices",
        foreign_keys=[user_id],
    )
    credentials: Mapped[list["DeviceCredential"]] = relationship(
        back_populates="device",
    )


class DeviceCredential(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Public key and scoped credential for a device (private keys are never stored)."""

    __tablename__ = "device_credentials"

    device_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("device_identities.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    key_id: Mapped[bytes] = mapped_column(LargeBinary(16), unique=True, nullable=False)
    purpose: Mapped[KeyPurpose] = mapped_column(
        sa_enum(KeyPurpose, name="device_key_purpose"),
        index=True,
        nullable=False,
    )
    algorithm: Mapped[str] = mapped_column(String(64), nullable=False)
    public_key_bytes: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    organization_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="RESTRICT"),
        index=True,
        nullable=True,
    )
    region_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("regions.id", ondelete="RESTRICT"),
        index=True,
        nullable=True,
    )
    allowed_actions: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    can_transport_relay: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    can_decrypt_rescue: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    directory_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    valid_from: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    valid_until: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    is_revoked: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revocation_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)

    device: Mapped["DeviceIdentity"] = relationship(
        back_populates="credentials",
        foreign_keys=[device_id],
    )
    organization: Mapped["Organization | None"] = relationship(
        foreign_keys=[organization_id],
    )
    region: Mapped["Region | None"] = relationship(
        foreign_keys=[region_id],
    )
