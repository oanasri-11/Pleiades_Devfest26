"""Audit trail and idempotency Pydantic v2 schemas (append-only)."""

from datetime import datetime
from typing import Any
import uuid

from pydantic import Field

from app.schemas.common import ORMReadSchema, StrictInputSchema


class AuditEventCreate(StrictInputSchema):
    actor_user_id: uuid.UUID | None = None
    actor_device_id: uuid.UUID | None = None
    organization_id: uuid.UUID | None = None
    operation_id: uuid.UUID
    action: str = Field(min_length=1, max_length=120)
    change_code: str = Field(min_length=1, max_length=64)
    entity_domain: str = Field(min_length=1, max_length=80)
    entity_id: str | None = Field(default=None, max_length=64)
    reason: str | None = Field(default=None, max_length=2000)
    occurred_at: datetime | None = None


class AuditEventRead(ORMReadSchema):
    id: uuid.UUID
    actor_user_id: uuid.UUID | None = None
    actor_device_id: uuid.UUID | None = None
    organization_id: uuid.UUID | None = None
    operation_id: uuid.UUID
    action: str
    change_code: str
    entity_domain: str
    entity_id: str | None = None
    reason: str | None = None
    occurred_at: datetime


class IdempotencyRecordRead(ORMReadSchema):
    id: uuid.UUID
    principal_scope: str
    action: str
    idempotency_key: str
    request_digest: str
    response_status: int
    response_body: dict[str, Any] | None = None
    created_at: datetime
    expires_at: datetime | None = None
