"""Organization and authorization scope ORM models: Organization, Membership, ScopeGrant."""

from datetime import datetime
from typing import TYPE_CHECKING
import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, utc_now
from app.models.enums import (
    MembershipRole,
    MembershipStatus,
    OrganizationType,
    OrganizationVerificationStatus,
    ScopeResourceType,
    sa_enum,
)

if TYPE_CHECKING:
    from app.models.geography import Region
    from app.models.identity import User


class Organization(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Humanitarian, medical, logistics, or partner organization."""

    __tablename__ = "organizations"
    __table_args__ = (
        CheckConstraint("row_version >= 1", name="organization_row_version_positive"),
    )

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
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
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
    row_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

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
    """Organization and region-scoped membership with role and lifecycle status."""

    __tablename__ = "memberships"
    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "organization_id",
            "region_id",
            "org_role",
            name="uq_membership_user_org_region_role",
        ),
        Index("ix_memberships_user_status", "user_id", "status"),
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
    region_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("regions.id", ondelete="RESTRICT"),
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
    region: Mapped["Region"] = relationship(
        foreign_keys=[region_id],
    )
    invited_by: Mapped["User | None"] = relationship(
        foreign_keys=[invited_by_id],
    )


class ScopeGrant(UUIDPrimaryKeyMixin, Base):
    """Explicit per-subject, per-resource permission grant for incident or resource sharing."""

    __tablename__ = "scope_grants"
    __table_args__ = (
        UniqueConstraint(
            "subject_user_id",
            "resource_type",
            "resource_id",
            "permission",
            name="uq_scope_grant_subject_resource_perm",
        ),
    )

    subject_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    resource_type: Mapped[ScopeResourceType] = mapped_column(
        sa_enum(ScopeResourceType, name="scope_resource_type"),
        index=True,
        nullable=False,
    )
    resource_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        index=True,
        nullable=False,
    )
    permission: Mapped[str] = mapped_column(String(64), nullable=False)
    granted_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    subject_user: Mapped["User"] = relationship(
        back_populates="scope_grants",
        foreign_keys=[subject_user_id],
    )
    granted_by: Mapped["User | None"] = relationship(
        foreign_keys=[granted_by_id],
    )
