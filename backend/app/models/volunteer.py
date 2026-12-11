"""Volunteer, qualification, availability, and assignment ORM models."""

from datetime import date, datetime
from typing import TYPE_CHECKING, Any
import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, utc_now
from app.models.enums import (
    AssignmentStatus,
    CredentialVerificationStatus,
    VolunteerAvailabilityStatus,
    sa_enum,
)

if TYPE_CHECKING:
    from app.models.geography import Region
    from app.models.identity import User
    from app.models.mission import Mission


class Skill(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Skill taxonomy catalog used by qualifications and mission eligibility checks."""

    __tablename__ = "skills"

    code: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    category: Mapped[str | None] = mapped_column(String(80), index=True, nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    qualifications: Mapped[list["Qualification"]] = relationship(
        back_populates="skill",
        passive_deletes="all",
    )


class Qualification(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Verified credential and skill record proving an account's qualification."""

    __tablename__ = "qualifications"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    skill_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("skills.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    credential_title: Mapped[str] = mapped_column(String(200), nullable=False)
    credential_number: Mapped[str | None] = mapped_column(String(120), nullable=True)
    issuing_authority: Mapped[str] = mapped_column(String(255), nullable=False)
    issued_at: Mapped[date | None] = mapped_column(Date, nullable=True)
    valid_from: Mapped[date | None] = mapped_column(Date, nullable=True)
    valid_until: Mapped[date | None] = mapped_column(Date, index=True, nullable=True)
    verification_status: Mapped[CredentialVerificationStatus] = mapped_column(
        sa_enum(CredentialVerificationStatus, name="qualification_verification_status"),
        default=CredentialVerificationStatus.PENDING,
        index=True,
        nullable=False,
    )
    verified_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    user: Mapped["User"] = relationship(
        back_populates="qualifications",
        foreign_keys=[user_id],
    )
    skill: Mapped["Skill"] = relationship(
        back_populates="qualifications",
        foreign_keys=[skill_id],
    )
    verified_by: Mapped["User | None"] = relationship(
        foreign_keys=[verified_by_id],
    )


class Availability(Base):
    """One-to-one volunteer availability, approximate working area, and freshness record."""

    __tablename__ = "availabilities"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        primary_key=True,
    )
    availability_status: Mapped[VolunteerAvailabilityStatus] = mapped_column(
        sa_enum(VolunteerAvailabilityStatus, name="volunteer_availability_status"),
        default=VolunteerAvailabilityStatus.AVAILABLE,
        index=True,
        nullable=False,
    )
    approx_region_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("regions.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    work_area_label: Mapped[str | None] = mapped_column(String(200), nullable=True)
    has_transport: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    access_constraints: Mapped[str | None] = mapped_column(Text, nullable=True)
    refreshed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        index=True,
        nullable=False,
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        onupdate=utc_now,
        nullable=False,
    )

    user: Mapped["User"] = relationship(
        back_populates="availability",
        foreign_keys=[user_id],
    )
    approx_region: Mapped["Region | None"] = relationship(
        foreign_keys=[approx_region_id],
    )


class Assignment(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Mission staff/volunteer assignment with eligibility evidence and response lifecycle."""

    __tablename__ = "assignments"
    __table_args__ = (
        UniqueConstraint("mission_id", "user_id", name="uq_assignment_mission_user"),
        CheckConstraint("row_version >= 1", name="assignment_row_version_positive"),
    )

    mission_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("missions.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    role_in_mission: Mapped[str | None] = mapped_column(String(100), nullable=True)
    status: Mapped[AssignmentStatus] = mapped_column(
        sa_enum(AssignmentStatus, name="assignment_status"),
        default=AssignmentStatus.OFFERED,
        index=True,
        nullable=False,
    )
    offered_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    offered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )
    responded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    qualification_snapshot: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    row_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    mission: Mapped["Mission"] = relationship(
        back_populates="assignments",
        foreign_keys=[mission_id],
    )
    user: Mapped["User"] = relationship(
        foreign_keys=[user_id],
    )
    offered_by: Mapped["User | None"] = relationship(
        foreign_keys=[offered_by_id],
    )
