"""Mission ORM models: Mission and MissionNeed."""

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING
import uuid

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import MissionStatus, MissionType, sa_enum

if TYPE_CHECKING:
    from app.models.delivery import Delivery
    from app.models.geography import Incident, Region
    from app.models.identity import User
    from app.models.need import Need, Unit
    from app.models.organization import Organization
    from app.models.volunteer import MissionAssignment


class Mission(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Coordinated field mission addressing one or more humanitarian needs."""

    __tablename__ = "missions"

    title: Mapped[str] = mapped_column(String(255), nullable=False)
    code: Mapped[str | None] = mapped_column(String(64), unique=True, index=True, nullable=True)
    mission_type: Mapped[MissionType] = mapped_column(
        sa_enum(MissionType, name="mission_type"),
        index=True,
        nullable=False,
    )
    status: Mapped[MissionStatus] = mapped_column(
        sa_enum(MissionStatus, name="mission_status"),
        default=MissionStatus.PLANNED,
        index=True,
        nullable=False,
    )
    organization_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="RESTRICT"),
        index=True,
        nullable=True,
    )
    incident_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("incidents.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    region_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("regions.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    lead_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    planned_start_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    organization: Mapped["Organization | None"] = relationship(
        foreign_keys=[organization_id],
    )
    incident: Mapped["Incident | None"] = relationship(
        back_populates="missions",
        foreign_keys=[incident_id],
    )
    region: Mapped["Region"] = relationship(
        foreign_keys=[region_id],
    )
    lead_user: Mapped["User | None"] = relationship(
        foreign_keys=[lead_user_id],
    )
    need_links: Mapped[list["MissionNeed"]] = relationship(
        back_populates="mission",
    )
    assignments: Mapped[list["MissionAssignment"]] = relationship(
        back_populates="mission",
    )
    deliveries: Mapped[list["Delivery"]] = relationship(
        back_populates="mission",
    )


class MissionNeed(TimestampMixin, Base):
    """Association entity linking missions and needs with target allocation quantities."""

    __tablename__ = "mission_needs"
    __table_args__ = (
        CheckConstraint(
            "target_quantity IS NULL OR target_quantity >= 0",
            name="mission_need_target_non_negative",
        ),
        CheckConstraint(
            "allocated_quantity IS NULL OR allocated_quantity >= 0",
            name="mission_need_allocated_non_negative",
        ),
    )

    mission_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("missions.id", ondelete="RESTRICT"),
        primary_key=True,
    )
    need_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("needs.id", ondelete="RESTRICT"),
        primary_key=True,
    )
    unit_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("units.id", ondelete="RESTRICT"),
        nullable=True,
    )
    target_quantity: Mapped[Decimal | None] = mapped_column(Numeric(14, 4), nullable=True)
    allocated_quantity: Mapped[Decimal | None] = mapped_column(Numeric(14, 4), nullable=True)
    priority_order: Mapped[int | None] = mapped_column(Integer, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    mission: Mapped["Mission"] = relationship(
        back_populates="need_links",
        foreign_keys=[mission_id],
    )
    need: Mapped["Need"] = relationship(
        back_populates="mission_links",
        foreign_keys=[need_id],
    )
    unit: Mapped["Unit | None"] = relationship(
        foreign_keys=[unit_id],
    )
