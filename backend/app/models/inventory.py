"""Inventory and allocation ORM models: Item, StockLocation, Lot, LotBalance, InventoryMovement, Allocation."""

from datetime import date, datetime
from typing import TYPE_CHECKING
import uuid

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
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
    AllocationStatus,
    InventoryMovementType,
    ItemCategory,
    ItemCondition,
    LotEligibilityStatus,
    StockLocationType,
    sa_enum,
)

if TYPE_CHECKING:
    from app.models.delivery import Delivery, DeliveryLine
    from app.models.donation import Receipt
    from app.models.geography import Region
    from app.models.identity import User
    from app.models.mission import Mission
    from app.models.need import Need
    from app.models.organization import Organization
    from app.models.transfer import TransferLine


class Item(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Standardized catalog item measured in integer canonical minimum units."""

    __tablename__ = "items"

    sku: Mapped[str | None] = mapped_column(String(64), unique=True, index=True, nullable=True)
    name: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    category: Mapped[ItemCategory] = mapped_column(
        sa_enum(ItemCategory, name="item_category"),
        index=True,
        nullable=False,
    )
    canonical_unit: Mapped[str] = mapped_column(String(32), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_perishable: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    requires_cold_chain: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    lots: Mapped[list["Lot"]] = relationship(
        back_populates="item",
        passive_deletes="all",
    )


class StockLocation(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Warehouse or storage location owned by a verified organization."""

    __tablename__ = "stock_locations"
    __table_args__ = (
        UniqueConstraint("id", "organization_id", name="uq_stock_location_id_org"),
    )

    name: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    code: Mapped[str | None] = mapped_column(String(64), unique=True, index=True, nullable=True)
    location_type: Mapped[StockLocationType] = mapped_column(
        sa_enum(StockLocationType, name="stock_location_type"),
        default=StockLocationType.WAREHOUSE,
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
    address: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    organization: Mapped["Organization"] = relationship(
        foreign_keys=[organization_id],
    )
    region: Mapped["Region"] = relationship(
        foreign_keys=[region_id],
    )
    lot_balances: Mapped[list["LotBalance"]] = relationship(
        back_populates="location",
        foreign_keys="LotBalance.location_id",
    )


class Lot(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Physical batch/lot of an item tracking condition, eligibility, and expiry for FEFO."""

    __tablename__ = "lots"
    __table_args__ = (
        Index("ix_lots_item_expiry_eligibility", "item_id", "expiry_date", "eligibility_status"),
    )

    item_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("items.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    batch_code: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    source_receipt_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("receipts.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    expiry_date: Mapped[date | None] = mapped_column(Date, index=True, nullable=True)
    condition: Mapped[ItemCondition] = mapped_column(
        sa_enum(ItemCondition, name="lot_condition"),
        default=ItemCondition.GOOD,
        nullable=False,
    )
    eligibility_status: Mapped[LotEligibilityStatus] = mapped_column(
        sa_enum(LotEligibilityStatus, name="lot_eligibility_status"),
        default=LotEligibilityStatus.ELIGIBLE,
        index=True,
        nullable=False,
    )
    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    item: Mapped["Item"] = relationship(
        back_populates="lots",
        foreign_keys=[item_id],
    )
    source_receipt: Mapped["Receipt | None"] = relationship(
        foreign_keys=[source_receipt_id],
    )
    balances: Mapped[list["LotBalance"]] = relationship(
        back_populates="lot",
    )
    movements: Mapped[list["InventoryMovement"]] = relationship(
        back_populates="lot",
    )


class LotBalance(UUIDPrimaryKeyMixin, Base):
    """Authoritative on-hand and reserved integer balances per lot and stock location."""

    __tablename__ = "lot_balances"
    __table_args__ = (
        UniqueConstraint("lot_id", "location_id", name="uq_lot_balance_lot_location"),
        ForeignKeyConstraint(
            ["location_id", "organization_id"],
            ["stock_locations.id", "stock_locations.organization_id"],
            ondelete="RESTRICT",
            name="fk_lot_balances_location_org",
        ),
        CheckConstraint("on_hand >= 0", name="lot_balance_on_hand_non_negative"),
        CheckConstraint(
            "reserved >= 0 AND reserved <= on_hand",
            name="lot_balance_reserved_bounds",
        ),
        CheckConstraint("row_version >= 1", name="lot_balance_row_version_positive"),
    )

    lot_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("lots.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    location_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        index=True,
        nullable=False,
    )
    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        index=True,
        nullable=False,
    )
    on_hand: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    reserved: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    row_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        onupdate=utc_now,
        nullable=False,
    )

    lot: Mapped["Lot"] = relationship(
        back_populates="balances",
        foreign_keys=[lot_id],
    )
    location: Mapped["StockLocation"] = relationship(
        back_populates="lot_balances",
        foreign_keys=[location_id],
    )
    allocations: Mapped[list["Allocation"]] = relationship(
        back_populates="lot_balance",
    )


class InventoryMovement(UUIDPrimaryKeyMixin, Base):
    """Append-only custody ledger recording every stock movement and operation ID.

    Sign convention:
      - `quantity` is the signed delta on the location balance field affected:
        `on_hand` for receipt, adjustment, issue, transfer_out, transfer_in, and return;
        `reserved` for reserve (+) and release (-).
      - For off-balance custody movements (`confirm_delivery`, `loss`), `quantity` is
        positive and `source_custody`/`destination_custody` record the custody transition.
    """

    __tablename__ = "inventory_movements"
    __table_args__ = (
        UniqueConstraint(
            "operation_id",
            "line_number",
            name="uq_inventory_movement_op_line",
        ),
        CheckConstraint("line_number >= 1", name="inventory_movement_line_num_positive"),
        CheckConstraint("quantity != 0", name="inventory_movement_non_zero_qty"),
    )

    lot_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("lots.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    location_id: Mapped[uuid.UUID] = mapped_column(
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
    quantity: Mapped[int] = mapped_column(BigInteger, nullable=False)
    source_custody: Mapped[str | None] = mapped_column(String(64), nullable=True)
    destination_custody: Mapped[str | None] = mapped_column(String(64), nullable=True)
    operation_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), index=True, nullable=False)
    line_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    receipt_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("receipts.id", ondelete="RESTRICT"),
        index=True,
        nullable=True,
    )
    allocation_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("allocations.id", ondelete="RESTRICT"),
        index=True,
        nullable=True,
    )
    delivery_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("deliveries.id", ondelete="RESTRICT"),
        index=True,
        nullable=True,
    )
    transfer_line_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("transfer_lines.id", ondelete="RESTRICT"),
        index=True,
        nullable=True,
    )
    recorded_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    reason: Mapped[str] = mapped_column(Text, nullable=False)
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

    lot: Mapped["Lot"] = relationship(
        back_populates="movements",
        foreign_keys=[lot_id],
    )
    location: Mapped["StockLocation"] = relationship(
        foreign_keys=[location_id],
    )
    receipt: Mapped["Receipt | None"] = relationship(
        foreign_keys=[receipt_id],
    )
    allocation: Mapped["Allocation | None"] = relationship(
        foreign_keys=[allocation_id],
    )
    delivery: Mapped["Delivery | None"] = relationship(
        foreign_keys=[delivery_id],
    )
    transfer_line: Mapped["TransferLine | None"] = relationship(
        foreign_keys=[transfer_line_id],
    )
    recorded_by: Mapped["User | None"] = relationship(
        foreign_keys=[recorded_by_id],
    )


class Allocation(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Commitment linking a Mission, Need, and LotBalance across reserved/dispatched/confirmed states."""

    __tablename__ = "allocations"
    __table_args__ = (
        CheckConstraint("reserved_quantity > 0", name="allocation_reserved_positive"),
        CheckConstraint("dispatched_quantity >= 0", name="allocation_dispatched_non_negative"),
        CheckConstraint("confirmed_quantity >= 0", name="allocation_confirmed_non_negative"),
        CheckConstraint("returned_quantity >= 0", name="allocation_returned_non_negative"),
        CheckConstraint("lost_quantity >= 0", name="allocation_lost_non_negative"),
        CheckConstraint("released_quantity >= 0", name="allocation_released_non_negative"),
        CheckConstraint("row_version >= 1", name="allocation_row_version_positive"),
    )

    mission_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("missions.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    need_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("needs.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    lot_balance_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("lot_balances.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    reserved_quantity: Mapped[int] = mapped_column(BigInteger, nullable=False)
    dispatched_quantity: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    confirmed_quantity: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    returned_quantity: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    lost_quantity: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    released_quantity: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    status: Mapped[AllocationStatus] = mapped_column(
        sa_enum(AllocationStatus, name="allocation_status"),
        default=AllocationStatus.RESERVED,
        index=True,
        nullable=False,
    )
    allocated_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    row_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    mission: Mapped["Mission"] = relationship(
        back_populates="allocations",
        foreign_keys=[mission_id],
    )
    need: Mapped["Need"] = relationship(
        back_populates="allocations",
        foreign_keys=[need_id],
    )
    lot_balance: Mapped["LotBalance"] = relationship(
        back_populates="allocations",
        foreign_keys=[lot_balance_id],
    )
    allocated_by: Mapped["User | None"] = relationship(
        foreign_keys=[allocated_by_id],
    )
    delivery_lines: Mapped[list["DeliveryLine"]] = relationship(
        back_populates="allocation",
    )
