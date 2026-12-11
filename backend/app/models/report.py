"""Report ORM models: Report and ReportIncidentLink."""

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING
import uuid

from sqlalchemy import (
    BigInteger,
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

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, utc_now
from app.models.enums import (
    NeedCategory,
    NeedPriority,
    ReportSourceType,
    SourceConfidence,
    VerificationStatus,
    sa_enum,
)

if TYPE_CHECKING:
    from app.models.beneficiary import Beneficiary
    from app.models.geography import Incident, Region
    from app.models.identity import User
    from app.models.need import Need
    from app.models.offline import SOSRequest
    from app.models.organization import Organization


class Report(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Scoped intake report sourced from offline SOS or authorized field/community reporters."""

    __tablename__ = "reports"
    __table_args__ = (
        CheckConstraint(
            "reported_quantity IS NULL OR reported_quantity >= 0",
            name="report_quantity_non_negative",
        ),
        CheckConstraint(
            "location_accuracy_m IS NULL OR location_accuracy_m >= 0",
            name="report_accuracy_non_negative",
        ),
        CheckConstraint("row_version >= 1", name="report_row_version_positive"),
    )

    incident_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("incidents.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    region_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("regions.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    beneficiary_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("beneficiaries.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    sos_request_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("sos_requests.id", ondelete="RESTRICT"),
        unique=True,
        index=True,
        nullable=True,
    )
    source_type: Mapped[ReportSourceType] = mapped_column(
        sa_enum(ReportSourceType, name="report_source_type"),
        index=True,
        nullable=False,
    )
    submitted_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    submitted_by_organization_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="SET NULL"),
        nullable=True,
    )
    reported_category: Mapped[NeedCategory] = mapped_column(
        sa_enum(NeedCategory, name="report_category"),
        index=True,
        nullable=False,
    )
    reported_urgency: Mapped[NeedPriority] = mapped_column(
        sa_enum(NeedPriority, name="report_urgency"),
        index=True,
        nullable=False,
    )
    reported_quantity: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    location_text: Mapped[str | None] = mapped_column(String(200), nullable=True)
    latitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6), nullable=True)
    longitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6), nullable=True)
    location_accuracy_m: Mapped[int | None] = mapped_column(Integer, nullable=True)
    location_fix_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_confidence: Mapped[SourceConfidence | None] = mapped_column(
        sa_enum(SourceConfidence, name="report_source_confidence"),
        nullable=True,
    )
    verification_status: Mapped[VerificationStatus] = mapped_column(
        sa_enum(VerificationStatus, name="report_verification_status"),
        default=VerificationStatus.REPORTED,
        index=True,
        nullable=False,
    )
    verified_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    review_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )
    row_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    incident: Mapped["Incident"] = relationship(
        back_populates="reports",
        foreign_keys=[incident_id],
    )
    region: Mapped["Region"] = relationship(
        foreign_keys=[region_id],
    )
    beneficiary: Mapped["Beneficiary | None"] = relationship(
        back_populates="reports",
        foreign_keys=[beneficiary_id],
    )
    sos_request: Mapped["SOSRequest | None"] = relationship(
        back_populates="report",
        foreign_keys=[sos_request_id],
    )
    submitted_by_user: Mapped["User | None"] = relationship(
        foreign_keys=[submitted_by_user_id],
    )
    submitted_by_organization: Mapped["Organization | None"] = relationship(
        foreign_keys=[submitted_by_organization_id],
    )
    verified_by: Mapped["User | None"] = relationship(
        foreign_keys=[verified_by_id],
    )
    needs: Mapped[list["Need"]] = relationship(
        back_populates="source_report",
    )
    incident_links: Mapped[list["ReportIncidentLink"]] = relationship(
        back_populates="report",
    )


class ReportIncidentLink(UUIDPrimaryKeyMixin, Base):
    """Audit history of report-to-incident reassignments."""

    __tablename__ = "report_incident_links"

    report_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("reports.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    previous_incident_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("incidents.id", ondelete="RESTRICT"),
        nullable=True,
    )
    new_incident_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("incidents.id", ondelete="RESTRICT"),
        nullable=False,
    )
    linked_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    linked_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        index=True,
        nullable=False,
    )

    report: Mapped["Report"] = relationship(
        back_populates="incident_links",
        foreign_keys=[report_id],
    )
    previous_incident: Mapped["Incident | None"] = relationship(
        foreign_keys=[previous_incident_id],
    )
    new_incident: Mapped["Incident"] = relationship(
        foreign_keys=[new_incident_id],
    )
    linked_by: Mapped["User | None"] = relationship(
        foreign_keys=[linked_by_id],
    )
