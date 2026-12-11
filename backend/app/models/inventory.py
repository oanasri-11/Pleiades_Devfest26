"""Inventory and resource allocation ORM models."""

from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING
import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, utc_now
from app.models.enums import (
    InventoryMovementType,
    ItemCategory,
    ItemCondition,
    ReservationStatus,
    StockLocationType,
    StockLotStatus,
    TransferStatus,
    sa_enum,
)

if TYPE_CHECKING:
    from app.models.delivery import Delivery
    from app.models.donation import DonationReceipt
    from app.models.geography import Region
    from app.models.identity import User
    from app.models.mission import Mission
    from app.models.need import Need, Unit
    from app.models.organization import Organization


class Item(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Standardized catalog item tracked in inventory and deliveries."""

    __tablename__ = "items"

    sku: Mapped[str | None] = mapped_column(String(64), unique=True, index=True, nullable=True)
    name: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    category: Mapped[ItemCategory] = mapped_column(
        sa_enum(ItemCategory, name="item_category"),
        index=True,
        nullable=False,
    )
    default_unit_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("units.id", ondelete="RESTRICT"),
        nullable=False,
    )
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_perishable: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    requires_cold_chain: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    default_unit: Mapped["Unit"] = relationship(
        foreign_keys=[default_unit_id],
    )
    stock_lots: Mapped[list["StockLot"]] = relationship(
        back_populates="item",
    )


class StockLocation(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Warehouse, hub, mobile unit, or storage facility holding stock lots."""

    __tablename__ = "stock_locations"

    name: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    code: Mapped[str | None] = mapped_column(String(64), unique=True, index=True, nullable=True)
    location_type: Mapped[StockLocationType] = mapped_column(
        sa_enum(StockLocationType, name="stock_location_type"),
        default=StockLocationType.WAREHOUSE,
        nullable=False,
    )
    organization_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="RESTRICT"),
        index=True,
        nullable=True,
    )
    region_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("regions.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    address: Mapped[str | None] = mapped_column(Text, nullable=True)
    latitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6), nullable=True)
    longitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    organization: Mapped["Organization | None"] = relationship(
        foreign_keys=[organization_id],
    )
    region: Mapped["Region"] = relationship(
        foreign_keys=[region_id],
    )
    stock_lots: Mapped[list["StockLot"]] = relationship(
        back_populates="stock_location",
    )


