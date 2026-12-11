"""Donations and collection points ORM models: CollectionPoint, PledgeGroup, Pledge, Receipt."""

from datetime import datetime
from typing import TYPE_CHECKING
import uuid

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, utc_now
from app.models.enums import CollectionPointStatus, ItemCondition, PledgeStatus, sa_enum

if TYPE_CHECKING:
    from app.models.geography import Region
    from app.models.identity import User
    from app.models.inventory import Item, StockLocation
    from app.models.need import Need
    from app.models.organization import Organization


class CollectionPoint(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Verified organization public collection point distinct from beneficiary delivery addresses."""

    __tablename__ = "collection_points"
    __table_args__ = (
        CheckConstraint(
            "max_capacity_units IS NULL OR max_capacity_units >= 0",
            name="collection_point_capacity_non_negative",
        ),
    )

    name: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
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
    stock_location_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("stock_locations.id", ondelete="SET NULL"),
        nullable=True,
    )
    public_address: Mapped[str | None] = mapped_column(Text, nullable=True)
    handling_instructions: Mapped[str | None] = mapped_column(Text, nullable=True)
    operating_hours: Mapped[str | None] = mapped_column(String(255), nullable=True)
    max_capacity_units: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    status: Mapped[CollectionPointStatus] = mapped_column(
        sa_enum(CollectionPointStatus, name="collection_point_status"),
        default=CollectionPointStatus.ACTIVE,
        index=True,
        nullable=False,
    )

    organization: Mapped["Organization"] = relationship(
        foreign_keys=[organization_id],
    )
    region: Mapped["Region"] = relationship(
        foreign_keys=[region_id],
    )
    stock_location: Mapped["StockLocation | None"] = relationship(
        foreign_keys=[stock_location_id],
    )
    pledge_groups: Mapped[list["PledgeGroup"]] = relationship(
        back_populates="collection_point",
    )
    receipts: Mapped[list["Receipt"]] = relationship(
        back_populates="collection_point",
    )


class PledgeGroup(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Donor pledge commitment group bound to one collection point, item, expiry, and donor handle."""

    __tablename__ = "pledge_groups"
    __table_args__ = (
        CheckConstraint("row_version >= 1", name="pledge_group_row_version_positive"),
    )

    collection_point_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("collection_points.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    item_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("items.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    donor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    donor_session_id: Mapped[str | None] = mapped_column(String(128), index=True, nullable=True)
    management_token_hash: Mapped[str | None] = mapped_column(
        String(128),
        unique=True,
        nullable=True,
    )
    drop_off_ref: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    offer_ref: Mapped[str | None] = mapped_column(String(128), nullable=True)
    status: Mapped[PledgeStatus] = mapped_column(
        sa_enum(PledgeStatus, name="pledge_group_status"),
        default=PledgeStatus.ACTIVE,
        index=True,
        nullable=False,
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        index=True,
        nullable=False,
    )
    row_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    collection_point: Mapped["CollectionPoint"] = relationship(
        back_populates="pledge_groups",
        foreign_keys=[collection_point_id],
    )
    item: Mapped["Item"] = relationship(
        foreign_keys=[item_id],
    )
    donor_user: Mapped["User | None"] = relationship(
        foreign_keys=[donor_user_id],
    )
    pledges: Mapped[list["Pledge"]] = relationship(
        back_populates="pledge_group",
    )


class Pledge(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Individual pledge line linking a PledgeGroup to an eligible private Need."""

    __tablename__ = "pledges"
    __table_args__ = (
        CheckConstraint("pledged_quantity > 0", name="pledge_quantity_positive"),
        CheckConstraint(
            "applied_receipt_quantity >= 0 AND applied_receipt_quantity <= pledged_quantity",
            name="pledge_applied_receipt_bounds",
        ),
    )

    pledge_group_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("pledge_groups.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    need_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("needs.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    pledged_quantity: Mapped[int] = mapped_column(BigInteger, nullable=False)
    applied_receipt_quantity: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    status: Mapped[PledgeStatus] = mapped_column(
        sa_enum(PledgeStatus, name="pledge_status"),
        default=PledgeStatus.ACTIVE,
        index=True,
        nullable=False,
    )
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    pledge_group: Mapped["PledgeGroup"] = relationship(
        back_populates="pledges",
        foreign_keys=[pledge_group_id],
    )
    need: Mapped["Need"] = relationship(
        foreign_keys=[need_id],
    )
    receipts: Mapped[list["Receipt"]] = relationship(
        back_populates="pledge",
    )


class Receipt(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Physical goods receipt recorded at a collection point with a scoped handoff reference."""

    __tablename__ = "receipts"
    __table_args__ = (
        UniqueConstraint(
            "collection_point_id",
            "handoff_reference",
            name="uq_receipt_cp_handoff_ref",
        ),
        CheckConstraint("received_quantity > 0", name="receipt_quantity_positive"),
        CheckConstraint(
            "unassigned_quantity >= 0 AND unassigned_quantity <= received_quantity",
            name="receipt_unassigned_bounds",
        ),
    )

    collection_point_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("collection_points.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    pledge_group_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("pledge_groups.id", ondelete="RESTRICT"),
        index=True,
        nullable=True,
    )
    pledge_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("pledges.id", ondelete="RESTRICT"),
        index=True,
        nullable=True,
    )
    handoff_reference: Mapped[str] = mapped_column(String(100), nullable=False)
    item_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("items.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    received_quantity: Mapped[int] = mapped_column(BigInteger, nullable=False)
    unassigned_quantity: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    condition: Mapped[ItemCondition] = mapped_column(
        sa_enum(ItemCondition, name="receipt_condition"),
        default=ItemCondition.GOOD,
        nullable=False,
    )
    received_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        index=True,
        nullable=False,
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    collection_point: Mapped["CollectionPoint"] = relationship(
        back_populates="receipts",
        foreign_keys=[collection_point_id],
    )
    pledge_group: Mapped["PledgeGroup | None"] = relationship(
        foreign_keys=[pledge_group_id],
    )
    pledge: Mapped["Pledge | None"] = relationship(
        back_populates="receipts",
        foreign_keys=[pledge_id],
    )
    item: Mapped["Item"] = relationship(
        foreign_keys=[item_id],
    )
    received_by: Mapped["User | None"] = relationship(
        foreign_keys=[received_by_id],
    )
