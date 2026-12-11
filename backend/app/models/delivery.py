"""Deliveries ORM models: Delivery and DeliveryItem."""

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING
import uuid

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Numeric, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import (
    DeliveryStatus,
    DeliveryVerificationStatus,
    ItemCondition,
    sa_enum,
)

if TYPE_CHECKING:
    from app.models.beneficiary import Household, Person
    from app.models.geography import Region
    from app.models.identity import User
    from app.models.inventory import Item, StockLot
    from app.models.mission import Mission
    from app.models.need import Need, Unit


class Delivery(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Assistance delivery optionally linked to a mission and/or household.

    Does not require beneficiary photographs or signatures.
    """

    __tablename__ = "deliveries"

    mission_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("missions.id", ondelete="RESTRICT"),
        index=True,
        nullable=True,
    )
    household_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("households.id", ondelete="RESTRICT"),
        index=True,
        nullable=True,
    )
    need_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("needs.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    region_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("regions.id", ondelete="RESTRICT"),
        index=True,
        nullable=True,
    )
    delivered_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    recipient_person_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("persons.id", ondelete="SET NULL"),
        nullable=True,
    )
    status: Mapped[DeliveryStatus] = mapped_column(
        sa_enum(DeliveryStatus, name="delivery_status"),
        default=DeliveryStatus.SCHEDULED,
        index=True,
        nullable=False,
    )
    verification_status: Mapped[DeliveryVerificationStatus] = mapped_column(
        sa_enum(DeliveryVerificationStatus, name="delivery_verification_status"),
        default=DeliveryVerificationStatus.UNVERIFIED,
        index=True,
        nullable=False,
    )
    confirmed_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    delivered_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        index=True,
        nullable=True,
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    mission: Mapped["Mission | None"] = relationship(
        back_populates="deliveries",
        foreign_keys=[mission_id],
    )
    household: Mapped["Household | None"] = relationship(
        back_populates="deliveries",
        foreign_keys=[household_id],
    )
    need: Mapped["Need | None"] = relationship(
        foreign_keys=[need_id],
    )
    region: Mapped["Region | None"] = relationship(
        foreign_keys=[region_id],
    )
    delivered_by: Mapped["User | None"] = relationship(
        foreign_keys=[delivered_by_id],
    )
    recipient_person: Mapped["Person | None"] = relationship(
        foreign_keys=[recipient_person_id],
    )
    confirmed_by: Mapped["User | None"] = relationship(
        foreign_keys=[confirmed_by_id],
    )
    items: Mapped[list["DeliveryItem"]] = relationship(
        back_populates="delivery",
    )


class DeliveryItem(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Individual item line included in a delivery."""

    __tablename__ = "delivery_items"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="delivery_item_quantity_positive"),
    )

    delivery_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("deliveries.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    item_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("items.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    stock_lot_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("stock_lots.id", ondelete="RESTRICT"),
        nullable=True,
    )
    unit_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("units.id", ondelete="RESTRICT"),
        nullable=False,
    )
    quantity: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    condition: Mapped[ItemCondition] = mapped_column(
        sa_enum(ItemCondition, name="delivery_item_condition"),
        default=ItemCondition.GOOD,
        nullable=False,
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    delivery: Mapped["Delivery"] = relationship(
        back_populates="items",
        foreign_keys=[delivery_id],
    )
    item: Mapped["Item"] = relationship(
        foreign_keys=[item_id],
    )
    stock_lot: Mapped["StockLot | None"] = relationship(
        foreign_keys=[stock_lot_id],
    )
    unit: Mapped["Unit"] = relationship(
        foreign_keys=[unit_id],
    )
