"""Needs Pydantic v2 schemas: Need and NeedRevision."""

from datetime import datetime
import uuid

from pydantic import Field, model_validator

from app.models.enums import (
    NeedCategory,
    NeedFulfillmentStatus,
    NeedPriority,
    NeedSubjectType,
    NeedVerificationStatus,
)
from app.schemas.common import (
    NonNegativeInt,
    ORMReadSchema,
    RowVersionInt,
    StrictInputSchema,
    TimestampedReadSchema,
)


class NeedCreate(StrictInputSchema):
    incident_id: uuid.UUID
    region_id: uuid.UUID
    subject_type: NeedSubjectType
    subject_beneficiary_id: uuid.UUID | None = None
    source_report_id: uuid.UUID | None = None
    assessment_id: uuid.UUID | None = None
    item_id: uuid.UUID | None = None
    service_scope: str | None = Field(default=None, min_length=1, max_length=120)
    category: NeedCategory
    priority: NeedPriority = NeedPriority.ROUTINE
    owner_user_id: uuid.UUID | None = None
    owner_organization_id: uuid.UUID | None = None
    required_quantity: NonNegativeInt | None = None

    @model_validator(mode="after")
    def validate_subject_and_target(self) -> "NeedCreate":
        if (
            self.subject_type == NeedSubjectType.BENEFICIARY
            and self.subject_beneficiary_id is None
        ):
            raise ValueError(
                "subject_beneficiary_id is required when subject_type is 'beneficiary'"
            )
        if self.item_id is None and self.service_scope is None:
            raise ValueError("Either item_id or service_scope must be provided")
        return self


class NeedUpdate(StrictInputSchema):
    expected_version: RowVersionInt
    priority: NeedPriority | None = None
    verification_status: NeedVerificationStatus | None = None
    fulfillment_status: NeedFulfillmentStatus | None = None
    required_quantity: NonNegativeInt | None = None
    reconciliation_hold: bool | None = None
    override_reason: str | None = Field(default=None, max_length=2000)


class NeedRead(TimestampedReadSchema):
    id: uuid.UUID
    incident_id: uuid.UUID
    region_id: uuid.UUID
    subject_type: NeedSubjectType
    subject_beneficiary_id: uuid.UUID | None = None
    source_report_id: uuid.UUID | None = None
    assessment_id: uuid.UUID | None = None
    item_id: uuid.UUID | None = None
    service_scope: str | None = None
    category: NeedCategory
    priority: NeedPriority
    owner_user_id: uuid.UUID | None = None
    owner_organization_id: uuid.UUID | None = None
    verification_status: NeedVerificationStatus
    fulfillment_status: NeedFulfillmentStatus
    reconciliation_hold: bool
    required_quantity: NonNegativeInt | None = None
    confirmed_quantity: NonNegativeInt
    allocated_quantity: NonNegativeInt
    pledged_quantity: NonNegativeInt
    verified_by_id: uuid.UUID | None = None
    verified_at: datetime | None = None
    override_reason: str | None = None
    row_version: RowVersionInt


class NeedRevisionCreate(StrictInputSchema):
    need_id: uuid.UUID
    expected_version: RowVersionInt
    target_quantity: NonNegativeInt | None = None
    priority: NeedPriority
    verification_status: NeedVerificationStatus
    rationale: str = Field(min_length=1, max_length=5000)


class NeedRevisionRead(ORMReadSchema):
    id: uuid.UUID
    need_id: uuid.UUID
    revision_number: int
    previous_version: int
    target_quantity: NonNegativeInt | None = None
    priority: NeedPriority
    verification_status: NeedVerificationStatus
    rationale: str
    actor_user_id: uuid.UUID | None = None
    created_at: datetime
