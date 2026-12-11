"""Donations and collection points Pydantic v2 schemas."""

from datetime import date, datetime
import uuid

from pydantic import Field

from app.models.enums import CollectionPointStatus, ItemCondition, PledgeStatus
from app.schemas.common import (
    NonNegativeInt,
    ORMReadSchema,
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


class PublicOfferRead(ORMReadSchema):
    """Coarse public shortage projection exposed to anonymous donors (no private need IDs)."""

    offer_ref: str = Field(min_length=1, max_length=128)
    region_id: uuid.UUID
    region_name: str
    item_id: uuid.UUID
    item_name: str
    canonical_unit: str
    quantity_band: str = Field(min_length=1, max_length=64)
    collection_point_id: uuid.UUID
    collection_point_name: str
    public_address: str | None = None
    operating_hours: str | None = None
    handling_instructions: str | None = None
    as_of: datetime


class PublicStatisticsRead(ORMReadSchema):
    """Coarse per-region aggregate shortage statistics with small-count suppression."""

    region_id: uuid.UUID
    region_name: str
    verified_open: int | None = None
    verified_partial: int | None = None
    verified_fulfilled: int | None = None
    as_of: datetime


class PublicPledgeCreate(StrictInputSchema):
    """Public donor pledge request matching POST /public/pledges."""

    offer_ref: str = Field(min_length=1, max_length=128)
    collection_point_id: uuid.UUID
    quantity: int = Field(gt=0, le=100000)


class PublicPledgeCreated(ORMReadSchema):
    """Response returned once upon creating a public pledge group."""

    pledge_id: uuid.UUID
    accepted_quantity: PositiveInt
    expires_at: datetime
    drop_off_ref: str
    management_token: str


class PledgeManageRequest(StrictInputSchema):
    """Self-service capability token payload for donor pledge status/cancellation."""

    management_token: str = Field(min_length=1, max_length=256)


class PublicPledgeStatusRead(ORMReadSchema):
    """Donor-facing pledge status without exposing underlying private need IDs."""

    pledge_id: uuid.UUID
    status: PledgeStatus
    pledged_total: PositiveInt
    received_total: NonNegativeInt
    outstanding_total: NonNegativeInt
    expires_at: datetime
    drop_off_ref: str
    collection_point_name: str
    public_address: str | None = None
    handling_instructions: str | None = None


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
    stock_location_id: uuid.UUID | None = None
    pledge_group_id: uuid.UUID | None = None
    pledge_id: uuid.UUID | None = None
    handoff_reference: str = Field(min_length=1, max_length=100)
    item_id: uuid.UUID
    received_quantity: PositiveInt
    condition: ItemCondition = ItemCondition.GOOD
    batch_code: str = Field(min_length=1, max_length=100)
    expiry_date: date | None = None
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
