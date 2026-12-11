"""Organization ORM models: Organization and Membership."""

from datetime import datetime
from typing import TYPE_CHECKING
import uuid

from sqlalchemy import DateTime, ForeignKey, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import (
    MembershipRole,
    MembershipStatus,
    OrganizationType,
    OrganizationVerificationStatus,
    sa_enum,
)

if TYPE_CHECKING:
    from app.models.geography import Region
    from app.models.identity import User


class Organization(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Humanitarian, medical, logistics, or partner organization."""

    __tablename__ = "organizations"

    name: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    slug: Mapped[str] = mapped_column(String(120), unique=True, index=True, nullable=False)
    organization_type: Mapped[OrganizationType] = mapped_column(
        sa_enum(OrganizationType, name="organization_type"),
        nullable=False,
    )
    verification_status: Mapped[OrganizationVerificationStatus] = mapped_column(
        sa_enum(OrganizationVerificationStatus, name="organization_verification_status"),
        default=OrganizationVerificationStatus.PENDING,
        index=True,
        nullable=False,
    )
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    verified_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    contact_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    contact_phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    primary_region_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("regions.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )

    memberships: Mapped[list["Membership"]] = relationship(
        back_populates="organization",
    )
    verified_by: Mapped["User | None"] = relationship(
        foreign_keys=[verified_by_id],
    )
    primary_region: Mapped["Region | None"] = relationship(
        foreign_keys=[primary_region_id],
    )


class Membership(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Association entity linking users to organizations with an organization-level role and status."""

    __tablename__ = "memberships"
    __table_args__ = (
        UniqueConstraint("user_id", "organization_id", name="uq_membership_user_org"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    org_role: Mapped[MembershipRole] = mapped_column(
        sa_enum(MembershipRole, name="membership_role"),
        default=MembershipRole.MEMBER,
        nullable=False,
    )
    status: Mapped[MembershipStatus] = mapped_column(
        sa_enum(MembershipStatus, name="membership_status"),
        default=MembershipStatus.INVITED,
        index=True,
        nullable=False,
    )
    joined_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    invited_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    user: Mapped["User"] = relationship(
        back_populates="memberships",
        foreign_keys=[user_id],
    )
    organization: Mapped["Organization"] = relationship(
        back_populates="memberships",
        foreign_keys=[organization_id],
    )
    invited_by: Mapped["User | None"] = relationship(
        foreign_keys=[invited_by_id],
    )
