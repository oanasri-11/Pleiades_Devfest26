"""Mission Pydantic v2 schemas: Mission and MissionNeed."""

from datetime import datetime
import uuid

from pydantic import BaseModel, Field

from app.models.enums import MissionStatus, MissionType
from app.schemas.common import NonNegativeQuantity, TimestampedReadSchema


class MissionBase(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    code: str | None = Field(default=None, min_length=1, max_length=64)
    mission_type: MissionType
    organization_id: uuid.UUID | None = None
    incident_id: uuid.UUID | None = None
    region_id: uuid.UUID
    lead_user_id: uuid.UUID | None = None
    planned_start_at: datetime | None = None
    description: str | None = Field(default=None, max_length=10000)


class MissionCreate(MissionBase):
    status: MissionStatus = MissionStatus.PLANNED


class MissionUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    mission_type: MissionType | None = None
    status: MissionStatus | None = None
    lead_user_id: uuid.UUID | None = None
    planned_start_at: datetime | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    description: str | None = Field(default=None, max_length=10000)


class MissionRead(MissionBase, TimestampedReadSchema):
    id: uuid.UUID
    status: MissionStatus
    started_at: datetime | None = None
    completed_at: datetime | None = None


class MissionNeedBase(BaseModel):
    mission_id: uuid.UUID
    need_id: uuid.UUID
    unit_id: uuid.UUID | None = None
    target_quantity: NonNegativeQuantity | None = None
    allocated_quantity: NonNegativeQuantity | None = None
    priority_order: int | None = Field(default=None, ge=1)
    notes: str | None = Field(default=None, max_length=2000)


class MissionNeedCreate(MissionNeedBase):
    pass


class MissionNeedUpdate(BaseModel):
    unit_id: uuid.UUID | None = None
    target_quantity: NonNegativeQuantity | None = None
    allocated_quantity: NonNegativeQuantity | None = None
    priority_order: int | None = Field(default=None, ge=1)
    notes: str | None = Field(default=None, max_length=2000)


class MissionNeedRead(MissionNeedBase, TimestampedReadSchema):
    pass
