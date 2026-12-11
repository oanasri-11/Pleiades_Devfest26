"""Deliveries ORM models: Delivery and DeliveryLine."""

from datetime import datetime
from typing import TYPE_CHECKING
import uuid

from sqlalchemy import (
    BigInteger,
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
from app.models.enums import DeliveryReviewStatus, sa_enum

if TYPE_CHECKING:
    from app.models.geography import Incident
    from app.models.identity import User
    from app.models.inventory import Allocation
    from app.models.mission import Mission
    from app.models.volunteer import Assignment


class Delivery(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Field delivery submission reviewed and confirmed against dispatched mission custody."""

    __tablename__ = "deliveries"
    __table_args__ = (
        UniqueConstraint("mission_id", "handoff_reference", name="uq_delivery_mission_handoff"),
        UniqueConstraint(
            "reported_by_id",
            "client_observation_id",
            name="uq_delivery_actor_observation",
        ),
        CheckConstraint("row_version >= 1", name="delivery_row_version_positive"),
    )

    mission_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("missions.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    assignment_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("assignments.id", ondelete="RESTRICT"),
        index=True,
        nullable=True,
    )
    reported_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    client_observation_id: Mapped[str] = mapped_column(String(128), nullable=False)
    handoff_reference: Mapped[str] = mapped_column(String(100), nullable=False)
    evidence_type: Mapped[str] = mapped_column(String(64), nullable=False)
    evidence_ref: Mapped[str | None] = mapped_column(String(255), nullable=True)
    review_status: Mapped[DeliveryReviewStatus] = mapped_column(
        sa_enum(DeliveryReviewStatus, name="delivery_review_status"),
        default=DeliveryReviewStatus.REPORTED,
        index=True,
        nullable=False,
    )
    reviewed_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    review_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    delivered_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        index=True,
        nullable=True,
    )
    row_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    mission: Mapped["Mission"] = relationship(
        back_populates="deliveries",
        foreign_keys=[mission_id],
    )
    assignment: Mapped["Assignment | None"] = relationship(
        foreign_keys=[assignment_id],
    )
    reported_by: Mapped["User | None"] = relationship(
        foreign_keys=[reported_by_id],
    )
    reviewed_by: Mapped["User | None"] = relationship(
        foreign_keys=[reviewed_by_id],
    )
    lines: Mapped[list["DeliveryLine"]] = relationship(
        back_populates="delivery",
    )


class DeliveryLine(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Per-allocation quantity line within a delivery submission and confirmation."""

    __tablename__ = "delivery_lines"
    __table_args__ = (
        UniqueConstraint("delivery_id", "allocation_id", name="uq_delivery_line_del_alloc"),
        CheckConstraint("reported_quantity > 0", name="delivery_line_reported_positive"),
        CheckConstraint(
            "confirmed_quantity IS NULL OR confirmed_quantity >= 0",
            name="delivery_line_confirmed_non_negative",
        ),
    )

    delivery_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("deliveries.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    allocation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("allocations.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    reported_quantity: Mapped[int] = mapped_column(BigInteger, nullable=False)
    confirmed_quantity: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    delivery: Mapped["Delivery"] = relationship(
        back_populates="lines",
        foreign_keys=[delivery_id],
    )
    allocation: Mapped["Allocation"] = relationship(
        back_populates="delivery_lines",
        foreign_keys=[allocation_id],
    )


class Feedback(UUIDPrimaryKeyMixin, Base):
    """Case-linked feedback with restricted narrative text."""

    __tablename__ = "feedback"

    incident_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("incidents.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    mission_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("missions.id", ondelete="RESTRICT"),
        index=True,
        nullable=True,
    )
    delivery_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("deliveries.id", ondelete="RESTRICT"),
        index=True,
        nullable=True,
    )
    submitted_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    narrative: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        index=True,
        nullable=False,
    )

    incident: Mapped["Incident"] = relationship(
        foreign_keys=[incident_id],
    )
    mission: Mapped["Mission | None"] = relationship(
        foreign_keys=[mission_id],
    )
    delivery: Mapped["Delivery | None"] = relationship(
        foreign_keys=[delivery_id],
    )
    submitted_by_user: Mapped["User | None"] = relationship(
        foreign_keys=[submitted_by_user_id],
    )
