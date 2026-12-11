"""WASL offline protocol, outbox status, rescue evidence, and sync Pydantic v2 schemas."""

from datetime import datetime
import uuid

from pydantic import Field

from app.models.enums import (
    ConflictResolutionStatus,
    ConflictType,
    MessageDisposition,
    MessageKind,
    OutboxSigningStatus,
    SOSLifecycleStatus,
    VerificationStatus,
)
from app.schemas.common import (
    Base64UrlBytes,
    HexBytes16,
    HexBytes32,
    NonNegativeInt,
    ORMReadSchema,
    RowVersionInt,
    StrictInputSchema,
    TimestampedReadSchema,
)


class SOSRequestRead(TimestampedReadSchema):
    id: uuid.UUID
    request_id: HexBytes16
    origin_pubkey: HexBytes32
    incident_id: uuid.UUID | None = None
    region_id: uuid.UUID | None = None
    latest_applied_revision: int
    next_issuer_seq: int
    closure_watermark: int | None = None
    lifecycle_status: SOSLifecycleStatus
    first_originated_at: datetime
    last_event_at: datetime
    row_version: RowVersionInt


class EventRecipientRead(ORMReadSchema):
    message_event_id: HexBytes16
    recipient_key_id: HexBytes16
    sealed_key: Base64UrlBytes
    created_at: datetime


class MessageEventRead(ORMReadSchema):
    event_id: HexBytes16
    sos_request_uuid: uuid.UUID | None = None
    request_id: HexBytes16
    kind: MessageKind
    revision: int
    issuer_id: HexBytes16 | None = None
    issuer_seq: int | None = None
    digest: HexBytes32
    priority: int
    issued_at: datetime
    ttl_seconds: int
    hop_limit: int
    signer_bytes: Base64UrlBytes
    raw_packet: Base64UrlBytes
    disposition: MessageDisposition
    ack_code: int | None = None
    ack_detail: int | None = None
    received_at: datetime
    recipients: list[EventRecipientRead] = Field(default_factory=list)


class StatusIntentRead(ORMReadSchema):
    id: uuid.UUID
    sos_request_id: uuid.UUID
    event_id: HexBytes16
    request_id: HexBytes16
    stream_position: int
    base_revision: int
    issuer_id: HexBytes16
    issuer_seq: int
    status_code: int
    detail: int
    signing_status: OutboxSigningStatus
    signed_packet: Base64UrlBytes | None = None
    issued_at: datetime | None = None
    expires_at: datetime | None = None
    created_at: datetime


class StatusGrantRead(ORMReadSchema):
    """Metadata view of a status-pull grant (never exposes grant_hash)."""

    id: uuid.UUID
    sos_request_id: uuid.UUID
    device_id: uuid.UUID | None = None
    last_cursor: NonNegativeInt
    expires_at: datetime
    revoked_at: datetime | None = None
    created_at: datetime


class WASLBatchItemInput(StrictInputSchema):
    packet: Base64UrlBytes = Field(min_length=1, max_length=768)


class WASLBatchUpload(StrictInputSchema):
    """Gateway batch ingest payload matching POST /api/v1/wasl/batches."""

    version: int = Field(default=1, ge=1, le=1)
    batch_id: uuid.UUID
    items: list[WASLBatchItemInput] = Field(min_length=1, max_length=16)


class WASLBatchItemOutcomeRead(ORMReadSchema):
    item_index: int
    message_event_id: HexBytes16 | None = None
    disposition: MessageDisposition
    rejection_code: str | None = None
    processed_at: datetime


class SyncBatchRead(ORMReadSchema):
    id: uuid.UUID
    batch_id: uuid.UUID
    version: int
    gateway_device_id: uuid.UUID
    item_count: int
    accepted_count: int
    duplicate_count: int
    conflict_count: int
    rejected_count: int
    uploaded_at: datetime
    items: list[WASLBatchItemOutcomeRead] = Field(default_factory=list)


class WASLStatusStreamCursor(StrictInputSchema):
    grant: str = Field(min_length=1, max_length=256)
    cursor: NonNegativeInt | None = None


class WASLStatusPullRequest(StrictInputSchema):
    """Status pull request matching POST /api/v1/wasl/status/pull."""

    streams: list[WASLStatusStreamCursor] = Field(min_length=1, max_length=8)
    limit: int = Field(default=16, ge=1, le=16)


class RescueEvidenceCreate(StrictInputSchema):
    """Rescue evidence submission matching POST /api/v1/wasl/rescue-evidence."""

    packet: Base64UrlBytes = Field(min_length=1, max_length=768)
    evidence_type: str = Field(min_length=1, max_length=64)
    evidence_note: str | None = Field(default=None, max_length=1000)


class RescueEvidenceReview(StrictInputSchema):
    review_status: VerificationStatus


class RescueEvidenceRead(ORMReadSchema):
    id: uuid.UUID
    sos_request_id: uuid.UUID
    message_event_id: HexBytes16
    rescue_device_id: uuid.UUID
    operation_key: str
    evidence_type: str
    evidence_note: str | None = None
    review_status: VerificationStatus
    reviewed_by_id: uuid.UUID | None = None
    reviewed_at: datetime | None = None
    created_at: datetime


class ConflictDecision(StrictInputSchema):
    resolution_status: ConflictResolutionStatus
    resolution_notes: str = Field(min_length=1, max_length=5000)


class ConflictRead(TimestampedReadSchema):
    id: uuid.UUID
    sos_request_id: uuid.UUID | None = None
    existing_event_id: HexBytes16 | None = None
    conflicting_digest: HexBytes32 | None = None
    conflict_type: ConflictType
    resolution_status: ConflictResolutionStatus
    resolved_by_id: uuid.UUID | None = None
    resolved_at: datetime | None = None
    resolution_notes: str | None = None
    detected_at: datetime
