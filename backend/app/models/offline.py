"""Offline GAITH communication and synchronization ORM models."""

from datetime import datetime
from typing import TYPE_CHECKING, Any
import uuid

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    JSON,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, utc_now
from app.models.enums import (
    ConflictResolutionStatus,
    ConflictType,
    MessageEventType,
    RelayReceiptState,
    SOSLifecycleStatus,
    SyncBatchStatus,
    SyncEventProcessingStatus,
    TombstoneReasonCode,
    sa_enum,
)

if TYPE_CHECKING:
    from app.models.beneficiary import Household
    from app.models.device import CryptographicKey, Device, DeviceCertificate
    from app.models.geography import Incident, Region
    from app.models.identity import User


class SOSRequest(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Logical SOS request lifecycle separated from individual transport events.

    Can originate from an anonymous device without a household or user account.
    """

    __tablename__ = "sos_requests"
    __table_args__ = (
        CheckConstraint("current_revision >= 1", name="sos_request_revision_positive"),
    )

    request_key: Mapped[str] = mapped_column(String(128), unique=True, index=True, nullable=False)
    origin_device_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("devices.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    household_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("households.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    region_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("regions.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    incident_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("incidents.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    lifecycle_status: Mapped[SOSLifecycleStatus] = mapped_column(
        sa_enum(SOSLifecycleStatus, name="sos_lifecycle_status"),
        default=SOSLifecycleStatus.OPEN,
        index=True,
        nullable=False,
    )
    current_revision: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    origin_metadata: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    first_originated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        index=True,
        nullable=False,
    )
    last_event_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    origin_device: Mapped["Device"] = relationship(
        foreign_keys=[origin_device_id],
    )
    household: Mapped["Household | None"] = relationship(
        foreign_keys=[household_id],
    )
    region: Mapped["Region | None"] = relationship(
        foreign_keys=[region_id],
    )
    incident: Mapped["Incident | None"] = relationship(
        foreign_keys=[incident_id],
    )
    events: Mapped[list["MessageEvent"]] = relationship(
        back_populates="sos_request",
        order_by="MessageEvent.revision",
    )
    tombstone: Mapped["Tombstone | None"] = relationship(
        back_populates="sos_request",
        uselist=False,
    )
    conflicts: Mapped[list["Conflict"]] = relationship(
        back_populates="sos_request",
    )


class MessageEvent(UUIDPrimaryKeyMixin, Base):
    """Immutable encrypted message event within the offline GAITH protocol.

    Sensitive SOS payloads are stored exclusively as binary ciphertext alongside
    cryptographic signatures; plaintext sensitive SOS data is never stored here.
    """

    __tablename__ = "message_events"
    __table_args__ = (
        CheckConstraint("revision >= 1", name="message_event_revision_positive"),
        UniqueConstraint(
            "sos_request_id",
            "revision",
            "issuer_device_id",
            name="uq_message_event_req_rev_issuer",
        ),
    )

    event_id: Mapped[str] = mapped_column(String(128), unique=True, index=True, nullable=False)
    sos_request_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("sos_requests.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    event_type: Mapped[MessageEventType] = mapped_column(
        sa_enum(MessageEventType, name="message_event_type"),
        index=True,
        nullable=False,
    )
    revision: Mapped[int] = mapped_column(Integer, nullable=False)
    issuer_device_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("devices.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    signing_key_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("cryptographic_keys.id", ondelete="RESTRICT"),
        nullable=False,
    )
    protocol_version: Mapped[str] = mapped_column(String(32), nullable=False)
    encrypted_payload: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    payload_nonce: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)
    signature: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    originated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        index=True,
        nullable=False,
    )
    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    sos_request: Mapped["SOSRequest"] = relationship(
        back_populates="events",
        foreign_keys=[sos_request_id],
    )
    issuer_device: Mapped["Device"] = relationship(
        foreign_keys=[issuer_device_id],
    )
    signing_key: Mapped["CryptographicKey"] = relationship(
        foreign_keys=[signing_key_id],
    )
    recipients: Mapped[list["EventRecipient"]] = relationship(
        back_populates="message_event",
    )
    relay_receipts: Mapped[list["RelayReceipt"]] = relationship(
        back_populates="message_event",
    )


class EventRecipient(Base):
    """Association entity linking an encrypted MessageEvent to each intended recipient key."""

    __tablename__ = "event_recipients"

    message_event_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("message_events.id", ondelete="RESTRICT"),
        primary_key=True,
    )
    recipient_key_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("cryptographic_keys.id", ondelete="RESTRICT"),
        primary_key=True,
    )
    encrypted_key_envelope: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    key_wrap_algorithm: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    message_event: Mapped["MessageEvent"] = relationship(
        back_populates="recipients",
        foreign_keys=[message_event_id],
    )
    recipient_key: Mapped["CryptographicKey"] = relationship(
        foreign_keys=[recipient_key_id],
    )


class RelayReceipt(UUIDPrimaryKeyMixin, Base):
    """Transport custody/relay receipt for a MessageEvent.

    Proves only the specific transport hop/state recorded and must not be
    treated as proof of physical rescue.
    """

    __tablename__ = "relay_receipts"
    __table_args__ = (
        CheckConstraint("hop_count >= 0", name="relay_receipt_hop_count_non_negative"),
    )

    message_event_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("message_events.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    relay_device_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("devices.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    receipt_state: Mapped[RelayReceiptState] = mapped_column(
        sa_enum(RelayReceiptState, name="relay_receipt_state"),
        index=True,
        nullable=False,
    )
    hop_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    receipt_signature: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        index=True,
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    message_event: Mapped["MessageEvent"] = relationship(
        back_populates="relay_receipts",
        foreign_keys=[message_event_id],
    )
    relay_device: Mapped["Device"] = relationship(
        foreign_keys=[relay_device_id],
    )


class Tombstone(UUIDPrimaryKeyMixin, Base):
    """Authorized terminal event closing an SOS request lifecycle."""

    __tablename__ = "tombstones"
    __table_args__ = (
        CheckConstraint("terminal_revision >= 1", name="tombstone_revision_positive"),
    )

    sos_request_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("sos_requests.id", ondelete="RESTRICT"),
        unique=True,
        index=True,
        nullable=False,
    )
    terminal_event_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("message_events.id", ondelete="RESTRICT"),
        unique=True,
        nullable=False,
    )
    authorized_by_device_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("devices.id", ondelete="RESTRICT"),
        nullable=False,
    )
    authorized_by_certificate_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("device_certificates.id", ondelete="RESTRICT"),
        nullable=True,
    )
    terminal_revision: Mapped[int] = mapped_column(Integer, nullable=False)
    reason_code: Mapped[TombstoneReasonCode] = mapped_column(
        sa_enum(TombstoneReasonCode, name="tombstone_reason_code"),
        nullable=False,
    )
    terminated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    sos_request: Mapped["SOSRequest"] = relationship(
        back_populates="tombstone",
        foreign_keys=[sos_request_id],
    )
    terminal_event: Mapped["MessageEvent"] = relationship(
        foreign_keys=[terminal_event_id],
    )
    authorized_by_device: Mapped["Device"] = relationship(
        foreign_keys=[authorized_by_device_id],
    )
    authorized_by_certificate: Mapped["DeviceCertificate | None"] = relationship(
        foreign_keys=[authorized_by_certificate_id],
    )


class SyncBatch(UUIDPrimaryKeyMixin, Base):
    """Gateway upload batch containing offline events for idempotent ingestion."""

    __tablename__ = "sync_batches"
    __table_args__ = (
        CheckConstraint("total_events >= 0", name="sync_batch_total_non_negative"),
        CheckConstraint("accepted_events >= 0", name="sync_batch_accepted_non_negative"),
        CheckConstraint("rejected_events >= 0", name="sync_batch_rejected_non_negative"),
    )

    gateway_device_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("devices.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    uploaded_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    batch_reference: Mapped[str] = mapped_column(
        String(128),
        unique=True,
        index=True,
        nullable=False,
    )
    status: Mapped[SyncBatchStatus] = mapped_column(
        sa_enum(SyncBatchStatus, name="sync_batch_status"),
        default=SyncBatchStatus.RECEIVED,
        index=True,
        nullable=False,
    )
    total_events: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    accepted_events: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    rejected_events: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    gateway_device: Mapped["Device"] = relationship(
        foreign_keys=[gateway_device_id],
    )
    uploaded_by_user: Mapped["User | None"] = relationship(
        foreign_keys=[uploaded_by_user_id],
    )
    sync_events: Mapped[list["SyncEvent"]] = relationship(
        back_populates="sync_batch",
    )


class SyncEvent(UUIDPrimaryKeyMixin, Base):
    """Per-event ingestion result supporting idempotency and rejection tracking."""

    __tablename__ = "sync_events"
    __table_args__ = (
        UniqueConstraint("sync_batch_id", "external_event_id", name="uq_sync_event_batch_ext_id"),
    )

    sync_batch_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("sync_batches.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    external_event_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    message_event_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("message_events.id", ondelete="RESTRICT"),
        index=True,
        nullable=True,
    )
    processing_status: Mapped[SyncEventProcessingStatus] = mapped_column(
        sa_enum(SyncEventProcessingStatus, name="sync_event_processing_status"),
        index=True,
        nullable=False,
    )
    rejection_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    raw_envelope_hash: Mapped[str | None] = mapped_column(String(128), nullable=True)
    processed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    sync_batch: Mapped["SyncBatch"] = relationship(
        back_populates="sync_events",
        foreign_keys=[sync_batch_id],
    )
    message_event: Mapped["MessageEvent | None"] = relationship(
        foreign_keys=[message_event_id],
    )


class Conflict(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Synchronization or SOS lifecycle conflict flagged for explicit human review.

    No automatic last-write-wins resolution is applied.
    """

    __tablename__ = "conflicts"

    sos_request_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("sos_requests.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    existing_event_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("message_events.id", ondelete="RESTRICT"),
        nullable=True,
    )
    conflicting_event_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("message_events.id", ondelete="RESTRICT"),
        nullable=True,
    )
    sync_event_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("sync_events.id", ondelete="SET NULL"),
        nullable=True,
    )
    conflict_type: Mapped[ConflictType] = mapped_column(
        sa_enum(ConflictType, name="conflict_type"),
        index=True,
        nullable=False,
    )
    resolution_status: Mapped[ConflictResolutionStatus] = mapped_column(
        sa_enum(ConflictResolutionStatus, name="conflict_resolution_status"),
        default=ConflictResolutionStatus.OPEN,
        index=True,
        nullable=False,
    )
    resolved_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resolution_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    details: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    detected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        index=True,
        nullable=False,
    )

    sos_request: Mapped["SOSRequest"] = relationship(
        back_populates="conflicts",
        foreign_keys=[sos_request_id],
    )
    existing_event: Mapped["MessageEvent | None"] = relationship(
        foreign_keys=[existing_event_id],
    )
    conflicting_event: Mapped["MessageEvent | None"] = relationship(
        foreign_keys=[conflicting_event_id],
    )
    sync_event: Mapped["SyncEvent | None"] = relationship(
        foreign_keys=[sync_event_id],
    )
    resolved_by: Mapped["User | None"] = relationship(
        foreign_keys=[resolved_by_id],
    )
