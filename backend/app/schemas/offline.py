"""Offline GAITH communication and synchronization Pydantic v2 schemas."""

from datetime import datetime
from typing import Any
import uuid

from pydantic import BaseModel, Field

from app.models.enums import (
    ConflictResolutionStatus,
    ConflictType,
    MessageEventType,
    RelayReceiptState,
    SOSLifecycleStatus,
    SyncBatchStatus,
    SyncEventProcessingStatus,
    TombstoneReasonCode,
)
from app.schemas.common import BinaryPayload, ORMReadSchema, TimestampedReadSchema


class SOSRequestBase(BaseModel):
    request_key: str = Field(min_length=1, max_length=128)
    origin_device_id: uuid.UUID
    household_id: uuid.UUID | None = None
    region_id: uuid.UUID | None = None
    incident_id: uuid.UUID | None = None
    origin_metadata: dict[str, Any] | None = None
    first_originated_at: datetime


class SOSRequestCreate(SOSRequestBase):
    current_revision: int = Field(default=1, ge=1)
    last_event_at: datetime | None = None


class SOSRequestUpdate(BaseModel):
    household_id: uuid.UUID | None = None
    region_id: uuid.UUID | None = None
    incident_id: uuid.UUID | None = None
    lifecycle_status: SOSLifecycleStatus | None = None
    current_revision: int | None = Field(default=None, ge=1)
    last_event_at: datetime | None = None


class SOSRequestRead(SOSRequestBase, TimestampedReadSchema):
    id: uuid.UUID
    lifecycle_status: SOSLifecycleStatus
    current_revision: int
    last_event_at: datetime


class EventRecipientCreate(BaseModel):
    message_event_id: uuid.UUID | None = None
    recipient_key_id: uuid.UUID
    encrypted_key_envelope: BinaryPayload
    key_wrap_algorithm: str = Field(min_length=1, max_length=64)


class EventRecipientRead(ORMReadSchema):
    message_event_id: uuid.UUID
    recipient_key_id: uuid.UUID
    encrypted_key_envelope: BinaryPayload
    key_wrap_algorithm: str
    created_at: datetime


class MessageEventCreate(BaseModel):
    event_id: str = Field(min_length=1, max_length=128)
    sos_request_id: uuid.UUID
    event_type: MessageEventType
    revision: int = Field(ge=1)
    issuer_device_id: uuid.UUID
    signing_key_id: uuid.UUID
    protocol_version: str = Field(min_length=1, max_length=32)
    encrypted_payload: BinaryPayload
    payload_nonce: BinaryPayload | None = None
    signature: BinaryPayload
    originated_at: datetime
    recipients: list[EventRecipientCreate] = Field(default_factory=list)


class MessageEventRead(ORMReadSchema):
    id: uuid.UUID
    event_id: str
    sos_request_id: uuid.UUID
    event_type: MessageEventType
    revision: int
    issuer_device_id: uuid.UUID
    signing_key_id: uuid.UUID
    protocol_version: str
    encrypted_payload: BinaryPayload
    payload_nonce: BinaryPayload | None = None
    signature: BinaryPayload
    originated_at: datetime
    received_at: datetime
    recipients: list[EventRecipientRead] = Field(default_factory=list)


class RelayReceiptCreate(BaseModel):
    message_event_id: uuid.UUID
    relay_device_id: uuid.UUID
    receipt_state: RelayReceiptState
    hop_count: int = Field(default=0, ge=0)
    receipt_signature: BinaryPayload | None = None
    recorded_at: datetime


class RelayReceiptRead(ORMReadSchema):
    id: uuid.UUID
    message_event_id: uuid.UUID
    relay_device_id: uuid.UUID
    receipt_state: RelayReceiptState
    hop_count: int
    receipt_signature: BinaryPayload | None = None
    recorded_at: datetime
    created_at: datetime


class TombstoneCreate(BaseModel):
    sos_request_id: uuid.UUID
    terminal_event_id: uuid.UUID
    authorized_by_device_id: uuid.UUID
    authorized_by_certificate_id: uuid.UUID | None = None
    terminal_revision: int = Field(ge=1)
    reason_code: TombstoneReasonCode
    terminated_at: datetime


class TombstoneRead(ORMReadSchema):
    id: uuid.UUID
    sos_request_id: uuid.UUID
    terminal_event_id: uuid.UUID
    authorized_by_device_id: uuid.UUID
    authorized_by_certificate_id: uuid.UUID | None = None
    terminal_revision: int
    reason_code: TombstoneReasonCode
    terminated_at: datetime
    created_at: datetime


class SyncBatchCreate(BaseModel):
    gateway_device_id: uuid.UUID
    uploaded_by_user_id: uuid.UUID | None = None
    batch_reference: str = Field(min_length=1, max_length=128)
    total_events: int = Field(default=0, ge=0)


class SyncBatchUpdate(BaseModel):
    status: SyncBatchStatus | None = None
    accepted_events: int | None = Field(default=None, ge=0)
    rejected_events: int | None = Field(default=None, ge=0)
    completed_at: datetime | None = None


class SyncBatchRead(ORMReadSchema):
    id: uuid.UUID
    gateway_device_id: uuid.UUID
    uploaded_by_user_id: uuid.UUID | None = None
    batch_reference: str
    status: SyncBatchStatus
    total_events: int
    accepted_events: int
    rejected_events: int
    uploaded_at: datetime
    completed_at: datetime | None = None


class SyncEventCreate(BaseModel):
    sync_batch_id: uuid.UUID
    external_event_id: str = Field(min_length=1, max_length=128)
    message_event_id: uuid.UUID | None = None
    processing_status: SyncEventProcessingStatus
    rejection_reason: str | None = Field(default=None, max_length=500)
    raw_envelope_hash: str | None = Field(default=None, max_length=128)


class SyncEventRead(ORMReadSchema):
    id: uuid.UUID
    sync_batch_id: uuid.UUID
    external_event_id: str
    message_event_id: uuid.UUID | None = None
    processing_status: SyncEventProcessingStatus
    rejection_reason: str | None = None
    raw_envelope_hash: str | None = None
    processed_at: datetime


class ConflictCreate(BaseModel):
    sos_request_id: uuid.UUID
    existing_event_id: uuid.UUID | None = None
    conflicting_event_id: uuid.UUID | None = None
    sync_event_id: uuid.UUID | None = None
    conflict_type: ConflictType
    details: dict[str, Any] | None = None
    detected_at: datetime | None = None


class ConflictUpdate(BaseModel):
    resolution_status: ConflictResolutionStatus | None = None
    resolved_by_id: uuid.UUID | None = None
    resolved_at: datetime | None = None
    resolution_notes: str | None = Field(default=None, max_length=5000)


class ConflictRead(TimestampedReadSchema):
    id: uuid.UUID
    sos_request_id: uuid.UUID
    existing_event_id: uuid.UUID | None = None
    conflicting_event_id: uuid.UUID | None = None
    sync_event_id: uuid.UUID | None = None
    conflict_type: ConflictType
    resolution_status: ConflictResolutionStatus
    resolved_by_id: uuid.UUID | None = None
    resolved_at: datetime | None = None
    resolution_notes: str | None = None
    details: dict[str, Any] | None = None
    detected_at: datetime
