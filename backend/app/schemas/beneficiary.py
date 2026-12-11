"""Beneficiary Pydantic v2 schemas separating restricted identity fields from summary views."""

import uuid

from pydantic import Field

from app.models.enums import BeneficiaryType, HouseholdRelationshipRole
from app.schemas.common import (
    PhoneStr,
    PositiveInt,
    RowVersionInt,
    StrictInputSchema,
    TimestampedReadSchema,
)


class BeneficiaryCreate(StrictInputSchema):
    beneficiary_type: BeneficiaryType
    household_id: uuid.UUID | None = None
    household_relationship: HouseholdRelationshipRole | None = None
    full_name: str | None = Field(default=None, min_length=1, max_length=200)
    contact_phone: PhoneStr | None = None
    approximate_age: int | None = Field(default=None, ge=0, le=150)
    gender: str | None = Field(default=None, max_length=32)
    household_size: PositiveInt | None = None
    region_id: uuid.UUID | None = None
    location_description: str | None = Field(default=None, max_length=2000)
    vulnerability_notes: str | None = Field(default=None, max_length=5000)


class BeneficiaryUpdate(StrictInputSchema):
    expected_version: RowVersionInt
    household_id: uuid.UUID | None = None
    household_relationship: HouseholdRelationshipRole | None = None
    full_name: str | None = Field(default=None, min_length=1, max_length=200)
    contact_phone: PhoneStr | None = None
    approximate_age: int | None = Field(default=None, ge=0, le=150)
    gender: str | None = Field(default=None, max_length=32)
    household_size: PositiveInt | None = None
    region_id: uuid.UUID | None = None
    location_description: str | None = Field(default=None, max_length=2000)
    vulnerability_notes: str | None = Field(default=None, max_length=5000)
    is_active: bool | None = None


class BeneficiarySummaryRead(TimestampedReadSchema):
    """Non-identifying operational summary without restricted name, phone, or exact address."""

    id: uuid.UUID
    beneficiary_type: BeneficiaryType
    household_id: uuid.UUID | None = None
    household_relationship: HouseholdRelationshipRole | None = None
    approximate_age: int | None = None
    gender: str | None = None
    household_size: PositiveInt | None = None
    region_id: uuid.UUID | None = None
    is_active: bool
    row_version: RowVersionInt


class BeneficiaryRestrictedRead(BeneficiarySummaryRead):
    """Restricted beneficiary view for authorized case staff."""

    full_name: str | None = None
    contact_phone: PhoneStr | None = None
    location_description: str | None = None
    vulnerability_notes: str | None = None
