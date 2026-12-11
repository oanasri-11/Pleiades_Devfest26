"""Deliveries Pydantic v2 schemas: Delivery and DeliveryLine."""

from datetime import datetime
import uuid

from pydantic import Field, field_validator

from app.models.enums import DeliveryReviewStatus
from app.schemas.common import (
    NonNegativeInt,
    ORMReadSchema,
    PositiveInt,
    RowVersionInt,
    StrictInputSchema,
    TimestampedReadSchema,
)


class DeliveryLineCreate(StrictInputSchema):
    allocation_id: uuid.UUID
    reported_quantity: PositiveInt
    notes: str | None = Field(default=None, max_length=2000)


class DeliveryLineConfirm(StrictInputSchema):
    allocation_id: uuid.UUID
    quantity: NonNegativeInt


class DeliveryLineRead(TimestampedReadSchema):
    id: uuid.UUID
    delivery_id: uuid.UUID
    allocation_id: uuid.UUID
    reported_quantity: PositiveInt
    confirmed_quantity: NonNegativeInt | None = None
    notes: str | None = None


class DeliveryCreate(StrictInputSchema):
    assignment_id: uuid.UUID | None = None
    client_observation_id: str = Field(min_length=1, max_length=128)
    handoff_reference: str = Field(min_length=1, max_length=100)
    evidence_type: str = Field(min_length=1, max_length=64)
    evidence_ref: str | None = Field(default=None, max_length=255)
    delivered_at: datetime | None = None
    lines: list[DeliveryLineCreate] = Field(min_length=1)


class DeliveryReview(StrictInputSchema):
    expected_version: RowVersionInt
    review_status: DeliveryReviewStatus
    lines: list[DeliveryLineConfirm] = Field(default_factory=list)
    reason: str = Field(min_length=1, max_length=2000)

    @field_validator("review_status")
    @classmethod
    def validate_terminal_decision(cls, value: DeliveryReviewStatus) -> DeliveryReviewStatus:
        if value not in (DeliveryReviewStatus.VERIFIED, DeliveryReviewStatus.REJECTED):
            raise ValueError("review_status must be 'verified' or 'rejected'")
        return value


class DeliveryRead(TimestampedReadSchema):
    id: uuid.UUID
    mission_id: uuid.UUID
    assignment_id: uuid.UUID | None = None
    reported_by_id: uuid.UUID | None = None
    client_observation_id: str
    handoff_reference: str
    evidence_type: str
    evidence_ref: str | None = None
    review_status: DeliveryReviewStatus
    reviewed_by_id: uuid.UUID | None = None
    reviewed_at: datetime | None = None
    review_reason: str | None = None
    delivered_at: datetime | None = None
    row_version: RowVersionInt
    lines: list[DeliveryLineRead] = Field(default_factory=list)


class FeedbackCreate(StrictInputSchema):
    incident_id: uuid.UUID
    mission_id: uuid.UUID | None = None
    delivery_id: uuid.UUID | None = None
    narrative: str = Field(min_length=1, max_length=4000)


class FeedbackRead(ORMReadSchema):
    """Feedback summary excluding restricted narrative text."""

    id: uuid.UUID
    incident_id: uuid.UUID
    mission_id: uuid.UUID | None = None
    delivery_id: uuid.UUID | None = None
    submitted_by_user_id: uuid.UUID | None = None
    created_at: datetime
