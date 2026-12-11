"""Beneficiary ORM models: Person, Household, HouseholdMember, and IdentityLink."""

from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any
import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, utc_now
from app.models.enums import (
    HouseholdRelationshipRole,
    HouseholdStatus,
    IdentityLinkType,
    IdentityReviewStatus,
    sa_enum,
)

if TYPE_CHECKING:
    from app.models.delivery import Delivery
    from app.models.geography import Region
    from app.models.identity import User
    from app.models.need import Need


class Person(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Individual beneficiary or contact who can exist without a registered user account."""

    __tablename__ = "persons"
    __table_args__ = (
        CheckConstraint(
            "approximate_age IS NULL OR (approximate_age >= 0 AND approximate_age <= 150)",
            name="person_approximate_age_range",
        ),
    )

    user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        unique=True,
        nullable=True,
    )
    full_name: Mapped[str | None] = mapped_column(String(200), index=True, nullable=True)
    preferred_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    date_of_birth: Mapped[date | None] = mapped_column(Date, nullable=True)
    approximate_age: Mapped[int | None] = mapped_column(Integer, nullable=True)
    gender: Mapped[str | None] = mapped_column(String(32), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(32), unique=True, index=True, nullable=True)
    national_id_hash: Mapped[str | None] = mapped_column(String(128), index=True, nullable=True)
    primary_region_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("regions.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    vulnerability_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    merged_into_person_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("persons.id", ondelete="SET NULL"),
        nullable=True,
    )

    user: Mapped["User | None"] = relationship(
        back_populates="person_record",
        foreign_keys=[user_id],
    )
    primary_region: Mapped["Region | None"] = relationship(
        foreign_keys=[primary_region_id],
    )
    merged_into: Mapped["Person | None"] = relationship(
        remote_side="Person.id",
        foreign_keys=[merged_into_person_id],
    )
    household_memberships: Mapped[list["HouseholdMember"]] = relationship(
        back_populates="person",
    )


class Household(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Household unit grouping one or more persons for assistance coordination."""

    __tablename__ = "households"
    __table_args__ = (
        CheckConstraint(
            "declared_size IS NULL OR declared_size >= 1",
            name="household_declared_size_positive",
        ),
    )

    label: Mapped[str | None] = mapped_column(String(200), index=True, nullable=True)
    region_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("regions.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    address_description: Mapped[str | None] = mapped_column(Text, nullable=True)
    latitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6), nullable=True)
    longitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6), nullable=True)
    declared_size: Mapped[int | None] = mapped_column(Integer, nullable=True)
    vulnerability_flags: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    status: Mapped[HouseholdStatus] = mapped_column(
        sa_enum(HouseholdStatus, name="household_status"),
        default=HouseholdStatus.ACTIVE,
        index=True,
        nullable=False,
    )

    region: Mapped["Region | None"] = relationship(
        foreign_keys=[region_id],
    )
    members: Mapped[list["HouseholdMember"]] = relationship(
        back_populates="household",
    )
    needs: Mapped[list["Need"]] = relationship(
        back_populates="household",
    )
    deliveries: Mapped[list["Delivery"]] = relationship(
        back_populates="household",
    )


class HouseholdMember(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Association entity preserving household membership, relationships, and history."""

    __tablename__ = "household_members"
    __table_args__ = (
        Index("ix_household_members_hh_person_current", "household_id", "person_id", "is_current"),
    )

    household_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("households.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    person_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("persons.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    relationship_role: Mapped[HouseholdRelationshipRole] = mapped_column(
        sa_enum(HouseholdRelationshipRole, name="household_relationship_role"),
        default=HouseholdRelationshipRole.OTHER,
        nullable=False,
    )
    is_primary_contact: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    joined_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )
    left_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    is_current: Mapped[bool] = mapped_column(Boolean, default=True, index=True, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    household: Mapped["Household"] = relationship(
        back_populates="members",
        foreign_keys=[household_id],
    )
    person: Mapped["Person"] = relationship(
        back_populates="household_memberships",
        foreign_keys=[person_id],
    )


class IdentityLink(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Candidate or reviewed duplicate-person link requiring explicit manual review."""

    __tablename__ = "identity_links"
    __table_args__ = (
        UniqueConstraint("source_person_id", "target_person_id", name="uq_identity_link_pair"),
        CheckConstraint(
            "source_person_id != target_person_id",
            name="identity_link_distinct_persons",
        ),
        CheckConstraint(
            "confidence_score IS NULL OR (confidence_score >= 0 AND confidence_score <= 1)",
            name="identity_link_confidence_range",
        ),
    )

    source_person_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("persons.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    target_person_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("persons.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    link_type: Mapped[IdentityLinkType] = mapped_column(
        sa_enum(IdentityLinkType, name="identity_link_type"),
        default=IdentityLinkType.DUPLICATE_CANDIDATE,
        nullable=False,
    )
    confidence_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 4), nullable=True)
    match_reasons: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    review_status: Mapped[IdentityReviewStatus] = mapped_column(
        sa_enum(IdentityReviewStatus, name="identity_review_status"),
        default=IdentityReviewStatus.PENDING_REVIEW,
        index=True,
        nullable=False,
    )
    reviewed_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    review_notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    source_person: Mapped["Person"] = relationship(
        foreign_keys=[source_person_id],
    )
    target_person: Mapped["Person"] = relationship(
        foreign_keys=[target_person_id],
    )
    reviewed_by: Mapped["User | None"] = relationship(
        foreign_keys=[reviewed_by_id],
    )