class StockLot(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Specific batch/lot of an item at a stock location, tracking expiry and condition."""

    __tablename__ = "stock_lots"
    __table_args__ = (
        UniqueConstraint(
            "item_id",
            "stock_location_id",
            "lot_number",
            name="uq_stock_lot_item_loc_num",
        ),
    )

    item_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("items.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    stock_location_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("stock_locations.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    unit_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("units.id", ondelete="RESTRICT"),
        nullable=False,
    )
    lot_number: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    expiry_date: Mapped[date | None] = mapped_column(Date, index=True, nullable=True)
    condition: Mapped[ItemCondition] = mapped_column(
        sa_enum(ItemCondition, name="stock_lot_condition"),
        default=ItemCondition.GOOD,
        nullable=False,
    )
    source_receipt_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("donation_receipts.id", ondelete="SET NULL"),
        nullable=True,
    )
    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )
    status: Mapped[StockLotStatus] = mapped_column(
        sa_enum(StockLotStatus, name="stock_lot_status"),
        default=StockLotStatus.AVAILABLE,
        index=True,
        nullable=False,
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    item: Mapped["Item"] = relationship(
        back_populates="stock_lots",
        foreign_keys=[item_id],
    )
    stock_location: Mapped["StockLocation"] = relationship(
        back_populates="stock_lots",
        foreign_keys=[stock_location_id],
    )
    unit: Mapped["Unit"] = relationship(
        foreign_keys=[unit_id],
    )
    source_receipt: Mapped["DonationReceipt | None"] = relationship(
        foreign_keys=[source_receipt_id],
    )
    movements: Mapped[list["InventoryMovement"]] = relationship(
        back_populates="stock_lot",
    )
    reservations: Mapped[list["Reservation"]] = relationship(
        back_populates="stock_lot",
    )


class InventoryMovement(UUIDPrimaryKeyMixin, Base):
    """Append-only movement ledger recording all physical stock quantity changes."""

    __tablename__ = "inventory_movements"
    __table_args__ = (
        CheckConstraint("quantity_delta != 0", name="inventory_movement_non_zero_delta"),
    )

    stock_lot_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("stock_lots.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    stock_location_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("stock_locations.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    movement_type: Mapped[InventoryMovementType] = mapped_column(
        sa_enum(InventoryMovementType, name="inventory_movement_type"),
        index=True,
        nullable=False,
    )
    quantity_delta: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    unit_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("units.id", ondelete="RESTRICT"),
        nullable=False,
    )
    donation_receipt_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("donation_receipts.id", ondelete="RESTRICT"),
        nullable=True,
    )
    transfer_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("transfers.id", ondelete="RESTRICT"),
        nullable=True,
    )
    delivery_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("deliveries.id", ondelete="RESTRICT"),
        nullable=True,
    )
    recorded_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        index=True,
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    stock_lot: Mapped["StockLot"] = relationship(
        back_populates="movements",
        foreign_keys=[stock_lot_id],
    )
    stock_location: Mapped["StockLocation"] = relationship(
        foreign_keys=[stock_location_id],
    )
    unit: Mapped["Unit"] = relationship(
        foreign_keys=[unit_id],
    )
    donation_receipt: Mapped["DonationReceipt | None"] = relationship(
        foreign_keys=[donation_receipt_id],
    )
    transfer: Mapped["Transfer | None"] = relationship(
        foreign_keys=[transfer_id],
    )
    delivery: Mapped["Delivery | None"] = relationship(
        foreign_keys=[delivery_id],
    )
    recorded_by: Mapped["User | None"] = relationship(
        foreign_keys=[recorded_by_id],
    )


class Reservation(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Allocation linking a stock lot to a need (and optionally a mission).

    Preventing over-reservation across concurrent requests requires explicit
    transactional locking in the service layer (not SQLite CHECK constraints).
    """

    __tablename__ = "reservations"
    __table_args__ = (
        CheckConstraint("reserved_quantity > 0", name="reservation_quantity_positive"),
    )

    stock_lot_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("stock_lots.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    need_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("needs.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    mission_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("missions.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    unit_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("units.id", ondelete="RESTRICT"),
        nullable=False,
    )
    reserved_quantity: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    status: Mapped[ReservationStatus] = mapped_column(
        sa_enum(ReservationStatus, name="reservation_status"),
        default=ReservationStatus.ACTIVE,
        index=True,
        nullable=False,
    )
    reserved_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    stock_lot: Mapped["StockLot"] = relationship(
        back_populates="reservations",
        foreign_keys=[stock_lot_id],
    )
    need: Mapped["Need"] = relationship(
        back_populates="reservations",
        foreign_keys=[need_id],
    )
    mission: Mapped["Mission | None"] = relationship(
        foreign_keys=[mission_id],
    )
    unit: Mapped["Unit"] = relationship(
        foreign_keys=[unit_id],
    )
    reserved_by: Mapped["User | None"] = relationship(
        foreign_keys=[reserved_by_id],
    )


class Transfer(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Inter-location stock transfer tracking dispatch and receipt independently."""

    __tablename__ = "transfers"
    __table_args__ = (
        CheckConstraint(
            "source_location_id != destination_location_id",
            name="transfer_distinct_locations",
        ),
    )

    source_location_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("stock_locations.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    destination_location_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("stock_locations.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    status: Mapped[TransferStatus] = mapped_column(
        sa_enum(TransferStatus, name="transfer_status"),
        default=TransferStatus.REQUESTED,
        index=True,
        nullable=False,
    )
    requested_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    dispatched_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    received_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    requested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )
    dispatched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    received_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    source_location: Mapped["StockLocation"] = relationship(
        foreign_keys=[source_location_id],
    )
    destination_location: Mapped["StockLocation"] = relationship(
        foreign_keys=[destination_location_id],
    )
    requested_by: Mapped["User | None"] = relationship(
        foreign_keys=[requested_by_id],
    )
    dispatched_by: Mapped["User | None"] = relationship(
        foreign_keys=[dispatched_by_id],
    )
    received_by: Mapped["User | None"] = relationship(
        foreign_keys=[received_by_id],
    )
    items: Mapped[list["TransferItem"]] = relationship(
        back_populates="transfer",
    )


class TransferItem(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Line item within a transfer separating requested, dispatched, and received quantities."""

    __tablename__ = "transfer_items"
    __table_args__ = (
        CheckConstraint("requested_quantity > 0", name="transfer_item_requested_positive"),
        CheckConstraint(
            "dispatched_quantity IS NULL OR dispatched_quantity >= 0",
            name="transfer_item_dispatched_non_negative",
        ),
        CheckConstraint(
            "received_quantity IS NULL OR received_quantity >= 0",
            name="transfer_item_received_non_negative",
        ),
    )

    transfer_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("transfers.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    item_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("items.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    source_stock_lot_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("stock_lots.id", ondelete="RESTRICT"),
        nullable=True,
    )
    destination_stock_lot_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("stock_lots.id", ondelete="RESTRICT"),
        nullable=True,
    )
    unit_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("units.id", ondelete="RESTRICT"),
        nullable=False,
    )
    requested_quantity: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    dispatched_quantity: Mapped[Decimal | None] = mapped_column(Numeric(14, 4), nullable=True)
    received_quantity: Mapped[Decimal | None] = mapped_column(Numeric(14, 4), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    transfer: Mapped["Transfer"] = relationship(
        back_populates="items",
        foreign_keys=[transfer_id],
    )
    item: Mapped["Item"] = relationship(
        foreign_keys=[item_id],
    )
    source_stock_lot: Mapped["StockLot | None"] = relationship(
        foreign_keys=[source_stock_lot_id],
    )
    destination_stock_lot: Mapped["StockLot | None"] = relationship(
        foreign_keys=[destination_stock_lot_id],
    )
    unit: Mapped["Unit"] = relationship(
        foreign_keys=[unit_id],
    )
