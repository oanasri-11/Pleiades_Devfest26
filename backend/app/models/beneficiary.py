"""Beneficiary ORM model aligned with architecture/01-domain-data.md."""

from datetime import datetime
from typing import TYPE_CHECKING
import uuid

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, utc_now
from app.models.enums import BeneficiaryType, HouseholdRelationshipRole, IdentityLinkType, sa_enum

if TYPE_CHECKING:
    from app.models.geography import Region
    from app.models.identity import User
    from app.models.need import Need
    from app.models.organization import Organization
    from app.models.report import Report


class Beneficiary(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Individual or household beneficiary record.

    Does not require identity documents, phone numbers, QR codes, or user
    accounts, and intentionally avoids uniqueness constraints on name or
    coordinates.
    """

    __tablename__ = "beneficiaries"
    __table_args__ = (
        CheckConstraint(
            "approximate_age IS NULL OR (approximate_age >= 0 AND approximate_age <= 150)",
            name="beneficiary_approximate_age_range",
        ),
        CheckConstraint(
            "household_size IS NULL OR household_size >= 1",
            name="beneficiary_household_size_positive",
        ),
        CheckConstraint("row_version >= 1", name="beneficiary_row_version_positive"),
    )

    beneficiary_type: Mapped[BeneficiaryType] = mapped_column(
        sa_enum(BeneficiaryType, name="beneficiary_type"),
        index=True,
        nullable=False,
    )
    household_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("beneficiaries.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    household_relationship: Mapped[HouseholdRelationshipRole | None] = mapped_column(
        sa_enum(HouseholdRelationshipRole, name="household_relationship_role"),
        nullable=True,
    )
    full_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    normalized_name: Mapped[str | None] = mapped_column(String(200), index=True, nullable=True)
    contact_phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    normalized_phone: Mapped[str | None] = mapped_column(String(32), index=True, nullable=True)
    approximate_age: Mapped[int | None] = mapped_column(Integer, nullable=True)
    gender: Mapped[str | None] = mapped_column(String(32), nullable=True)
    household_size: Mapped[int | None] = mapped_column(Integer, nullable=True)
    region_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("regions.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    organization_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="RESTRICT"),
        index=True,
        nullable=True,
    )
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    location_description: Mapped[str | None] = mapped_column(Text, nullable=True)
    vulnerability_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    qr_reference: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    row_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    household: Mapped["Beneficiary | None"] = relationship(
        back_populates="household_members",
        remote_side="Beneficiary.id",
        foreign_keys=[household_id],
    )
    household_members: Mapped[list["Beneficiary"]] = relationship(
        back_populates="household",
        foreign_keys=[household_id],
    )
    region: Mapped["Region | None"] = relationship(
        foreign_keys=[region_id],
    )
    organization: Mapped["Organization | None"] = relationship(
        foreign_keys=[organization_id],
    )
    created_by_user: Mapped["User | None"] = relationship(
        foreign_keys=[created_by_user_id],
    )
    reports: Mapped[list["Report"]] = relationship(
        back_populates="beneficiary",
    )
    needs: Mapped[list["Need"]] = relationship(
        back_populates="subject_beneficiary",
    )


class IdentityLink(UUIDPrimaryKeyMixin, Base):
    """Audited candidate, link, merge, or reversal record between Beneficiary records."""

    __tablename__ = "identity_links"
    __table_args__ = (
        CheckConstraint(
            "source_beneficiary_id != target_beneficiary_id",
            name="identity_link_distinct_subjects",
        ),
        CheckConstraint(
            "link_type != 'reversal' OR reverses_link_id IS NOT NULL",
            name="identity_link_reversal_target",
        ),
    )

    source_beneficiary_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("beneficiaries.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    target_beneficiary_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("beneficiaries.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    link_type: Mapped[IdentityLinkType] = mapped_column(
        sa_enum(IdentityLinkType, name="identity_link_type"),
        index=True,
        nullable=False,
    )
    effective_beneficiary_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("beneficiaries.id", ondelete="RESTRICT"),
        index=True,
        nullable=True,
    )
    reverses_link_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("identity_links.id", ondelete="RESTRICT"),
        unique=True,
        nullable=True,
    )
    reviewer_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        index=True,
        nullable=False,
    )

    source_beneficiary: Mapped["Beneficiary"] = relationship(
        foreign_keys=[source_beneficiary_id],
    )
    target_beneficiary: Mapped["Beneficiary"] = relationship(
        foreign_keys=[target_beneficiary_id],
    )
    effective_beneficiary: Mapped["Beneficiary | None"] = relationship(
        foreign_keys=[effective_beneficiary_id],
    )
    reverses_link: Mapped["IdentityLink | None"] = relationship(
        remote_side="IdentityLink.id",
        foreign_keys=[reverses_link_id],
    )
    reviewer_user: Mapped["User | None"] = relationship(
        foreign_keys=[reviewer_user_id],
    )
