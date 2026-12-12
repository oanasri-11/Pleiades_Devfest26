"""Humanitarian Discovery Map: geographic zones, field observations and discovery missions."""

from datetime import datetime
import uuid

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, utc_now


class DiscoveryZone(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Rectangular monitoring cell inside an incident's disaster scope (MVP stand-in for real polygons)."""

    __tablename__ = "discovery_zones"

    incident_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("incidents.id", ondelete="CASCADE"), index=True, nullable=False)
    code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    min_lat: Mapped[float] = mapped_column(Float, nullable=False)
    min_lon: Mapped[float] = mapped_column(Float, nullable=False)
    max_lat: Mapped[float] = mapped_column(Float, nullable=False)
    max_lon: Mapped[float] = mapped_column(Float, nullable=False)
    polygon: Mapped[list | None] = mapped_column(JSON, nullable=True)  # [[lat, lon], ...]; bbox above is its bounding box (None = plain rectangle)
    population_estimate: Mapped[int | None] = mapped_column(Integer, nullable=True)  # None = unknown (never treated as zero)
    exposure: Mapped[str | None] = mapped_column(String(16), nullable=True)  # high | medium | low | None = unknown
    accessibility: Mapped[str] = mapped_column(String(16), default="unknown", nullable=False)  # accessible | restricted | inaccessible | unknown


class DiscoveryMission(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Exploration mission for one zone; backed by a regular Mission (assessment type) for the shared mission system."""

    __tablename__ = "discovery_missions"

    zone_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("discovery_zones.id", ondelete="CASCADE"), index=True, nullable=False)
    incident_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("incidents.id", ondelete="CASCADE"), index=True, nullable=False)
    organization_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False)
    mission_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("missions.id", ondelete="RESTRICT"), unique=True, nullable=False)
    objective: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="pending", index=True, nullable=False)
    assigned_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_by_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)


class DiscoveryObservation(UUIDPrimaryKeyMixin, Base):
    """One piece of evidence for a zone. `observed_at` = when it happened, `recorded_at` = when it reached the server (sync time)."""

    __tablename__ = "discovery_observations"

    zone_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("discovery_zones.id", ondelete="CASCADE"), index=True, nullable=False)
    mission_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("discovery_missions.id", ondelete="SET NULL"), nullable=True)
    kind: Mapped[str] = mapped_column(String(24), index=True, nullable=False)  # request_origin | collection | visit | assessment
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    lon: Mapped[float | None] = mapped_column(Float, nullable=True)
    request_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    outcome: Mapped[str | None] = mapped_column(String(32), nullable=True)  # assessments: needs_confirmed | no_urgent_needs_found | partial | inaccessible
    trusted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)  # submitted by an authorized, authenticated field user
    submitted_by_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    note: Mapped[str | None] = mapped_column(String(500), nullable=True)
