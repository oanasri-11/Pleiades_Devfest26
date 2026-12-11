"""Beneficiary Pydantic v2 schemas: Person, Household, HouseholdMember, IdentityLink."""

from datetime import date, datetime
from decimal import Decimal
from typing import Any
import uuid

from pydantic import BaseModel, Field, model_validator

from app.models.enums import (
    HouseholdRelationshipRole,
    HouseholdStatus,
    IdentityLinkType,
    IdentityReviewStatus,
)
from app.schemas.common import Latitude, Longitude, PhoneStr, TimestampedReadSchema


class PersonBase(BaseModel):
    user_id: uuid.UUID | None = None
    full_name: str | None = Field(default=None, min_length=1, max_length=200)
    preferred_name: str | None = Field(default=None, max_length=120)
    date_of_birth: date | None = None
    approximate_age: int | None = Field(default=None, ge=0, le=150)
    gender: str | None = Field(default=None, max_length=32)
    phone: PhoneStr | None = None
    primary_region_id: uuid.UUID | None = None
    vulnerability_notes: str | None = Field(default=None, max_length=5000)


class PersonCreate(PersonBase):
    pass


class PersonUpdate(PersonBase):
    is_active: bool | None = None


class PersonRead(PersonBase, TimestampedReadSchema):
    id: uuid.UUID
    is_active: bool
    merged_into_person_id: uuid.UUID | None = None


class HouseholdBase(BaseModel):
    label: str | None = Field(default=None, max_length=200)
    region_id: uuid.UUID | None = None
    address_description: str | None = Field(default=None, max_length=2000)
    latitude: Latitude | None = None
    longitude: Longitude | None = None
    declared_size: int | None = Field(default=None, ge=1)
    vulnerability_flags: dict[str, Any] | None = None


class HouseholdCreate(HouseholdBase):
    status: HouseholdStatus = HouseholdStatus.ACTIVE


class HouseholdUpdate(HouseholdBase):
    status: HouseholdStatus | None = None


class HouseholdRead(HouseholdBase, TimestampedReadSchema):
    id: uuid.UUID
    status: HouseholdStatus


class HouseholdMemberBase(BaseModel):
    household_id: uuid.UUID
    person_id: uuid.UUID
    relationship_role: HouseholdRelationshipRole = HouseholdRelationshipRole.OTHER
    is_primary_contact: bool = False
    notes: str | None = Field(default=None, max_length=2000)


class HouseholdMemberCreate(HouseholdMemberBase):
    joined_at: datetime | None = None


class HouseholdMemberUpdate(BaseModel):
    relationship_role: HouseholdRelationshipRole | None = None
    is_primary_contact: bool | None = None
    left_at: datetime | None = None
    is_current: bool | None = None
    notes: str | None = Field(default=None, max_length=2000)


class HouseholdMemberRead(HouseholdMemberBase, TimestampedReadSchema):
    id: uuid.UUID
    joined_at: datetime
    left_at: datetime | None = None
    is_current: bool


class IdentityLinkBase(BaseModel):
    source_person_id: uuid.UUID
    target_person_id: uuid.UUID
    link_type: IdentityLinkType = IdentityLinkType.DUPLICATE_CANDIDATE
    confidence_score: Decimal | None = Field(default=None, ge=Decimal("0"), le=Decimal("1"))
    match_reasons: dict[str, Any] | None = None

    @model_validator(mode="after")
    def check_distinct_persons(self) -> "IdentityLinkBase":
        if self.source_person_id == self.target_person_id:
            raise ValueError("source_person_id and target_person_id must be distinct")
        return self


class IdentityLinkCreate(IdentityLinkBase):
    pass


class IdentityLinkUpdate(BaseModel):
    link_type: IdentityLinkType | None = None
    review_status: IdentityReviewStatus | None = None
    reviewed_by_id: uuid.UUID | None = None
    reviewed_at: datetime | None = None
    review_notes: str | None = Field(default=None, max_length=2000)


class IdentityLinkRead(IdentityLinkBase, TimestampedReadSchema):
    id: uuid.UUID
    review_status: IdentityReviewStatus
    reviewed_by_id: uuid.UUID | None = None
    reviewed_at: datetime | None = None
    review_notes: str | None = None
