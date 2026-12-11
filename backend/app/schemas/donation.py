"""Donations and collection points Pydantic v2 schemas."""

from datetime import datetime
from decimal import Decimal
import uuid

from pydantic import BaseModel, Field

from app.models.enums import (
    CampaignStatus,
    CollectionPointStatus,
    ItemCondition,
    PledgeStatus,
)
from app.schemas.common import (
    Latitude,
    Longitude,
    NonNegativeQuantity,
    PhoneStr,
    PositiveQuantity,
    TimestampedReadSchema,
)


class CollectionPointBase(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    organization_id: uuid.UUID | None = None
    region_id: uuid.UUID
    stock_location_id: uuid.UUID | None = None
    address: str | None = Field(default=None, max_length=2000)
    latitude: Latitude | None = None
    longitude: Longitude | None = None
    contact_phone: PhoneStr | None = None
    operating_hours: str | None = Field(default=None, max_length=255)


class CollectionPointCreate(CollectionPointBase):
    status: CollectionPointStatus = CollectionPointStatus.ACTIVE


class CollectionPointUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    stock_location_id: uuid.UUID | None = None
    address: str | None = Field(default=None, max_length=2000)
    latitude: Latitude | None = None
    longitude: Longitude | None = None
    contact_phone: PhoneStr | None = None
    operating_hours: str | None = Field(default=None, max_length=255)
    status: CollectionPointStatus | None = None


class CollectionPointRead(CollectionPointBase, TimestampedReadSchema):
    id: uuid.UUID
    status: CollectionPointStatus


class DonationCampaignBase(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=5000)
    organization_id: uuid.UUID | None = None
    target_need_id: uuid.UUID | None = None
    incident_id: uuid.UUID | None = None
    region_id: uuid.UUID | None = None
    starts_at: datetime | None = None
    ends_at: datetime | None = None


class DonationCampaignCreate(DonationCampaignBase):
    status: CampaignStatus = CampaignStatus.DRAFT


class DonationCampaignUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=5000)
    target_need_id: uuid.UUID | None = None
    status: CampaignStatus | None = None
    starts_at: datetime | None = None
    ends_at: datetime | None = None


class DonationCampaignRead(DonationCampaignBase, TimestampedReadSchema):
    id: uuid.UUID
    status: CampaignStatus


class PledgeBase(BaseModel):
    campaign_id: uuid.UUID | None = None
    need_id: uuid.UUID | None = None
    collection_point_id: uuid.UUID | None = None
    donor_user_id: uuid.UUID | None = None
    donor_organization_id: uuid.UUID | None = None
    is_anonymous: bool = False
    donor_display_name: str | None = Field(default=None, max_length=200)
    item_id: uuid.UUID | None = None
    item_description: str | None = Field(default=None, max_length=255)
    unit_id: uuid.UUID
    pledged_quantity: PositiveQuantity
    promised_by_at: datetime | None = None
    notes: str | None = Field(default=None, max_length=2000)


class PledgeCreate(PledgeBase):
    pass


class PledgeUpdate(BaseModel):
    collection_point_id: uuid.UUID | None = None
    pledged_quantity: PositiveQuantity | None = None
    received_quantity: NonNegativeQuantity | None = None
    status: PledgeStatus | None = None
    promised_by_at: datetime | None = None
    notes: str | None = Field(default=None, max_length=2000)


class PledgeRead(PledgeBase, TimestampedReadSchema):
    id: uuid.UUID
    received_quantity: Decimal
    status: PledgeStatus


class DonationReceiptBase(BaseModel):
    pledge_id: uuid.UUID | None = None
    campaign_id: uuid.UUID | None = None
    collection_point_id: uuid.UUID
    donor_user_id: uuid.UUID | None = None
    donor_organization_id: uuid.UUID | None = None
    is_anonymous: bool = False
    item_id: uuid.UUID
    unit_id: uuid.UUID
    received_quantity: PositiveQuantity
    condition: ItemCondition = ItemCondition.GOOD
    received_by_id: uuid.UUID | None = None
    received_at: datetime | None = None
    receipt_reference: str | None = Field(default=None, max_length=100)
    notes: str | None = Field(default=None, max_length=2000)


class DonationReceiptCreate(DonationReceiptBase):
    pass


class DonationReceiptUpdate(BaseModel):
    condition: ItemCondition | None = None
    notes: str | None = Field(default=None, max_length=2000)


class DonationReceiptRead(DonationReceiptBase, TimestampedReadSchema):
    id: uuid.UUID
    received_at: datetime
