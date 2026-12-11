"""Audit trail and command idempotency ORM models: AuditEvent and IdempotencyRecord."""

from datetime import datetime
from typing import TYPE_CHECKING, Any
import uuid

from sqlalchemy import DateTime, ForeignKey, Integer, JSON, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, UUIDPrimaryKeyMixin, utc_now

if TYPE_CHECKING:
    from app.models.device import DeviceIdentity
    from app.models.identity import User
    from app.models.organization import Organization


class AuditEvent(UUIDPrimaryKeyMixin, Base):
    """Append-only platform audit record carrying references and change codes only.

    Sensitive restricted details stay in their domain tables rather than audit logs.
    """

    __tablename__ = "audit_events"

    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    actor_device_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("device_identities.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    organization_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    operation_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), index=True, nullable=False)
    action: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    change_code: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    entity_domain: Mapped[str] = mapped_column(String(80), index=True, nullable=False)
    entity_id: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        index=True,
        nullable=False,
    )

    actor_user: Mapped["User | None"] = relationship(
        foreign_keys=[actor_user_id],
    )
    actor_device: Mapped["DeviceIdentity | None"] = relationship(
        foreign_keys=[actor_device_id],
    )
    organization: Mapped["Organization | None"] = relationship(
        foreign_keys=[organization_id],
    )


class IdempotencyRecord(UUIDPrimaryKeyMixin, Base):
    """Scoped HTTP command replay record storing request digest and committed effect."""

    __tablename__ = "idempotency_records"
    __table_args__ = (
        UniqueConstraint(
            "principal_scope",
            "action",
            "idempotency_key",
            name="uq_idempotency_scope_action_key",
        ),
    )

    principal_scope: Mapped[str] = mapped_column(String(128), nullable=False)
    action: Mapped[str] = mapped_column(String(120), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    request_digest: Mapped[str] = mapped_column(String(64), nullable=False)
    response_status: Mapped[int] = mapped_column(Integer, nullable=False)
    response_body: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )
    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        index=True,
        nullable=True,
    )
