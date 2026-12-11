"""Audit trail Pydantic v2 schemas: AuditEvent (append-only)."""

from datetime import datetime
from typing import Any
import uuid

from pydantic import BaseModel, Field

from app.schemas.common import ORMReadSchema


class AuditEventCreate(BaseModel):
    actor_user_id: uuid.UUID | None = None
    actor_device_id: uuid.UUID | None = None
    organization_id: uuid.UUID | None = None
    action: str = Field(min_length=1, max_length=120)
    entity_domain: str = Field(min_length=1, max_length=80)
    entity_id: str | None = Field(default=None, max_length=64)
    summary: str | None = Field(default=None, max_length=5000)
    payload: dict[str, Any] | None = None
    occurred_at: datetime | None = None


class AuditEventRead(ORMReadSchema):
    id: uuid.UUID
    actor_user_id: uuid.UUID | None = None
    actor_device_id: uuid.UUID | None = None
    organization_id: uuid.UUID | None = None
    action: str
    entity_domain: str
    entity_id: str | None = None
    summary: str | None = None
    payload: dict[str, Any] | None = None
    occurred_at: datetime
