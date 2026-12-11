"""Geography and incident Pydantic v2 schemas: Region, Incident, and Assessment."""

from datetime import datetime
from typing import Any
import uuid

from pydantic import BaseModel, Field

from app.models.enums import (
    IncidentSeverity,
    IncidentStatus,
    ObserverType,
    VerificationStatus,
)
from app.schemas.common import Latitude, Longitude, TimestampedReadSchema


class RegionBase(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    code: str | None = Field(default=None, min_length=1, max_length=64)
    level_type: str = Field(min_length=1, max_length=64)
    parent_id: uuid.UUID | None = None
    latitude: Latitude | None = None
    longitude: Longitude | None = None
    metadata_json: dict[str, Any] | None = None


class RegionCreate(RegionBase):
    pass


class RegionUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    code: str | None = Field(default=None, min_length=1, max_length=64)
    level_type: str | None = Field(default=None, min_length=1, max_length=64)
    parent_id: uuid.UUID | None = None
    latitude: Latitude | None = None
    longitude: Longitude | None = None
    metadata_json: dict[str, Any] | None = None


class RegionRead(RegionBase, TimestampedReadSchema):
    id: uuid.UUID


class IncidentBase(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    code: str | None = Field(default=None, min_length=1, max_length=64)
    incident_type: str = Field(min_length=1, max_length=80)
    severity: IncidentSeverity
    primary_region_id: uuid.UUID
    affected_area_notes: str | None = Field(default=None, max_length=5000)
    scope_metadata: dict[str, Any] | None = None
    latitude: Latitude | None = None
    longitude: Longitude | None = None
    started_at: datetime
    description: str | None = Field(default=None, max_length=10000)


class IncidentCreate(IncidentBase):
    status: IncidentStatus = IncidentStatus.ACTIVE
    created_by_id: uuid.UUID | None = None


class IncidentUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    incident_type: str | None = Field(default=None, min_length=1, max_length=80)
    severity: IncidentSeverity | None = None
    status: IncidentStatus | None = None
    primary_region_id: uuid.UUID | None = None
    affected_area_notes: str | None = Field(default=None, max_length=5000)
    scope_metadata: dict[str, Any] | None = None
    latitude: Latitude | None = None
    longitude: Longitude | None = None
    resolved_at: datetime | None = None
    description: str | None = Field(default=None, max_length=10000)


class IncidentRead(IncidentBase, TimestampedReadSchema):
    id: uuid.UUID
    status: IncidentStatus
    resolved_at: datetime | None = None
    created_by_id: uuid.UUID | None = None


class AssessmentBase(BaseModel):
    incident_id: uuid.UUID | None = None
    region_id: uuid.UUID
    observer_type: ObserverType
    observer_user_id: uuid.UUID | None = None
    observer_organization_id: uuid.UUID | None = None
    observer_device_id: uuid.UUID | None = None
    observer_label: str | None = Field(default=None, max_length=200)
    observed_at: datetime
    summary: str = Field(min_length=1, max_length=10000)
    findings: dict[str, Any] | None = None
    latitude: Latitude | None = None
    longitude: Longitude | None = None


class AssessmentCreate(AssessmentBase):
    pass


class AssessmentUpdate(BaseModel):
    verification_status: VerificationStatus | None = None
    verified_by_id: uuid.UUID | None = None
    verified_at: datetime | None = None
    summary: str | None = Field(default=None, min_length=1, max_length=10000)
    findings: dict[str, Any] | None = None


class AssessmentRead(AssessmentBase, TimestampedReadSchema):
    id: uuid.UUID
    verification_status: VerificationStatus
    verified_by_id: uuid.UUID | None = None
    verified_at: datetime | None = None
