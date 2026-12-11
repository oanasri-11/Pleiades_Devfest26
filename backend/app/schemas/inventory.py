"""Inventory and allocation Pydantic v2 schemas."""

from datetime import date, datetime
import uuid

from pydantic import Field, model_validator

from app.models.enums import (
    AllocationStatus,
    InventoryMovementType,
    ItemCategory,
    ItemCondition,
    LotEligibilityStatus,
    StockLocationType,
)
from app.schemas.common import (
    NonNegativeInt,
    ORMReadSchema,
    PositiveInt,
    RowVersionInt,
    StrictInputSchema,
    TimestampedReadSchema,
)


class ItemCreate(StrictInputSchema):
    sku: str | None = Field(default=None, min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=255)
    category: ItemCategory
    canonical_unit: str = Field(min_length=1, max_length=32)
    description: str | None = Field(default=None, max_length=5000)
    is_perishable: bool = False
    requires_cold_chain: bool = False
    is_active: bool = True


class ItemUpdate(StrictInputSchema):
    sku: str | None = Field(default=None, min_length=1, max_length=64)
    name: str | None = Field(default=None, min_length=1, max_length=255)
    category: ItemCategory | None = None
    description: str | None = Field(default=None, max_length=5000)
    is_perishable: bool | None = None
    requires_cold_chain: bool | None = None
    is_active: bool | None = None


class ItemRead(TimestampedReadSchema):
    id: uuid.UUID
    sku: str | None = None
    name: str
    category: ItemCategory
    canonical_unit: str
    description: str | None = None
    is_perishable: bool
    requires_cold_chain: bool
    is_active: bool


class StockLocationCreate(StrictInputSchema):
    name: str = Field(min_length=1, max_length=255)
    code: str | None = Field(default=None, min_length=1, max_length=64)
    location_type: StockLocationType = StockLocationType.WAREHOUSE
    organization_id: uuid.UUID
    region_id: uuid.UUID
    address: str | None = Field(default=None, max_length=2000)
    is_active: bool = True


class StockLocationUpdate(StrictInputSchema):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    location_type: StockLocationType | None = None
    address: str | None = Field(default=None, max_length=2000)
    is_active: bool | None = None


class StockLocationRead(TimestampedReadSchema):
    id: uuid.UUID
    name: str
    code: str | None = None
    location_type: StockLocationType
    organization_id: uuid.UUID
    region_id: uuid.UUID
    address: str | None = None
    is_active: bool


class LotCreate(StrictInputSchema):
    item_id: uuid.UUID
    batch_code: str = Field(min_length=1, max_length=100)
    source_receipt_id: uuid.UUID | None = None
    expiry_date: date | None = None
    condition: ItemCondition = ItemCondition.GOOD
    eligibility_status: LotEligibilityStatus = LotEligibilityStatus.ELIGIBLE
    received_at: datetime | None = None
    notes: str | None = Field(default=None, max_length=2000)


class LotUpdate(StrictInputSchema):
    expiry_date: date | None = None
    condition: ItemCondition | None = None
    eligibility_status: LotEligibilityStatus | None = None
    notes: str | None = Field(default=None, max_length=2000)


class LotRead(TimestampedReadSchema):
    id: uuid.UUID
    item_id: uuid.UUID
    batch_code: str
    source_receipt_id: uuid.UUID | None = None
    expiry_date: date | None = None
    condition: ItemCondition
    eligibility_status: LotEligibilityStatus
    received_at: datetime
    notes: str | None = None


class LotBalanceRead(ORMReadSchema):
    id: uuid.UUID
    lot_id: uuid.UUID
    location_id: uuid.UUID
    organization_id: uuid.UUID
    on_hand: NonNegativeInt
    reserved: NonNegativeInt
    row_version: RowVersionInt
    updated_at: datetime


class InventoryMovementCreate(StrictInputSchema):
    lot_id: uuid.UUID
    location_id: uuid.UUID
    movement_type: InventoryMovementType
    quantity: int
    source_custody: str | None = Field(default=None, max_length=64)
    destination_custody: str | None = Field(default=None, max_length=64)
    operation_id: uuid.UUID
    receipt_id: uuid.UUID | None = None
    allocation_id: uuid.UUID | None = None
    delivery_id: uuid.UUID | None = None
    reason: str = Field(min_length=1, max_length=2000)
    occurred_at: datetime | None = None

    @model_validator(mode="after")
    def validate_non_zero_quantity(self) -> "InventoryMovementCreate":
        if self.quantity == 0:
            raise ValueError("quantity must be non-zero")
        return self


class InventoryMovementRead(ORMReadSchema):
    id: uuid.UUID
    lot_id: uuid.UUID
    location_id: uuid.UUID
    movement_type: InventoryMovementType
    quantity: int
    source_custody: str | None = None
    destination_custody: str | None = None
    operation_id: uuid.UUID
    receipt_id: uuid.UUID | None = None
    allocation_id: uuid.UUID | None = None
    delivery_id: uuid.UUID | None = None
    recorded_by_id: uuid.UUID | None = None
    reason: str
    occurred_at: datetime
    created_at: datetime


class AllocationCreate(StrictInputSchema):
    mission_id: uuid.UUID
    need_id: uuid.UUID
    lot_balance_id: uuid.UUID
    reserved_quantity: PositiveInt


class AllocationUpdate(StrictInputSchema):
    expected_version: RowVersionInt
    dispatched_quantity: NonNegativeInt | None = None
    confirmed_quantity: NonNegativeInt | None = None
    returned_quantity: NonNegativeInt | None = None
    lost_quantity: NonNegativeInt | None = None
    released_quantity: NonNegativeInt | None = None
    status: AllocationStatus | None = None


class AllocationRead(TimestampedReadSchema):
    id: uuid.UUID
    mission_id: uuid.UUID
    need_id: uuid.UUID
    lot_balance_id: uuid.UUID
    reserved_quantity: PositiveInt
    dispatched_quantity: NonNegativeInt
    confirmed_quantity: NonNegativeInt
    returned_quantity: NonNegativeInt
    lost_quantity: NonNegativeInt
    released_quantity: NonNegativeInt
    status: AllocationStatus
    allocated_by_id: uuid.UUID | None = None
    row_version: RowVersionInt
