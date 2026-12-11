"""Mission and service outcome ORM models: Mission and ServiceOutcome."""

from datetime import datetime
from typing import TYPE_CHECKING
import uuid

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text, Uuid, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, utc_now
from app.models.enums import MissionStatus, MissionType, VerificationStatus, sa_enum

if TYPE_CHECKING:
    from app.models.delivery import Delivery
    from app.models.geography import Incident, Region
    from app.models.identity import User
    from app.models.inventory import Allocation
    from app.models.offline import SOSRequest
    from app.models.organization import Organization
    from app.models.volunteer import Assignment


class Mission(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Mission targeting one Incident via commodity Allocations or an emergency service scope."""

    __tablename__ = "missions"
    __table_args__ = (
        CheckConstraint("row_version >= 1", name="mission_row_version_positive"),
        Index(
            "uq_active_service_mission_scope",
            "incident_id",
            "emergency_service_scope",
            unique=True,
            sqlite_where=text(
                "emergency_service_scope IS NOT NULL AND status IN ('open', 'reserved', 'assigned', 'in_progress')"
            ),
            postgresql_where=text(
                "emergency_service_scope IS NOT NULL AND status IN ('open', 'reserved', 'assigned', 'in_progress')"
            ),
        ),
    )

    incident_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("incidents.id", ondelete="RESTRICT"),
        index=True,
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
    lead_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    code: Mapped[str | None] = mapped_column(String(64), unique=True, index=True, nullable=True)
    mission_type: Mapped[MissionType] = mapped_column(
        sa_enum(MissionType, name="mission_type"),
        index=True,
        nullable=False,
    )
    emergency_service_scope: Mapped[str | None] = mapped_column(String(120), nullable=True)
    status: Mapped[MissionStatus] = mapped_column(
        sa_enum(MissionStatus, name="mission_status"),
        default=MissionStatus.OPEN,
        index=True,
        nullable=False,
    )
    deadline_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    row_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    incident: Mapped["Incident"] = relationship(
        back_populates="missions",
        foreign_keys=[incident_id],
    )
    organization: Mapped["Organization"] = relationship(
        foreign_keys=[organization_id],
    )
    region: Mapped["Region"] = relationship(
        foreign_keys=[region_id],
    )
    lead_user: Mapped["User | None"] = relationship(
        foreign_keys=[lead_user_id],
    )
    allocations: Mapped[list["Allocation"]] = relationship(
        back_populates="mission",
    )
    assignments: Mapped[list["Assignment"]] = relationship(
        back_populates="mission",
    )
    deliveries: Mapped[list["Delivery"]] = relationship(
        back_populates="mission",
    )


class ServiceOutcome(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Incident-scoped verified service/rescue outcome separate from commodity deliveries."""

    __tablename__ = "service_outcomes"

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
    sos_request_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("sos_requests.id", ondelete="RESTRICT"),
        index=True,
        nullable=True,
    )
    confirmed_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    evidence_type: Mapped[str] = mapped_column(String(64), nullable=False)
    evidence_ref: Mapped[str | None] = mapped_column(String(255), nullable=True)
    review_status: Mapped[VerificationStatus] = mapped_column(
        sa_enum(VerificationStatus, name="service_outcome_review_status"),
        default=VerificationStatus.REPORTED,
        index=True,
        nullable=False,
    )
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    confirmed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    incident: Mapped["Incident"] = relationship(
        foreign_keys=[incident_id],
    )
    mission: Mapped["Mission | None"] = relationship(
        foreign_keys=[mission_id],
    )
    sos_request: Mapped["SOSRequest | None"] = relationship(
        foreign_keys=[sos_request_id],
    )
    confirmed_by: Mapped["User | None"] = relationship(
        foreign_keys=[confirmed_by_id],
    )
