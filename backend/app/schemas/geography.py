"""Geography and incident Pydantic v2 schemas: Region, Incident, and Assessment."""

from datetime import datetime
import uuid

from pydantic import Field, model_validator

from app.database.base import ensure_aware
from app.models.enums import (
    IncidentSeverity,
    IncidentStatus,
    ObserverType,
    SourceConfidence,
    VerificationStatus,
)
from app.schemas.common import (
    Latitude,
    Longitude,
    NonNegativeInt,
    RowVersionInt,
    StrictInputSchema,
    TimestampedReadSchema,
)


class RegionCreate(StrictInputSchema):
    name: str = Field(min_length=1, max_length=200)
    code: str | None = Field(default=None, min_length=1, max_length=64)
    level_type: str = Field(min_length=1, max_length=64)
    timezone: str = Field(default="UTC", min_length=1, max_length=64)
    parent_id: uuid.UUID | None = None


class RegionUpdate(StrictInputSchema):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    code: str | None = Field(default=None, min_length=1, max_length=64)
    level_type: str | None = Field(default=None, min_length=1, max_length=64)
    timezone: str | None = Field(default=None, min_length=1, max_length=64)
    parent_id: uuid.UUID | None = None


class RegionRead(TimestampedReadSchema):
    id: uuid.UUID
    name: str
    code: str | None = None
    level_type: str
    timezone: str
    parent_id: uuid.UUID | None = None


class IncidentCreate(StrictInputSchema):
    title: str = Field(min_length=1, max_length=255)
    code: str | None = Field(default=None, min_length=1, max_length=64)
    hazard_type: str | None = Field(default=None, min_length=1, max_length=80)
    severity: IncidentSeverity
    status: IncidentStatus = IncidentStatus.ACTIVE
    region_id: uuid.UUID
    owner_user_id: uuid.UUID | None = None
    owner_organization_id: uuid.UUID | None = None
    started_at: datetime
    description: str | None = Field(default=None, max_length=10000)


class IncidentUpdate(StrictInputSchema):
    expected_version: RowVersionInt
    title: str | None = Field(default=None, min_length=1, max_length=255)
    hazard_type: str | None = Field(default=None, min_length=1, max_length=80)
    severity: IncidentSeverity | None = None
    status: IncidentStatus | None = None
    owner_user_id: uuid.UUID | None = None
    owner_organization_id: uuid.UUID | None = None
    resolved_at: datetime | None = None
    description: str | None = Field(default=None, max_length=10000)


class IncidentRead(TimestampedReadSchema):
    id: uuid.UUID
    title: str
    code: str | None = None
    hazard_type: str | None = None
    severity: IncidentSeverity
    status: IncidentStatus
    region_id: uuid.UUID
    owner_user_id: uuid.UUID | None = None
    owner_organization_id: uuid.UUID | None = None
    started_at: datetime
    resolved_at: datetime | None = None
    description: str | None = None
    row_version: RowVersionInt


class AssessmentCreate(StrictInputSchema):
    incident_id: uuid.UUID | None = None
    region_id: uuid.UUID
    coverage_area_label: str | None = Field(default=None, max_length=200)
    population_denominator: NonNegativeInt | None = None
    period_start: datetime | None = None
    period_end: datetime | None = None
    observer_type: ObserverType
    observer_user_id: uuid.UUID | None = None
    observer_organization_id: uuid.UUID | None = None
    observer_device_id: uuid.UUID | None = None
    observed_at: datetime
    source_confidence: SourceConfidence | None = None
    summary: str = Field(min_length=1, max_length=10000)
    latitude: Latitude | None = None
    longitude: Longitude | None = None

    @model_validator(mode="after")
    def validate_period_range(self) -> "AssessmentCreate":
        if (
            self.period_start is not None
            and self.period_end is not None
            and ensure_aware(self.period_end) < ensure_aware(self.period_start)
        ):
            raise ValueError("period_end must not be earlier than period_start")
        return self


class AssessmentUpdate(StrictInputSchema):
    expected_version: RowVersionInt
    verification_status: VerificationStatus | None = None
    summary: str | None = Field(default=None, min_length=1, max_length=10000)


class AssessmentRead(TimestampedReadSchema):
    id: uuid.UUID
    incident_id: uuid.UUID | None = None
    region_id: uuid.UUID
    coverage_area_label: str | None = None
    population_denominator: NonNegativeInt | None = None
    period_start: datetime | None = None
    period_end: datetime | None = None
    observer_type: ObserverType
    observer_user_id: uuid.UUID | None = None
    observer_organization_id: uuid.UUID | None = None
    observer_device_id: uuid.UUID | None = None
    observed_at: datetime
    recorded_at: datetime
    source_confidence: SourceConfidence | None = None
    verification_status: VerificationStatus
    verified_by_id: uuid.UUID | None = None
    verified_at: datetime | None = None
    summary: str
    row_version: RowVersionInt


class AssessmentRestrictedRead(AssessmentRead):
    """Restricted operational view including precise site coordinates."""

    latitude: Latitude | None = None
    longitude: Longitude | None = None
