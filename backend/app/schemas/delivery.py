"""Deliveries Pydantic v2 schemas: Delivery and DeliveryItem."""

from datetime import datetime
import uuid

from pydantic import BaseModel, Field

from app.models.enums import (
    DeliveryStatus,
    DeliveryVerificationStatus,
    ItemCondition,
)
from app.schemas.common import PositiveQuantity, TimestampedReadSchema


class DeliveryItemBase(BaseModel):
    item_id: uuid.UUID
    stock_lot_id: uuid.UUID | None = None
    unit_id: uuid.UUID
    quantity: PositiveQuantity
    condition: ItemCondition = ItemCondition.GOOD
    notes: str | None = Field(default=None, max_length=2000)


class DeliveryItemCreate(DeliveryItemBase):
    delivery_id: uuid.UUID | None = None


class DeliveryItemUpdate(BaseModel):
    quantity: PositiveQuantity | None = None
    condition: ItemCondition | None = None
    notes: str | None = Field(default=None, max_length=2000)


class DeliveryItemRead(DeliveryItemBase, TimestampedReadSchema):
    id: uuid.UUID
    delivery_id: uuid.UUID


class DeliveryBase(BaseModel):
    mission_id: uuid.UUID | None = None
    household_id: uuid.UUID | None = None
    need_id: uuid.UUID | None = None
    region_id: uuid.UUID | None = None
    delivered_by_id: uuid.UUID | None = None
    recipient_person_id: uuid.UUID | None = None
    notes: str | None = Field(default=None, max_length=5000)


class DeliveryCreate(DeliveryBase):
    status: DeliveryStatus = DeliveryStatus.SCHEDULED


class DeliveryUpdate(BaseModel):
    status: DeliveryStatus | None = None
    verification_status: DeliveryVerificationStatus | None = None
    confirmed_by_id: uuid.UUID | None = None
    confirmed_at: datetime | None = None
    delivered_at: datetime | None = None
    notes: str | None = Field(default=None, max_length=5000)


class DeliveryRead(DeliveryBase, TimestampedReadSchema):
    id: uuid.UUID
    status: DeliveryStatus
    verification_status: DeliveryVerificationStatus
    confirmed_by_id: uuid.UUID | None = None
    confirmed_at: datetime | None = None
    delivered_at: datetime | None = None
    items: list[DeliveryItemRead] = Field(default_factory=list)
