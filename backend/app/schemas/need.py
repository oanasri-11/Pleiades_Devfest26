"""Needs and units Pydantic v2 schemas: Unit, Need, and NeedEvent."""

from datetime import datetime
from decimal import Decimal
from typing import Any
import uuid

from pydantic import BaseModel, Field, model_validator

from app.models.enums import (
    NeedCategory,
    NeedEventType,
    NeedFulfillmentStatus,
    NeedPriority,
    NeedVerificationStatus,
    UnitCategory,
)
from app.schemas.common import NonNegativeQuantity, ORMReadSchema, TimestampedReadSchema


class UnitBase(BaseModel):
    code: str = Field(min_length=1, max_length=32)
    name: str = Field(min_length=1, max_length=100)
    symbol: str | None = Field(default=None, max_length=16)
    category: UnitCategory = UnitCategory.COUNT


class UnitCreate(UnitBase):
    is_active: bool = True


class UnitUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    symbol: str | None = Field(default=None, max_length=16)
    category: UnitCategory | None = None
    is_active: bool | None = None


class UnitRead(UnitBase, TimestampedReadSchema):
    id: uuid.UUID
    is_active: bool


class NeedBase(BaseModel):
    household_id: uuid.UUID | None = None
    region_id: uuid.UUID | None = None
    incident_id: uuid.UUID | None = None
    assessment_id: uuid.UUID | None = None
    item_id: uuid.UUID | None = None
    unit_id: uuid.UUID | None = None
    category: NeedCategory
    title: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=10000)
    priority: NeedPriority = NeedPriority.MEDIUM
    is_quantity_known: bool = False
    quantity_needed: NonNegativeQuantity | None = None


class NeedCreate(NeedBase):
    created_by_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def validate_scope_and_quantity(self) -> "NeedCreate":
        if not any([self.household_id, self.region_id, self.incident_id]):
            raise ValueError("Need must reference at least one household, region, or incident")
        if self.is_quantity_known and self.quantity_needed is None:
            raise ValueError("quantity_needed is required when is_quantity_known is True")
        if not self.is_quantity_known and self.quantity_needed is not None:
            raise ValueError("quantity_needed must be None when is_quantity_known is False")
        return self


class NeedUpdate(BaseModel):
    unit_id: uuid.UUID | None = None
    category: NeedCategory | None = None
    title: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=10000)
    priority: NeedPriority | None = None
    verification_status: NeedVerificationStatus | None = None
    fulfillment_status: NeedFulfillmentStatus | None = None
    is_quantity_known: bool | None = None
    quantity_needed: NonNegativeQuantity | None = None
    quantity_fulfilled: NonNegativeQuantity | None = None

    @model_validator(mode="after")
    def validate_quantity_update(self) -> "NeedUpdate":
        if self.is_quantity_known is True and self.quantity_needed is None:
            raise ValueError("quantity_needed is required when setting is_quantity_known=True")
        if self.is_quantity_known is False and self.quantity_needed is not None:
            raise ValueError("quantity_needed must be None when setting is_quantity_known=False")
        return self


class NeedRead(NeedBase, TimestampedReadSchema):
    id: uuid.UUID
    verification_status: NeedVerificationStatus
    fulfillment_status: NeedFulfillmentStatus
    quantity_fulfilled: Decimal
    verified_by_id: uuid.UUID | None = None
    verified_at: datetime | None = None
    created_by_id: uuid.UUID | None = None


class NeedEventCreate(BaseModel):
    need_id: uuid.UUID
    event_type: NeedEventType
    previous_verification_status: NeedVerificationStatus | None = None
    new_verification_status: NeedVerificationStatus | None = None
    previous_fulfillment_status: NeedFulfillmentStatus | None = None
    new_fulfillment_status: NeedFulfillmentStatus | None = None
    actor_user_id: uuid.UUID | None = None
    reason: str | None = Field(default=None, max_length=5000)
    metadata_json: dict[str, Any] | None = None
    occurred_at: datetime | None = None


class NeedEventRead(ORMReadSchema):
    id: uuid.UUID
    need_id: uuid.UUID
    event_type: NeedEventType
    previous_verification_status: NeedVerificationStatus | None = None
    new_verification_status: NeedVerificationStatus | None = None
    previous_fulfillment_status: NeedFulfillmentStatus | None = None
    new_fulfillment_status: NeedFulfillmentStatus | None = None
    actor_user_id: uuid.UUID | None = None
    reason: str | None = None
    metadata_json: dict[str, Any] | None = None
    occurred_at: datetime
