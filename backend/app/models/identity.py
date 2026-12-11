"""Identity ORM models: User (Account), Role, UserRole, and EnrollmentInvitation."""

from datetime import datetime
from typing import TYPE_CHECKING
import uuid

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Integer, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, utc_now
from app.models.enums import MembershipRole, sa_enum

if TYPE_CHECKING:
    from app.models.device import DeviceIdentity
    from app.models.organization import Membership, Organization, ScopeGrant
    from app.models.volunteer import Availability, Qualification


class User(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Registered platform user account (ACCOUNT in the architecture ERD)."""

    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("row_version >= 1", name="user_row_version_positive"),
    )

    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    phone: Mapped[str | None] = mapped_column(String(32), unique=True, index=True, nullable=True)
    full_name: Mapped[str] = mapped_column(String(200), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    row_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    role_assignments: Mapped[list["UserRole"]] = relationship(
        back_populates="user",
        foreign_keys="UserRole.user_id",
        cascade="all, delete-orphan",
    )
    memberships: Mapped[list["Membership"]] = relationship(
        back_populates="user",
        foreign_keys="Membership.user_id",
    )
    scope_grants: Mapped[list["ScopeGrant"]] = relationship(
        back_populates="subject_user",
        foreign_keys="ScopeGrant.subject_user_id",
    )
    qualifications: Mapped[list["Qualification"]] = relationship(
        back_populates="user",
        foreign_keys="Qualification.user_id",
    )
    availability: Mapped["Availability | None"] = relationship(
        back_populates="user",
        foreign_keys="Availability.user_id",
        uselist=False,
    )
    devices: Mapped[list["DeviceIdentity"]] = relationship(
        back_populates="user",
        foreign_keys="DeviceIdentity.user_id",
    )
    sessions: Mapped[list["UserSession"]] = relationship(
        back_populates="user",
        foreign_keys="UserSession.user_id",
        cascade="all, delete-orphan",
    )


class Role(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Global platform role definition."""

    __tablename__ = "roles"

    name: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)

    user_assignments: Mapped[list["UserRole"]] = relationship(
        back_populates="role",
        passive_deletes="all",
    )


class UserRole(Base):
    """Association entity linking accounts to global platform roles."""

    __tablename__ = "user_roles"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    )
    role_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("roles.id", ondelete="RESTRICT"),
        primary_key=True,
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

    user: Mapped["User"] = relationship(
        back_populates="role_assignments",
        foreign_keys=[user_id],
    )
    role: Mapped["Role"] = relationship(
        back_populates="user_assignments",
        foreign_keys=[role_id],
    )
    assigned_by: Mapped["User | None"] = relationship(
        foreign_keys=[assigned_by_id],
    )


class EnrollmentInvitation(UUIDPrimaryKeyMixin, Base):
    """Single-use expiring invitation scoped to organization, email, and approved role."""

    __tablename__ = "enrollment_invitations"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    region_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("regions.id", ondelete="RESTRICT"),
        index=True,
        nullable=True,
    )
    email: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    approved_global_role: Mapped[str | None] = mapped_column(String(64), nullable=True)
    approved_org_role: Mapped[MembershipRole] = mapped_column(
        sa_enum(MembershipRole, name="invitation_org_role"),
        nullable=False,
    )
    token_hash: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    consumed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    organization: Mapped["Organization"] = relationship(
        foreign_keys=[organization_id],
    )
    consumed_by_user: Mapped["User | None"] = relationship(
        foreign_keys=[consumed_by_user_id],
    )
    created_by: Mapped["User | None"] = relationship(
        foreign_keys=[created_by_id],
    )


class UserSession(UUIDPrimaryKeyMixin, Base):
    """Server-side authenticated session record enabling token revocation and expiry."""

    __tablename__ = "user_sessions"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    token_digest: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        index=True,
        nullable=False,
    )
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    user: Mapped["User"] = relationship(
        back_populates="sessions",
        foreign_keys=[user_id],
    )
