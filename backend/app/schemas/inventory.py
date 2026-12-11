"""Inventory and resource allocation Pydantic v2 schemas."""

from datetime import date, datetime
from decimal import Decimal
import uuid

from pydantic import BaseModel, Field, model_validator

from app.models.enums import (
    InventoryMovementType,
    ItemCategory,
    ItemCondition,
    ReservationStatus,
    StockLocationType,
    StockLotStatus,
    TransferStatus,
)
from app.schemas.common import (
    Latitude,
    Longitude,
    NonNegativeQuantity,
    ORMReadSchema,
    PositiveQuantity,
    TimestampedReadSchema,
)


class ItemBase(BaseModel):
    sku: str | None = Field(default=None, min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=255)
    category: ItemCategory
    default_unit_id: uuid.UUID
    description: str | None = Field(default=None, max_length=5000)
    is_perishable: bool = False
    requires_cold_chain: bool = False


class ItemCreate(ItemBase):
    is_active: bool = True


class ItemUpdate(BaseModel):
    sku: str | None = Field(default=None, min_length=1, max_length=64)
    name: str | None = Field(default=None, min_length=1, max_length=255)
    category: ItemCategory | None = None
    default_unit_id: uuid.UUID | None = None
    description: str | None = Field(default=None, max_length=5000)
    is_perishable: bool | None = None
    requires_cold_chain: bool | None = None
    is_active: bool | None = None


class ItemRead(ItemBase, TimestampedReadSchema):
    id: uuid.UUID
    is_active: bool


class StockLocationBase(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    code: str | None = Field(default=None, min_length=1, max_length=64)
    location_type: StockLocationType = StockLocationType.WAREHOUSE
    organization_id: uuid.UUID | None = None
    region_id: uuid.UUID
    address: str | None = Field(default=None, max_length=2000)
    latitude: Latitude | None = None
    longitude: Longitude | None = None


class StockLocationCreate(StockLocationBase):
    is_active: bool = True


class StockLocationUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    location_type: StockLocationType | None = None
    address: str | None = Field(default=None, max_length=2000)
    latitude: Latitude | None = None
    longitude: Longitude | None = None
    is_active: bool | None = None


class StockLocationRead(StockLocationBase, TimestampedReadSchema):
    id: uuid.UUID
    is_active: bool


class StockLotBase(BaseModel):
    item_id: uuid.UUID
    stock_location_id: uuid.UUID
    unit_id: uuid.UUID
    lot_number: str = Field(min_length=1, max_length=100)
    expiry_date: date | None = None
    condition: ItemCondition = ItemCondition.GOOD
    source_receipt_id: uuid.UUID | None = None
    notes: str | None = Field(default=None, max_length=2000)


class StockLotCreate(StockLotBase):
    received_at: datetime | None = None
    status: StockLotStatus = StockLotStatus.AVAILABLE


class StockLotUpdate(BaseModel):
    expiry_date: date | None = None
    condition: ItemCondition | None = None
    status: StockLotStatus | None = None
    notes: str | None = Field(default=None, max_length=2000)


class StockLotRead(StockLotBase, TimestampedReadSchema):
    id: uuid.UUID
    received_at: datetime
    status: StockLotStatus


class InventoryMovementCreate(BaseModel):
    stock_lot_id: uuid.UUID
    stock_location_id: uuid.UUID
    movement_type: InventoryMovementType
    quantity_delta: Decimal
    unit_id: uuid.UUID
    donation_receipt_id: uuid.UUID | None = None
    transfer_id: uuid.UUID | None = None
    delivery_id: uuid.UUID | None = None
    recorded_by_id: uuid.UUID | None = None
    reason: str | None = Field(default=None, max_length=2000)
    occurred_at: datetime | None = None

    @model_validator(mode="after")
    def validate_non_zero_delta(self) -> "InventoryMovementCreate":
        if self.quantity_delta == Decimal("0"):
            raise ValueError("quantity_delta must be non-zero")
        return self


class InventoryMovementRead(ORMReadSchema):
    id: uuid.UUID
    stock_lot_id: uuid.UUID
    stock_location_id: uuid.UUID
    movement_type: InventoryMovementType
    quantity_delta: Decimal
    unit_id: uuid.UUID
    donation_receipt_id: uuid.UUID | None = None
    transfer_id: uuid.UUID | None = None
    delivery_id: uuid.UUID | None = None
    recorded_by_id: uuid.UUID | None = None
    reason: str | None = None
    occurred_at: datetime
    created_at: datetime


class ReservationBase(BaseModel):
    stock_lot_id: uuid.UUID
    need_id: uuid.UUID
    mission_id: uuid.UUID | None = None
    unit_id: uuid.UUID
    reserved_quantity: PositiveQuantity
    expires_at: datetime | None = None
    notes: str | None = Field(default=None, max_length=2000)


class ReservationCreate(ReservationBase):
    reserved_by_id: uuid.UUID | None = None


class ReservationUpdate(BaseModel):
    mission_id: uuid.UUID | None = None
    reserved_quantity: PositiveQuantity | None = None
    status: ReservationStatus | None = None
    expires_at: datetime | None = None
    notes: str | None = Field(default=None, max_length=2000)


class ReservationRead(ReservationBase, TimestampedReadSchema):
    id: uuid.UUID
    status: ReservationStatus
    reserved_by_id: uuid.UUID | None = None


class TransferItemBase(BaseModel):
    item_id: uuid.UUID
    source_stock_lot_id: uuid.UUID | None = None
    destination_stock_lot_id: uuid.UUID | None = None
    unit_id: uuid.UUID
    requested_quantity: PositiveQuantity
    dispatched_quantity: NonNegativeQuantity | None = None
    received_quantity: NonNegativeQuantity | None = None
    notes: str | None = Field(default=None, max_length=2000)


class TransferItemCreate(TransferItemBase):
    transfer_id: uuid.UUID | None = None


class TransferItemUpdate(BaseModel):
    source_stock_lot_id: uuid.UUID | None = None
    destination_stock_lot_id: uuid.UUID | None = None
    dispatched_quantity: NonNegativeQuantity | None = None
    received_quantity: NonNegativeQuantity | None = None
    notes: str | None = Field(default=None, max_length=2000)


class TransferItemRead(TransferItemBase, TimestampedReadSchema):
    id: uuid.UUID
    transfer_id: uuid.UUID


class TransferBase(BaseModel):
    source_location_id: uuid.UUID
    destination_location_id: uuid.UUID
    notes: str | None = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def validate_distinct_locations(self) -> "TransferBase":
        if self.source_location_id == self.destination_location_id:
            raise ValueError("source_location_id and destination_location_id must be distinct")
        return self


class TransferCreate(TransferBase):
    requested_by_id: uuid.UUID | None = None
    requested_at: datetime | None = None


class TransferUpdate(BaseModel):
    status: TransferStatus | None = None
    dispatched_by_id: uuid.UUID | None = None
    received_by_id: uuid.UUID | None = None
    dispatched_at: datetime | None = None
    received_at: datetime | None = None
    notes: str | None = Field(default=None, max_length=2000)


class TransferRead(TransferBase, TimestampedReadSchema):
    id: uuid.UUID
    status: TransferStatus
    requested_by_id: uuid.UUID | None = None
    dispatched_by_id: uuid.UUID | None = None
    received_by_id: uuid.UUID | None = None
    requested_at: datetime
    dispatched_at: datetime | None = None
    received_at: datetime | None = None
    items: list[TransferItemRead] = Field(default_factory=list)
