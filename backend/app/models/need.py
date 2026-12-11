"""Needs and units ORM models: Unit, Need, and NeedEvent."""

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any
import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    JSON,
    Numeric,
    String,
    Text,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, utc_now
from app.models.enums import (
    NeedCategory,
    NeedEventType,
    NeedFulfillmentStatus,
    NeedPriority,
    NeedVerificationStatus,
    UnitCategory,
    sa_enum,
)

if TYPE_CHECKING:
    from app.models.beneficiary import Household
    from app.models.geography import Assessment, Incident, Region
    from app.models.identity import User
    from app.models.inventory import Item, Reservation
    from app.models.mission import MissionNeed


class Unit(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Standardized unit of measurement referenced across needs, donations, and inventory."""

    __tablename__ = "units"

    code: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    symbol: Mapped[str | None] = mapped_column(String(16), nullable=True)
    category: Mapped[UnitCategory] = mapped_column(
        sa_enum(UnitCategory, name="unit_category"),
        default=UnitCategory.COUNT,
        nullable=False,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class Need(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Humanitarian need linked to a household, region, and/or incident.

    Represents category, priority, verification state, and fulfillment state
    independently, and explicitly tracks whether quantity is known so unknown
    quantities are never stored or interpreted as zero.
    """

    __tablename__ = "needs"
    __table_args__ = (
        CheckConstraint(
            "household_id IS NOT NULL OR region_id IS NOT NULL OR incident_id IS NOT NULL",
            name="need_has_scope",
        ),
        CheckConstraint(
            "(NOT is_quantity_known AND quantity_needed IS NULL) OR "
            "(is_quantity_known AND quantity_needed IS NOT NULL AND quantity_needed >= 0)",
            name="need_quantity_known_consistency",
        ),
        CheckConstraint(
            "quantity_fulfilled >= 0",
            name="need_quantity_fulfilled_non_negative",
        ),
    )

    household_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("households.id", ondelete="RESTRICT"),
        index=True,
        nullable=True,
    )
    region_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("regions.id", ondelete="RESTRICT"),
        index=True,
        nullable=True,
    )
    incident_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("incidents.id", ondelete="RESTRICT"),
        index=True,
        nullable=True,
    )
    assessment_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("assessments.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    item_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("items.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    unit_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("units.id", ondelete="RESTRICT"),
        index=True,
        nullable=True,
    )
    category: Mapped[NeedCategory] = mapped_column(
        sa_enum(NeedCategory, name="need_category"),
        index=True,
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    priority: Mapped[NeedPriority] = mapped_column(
        sa_enum(NeedPriority, name="need_priority"),
        default=NeedPriority.MEDIUM,
        index=True,
        nullable=False,
    )
    verification_status: Mapped[NeedVerificationStatus] = mapped_column(
        sa_enum(NeedVerificationStatus, name="need_verification_status"),
        default=NeedVerificationStatus.REPORTED,
        index=True,
        nullable=False,
    )
    fulfillment_status: Mapped[NeedFulfillmentStatus] = mapped_column(
        sa_enum(NeedFulfillmentStatus, name="need_fulfillment_status"),
        default=NeedFulfillmentStatus.OPEN,
        index=True,
        nullable=False,
    )
    is_quantity_known: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    quantity_needed: Mapped[Decimal | None] = mapped_column(Numeric(14, 4), nullable=True)
    quantity_fulfilled: Mapped[Decimal] = mapped_column(
        Numeric(14, 4),
        default=Decimal("0"),
        nullable=False,
    )
    verified_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    household: Mapped["Household | None"] = relationship(
        back_populates="needs",
        foreign_keys=[household_id],
    )
    region: Mapped["Region | None"] = relationship(
        foreign_keys=[region_id],
    )
    incident: Mapped["Incident | None"] = relationship(
        back_populates="needs",
        foreign_keys=[incident_id],
    )
    assessment: Mapped["Assessment | None"] = relationship(
        foreign_keys=[assessment_id],
    )
    item: Mapped["Item | None"] = relationship(
        foreign_keys=[item_id],
    )
    unit: Mapped["Unit | None"] = relationship(
        foreign_keys=[unit_id],
    )
    verified_by: Mapped["User | None"] = relationship(
        foreign_keys=[verified_by_id],
    )
    created_by: Mapped["User | None"] = relationship(
        foreign_keys=[created_by_id],
    )
    events: Mapped[list["NeedEvent"]] = relationship(
        back_populates="need",
        order_by="NeedEvent.occurred_at",
    )
    mission_links: Mapped[list["MissionNeed"]] = relationship(
        back_populates="need",
    )
    reservations: Mapped[list["Reservation"]] = relationship(
        back_populates="need",
    )


class NeedEvent(UUIDPrimaryKeyMixin, Base):
    """Append-only historical record of changes to a Need's verification, fulfillment, or quantity."""

    __tablename__ = "need_events"

    need_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("needs.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    event_type: Mapped[NeedEventType] = mapped_column(
        sa_enum(NeedEventType, name="need_event_type"),
        index=True,
        nullable=False,
    )
    previous_verification_status: Mapped[NeedVerificationStatus | None] = mapped_column(
        sa_enum(NeedVerificationStatus, name="need_event_prev_verification"),
        nullable=True,
    )
    new_verification_status: Mapped[NeedVerificationStatus | None] = mapped_column(
        sa_enum(NeedVerificationStatus, name="need_event_new_verification"),
        nullable=True,
    )
    previous_fulfillment_status: Mapped[NeedFulfillmentStatus | None] = mapped_column(
        sa_enum(NeedFulfillmentStatus, name="need_event_prev_fulfillment"),
        nullable=True,
    )
    new_fulfillment_status: Mapped[NeedFulfillmentStatus | None] = mapped_column(
        sa_enum(NeedFulfillmentStatus, name="need_event_new_fulfillment"),
        nullable=True,
    )
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        index=True,
        nullable=False,
    )

    need: Mapped["Need"] = relationship(
        back_populates="events",
        foreign_keys=[need_id],
    )
    actor_user: Mapped["User | None"] = relationship(
        foreign_keys=[actor_user_id],
    )
