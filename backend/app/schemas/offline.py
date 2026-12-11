"""GAITH offline protocol, outbox status, rescue evidence, and sync Pydantic v2 schemas."""

from datetime import datetime
import uuid

from pydantic import Field, field_validator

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


class MessageEventRead(ORMReadSchema):
    """Metadata view of an offline wire message event (never exposes raw_packet or sealed keys)."""

    event_id: HexBytes16
    sos_request_uuid: uuid.UUID | None = None
    request_id: HexBytes16 | None = None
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
    disposition: MessageDisposition
    ack_code: int | None = None
    ack_detail: int | None = None
    received_at: datetime


class StatusIntentRead(ORMReadSchema):
    """Outbound status intent projection (never exposes raw signed_packet)."""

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
    issued_at: datetime | None = None
    expires_at: datetime | None = None
    created_at: datetime


class OfflineBatchItemInput(StrictInputSchema):
    packet: Base64UrlBytes = Field(min_length=1, max_length=768)


class OfflineBatchUpload(StrictInputSchema):
    """Gateway batch ingest payload matching POST /api/v1/offline/batches."""

    version: int = Field(default=1, ge=1, le=1)
    batch_id: uuid.UUID
    items: list[OfflineBatchItemInput] = Field(min_length=1, max_length=16)


class OfflineBatchItemOutcomeRead(ORMReadSchema):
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
    items: list[OfflineBatchItemOutcomeRead] = Field(default_factory=list)


class OfflineStatusStreamCursor(StrictInputSchema):
    grant: str = Field(min_length=1, max_length=256)
    cursor: NonNegativeInt | None = None


class OfflineStatusPullRequest(StrictInputSchema):
    """Status pull request matching POST /api/v1/offline/status/pull."""

    streams: list[OfflineStatusStreamCursor] = Field(min_length=1, max_length=8)
    limit: int = Field(default=16, ge=1, le=16)


class RescueEvidenceCreate(StrictInputSchema):
    """Rescue evidence submission matching POST /api/v1/offline/rescue-evidence."""

    packet: Base64UrlBytes = Field(min_length=1, max_length=768)
    evidence_type: str = Field(min_length=1, max_length=64)
    evidence_note: str | None = Field(default=None, max_length=1000)


class RescueEvidenceReview(StrictInputSchema):
    review_status: VerificationStatus

    @field_validator("review_status")
    @classmethod
    def validate_terminal_decision(cls, value: VerificationStatus) -> VerificationStatus:
        if value not in (VerificationStatus.VERIFIED, VerificationStatus.REJECTED):
            raise ValueError("review_status must be 'verified' or 'rejected'")
        return value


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

    @field_validator("resolution_status")
    @classmethod
    def validate_decision_status(
        cls, value: ConflictResolutionStatus
    ) -> ConflictResolutionStatus:
        if value == ConflictResolutionStatus.OPEN:
            raise ValueError("resolution_status cannot be 'open'")
        return value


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
