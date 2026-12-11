"""Donations and collection points ORM models."""

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING
import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Numeric,
    String,
    Text,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, utc_now
from app.models.enums import (
    CampaignStatus,
    CollectionPointStatus,
    ItemCondition,
    PledgeStatus,
    sa_enum,
)

if TYPE_CHECKING:
    from app.models.geography import Incident, Region
    from app.models.identity import User
    from app.models.inventory import Item, StockLocation
    from app.models.need import Need, Unit
    from app.models.organization import Organization


class CollectionPoint(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Physical location accepting in-kind donations from donors."""

    __tablename__ = "collection_points"

    name: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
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
    stock_location_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("stock_locations.id", ondelete="SET NULL"),
        nullable=True,
    )
    address: Mapped[str | None] = mapped_column(Text, nullable=True)
    latitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6), nullable=True)
    longitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6), nullable=True)
    contact_phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    operating_hours: Mapped[str | None] = mapped_column(String(255), nullable=True)
    status: Mapped[CollectionPointStatus] = mapped_column(
        sa_enum(CollectionPointStatus, name="collection_point_status"),
        default=CollectionPointStatus.ACTIVE,
        index=True,
        nullable=False,
    )

    organization: Mapped["Organization | None"] = relationship(
        foreign_keys=[organization_id],
    )
    region: Mapped["Region"] = relationship(
        foreign_keys=[region_id],
    )
    stock_location: Mapped["StockLocation | None"] = relationship(
        foreign_keys=[stock_location_id],
    )
    pledges: Mapped[list["Pledge"]] = relationship(
        back_populates="collection_point",
    )
    receipts: Mapped[list["DonationReceipt"]] = relationship(
        back_populates="collection_point",
    )


class DonationCampaign(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Coordinated donation drive that may target a specific need or incident."""

    __tablename__ = "donation_campaigns"

    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    organization_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="RESTRICT"),
        index=True,
        nullable=True,
    )
    target_need_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("needs.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    incident_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("incidents.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    region_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("regions.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    status: Mapped[CampaignStatus] = mapped_column(
        sa_enum(CampaignStatus, name="campaign_status"),
        default=CampaignStatus.DRAFT,
        index=True,
        nullable=False,
    )
    starts_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    organization: Mapped["Organization | None"] = relationship(
        foreign_keys=[organization_id],
    )
    target_need: Mapped["Need | None"] = relationship(
        foreign_keys=[target_need_id],
    )
    incident: Mapped["Incident | None"] = relationship(
        foreign_keys=[incident_id],
    )
    region: Mapped["Region | None"] = relationship(
        foreign_keys=[region_id],
    )
    pledges: Mapped[list["Pledge"]] = relationship(
        back_populates="campaign",
    )


class Pledge(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Donor commitment to supply goods.

    A pledge is strictly a commitment and must not be counted as physically
    received inventory stock.
    """

    __tablename__ = "pledges"
    __table_args__ = (
        CheckConstraint("pledged_quantity > 0", name="pledge_quantity_positive"),
        CheckConstraint("received_quantity >= 0", name="pledge_received_non_negative"),
    )

    campaign_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("donation_campaigns.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    need_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("needs.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    collection_point_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("collection_points.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    donor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    donor_organization_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    is_anonymous: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    donor_display_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    item_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("items.id", ondelete="RESTRICT"),
        index=True,
        nullable=True,
    )
    item_description: Mapped[str | None] = mapped_column(String(255), nullable=True)
    unit_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("units.id", ondelete="RESTRICT"),
        nullable=False,
    )
    pledged_quantity: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    received_quantity: Mapped[Decimal] = mapped_column(
        Numeric(14, 4),
        default=Decimal("0"),
        nullable=False,
    )
    status: Mapped[PledgeStatus] = mapped_column(
        sa_enum(PledgeStatus, name="pledge_status"),
        default=PledgeStatus.PENDING,
        index=True,
        nullable=False,
    )
    promised_by_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    campaign: Mapped["DonationCampaign | None"] = relationship(
        back_populates="pledges",
        foreign_keys=[campaign_id],
    )
    need: Mapped["Need | None"] = relationship(
        foreign_keys=[need_id],
    )
    collection_point: Mapped["CollectionPoint | None"] = relationship(
        back_populates="pledges",
        foreign_keys=[collection_point_id],
    )
    donor_user: Mapped["User | None"] = relationship(
        foreign_keys=[donor_user_id],
    )
    donor_organization: Mapped["Organization | None"] = relationship(
        foreign_keys=[donor_organization_id],
    )
    item: Mapped["Item | None"] = relationship(
        foreign_keys=[item_id],
    )
    unit: Mapped["Unit"] = relationship(
        foreign_keys=[unit_id],
    )
    receipts: Mapped[list["DonationReceipt"]] = relationship(
        back_populates="pledge",
    )


class DonationReceipt(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Record of goods physically received at a collection point.

    Supports partial fulfillment of pledges as well as direct walk-in receipts
    without a prior pledge, and anonymous donations.
    """

    __tablename__ = "donation_receipts"
    __table_args__ = (
        CheckConstraint("received_quantity > 0", name="donation_receipt_quantity_positive"),
    )

    pledge_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("pledges.id", ondelete="RESTRICT"),
        index=True,
        nullable=True,
    )
    campaign_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("donation_campaigns.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    collection_point_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("collection_points.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    donor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    donor_organization_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="SET NULL"),
        nullable=True,
    )
    is_anonymous: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    item_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("items.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    unit_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("units.id", ondelete="RESTRICT"),
        nullable=False,
    )
    received_quantity: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    condition: Mapped[ItemCondition] = mapped_column(
        sa_enum(ItemCondition, name="donation_receipt_condition"),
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
    receipt_reference: Mapped[str | None] = mapped_column(String(100), unique=True, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    pledge: Mapped["Pledge | None"] = relationship(
        back_populates="receipts",
        foreign_keys=[pledge_id],
    )
    campaign: Mapped["DonationCampaign | None"] = relationship(
        foreign_keys=[campaign_id],
    )
    collection_point: Mapped["CollectionPoint"] = relationship(
        back_populates="receipts",
        foreign_keys=[collection_point_id],
    )
    donor_user: Mapped["User | None"] = relationship(
        foreign_keys=[donor_user_id],
    )
    donor_organization: Mapped["Organization | None"] = relationship(
        foreign_keys=[donor_organization_id],
    )
    item: Mapped["Item"] = relationship(
        foreign_keys=[item_id],
    )
    unit: Mapped["Unit"] = relationship(
        foreign_keys=[unit_id],
    )
    received_by: Mapped["User | None"] = relationship(
        foreign_keys=[received_by_id],
    )
