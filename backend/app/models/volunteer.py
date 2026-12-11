"""Volunteer ORM models: VolunteerProfile, Skill, VolunteerSkill, Credential, MissionAssignment."""

from datetime import date, datetime
from typing import TYPE_CHECKING
import uuid

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, utc_now
from app.models.enums import (
    CredentialVerificationStatus,
    MissionAssignmentStatus,
    SkillProficiencyLevel,
    SkillVerificationStatus,
    VolunteerAvailabilityStatus,
    sa_enum,
)

if TYPE_CHECKING:
    from app.models.geography import Region
    from app.models.identity import User
    from app.models.mission import Mission


class VolunteerProfile(TimestampMixin, Base):
    """One-to-one volunteer extension of a User using a shared primary key."""

    __tablename__ = "volunteer_profiles"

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
    base_region_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("regions.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    emergency_contact_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    emergency_contact_phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    has_transport: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    user: Mapped["User"] = relationship(
        back_populates="volunteer_profile",
        foreign_keys=[user_id],
    )
    base_region: Mapped["Region | None"] = relationship(
        foreign_keys=[base_region_id],
    )
    skills: Mapped[list["VolunteerSkill"]] = relationship(
        back_populates="volunteer",
        cascade="all, delete-orphan",
    )
    credentials: Mapped[list["Credential"]] = relationship(
        back_populates="volunteer",
    )
    assignments: Mapped[list["MissionAssignment"]] = relationship(
        back_populates="volunteer",
    )


class Skill(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Catalog of volunteer skills and competencies."""

    __tablename__ = "skills"

    code: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    category: Mapped[str | None] = mapped_column(String(80), index=True, nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    volunteer_links: Mapped[list["VolunteerSkill"]] = relationship(
        back_populates="skill",
    )


class VolunteerSkill(TimestampMixin, Base):
    """Association entity linking volunteer profiles to skills with verification status."""

    __tablename__ = "volunteer_skills"

    volunteer_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("volunteer_profiles.user_id", ondelete="CASCADE"),
        primary_key=True,
    )
    skill_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("skills.id", ondelete="RESTRICT"),
        primary_key=True,
    )
    proficiency_level: Mapped[SkillProficiencyLevel] = mapped_column(
        sa_enum(SkillProficiencyLevel, name="skill_proficiency_level"),
        default=SkillProficiencyLevel.INTERMEDIATE,
        nullable=False,
    )
    verification_status: Mapped[SkillVerificationStatus] = mapped_column(
        sa_enum(SkillVerificationStatus, name="skill_verification_status"),
        default=SkillVerificationStatus.SELF_REPORTED,
        index=True,
        nullable=False,
    )
    verified_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    volunteer: Mapped["VolunteerProfile"] = relationship(
        back_populates="skills",
        foreign_keys=[volunteer_user_id],
    )
    skill: Mapped["Skill"] = relationship(
        back_populates="volunteer_links",
        foreign_keys=[skill_id],
    )
    verified_by: Mapped["User | None"] = relationship(
        foreign_keys=[verified_by_id],
    )


class Credential(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Formal license, certification, or credential held by a volunteer."""

    __tablename__ = "credentials"

    volunteer_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("volunteer_profiles.user_id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    credential_type: Mapped[str] = mapped_column(String(100), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    credential_number: Mapped[str | None] = mapped_column(String(120), nullable=True)
    issuing_authority: Mapped[str] = mapped_column(String(255), nullable=False)
    issued_at: Mapped[date | None] = mapped_column(Date, nullable=True)
    expires_at: Mapped[date | None] = mapped_column(Date, index=True, nullable=True)
    verification_status: Mapped[CredentialVerificationStatus] = mapped_column(
        sa_enum(CredentialVerificationStatus, name="credential_verification_status"),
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

    volunteer: Mapped["VolunteerProfile"] = relationship(
        back_populates="credentials",
        foreign_keys=[volunteer_user_id],
    )
    verified_by: Mapped["User | None"] = relationship(
        foreign_keys=[verified_by_id],
    )


class MissionAssignment(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Assignment of a qualified volunteer to a mission with lifecycle timestamps."""

    __tablename__ = "mission_assignments"
    __table_args__ = (
        UniqueConstraint("mission_id", "volunteer_user_id", name="uq_mission_assignment_pair"),
    )

    mission_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("missions.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    volunteer_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("volunteer_profiles.user_id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    role_in_mission: Mapped[str | None] = mapped_column(String(100), nullable=True)
    status: Mapped[MissionAssignmentStatus] = mapped_column(
        sa_enum(MissionAssignmentStatus, name="mission_assignment_status"),
        default=MissionAssignmentStatus.ASSIGNED,
        index=True,
        nullable=False,
    )
    assigned_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    assigned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    mission: Mapped["Mission"] = relationship(
        back_populates="assignments",
        foreign_keys=[mission_id],
    )
    volunteer: Mapped["VolunteerProfile"] = relationship(
        back_populates="assignments",
        foreign_keys=[volunteer_user_id],
    )
    assigned_by: Mapped["User | None"] = relationship(
        foreign_keys=[assigned_by_id],
    )
