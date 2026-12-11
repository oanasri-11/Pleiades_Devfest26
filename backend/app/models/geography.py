"""Geography and incident ORM models: Region, Incident, and Assessment."""

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING
import uuid

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, Numeric, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, utc_now
from app.models.enums import (
    IncidentSeverity,
    IncidentStatus,
    ObserverType,
    SourceConfidence,
    VerificationStatus,
    sa_enum,
)

if TYPE_CHECKING:
    from app.models.device import DeviceIdentity
    from app.models.identity import User
    from app.models.mission import Mission
    from app.models.need import Need
    from app.models.organization import Organization
    from app.models.report import Report


class Region(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Hierarchical geographic region with configurable time zone."""

    __tablename__ = "regions"

    name: Mapped[str] = mapped_column(String(200), index=True, nullable=False)
    code: Mapped[str | None] = mapped_column(String(64), unique=True, index=True, nullable=True)
    level_type: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), default="UTC", nullable=False)
    parent_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("regions.id", ondelete="RESTRICT"),
        index=True,
        nullable=True,
    )

    parent: Mapped["Region | None"] = relationship(
        back_populates="children",
        remote_side="Region.id",
        foreign_keys=[parent_id],
    )
    children: Mapped[list["Region"]] = relationship(
        back_populates="parent",
        foreign_keys=[parent_id],
        passive_deletes="all",
    )
    incidents: Mapped[list["Incident"]] = relationship(
        back_populates="region",
        foreign_keys="Incident.region_id",
        passive_deletes="all",
    )


class Incident(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Coordination case anchored to an owner, region, and optional hazard.

    Exact incident sites belong in restricted Report or Assessment records.
    """

    __tablename__ = "incidents"
    __table_args__ = (
        CheckConstraint("row_version >= 1", name="incident_row_version_positive"),
    )

    title: Mapped[str] = mapped_column(String(255), nullable=False)
    code: Mapped[str | None] = mapped_column(String(64), unique=True, index=True, nullable=True)
    hazard_type: Mapped[str | None] = mapped_column(String(80), index=True, nullable=True)
    severity: Mapped[IncidentSeverity] = mapped_column(
        sa_enum(IncidentSeverity, name="incident_severity"),
        index=True,
        nullable=False,
    )
    status: Mapped[IncidentStatus] = mapped_column(
        sa_enum(IncidentStatus, name="incident_status"),
        default=IncidentStatus.ACTIVE,
        index=True,
        nullable=False,
    )
    region_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("regions.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    owner_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    owner_organization_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    row_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    region: Mapped["Region"] = relationship(
        back_populates="incidents",
        foreign_keys=[region_id],
    )
    owner_user: Mapped["User | None"] = relationship(
        foreign_keys=[owner_user_id],
    )
    owner_organization: Mapped["Organization | None"] = relationship(
        foreign_keys=[owner_organization_id],
    )
    assessments: Mapped[list["Assessment"]] = relationship(
        back_populates="incident",
    )
    reports: Mapped[list["Report"]] = relationship(
        back_populates="incident",
    )
    needs: Mapped[list["Need"]] = relationship(
        back_populates="incident",
    )
    missions: Mapped[list["Mission"]] = relationship(
        back_populates="incident",
    )


class Assessment(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Coverage or situational assessment preserving provenance, denominator, and period."""

    __tablename__ = "assessments"
    __table_args__ = (
        CheckConstraint(
            "population_denominator IS NULL OR population_denominator >= 0",
            name="assessment_denominator_non_negative",
        ),
        CheckConstraint("row_version >= 1", name="assessment_row_version_positive"),
    )

    incident_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("incidents.id", ondelete="RESTRICT"),
        index=True,
        nullable=True,
    )
    region_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("regions.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    coverage_area_label: Mapped[str | None] = mapped_column(String(200), nullable=True)
    population_denominator: Mapped[int | None] = mapped_column(Integer, nullable=True)
    period_start: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    period_end: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    observer_type: Mapped[ObserverType] = mapped_column(
        sa_enum(ObserverType, name="observer_type"),
        nullable=False,
    )
    observer_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    observer_organization_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    observer_device_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("device_identities.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )
    source_confidence: Mapped[SourceConfidence | None] = mapped_column(
        sa_enum(SourceConfidence, name="assessment_source_confidence"),
        nullable=True,
    )
    verification_status: Mapped[VerificationStatus] = mapped_column(
        sa_enum(VerificationStatus, name="assessment_verification_status"),
        default=VerificationStatus.REPORTED,
        index=True,
        nullable=False,
    )
    verified_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    latitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6), nullable=True)
    longitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6), nullable=True)
    row_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    incident: Mapped["Incident | None"] = relationship(
        back_populates="assessments",
        foreign_keys=[incident_id],
    )
    region: Mapped["Region"] = relationship(
        foreign_keys=[region_id],
    )
    observer_user: Mapped["User | None"] = relationship(
        foreign_keys=[observer_user_id],
    )
    observer_organization: Mapped["Organization | None"] = relationship(
        foreign_keys=[observer_organization_id],
    )
    observer_device: Mapped["DeviceIdentity | None"] = relationship(
        foreign_keys=[observer_device_id],
    )
    verified_by: Mapped["User | None"] = relationship(
        foreign_keys=[verified_by_id],
    )
