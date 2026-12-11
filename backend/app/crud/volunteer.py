"""CRUD operations for Skill, Qualification, Availability, and Assignment."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import BusinessRuleError
from app.crud.base import create_record, delete_record, get_or_404, paginate, update_record
from app.database.base import utc_now
from app.models.enums import AssignmentStatus, CredentialVerificationStatus
from app.models.identity import User
from app.models.volunteer import Assignment, Availability, Qualification, Skill
from app.schemas.volunteer import (
    QualificationCreate,
    QualificationUpdate,
    SkillCreate,
    SkillUpdate,
)


def create_skill(db: Session, payload: SkillCreate) -> Skill:
    return create_record(db, Skill, payload.model_dump())


def get_skill(db: Session, skill_id: uuid.UUID) -> Skill:
    return get_or_404(db, Skill, skill_id, "Skill")


def list_skills(
    db: Session,
    *,
    category: str | None = None,
    cursor: str | None = None,
    limit: int = 50,
) -> tuple[list[Skill], str | None]:
    stmt = select(Skill)
    if category is not None:
        stmt = stmt.where(Skill.category == category)
    return paginate(db, stmt, Skill.id, cursor=cursor, limit=limit)


def update_skill(db: Session, skill_id: uuid.UUID, payload: SkillUpdate) -> Skill:
    skill = get_skill(db, skill_id)
    return update_record(db, skill, payload.model_dump(exclude_unset=True))


def delete_skill(db: Session, skill_id: uuid.UUID) -> None:
    skill = get_skill(db, skill_id)
    delete_record(db, skill)


def create_qualification(db: Session, payload: QualificationCreate) -> Qualification:
    get_or_404(db, User, payload.user_id, "User")
    get_skill(db, payload.skill_id)
    return create_record(db, Qualification, payload.model_dump())


def get_qualification(db: Session, qual_id: uuid.UUID) -> Qualification:
    return get_or_404(db, Qualification, qual_id, "Qualification")


def list_qualifications(
    db: Session,
    *,
    user_id: uuid.UUID | None = None,
    skill_id: uuid.UUID | None = None,
    verification_status: CredentialVerificationStatus | None = None,
    extra_filter=None,
    cursor: str | None = None,
    limit: int = 50,
) -> tuple[list[Qualification], str | None]:
    stmt = select(Qualification)
    if user_id is not None:
        stmt = stmt.where(Qualification.user_id == user_id)
    if skill_id is not None:
        stmt = stmt.where(Qualification.skill_id == skill_id)
    if verification_status is not None:
        stmt = stmt.where(Qualification.verification_status == verification_status)
    if extra_filter is not None:
        stmt = stmt.where(extra_filter)
    return paginate(db, stmt, Qualification.id, cursor=cursor, limit=limit)


def update_qualification(
    db: Session,
    qual_id: uuid.UUID,
    payload: QualificationUpdate,
    *,
    verified_by_id: uuid.UUID | None = None,
) -> Qualification:
    qual = get_qualification(db, qual_id)
    data = payload.model_dump(exclude_unset=True)
    if (
        data.get("valid_until") is not None
        and qual.valid_from is not None
        and data["valid_until"] < qual.valid_from
    ):
        raise BusinessRuleError(
            code="INVALID_VALIDITY_WINDOW",
            detail="valid_until must not be earlier than valid_from",
        )
    if data.get("verification_status") in (
        CredentialVerificationStatus.VERIFIED,
        CredentialVerificationStatus.REJECTED,
        CredentialVerificationStatus.REVOKED,
    ):
        if qual.verified_at is None:
            data["verified_at"] = utc_now()
        if verified_by_id is not None:
            data["verified_by_id"] = verified_by_id
    return update_record(db, qual, data)


def get_availability(db: Session, user_id: uuid.UUID) -> Availability:
    return get_or_404(db, Availability, user_id, "Availability")


def get_assignment(db: Session, assignment_id: uuid.UUID) -> Assignment:
    return get_or_404(db, Assignment, assignment_id, "Assignment")


def list_assignments(
    db: Session,
    *,
    mission_id: uuid.UUID | None = None,
    user_id: uuid.UUID | None = None,
    status: AssignmentStatus | None = None,
    extra_filter=None,
    cursor: str | None = None,
    limit: int = 50,
) -> tuple[list[Assignment], str | None]:
    stmt = select(Assignment)
    if mission_id is not None:
        stmt = stmt.where(Assignment.mission_id == mission_id)
    if user_id is not None:
        stmt = stmt.where(Assignment.user_id == user_id)
    if status is not None:
        stmt = stmt.where(Assignment.status == status)
    if extra_filter is not None:
        stmt = stmt.where(extra_filter)
    return paginate(db, stmt, Assignment.id, cursor=cursor, limit=limit)
