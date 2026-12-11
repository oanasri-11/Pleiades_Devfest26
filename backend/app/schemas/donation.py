"""Donations and collection points Pydantic v2 schemas."""

from datetime import datetime
import uuid

from pydantic import Field

from app.models.enums import CollectionPointStatus, ItemCondition, PledgeStatus
from app.schemas.common import (
    NonNegativeInt,
    PositiveInt,
    RowVersionInt,
    StrictInputSchema,
    TimestampedReadSchema,
)


class CollectionPointCreate(StrictInputSchema):
    name: str = Field(min_length=1, max_length=255)
    organization_id: uuid.UUID
    region_id: uuid.UUID
    stock_location_id: uuid.UUID | None = None
    public_address: str | None = Field(default=None, max_length=2000)
    handling_instructions: str | None = Field(default=None, max_length=2000)
    operating_hours: str | None = Field(default=None, max_length=255)
    max_capacity_units: NonNegativeInt | None = None
    status: CollectionPointStatus = CollectionPointStatus.ACTIVE


class CollectionPointUpdate(StrictInputSchema):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    stock_location_id: uuid.UUID | None = None
    public_address: str | None = Field(default=None, max_length=2000)
    handling_instructions: str | None = Field(default=None, max_length=2000)
    operating_hours: str | None = Field(default=None, max_length=255)
    max_capacity_units: NonNegativeInt | None = None
    is_verified: bool | None = None
    status: CollectionPointStatus | None = None


class CollectionPointRead(TimestampedReadSchema):
    id: uuid.UUID
    name: str
    organization_id: uuid.UUID
    region_id: uuid.UUID
    stock_location_id: uuid.UUID | None = None
    public_address: str | None = None
    handling_instructions: str | None = None
    operating_hours: str | None = None
    max_capacity_units: NonNegativeInt | None = None
    is_verified: bool
    status: CollectionPointStatus


class PublicOfferRead(StrictInputSchema):
    """Coarse public shortage projection exposed to anonymous donors (no private need IDs)."""

    offer_ref: str = Field(min_length=1, max_length=128)
    region_id: uuid.UUID
    item_id: uuid.UUID
    canonical_unit: str
    quantity_band: str = Field(min_length=1, max_length=64)
    collection_point_id: uuid.UUID
    as_of: datetime


class PublicPledgeCreate(StrictInputSchema):
    """Public donor pledge request matching POST /public/pledges."""

    offer_ref: str = Field(min_length=1, max_length=128)
    collection_point_id: uuid.UUID
    quantity: PositiveInt


class PledgeRead(TimestampedReadSchema):
    id: uuid.UUID
    pledge_group_id: uuid.UUID
    need_id: uuid.UUID
    pledged_quantity: PositiveInt
    applied_receipt_quantity: NonNegativeInt
    status: PledgeStatus
    cancelled_at: datetime | None = None


class PledgeGroupRead(TimestampedReadSchema):
    """Donor-facing pledge group summary (never exposes management_token_hash)."""

    id: uuid.UUID
    collection_point_id: uuid.UUID
    item_id: uuid.UUID
    donor_user_id: uuid.UUID | None = None
    drop_off_ref: str
    offer_ref: str | None = None
    status: PledgeStatus
    expires_at: datetime
    row_version: RowVersionInt
    pledges: list[PledgeRead] = Field(default_factory=list)


class ReceiptCreate(StrictInputSchema):
    collection_point_id: uuid.UUID
    pledge_group_id: uuid.UUID | None = None
    pledge_id: uuid.UUID | None = None
    handoff_reference: str = Field(min_length=1, max_length=100)
    item_id: uuid.UUID
    received_quantity: PositiveInt
    unassigned_quantity: NonNegativeInt = 0
    condition: ItemCondition = ItemCondition.GOOD
    notes: str | None = Field(default=None, max_length=2000)


class ReceiptRead(TimestampedReadSchema):
    id: uuid.UUID
    collection_point_id: uuid.UUID
    pledge_group_id: uuid.UUID | None = None
    pledge_id: uuid.UUID | None = None
    handoff_reference: str
    item_id: uuid.UUID
    received_quantity: PositiveInt
    unassigned_quantity: NonNegativeInt
    condition: ItemCondition
    received_by_id: uuid.UUID | None = None
    received_at: datetime
    notes: str | None = None
