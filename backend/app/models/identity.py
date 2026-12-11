"""Identity ORM models: User, Role, and UserRole."""

from datetime import datetime
from typing import TYPE_CHECKING
import uuid

from sqlalchemy import Boolean, DateTime, ForeignKey, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, utc_now

if TYPE_CHECKING:
    from app.models.beneficiary import Person
    from app.models.device import Device
    from app.models.organization import Membership
    from app.models.volunteer import VolunteerProfile


class User(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Registered platform user.

    Role assignments and optional volunteer profiles extend the user via
    composition rather than ORM inheritance. No private cryptographic keys are
    stored on this table.
    """

    __tablename__ = "users"

    email: Mapped[str | None] = mapped_column(String(255), unique=True, index=True, nullable=True)
    phone: Mapped[str | None] = mapped_column(String(32), unique=True, index=True, nullable=True)
    full_name: Mapped[str] = mapped_column(String(200), nullable=False)
    password_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    role_assignments: Mapped[list["UserRole"]] = relationship(
        back_populates="user",
        foreign_keys="UserRole.user_id",
        cascade="all, delete-orphan",
    )
    memberships: Mapped[list["Membership"]] = relationship(
        back_populates="user",
        foreign_keys="Membership.user_id",
    )
    volunteer_profile: Mapped["VolunteerProfile | None"] = relationship(
        back_populates="user",
        foreign_keys="VolunteerProfile.user_id",
        uselist=False,
    )
    person_record: Mapped["Person | None"] = relationship(
        back_populates="user",
        foreign_keys="Person.user_id",
        uselist=False,
    )
    devices: Mapped[list["Device"]] = relationship(
        back_populates="user",
        foreign_keys="Device.user_id",
    )


class Role(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Global platform role definition (e.g., admin, coordinator, responder, donor)."""

    __tablename__ = "roles"

    name: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)

    user_assignments: Mapped[list["UserRole"]] = relationship(
        back_populates="role",
    )


class UserRole(Base):
    """Association entity linking users to global platform roles."""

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
