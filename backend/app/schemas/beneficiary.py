"""Beneficiary Pydantic v2 schemas separating restricted identity fields from summary views."""

from datetime import datetime
import uuid

from pydantic import Field, model_validator

from app.models.enums import BeneficiaryType, HouseholdRelationshipRole, IdentityLinkType
from app.schemas.common import (
    ORMReadSchema,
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
    organization_id: uuid.UUID | None = None
    location_description: str | None = Field(default=None, max_length=2000)
    vulnerability_notes: str | None = Field(default=None, max_length=5000)
    qr_reference: str | None = Field(default=None, min_length=1, max_length=64)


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
    organization_id: uuid.UUID | None = None
    location_description: str | None = Field(default=None, max_length=2000)
    vulnerability_notes: str | None = Field(default=None, max_length=5000)
    qr_reference: str | None = Field(default=None, min_length=1, max_length=64)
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
    organization_id: uuid.UUID | None = None
    is_active: bool
    row_version: RowVersionInt


class BeneficiaryRestrictedRead(BeneficiarySummaryRead):
    """Restricted beneficiary view for authorized case staff."""

    full_name: str | None = None
    contact_phone: PhoneStr | None = None
    location_description: str | None = None
    vulnerability_notes: str | None = None
    qr_reference: str | None = None


class DuplicateCandidateRead(ORMReadSchema):
    """Restricted candidate match listing matching attribute categories without PII."""

    beneficiary_id: uuid.UUID
    match_reasons: list[str]


class IdentityLinkCreate(StrictInputSchema):
    source_beneficiary_id: uuid.UUID
    target_beneficiary_id: uuid.UUID
    link_type: IdentityLinkType
    effective_beneficiary_id: uuid.UUID | None = None
    reverses_link_id: uuid.UUID | None = None
    reason: str = Field(min_length=1, max_length=2000)

    @model_validator(mode="after")
    def validate_link_rules(self) -> "IdentityLinkCreate":
        if self.source_beneficiary_id == self.target_beneficiary_id:
            raise ValueError("source_beneficiary_id and target_beneficiary_id must differ")
        if self.link_type == IdentityLinkType.REVERSAL and self.reverses_link_id is None:
            raise ValueError("reverses_link_id is required when link_type is 'reversal'")
        if (
            self.effective_beneficiary_id is not None
            and self.effective_beneficiary_id
            not in (self.source_beneficiary_id, self.target_beneficiary_id)
        ):
            raise ValueError(
                "effective_beneficiary_id must be either source_beneficiary_id or target_beneficiary_id"
            )
        return self


class IdentityLinkRead(ORMReadSchema):
    id: uuid.UUID
    source_beneficiary_id: uuid.UUID
    target_beneficiary_id: uuid.UUID
    link_type: IdentityLinkType
    effective_beneficiary_id: uuid.UUID | None = None
    reverses_link_id: uuid.UUID | None = None
    reviewer_user_id: uuid.UUID | None = None
    reason: str
    created_at: datetime
