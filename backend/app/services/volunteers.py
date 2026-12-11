"""Transactional service commands for volunteer availability and mission assignments."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import BusinessRuleError, ConflictError, NotFoundError
from app.crud.base import check_version, get_or_404, transaction
from app.database.base import utc_now
from app.models.enums import (
    AssignmentStatus,
    CredentialVerificationStatus,
    MissionStatus,
    VolunteerAvailabilityStatus,
)
from app.models.geography import Region
from app.models.identity import User
from app.models.mission import Mission
from app.models.volunteer import Assignment, Availability, Qualification
from app.schemas.volunteer import (
    AssignmentCreate,
    AssignmentRespond,
    AssignmentRevoke,
    AvailabilityUpsert,
)
from app.services.audit import record_audit


def upsert_availability(
    db: Session,
    user_id: uuid.UUID,
    payload: AvailabilityUpsert,
) -> Availability:
    """Create or update a volunteer's availability record and refresh timestamp."""
    get_or_404(db, User, user_id, "User")
    if payload.approx_region_id is not None:
        get_or_404(db, Region, payload.approx_region_id, "Region")
    now = utc_now()
    with transaction(db):
        avail = db.get(Availability, user_id)
        if avail is None:
            avail = Availability(user_id=user_id, refreshed_at=now, **payload.model_dump())
            db.add(avail)
        else:
            for key, value in payload.model_dump().items():
                setattr(avail, key, value)
            avail.refreshed_at = now
    db.refresh(avail)
    return avail


def offer_assignment(
    db: Session,
    mission_id: uuid.UUID,
    payload: AssignmentCreate,
    *,
    offered_by_id: uuid.UUID | None = None,
) -> Assignment:
    """Offer a mission assignment to an active user."""
    with transaction(db):
        mission = db.scalars(
            select(Mission).where(Mission.id == mission_id).with_for_update()
        ).first()
        if mission is None:
            raise NotFoundError("Mission")
        if mission.status in (
            MissionStatus.COMPLETED,
            MissionStatus.FAILED,
            MissionStatus.CANCELLED,
        ):
            raise ConflictError(
                code="INVALID_STATE",
                detail=f"Cannot offer assignment for mission in '{mission.status.value}' status",
            )
        user = get_or_404(db, User, payload.user_id, "User")
        if not user.is_active:
            raise BusinessRuleError(
                code="USER_INACTIVE",
                detail="Cannot assign an inactive user",
            )

        assignment = Assignment(
            mission_id=mission.id,
            user_id=user.id,
            role_in_mission=payload.role_in_mission,
            status=AssignmentStatus.OFFERED,
            offered_by_id=offered_by_id,
            notes=payload.notes,
        )
        db.add(assignment)
        db.flush()
        record_audit(
            db,
            action="assignment.offer",
            change_code="ASSIGNMENT_OFFERED",
            entity_domain="volunteer",
            entity_id=assignment.id,
            organization_id=mission.organization_id,
        )
    db.refresh(assignment)
    return assignment


def respond_assignment(
    db: Session,
    assignment_id: uuid.UUID,
    payload: AssignmentRespond,
) -> Assignment:
    """Accept or decline a mission assignment with qualification and availability recheck."""
    now = utc_now()
    today = now.date()
    with transaction(db):
        prelim = get_or_404(db, Assignment, assignment_id, "Assignment")
        mission = db.scalars(
            select(Mission).where(Mission.id == prelim.mission_id).with_for_update()
        ).first()
        assignment = db.scalars(
            select(Assignment).where(Assignment.id == assignment_id).with_for_update()
        ).first()
        if mission is None or assignment is None:
            raise NotFoundError("Assignment")

        if assignment.status != AssignmentStatus.OFFERED:
            raise ConflictError(
                code="INVALID_STATE",
                detail="Only offered assignments can be responded to",
            )
        check_version(assignment, payload.expected_version)

        if payload.status == AssignmentStatus.ACCEPTED:
            if mission.status in (
                MissionStatus.COMPLETED,
                MissionStatus.FAILED,
                MissionStatus.CANCELLED,
            ):
                raise ConflictError(
                    code="INVALID_STATE",
                    detail=f"Mission is already '{mission.status.value}'",
                )
            user = get_or_404(db, User, assignment.user_id, "User")
            if not user.is_active:
                raise BusinessRuleError(
                    code="USER_INACTIVE",
                    detail="Inactive user cannot accept an assignment",
                )
            avail = db.get(Availability, assignment.user_id)
            if (
                avail is None
                or avail.availability_status != VolunteerAvailabilityStatus.AVAILABLE
            ):
                raise BusinessRuleError(
                    code="VOLUNTEER_UNAVAILABLE",
                    detail="Volunteer must be in 'available' status to accept an assignment",
                )

            valid_quals = list(
                db.scalars(
                    select(Qualification).where(
                        Qualification.user_id == assignment.user_id,
                        Qualification.verification_status
                        == CredentialVerificationStatus.VERIFIED,
                        (Qualification.valid_from.is_(None) | (Qualification.valid_from <= today)),
                        (Qualification.valid_until.is_(None) | (Qualification.valid_until >= today)),
                    )
                ).all()
            )
            if not valid_quals:
                raise BusinessRuleError(
                    code="VOLUNTEER_UNQUALIFIED",
                    detail="Volunteer requires at least one verified valid qualification to accept an assignment",
                )
            assignment.qualification_snapshot = {
                "availability_refreshed_at": avail.refreshed_at.isoformat(),
                "qualification_ids": [str(q.id) for q in valid_quals],
                "skill_ids": [str(q.skill_id) for q in valid_quals],
            }
            if mission.status in (MissionStatus.OPEN, MissionStatus.RESERVED):
                mission.status = MissionStatus.ASSIGNED
                mission.row_version += 1

        assignment.status = payload.status
        assignment.responded_at = now
        if payload.notes is not None:
            assignment.notes = payload.notes

        record_audit(
            db,
            action=f"assignment.{payload.status.value}",
            change_code=f"ASSIGNMENT_{payload.status.value.upper()}",
            entity_domain="volunteer",
            entity_id=assignment.id,
            organization_id=mission.organization_id,
        )
    db.refresh(assignment)
    return assignment


def revoke_assignment(
    db: Session,
    assignment_id: uuid.UUID,
    payload: AssignmentRevoke,
) -> Assignment:
    """Revoke an offered or accepted assignment."""
    with transaction(db):
        prelim = get_or_404(db, Assignment, assignment_id, "Assignment")
        mission = db.scalars(
            select(Mission).where(Mission.id == prelim.mission_id).with_for_update()
        ).first()
        assignment = db.scalars(
            select(Assignment).where(Assignment.id == assignment_id).with_for_update()
        ).first()
        if mission is None or assignment is None:
            raise NotFoundError("Assignment")

        if assignment.status not in (AssignmentStatus.OFFERED, AssignmentStatus.ACCEPTED):
            raise ConflictError(
                code="INVALID_STATE",
                detail="Only offered or accepted assignments can be revoked",
            )
        check_version(assignment, payload.expected_version)
        assignment.status = AssignmentStatus.REVOKED
        if payload.reason is not None:
            assignment.notes = payload.reason

        record_audit(
            db,
            action="assignment.revoke",
            change_code="ASSIGNMENT_REVOKED",
            entity_domain="volunteer",
            entity_id=assignment.id,
            reason=payload.reason,
            organization_id=mission.organization_id,
        )
    db.refresh(assignment)
    return assignment
