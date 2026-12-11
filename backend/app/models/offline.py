"""GAITH offline protocol, outbox status, rescue evidence, and sync ORM models."""

from datetime import datetime
from typing import TYPE_CHECKING
import uuid

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, utc_now
from app.models.enums import (
    ConflictResolutionStatus,
    ConflictType,
    MessageDisposition,
    MessageKind,
    OutboxSigningStatus,
    SOSLifecycleStatus,
    VerificationStatus,
    sa_enum,
)

if TYPE_CHECKING:
    from app.models.device import DeviceIdentity
    from app.models.geography import Incident, Region
    from app.models.identity import User
    from app.models.report import Report


class SOSRequest(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Logical SOS request anchor owning applied revision, closure watermark, and publication sequence."""

    __tablename__ = "sos_requests"
    __table_args__ = (
        CheckConstraint("latest_applied_revision >= 1", name="sos_request_rev_positive"),
        CheckConstraint("next_issuer_seq >= 1", name="sos_request_issuer_seq_positive"),
        CheckConstraint(
            "closure_watermark IS NULL OR closure_watermark >= 1",
            name="sos_request_watermark_positive",
        ),
        CheckConstraint("row_version >= 1", name="sos_request_row_version_positive"),
    )

    request_id: Mapped[bytes] = mapped_column(LargeBinary(16), unique=True, nullable=False)
    origin_pubkey: Mapped[bytes] = mapped_column(LargeBinary(32), index=True, nullable=False)
    incident_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("incidents.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    region_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("regions.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    latest_applied_revision: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    next_issuer_seq: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    closure_watermark: Mapped[int | None] = mapped_column(Integer, nullable=True)
    lifecycle_status: Mapped[SOSLifecycleStatus] = mapped_column(
        sa_enum(SOSLifecycleStatus, name="sos_lifecycle_status"),
        default=SOSLifecycleStatus.OPEN,
        index=True,
        nullable=False,
    )
    first_originated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        index=True,
        nullable=False,
    )
    last_event_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    row_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    incident: Mapped["Incident | None"] = relationship(
        foreign_keys=[incident_id],
    )
    region: Mapped["Region | None"] = relationship(
        foreign_keys=[region_id],
    )
    report: Mapped["Report | None"] = relationship(
        back_populates="sos_request",
        uselist=False,
    )
    events: Mapped[list["MessageEvent"]] = relationship(
        back_populates="sos_request",
        order_by="MessageEvent.revision",
    )
    status_intents: Mapped[list["StatusIntent"]] = relationship(
        back_populates="sos_request",
        order_by="StatusIntent.stream_position",
    )
    status_grants: Mapped[list["StatusGrant"]] = relationship(
        back_populates="sos_request",
    )
    rescue_evidence: Mapped[list["RescueEvidence"]] = relationship(
        back_populates="sos_request",
    )
    conflicts: Mapped[list["Conflict"]] = relationship(
        back_populates="sos_request",
    )


class MessageEvent(Base):
    """Immutable offline wire message event keyed by 16-byte event_id."""

    __tablename__ = "message_events"
    __table_args__ = (
        CheckConstraint("length(event_id) = 16", name="message_event_id_len_16"),
        CheckConstraint(
            "request_id IS NULL OR length(request_id) = 16",
            name="message_event_req_len_16",
        ),
        CheckConstraint(
            "kind = 'ALERT' OR request_id IS NOT NULL",
            name="message_event_request_required",
        ),
        CheckConstraint("length(digest) = 32", name="message_event_digest_len_32"),
        CheckConstraint("revision >= 0 AND revision <= 4294967295", name="message_event_rev_u32"),
        CheckConstraint(
            "issuer_seq IS NULL OR (issuer_seq >= 1 AND issuer_seq <= 4294967295)",
            name="message_event_issuer_seq_u32",
        ),
        CheckConstraint(
            "kind != 'ACK' OR (issuer_id IS NOT NULL AND issuer_seq IS NOT NULL)",
            name="message_event_ack_requires_issuer",
        ),
        CheckConstraint("priority IN (0, 1, 2)", name="message_event_priority_range"),
        CheckConstraint(
            "ttl_seconds >= 1 AND ttl_seconds <= 259200",
            name="message_event_ttl_range",
        ),
        CheckConstraint("hop_limit >= 1 AND hop_limit <= 8", name="message_event_hop_limit_range"),
        Index(
            "ix_message_events_origin_revision",
            "request_id",
            "revision",
            unique=True,
            sqlite_where=text("kind IN ('SOS', 'UPDATE', 'CANCEL')"),
            postgresql_where=text("kind IN ('SOS', 'UPDATE', 'CANCEL')"),
        ),
        Index(
            "ix_message_events_issuer_sequence",
            "request_id",
            "issuer_id",
            "issuer_seq",
            unique=True,
            sqlite_where=text("kind = 'ACK'"),
            postgresql_where=text("kind = 'ACK'"),
        ),
    )

    event_id: Mapped[bytes] = mapped_column(LargeBinary(16), primary_key=True)
    sos_request_uuid: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("sos_requests.id", ondelete="RESTRICT"),
        index=True,
        nullable=True,
    )
    request_id: Mapped[bytes | None] = mapped_column(LargeBinary(16), index=True, nullable=True)
    kind: Mapped[MessageKind] = mapped_column(
        sa_enum(MessageKind, name="message_kind"),
        index=True,
        nullable=False,
    )
    revision: Mapped[int] = mapped_column(BigInteger, nullable=False)
    issuer_id: Mapped[bytes | None] = mapped_column(LargeBinary(16), nullable=True)
    issuer_seq: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    digest: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    priority: Mapped[int] = mapped_column(Integer, nullable=False)
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ttl_seconds: Mapped[int] = mapped_column(Integer, nullable=False)
    hop_limit: Mapped[int] = mapped_column(Integer, nullable=False)
    signer_bytes: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    raw_packet: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    disposition: Mapped[MessageDisposition] = mapped_column(
        sa_enum(MessageDisposition, name="message_disposition"),
        index=True,
        nullable=False,
    )
    ack_code: Mapped[int | None] = mapped_column(Integer, nullable=True)
    ack_detail: Mapped[int | None] = mapped_column(Integer, nullable=True)
    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        index=True,
        nullable=False,
    )

    sos_request: Mapped["SOSRequest | None"] = relationship(
        back_populates="events",
        foreign_keys=[sos_request_uuid],
    )
    recipients: Mapped[list["EventRecipient"]] = relationship(
        back_populates="message_event",
    )


class EventRecipient(Base):
    """Recipient key slot and 80-byte sealed content key for an encrypted MessageEvent."""

    __tablename__ = "event_recipients"

    message_event_id: Mapped[bytes] = mapped_column(
        LargeBinary(16),
        ForeignKey("message_events.event_id", ondelete="RESTRICT"),
        primary_key=True,
    )
    recipient_key_id: Mapped[bytes] = mapped_column(LargeBinary(16), primary_key=True)
    sealed_key: Mapped[bytes] = mapped_column(LargeBinary(80), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    message_event: Mapped["MessageEvent"] = relationship(
        back_populates="recipients",
        foreign_keys=[message_event_id],
    )


class StatusIntent(UUIDPrimaryKeyMixin, Base):
    """Committed outbound platform status intent signed asynchronously by the outbox signer."""

    __tablename__ = "status_intents"
    __table_args__ = (
        UniqueConstraint("sos_request_id", "stream_position", name="uq_status_intent_stream_pos"),
        UniqueConstraint(
            "request_id",
            "issuer_id",
            "issuer_seq",
            name="uq_status_intent_issuer_seq",
        ),
        CheckConstraint("stream_position >= 1", name="status_intent_stream_pos_positive"),
        CheckConstraint("base_revision >= 1", name="status_intent_base_rev_positive"),
        CheckConstraint("issuer_seq >= 1", name="status_intent_issuer_seq_positive"),
        CheckConstraint("status_code IN (2, 7, 8, 9, 10)", name="status_intent_code_valid"),
        CheckConstraint("detail IN (0, 1)", name="status_intent_detail_valid"),
    )

    sos_request_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("sos_requests.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    event_id: Mapped[bytes] = mapped_column(LargeBinary(16), unique=True, nullable=False)
    request_id: Mapped[bytes | None] = mapped_column(LargeBinary(16), index=True, nullable=True)
    stream_position: Mapped[int] = mapped_column(BigInteger, nullable=False)
    base_revision: Mapped[int] = mapped_column(BigInteger, nullable=False)
    issuer_id: Mapped[bytes] = mapped_column(LargeBinary(16), nullable=False)
    issuer_seq: Mapped[int] = mapped_column(BigInteger, nullable=False)
    status_code: Mapped[int] = mapped_column(Integer, nullable=False)
    detail: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    signing_status: Mapped[OutboxSigningStatus] = mapped_column(
        sa_enum(OutboxSigningStatus, name="outbox_signing_status"),
        default=OutboxSigningStatus.PENDING,
        index=True,
        nullable=False,
    )
    signed_packet: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)
    issued_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        index=True,
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    sos_request: Mapped["SOSRequest"] = relationship(
        back_populates="status_intents",
        foreign_keys=[sos_request_id],
    )


class StatusGrant(UUIDPrimaryKeyMixin, Base):
    """Hashed bearer grant authorizing scoped status-pull retrieval for one SOS request."""

    __tablename__ = "status_grants"
    __table_args__ = (
        CheckConstraint("last_cursor >= 0", name="status_grant_cursor_non_negative"),
    )

    sos_request_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("sos_requests.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    device_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("device_identities.id", ondelete="RESTRICT"),
        index=True,
        nullable=True,
    )
    grant_hash: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    last_cursor: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        index=True,
        nullable=False,
    )
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    sos_request: Mapped["SOSRequest"] = relationship(
        back_populates="status_grants",
        foreign_keys=[sos_request_id],
    )
    device: Mapped["DeviceIdentity | None"] = relationship(
        foreign_keys=[device_id],
    )


class RescueEvidence(UUIDPrimaryKeyMixin, Base):
    """Scoped rescue evidence submitted by an enrolled rescue device (no attachments in MVP)."""

    __tablename__ = "rescue_evidence"

    sos_request_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("sos_requests.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    message_event_id: Mapped[bytes] = mapped_column(
        LargeBinary(16),
        ForeignKey("message_events.event_id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    rescue_device_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("device_identities.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    operation_key: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    evidence_type: Mapped[str] = mapped_column(String(64), nullable=False)
    evidence_note: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    review_status: Mapped[VerificationStatus] = mapped_column(
        sa_enum(VerificationStatus, name="rescue_evidence_review_status"),
        default=VerificationStatus.REPORTED,
        index=True,
        nullable=False,
    )
    reviewed_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    sos_request: Mapped["SOSRequest"] = relationship(
        back_populates="rescue_evidence",
        foreign_keys=[sos_request_id],
    )
    message_event: Mapped["MessageEvent"] = relationship(
        foreign_keys=[message_event_id],
    )
    rescue_device: Mapped["DeviceIdentity"] = relationship(
        foreign_keys=[rescue_device_id],
    )
    reviewed_by: Mapped["User | None"] = relationship(
        foreign_keys=[reviewed_by_id],
    )


class SyncBatch(UUIDPrimaryKeyMixin, Base):
    """Offline gateway upload batch bounded to <= 16 items."""

    __tablename__ = "sync_batches"
    __table_args__ = (
        CheckConstraint("version >= 1", name="sync_batch_version_positive"),
        CheckConstraint("item_count >= 0 AND item_count <= 16", name="sync_batch_item_cap"),
        CheckConstraint("accepted_count >= 0", name="sync_batch_accepted_non_negative"),
        CheckConstraint("duplicate_count >= 0", name="sync_batch_duplicate_non_negative"),
        CheckConstraint("conflict_count >= 0", name="sync_batch_conflict_non_negative"),
        CheckConstraint("rejected_count >= 0", name="sync_batch_rejected_non_negative"),
    )

    batch_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        unique=True,
        index=True,
        nullable=False,
    )
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    gateway_device_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("device_identities.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    item_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    accepted_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    duplicate_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    conflict_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    rejected_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        index=True,
        nullable=False,
    )

    gateway_device: Mapped["DeviceIdentity"] = relationship(
        foreign_keys=[gateway_device_id],
    )
    items: Mapped[list["SyncBatchItem"]] = relationship(
        back_populates="sync_batch",
        order_by="SyncBatchItem.item_index",
    )


class SyncBatchItem(UUIDPrimaryKeyMixin, Base):
    """Per-index ingestion disposition within an offline SyncBatch."""

    __tablename__ = "sync_batch_items"
    __table_args__ = (
        UniqueConstraint("sync_batch_id", "item_index", name="uq_sync_batch_item_index"),
        CheckConstraint("item_index >= 0 AND item_index < 16", name="sync_batch_item_index_cap"),
    )

    sync_batch_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("sync_batches.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    item_index: Mapped[int] = mapped_column(Integer, nullable=False)
    message_event_id: Mapped[bytes | None] = mapped_column(
        LargeBinary(16),
        ForeignKey("message_events.event_id", ondelete="RESTRICT"),
        index=True,
        nullable=True,
    )
    disposition: Mapped[MessageDisposition] = mapped_column(
        sa_enum(MessageDisposition, name="sync_batch_item_disposition"),
        index=True,
        nullable=False,
    )
    rejection_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    processed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    sync_batch: Mapped["SyncBatch"] = relationship(
        back_populates="items",
        foreign_keys=[sync_batch_id],
    )
    message_event: Mapped["MessageEvent | None"] = relationship(
        foreign_keys=[message_event_id],
    )


class Conflict(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Bounded offline synchronization or rescue conflict requiring human review."""

    __tablename__ = "conflicts"

    sos_request_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("sos_requests.id", ondelete="RESTRICT"),
        index=True,
        nullable=True,
    )
    existing_event_id: Mapped[bytes | None] = mapped_column(
        LargeBinary(16),
        ForeignKey("message_events.event_id", ondelete="RESTRICT"),
        nullable=True,
    )
    conflicting_digest: Mapped[bytes | None] = mapped_column(LargeBinary(32), nullable=True)
    conflicting_packet: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)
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
    detected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        index=True,
        nullable=False,
    )

    sos_request: Mapped["SOSRequest | None"] = relationship(
        back_populates="conflicts",
        foreign_keys=[sos_request_id],
    )
    existing_event: Mapped["MessageEvent | None"] = relationship(
        foreign_keys=[existing_event_id],
    )
    resolved_by: Mapped["User | None"] = relationship(
        foreign_keys=[resolved_by_id],
    )
