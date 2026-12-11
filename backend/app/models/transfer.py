"""Inter-location and inter-organization stock transfer ORM models."""

from datetime import datetime
from typing import TYPE_CHECKING
import uuid

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import CustodyDisposition, TransferStatus, sa_enum

if TYPE_CHECKING:
    from app.models.identity import User
    from app.models.inventory import Lot, LotBalance


class Transfer(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Inter-location stock transfer header tracking origin and destination acceptances."""

    __tablename__ = "transfers"
    __table_args__ = (
        ForeignKeyConstraint(
            ["origin_location_id", "origin_organization_id"],
            ["stock_locations.id", "stock_locations.organization_id"],
            ondelete="RESTRICT",
            name="fk_transfers_origin_location_org",
        ),
        ForeignKeyConstraint(
            ["destination_location_id", "destination_organization_id"],
            ["stock_locations.id", "stock_locations.organization_id"],
            ondelete="RESTRICT",
            name="fk_transfers_destination_location_org",
        ),
        CheckConstraint(
            "origin_location_id != destination_location_id",
            name="transfer_distinct_locations",
        ),
        CheckConstraint("row_version >= 1", name="transfer_row_version_positive"),
    )

    origin_organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    origin_location_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        index=True,
        nullable=False,
    )
    destination_organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    destination_location_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        index=True,
        nullable=False,
    )
    status: Mapped[TransferStatus] = mapped_column(
        sa_enum(TransferStatus, name="transfer_status"),
        default=TransferStatus.PROPOSED,
        index=True,
        nullable=False,
    )
    proposed_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    origin_accepted_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    destination_accepted_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    origin_accepted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    destination_accepted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    dispatched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    received_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    row_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    lines: Mapped[list["TransferLine"]] = relationship(
        back_populates="transfer",
    )
    proposed_by: Mapped["User | None"] = relationship(
        foreign_keys=[proposed_by_id],
    )
    origin_accepted_by: Mapped["User | None"] = relationship(
        foreign_keys=[origin_accepted_by_id],
    )
    destination_accepted_by: Mapped["User | None"] = relationship(
        foreign_keys=[destination_accepted_by_id],
    )


class TransferLine(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Per-lot transfer custody line tracking requested, reserved, dispatched, received, and disposition quantities."""

    __tablename__ = "transfer_lines"
    __table_args__ = (
        UniqueConstraint(
            "transfer_id",
            "source_lot_balance_id",
            name="uq_transfer_line_transfer_src_balance",
        ),
        CheckConstraint("requested_quantity > 0", name="transfer_line_requested_positive"),
        CheckConstraint("reserved_quantity >= 0", name="transfer_line_reserved_non_negative"),
        CheckConstraint("dispatched_quantity >= 0", name="transfer_line_dispatched_non_negative"),
        CheckConstraint("received_quantity >= 0", name="transfer_line_received_non_negative"),
        CheckConstraint(
            "disposition_quantity >= 0",
            name="transfer_line_disposition_non_negative",
        ),
        CheckConstraint(
            "reserved_quantity <= requested_quantity",
            name="transfer_line_reserved_bounds",
        ),
        CheckConstraint(
            "dispatched_quantity <= reserved_quantity",
            name="transfer_line_dispatched_bounds",
        ),
        CheckConstraint(
            "received_quantity + disposition_quantity <= dispatched_quantity",
            name="transfer_line_received_disposition_bounds",
        ),
    )

    transfer_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("transfers.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    lot_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("lots.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    source_lot_balance_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("lot_balances.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    destination_lot_balance_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("lot_balances.id", ondelete="RESTRICT"),
        index=True,
        nullable=True,
    )
    requested_quantity: Mapped[int] = mapped_column(BigInteger, nullable=False)
    reserved_quantity: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    dispatched_quantity: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    received_quantity: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    disposition_quantity: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    disposition_type: Mapped[CustodyDisposition | None] = mapped_column(
        sa_enum(CustodyDisposition, name="transfer_custody_disposition"),
        nullable=True,
    )
    discrepancy_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    transfer: Mapped["Transfer"] = relationship(
        back_populates="lines",
        foreign_keys=[transfer_id],
    )
    lot: Mapped["Lot"] = relationship(
        foreign_keys=[lot_id],
    )
    source_lot_balance: Mapped["LotBalance"] = relationship(
        foreign_keys=[source_lot_balance_id],
    )
    destination_lot_balance: Mapped["LotBalance | None"] = relationship(
        foreign_keys=[destination_lot_balance_id],
    )
