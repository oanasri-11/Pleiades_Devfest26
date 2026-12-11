"""Geography and incident ORM models: Region, Incident, and Assessment."""

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any
import uuid

from sqlalchemy import DateTime, ForeignKey, JSON, Numeric, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import (
    IncidentSeverity,
    IncidentStatus,
    ObserverType,
    VerificationStatus,
    sa_enum,
)

if TYPE_CHECKING:
    from app.models.device import Device
    from app.models.identity import User
    from app.models.mission import Mission
    from app.models.need import Need
    from app.models.organization import Organization


class Region(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Hierarchical geographic region without hardcoded administrative levels."""

    __tablename__ = "regions"

    name: Mapped[str] = mapped_column(String(200), index=True, nullable=False)
    code: Mapped[str | None] = mapped_column(String(64), unique=True, index=True, nullable=True)
    level_type: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    parent_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("regions.id", ondelete="RESTRICT"),
        index=True,
        nullable=True,
    )
    latitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6), nullable=True)
    longitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6), nullable=True)
    metadata_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)

    parent: Mapped["Region | None"] = relationship(
        back_populates="children",
        remote_side="Region.id",
        foreign_keys=[parent_id],
    )
    children: Mapped[list["Region"]] = relationship(
        back_populates="parent",
        foreign_keys=[parent_id],
    )
    incidents: Mapped[list["Incident"]] = relationship(
        back_populates="primary_region",
        foreign_keys="Incident.primary_region_id",
    )


class Incident(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Emergency or humanitarian incident anchored to a primary region.

    Designed so multi-region coverage can later extend cleanly via a dedicated
    association table without breaking `primary_region_id`.
    """

    __tablename__ = "incidents"

    title: Mapped[str] = mapped_column(String(255), nullable=False)
    code: Mapped[str | None] = mapped_column(String(64), unique=True, index=True, nullable=True)
    incident_type: Mapped[str] = mapped_column(String(80), index=True, nullable=False)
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
    primary_region_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("regions.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    affected_area_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    scope_metadata: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    latitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6), nullable=True)
    longitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6), nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    primary_region: Mapped["Region"] = relationship(
        back_populates="incidents",
        foreign_keys=[primary_region_id],
    )
    created_by: Mapped["User | None"] = relationship(
        foreign_keys=[created_by_id],
    )
    assessments: Mapped[list["Assessment"]] = relationship(
        back_populates="incident",
    )
    needs: Mapped[list["Need"]] = relationship(
        back_populates="incident",
    )
    missions: Mapped[list["Mission"]] = relationship(
        back_populates="incident",
    )


class Assessment(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Field or situational observation preserving observer provenance and verification state."""

    __tablename__ = "assessments"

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
        ForeignKey("devices.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    observer_label: Mapped[str | None] = mapped_column(String(200), nullable=True)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    verification_status: Mapped[VerificationStatus] = mapped_column(
        sa_enum(VerificationStatus, name="assessment_verification_status"),
        default=VerificationStatus.UNVERIFIED,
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
    findings: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    latitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6), nullable=True)
    longitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6), nullable=True)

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
    observer_device: Mapped["Device | None"] = relationship(
        foreign_keys=[observer_device_id],
    )
    verified_by: Mapped["User | None"] = relationship(
        foreign_keys=[verified_by_id],
    )
