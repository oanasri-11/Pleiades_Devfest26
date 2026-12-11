"""Transfer Pydantic v2 schemas: Transfer and TransferLine."""

from datetime import datetime
from typing import Literal
import uuid

from pydantic import Field

from app.models.enums import CustodyDisposition, TransferStatus
from app.schemas.common import (
    NonNegativeInt,
    PositiveInt,
    RowVersionInt,
    StrictInputSchema,
    TimestampedReadSchema,
)


class TransferLineCreate(StrictInputSchema):
    source_lot_balance_id: uuid.UUID
    quantity: PositiveInt


class TransferCreate(StrictInputSchema):
    destination_location_id: uuid.UUID
    reason: str | None = Field(default=None, max_length=2000)
    lines: list[TransferLineCreate] = Field(min_length=1, max_length=50)


class TransferLineActionInput(StrictInputSchema):
    line_id: uuid.UUID
    quantity: NonNegativeInt
    disposition_type: CustodyDisposition | None = None


class TransferActionRequest(StrictInputSchema):
    action: Literal["accept", "reserve", "dispatch", "receive", "reconcile", "cancel"]
    expected_version: RowVersionInt
    side: Literal["origin", "destination"] | None = None
    lines: list[TransferLineActionInput] | None = None
    reason: str | None = Field(default=None, max_length=2000)


class TransferLineRead(TimestampedReadSchema):
    id: uuid.UUID
    transfer_id: uuid.UUID
    lot_id: uuid.UUID
    source_lot_balance_id: uuid.UUID
    destination_lot_balance_id: uuid.UUID | None = None
    requested_quantity: PositiveInt
    reserved_quantity: NonNegativeInt
    dispatched_quantity: NonNegativeInt
    received_quantity: NonNegativeInt
    disposition_quantity: NonNegativeInt
    disposition_type: CustodyDisposition | None = None
    discrepancy_reason: str | None = None


class TransferRead(TimestampedReadSchema):
    id: uuid.UUID
    origin_organization_id: uuid.UUID
    origin_location_id: uuid.UUID
    destination_organization_id: uuid.UUID
    destination_location_id: uuid.UUID
    status: TransferStatus
    proposed_by_id: uuid.UUID | None = None
    origin_accepted_by_id: uuid.UUID | None = None
    destination_accepted_by_id: uuid.UUID | None = None
    origin_accepted_at: datetime | None = None
    destination_accepted_at: datetime | None = None
    dispatched_at: datetime | None = None
    received_at: datetime | None = None
    cancelled_at: datetime | None = None
    reason: str | None = None
    row_version: RowVersionInt
    lines: list[TransferLineRead] = Field(default_factory=list)
