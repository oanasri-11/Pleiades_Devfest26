"""Needs ORM models: Need and NeedRevision."""

from datetime import datetime
from typing import TYPE_CHECKING
import uuid

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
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
    NeedCategory,
    NeedFulfillmentStatus,
    NeedPriority,
    NeedSubjectType,
    NeedVerificationStatus,
    sa_enum,
)

if TYPE_CHECKING:
    from app.models.beneficiary import Beneficiary
    from app.models.geography import Assessment, Incident, Region
    from app.models.identity import User
    from app.models.inventory import Allocation, Item
    from app.models.organization import Organization
    from app.models.report import Report


class Need(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Verified or reported need anchored to an incident and explicit subject."""

    __tablename__ = "needs"
    __table_args__ = (
        CheckConstraint(
            "subject_type != 'beneficiary' OR subject_beneficiary_id IS NOT NULL",
            name="need_beneficiary_subject_target",
        ),
        CheckConstraint(
            "subject_type = 'beneficiary' OR subject_beneficiary_id IS NULL",
            name="need_beneficiary_fk_only_for_beneficiary",
        ),
        CheckConstraint(
            "item_id IS NOT NULL OR service_scope IS NOT NULL",
            name="need_item_or_service_scope",
        ),
        CheckConstraint(
            "required_quantity IS NULL OR required_quantity >= 0",
            name="need_required_quantity_non_negative",
        ),
        CheckConstraint("confirmed_quantity >= 0", name="need_confirmed_non_negative"),
        CheckConstraint("allocated_quantity >= 0", name="need_allocated_non_negative"),
        CheckConstraint("pledged_quantity >= 0", name="need_pledged_non_negative"),
        CheckConstraint("row_version >= 1", name="need_row_version_positive"),
        Index(
            "ix_needs_region_item_priority_state",
            "region_id",
            "item_id",
            "priority",
            "verification_status",
            "fulfillment_status",
        ),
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
    subject_type: Mapped[NeedSubjectType] = mapped_column(
        sa_enum(NeedSubjectType, name="need_subject_type"),
        nullable=False,
    )
    subject_beneficiary_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("beneficiaries.id", ondelete="RESTRICT"),
        index=True,
        nullable=True,
    )
    source_report_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("reports.id", ondelete="SET NULL"),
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
        ForeignKey("items.id", ondelete="RESTRICT"),
        index=True,
        nullable=True,
    )
    service_scope: Mapped[str | None] = mapped_column(String(120), nullable=True)
    category: Mapped[NeedCategory] = mapped_column(
        sa_enum(NeedCategory, name="need_category"),
        index=True,
        nullable=False,
    )
    priority: Mapped[NeedPriority] = mapped_column(
        sa_enum(NeedPriority, name="need_priority"),
        default=NeedPriority.ROUTINE,
        index=True,
        nullable=False,
    )
    owner_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    owner_organization_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="SET NULL"),
        nullable=True,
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
    reconciliation_hold: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    required_quantity: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    confirmed_quantity: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    allocated_quantity: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    pledged_quantity: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    verified_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    observed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    override_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    row_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    incident: Mapped["Incident"] = relationship(
        back_populates="needs",
        foreign_keys=[incident_id],
    )
    region: Mapped["Region"] = relationship(
        foreign_keys=[region_id],
    )
    subject_beneficiary: Mapped["Beneficiary | None"] = relationship(
        back_populates="needs",
        foreign_keys=[subject_beneficiary_id],
    )
    source_report: Mapped["Report | None"] = relationship(
        back_populates="needs",
        foreign_keys=[source_report_id],
    )
    assessment: Mapped["Assessment | None"] = relationship(
        foreign_keys=[assessment_id],
    )
    item: Mapped["Item | None"] = relationship(
        foreign_keys=[item_id],
    )
    owner_user: Mapped["User | None"] = relationship(
        foreign_keys=[owner_user_id],
    )
    owner_organization: Mapped["Organization | None"] = relationship(
        foreign_keys=[owner_organization_id],
    )
    verified_by: Mapped["User | None"] = relationship(
        foreign_keys=[verified_by_id],
    )
    revisions: Mapped[list["NeedRevision"]] = relationship(
        back_populates="need",
        order_by="NeedRevision.revision_number",
    )
    allocations: Mapped[list["Allocation"]] = relationship(
        back_populates="need",
    )


class NeedRevision(UUIDPrimaryKeyMixin, Base):
    """Append-only revision history for Need target quantities, priority, and verification."""

    __tablename__ = "need_revisions"
    __table_args__ = (
        UniqueConstraint("need_id", "revision_number", name="uq_need_revision_number"),
        CheckConstraint("revision_number >= 1", name="need_revision_num_positive"),
        CheckConstraint("previous_version >= 1", name="need_revision_prev_ver_positive"),
        CheckConstraint(
            "target_quantity IS NULL OR target_quantity >= 0",
            name="need_revision_target_non_negative",
        ),
    )

    need_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("needs.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    revision_number: Mapped[int] = mapped_column(Integer, nullable=False)
    previous_version: Mapped[int] = mapped_column(Integer, nullable=False)
    target_quantity: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    priority: Mapped[NeedPriority] = mapped_column(
        sa_enum(NeedPriority, name="need_revision_priority"),
        nullable=False,
    )
    verification_status: Mapped[NeedVerificationStatus] = mapped_column(
        sa_enum(NeedVerificationStatus, name="need_revision_verification_status"),
        nullable=False,
    )
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        index=True,
        nullable=False,
    )

    need: Mapped["Need"] = relationship(
        back_populates="revisions",
        foreign_keys=[need_id],
    )
    actor_user: Mapped["User | None"] = relationship(
        foreign_keys=[actor_user_id],
    )
