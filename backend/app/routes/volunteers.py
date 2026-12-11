"""Skills, qualifications, volunteer availability, and assignment response routes."""

import uuid

from fastapi import APIRouter, Response, status

from app.crud import volunteer as volunteer_crud
from app.models.enums import AssignmentStatus, CredentialVerificationStatus
from app.routes.deps import DBSession, Pagination, build_page
from app.schemas.common import Page
from app.schemas.volunteer import (
    AssignmentRead,
    AssignmentRespond,
    AssignmentRevoke,
    AvailabilityRead,
    AvailabilityUpsert,
    QualificationCreate,
    QualificationRead,
    QualificationUpdate,
    SkillCreate,
    SkillRead,
    SkillUpdate,
)
from app.services import volunteers as volunteer_service

router = APIRouter(tags=["volunteers"])


@router.post("/skills", response_model=SkillRead, status_code=status.HTTP_201_CREATED)
def create_skill(payload: SkillCreate, db: DBSession) -> SkillRead:
    return SkillRead.model_validate(volunteer_crud.create_skill(db, payload))


@router.get("/skills", response_model=Page[SkillRead])
def list_skills(
    db: DBSession,
    page: Pagination,
    category: str | None = None,
) -> Page[SkillRead]:
    items, next_cursor = volunteer_crud.list_skills(
        db, category=category, cursor=page.cursor, limit=page.limit
    )
    return build_page(items, next_cursor, SkillRead)


@router.get("/skills/{skill_id}", response_model=SkillRead)
def get_skill(skill_id: uuid.UUID, db: DBSession) -> SkillRead:
    return SkillRead.model_validate(volunteer_crud.get_skill(db, skill_id))


@router.patch("/skills/{skill_id}", response_model=SkillRead)
def update_skill(skill_id: uuid.UUID, payload: SkillUpdate, db: DBSession) -> SkillRead:
    return SkillRead.model_validate(volunteer_crud.update_skill(db, skill_id, payload))


@router.delete("/skills/{skill_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_skill(skill_id: uuid.UUID, db: DBSession) -> Response:
    volunteer_crud.delete_skill(db, skill_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/qualifications",
    response_model=QualificationRead,
    status_code=status.HTTP_201_CREATED,
)
def create_qualification(payload: QualificationCreate, db: DBSession) -> QualificationRead:
    return QualificationRead.model_validate(volunteer_crud.create_qualification(db, payload))


@router.get("/qualifications", response_model=Page[QualificationRead])
def list_qualifications(
    db: DBSession,
    page: Pagination,
    user_id: uuid.UUID | None = None,
    skill_id: uuid.UUID | None = None,
    verification_status: CredentialVerificationStatus | None = None,
) -> Page[QualificationRead]:
    items, next_cursor = volunteer_crud.list_qualifications(
        db,
        user_id=user_id,
        skill_id=skill_id,
        verification_status=verification_status,
        cursor=page.cursor,
        limit=page.limit,
    )
    return build_page(items, next_cursor, QualificationRead)


@router.get("/qualifications/{qualification_id}", response_model=QualificationRead)
def get_qualification(qualification_id: uuid.UUID, db: DBSession) -> QualificationRead:
    return QualificationRead.model_validate(
        volunteer_crud.get_qualification(db, qualification_id)
    )


@router.patch("/qualifications/{qualification_id}", response_model=QualificationRead)
def update_qualification(
    qualification_id: uuid.UUID,
    payload: QualificationUpdate,
    db: DBSession,
) -> QualificationRead:
    return QualificationRead.model_validate(
        volunteer_crud.update_qualification(db, qualification_id, payload)
    )


@router.put("/volunteers/{user_id}/availability", response_model=AvailabilityRead)
def upsert_availability(
    user_id: uuid.UUID,
    payload: AvailabilityUpsert,
    db: DBSession,
) -> AvailabilityRead:
    return AvailabilityRead.model_validate(
        volunteer_service.upsert_availability(db, user_id, payload)
    )


@router.get("/volunteers/{user_id}/availability", response_model=AvailabilityRead)
def get_availability(user_id: uuid.UUID, db: DBSession) -> AvailabilityRead:
    return AvailabilityRead.model_validate(volunteer_crud.get_availability(db, user_id))


@router.get("/assignments", response_model=Page[AssignmentRead])
def list_assignments(
    db: DBSession,
    page: Pagination,
    mission_id: uuid.UUID | None = None,
    user_id: uuid.UUID | None = None,
    assignment_status: AssignmentStatus | None = None,
) -> Page[AssignmentRead]:
    items, next_cursor = volunteer_crud.list_assignments(
        db,
        mission_id=mission_id,
        user_id=user_id,
        status=assignment_status,
        cursor=page.cursor,
        limit=page.limit,
    )
    return build_page(items, next_cursor, AssignmentRead)


@router.get("/assignments/{assignment_id}", response_model=AssignmentRead)
def get_assignment(assignment_id: uuid.UUID, db: DBSession) -> AssignmentRead:
    return AssignmentRead.model_validate(volunteer_crud.get_assignment(db, assignment_id))


@router.post("/assignments/{assignment_id}/respond", response_model=AssignmentRead)
def respond_assignment(
    assignment_id: uuid.UUID,
    payload: AssignmentRespond,
    db: DBSession,
) -> AssignmentRead:
    return AssignmentRead.model_validate(
        volunteer_service.respond_assignment(db, assignment_id, payload)
    )


@router.post("/assignments/{assignment_id}/revoke", response_model=AssignmentRead)
def revoke_assignment(
    assignment_id: uuid.UUID,
    payload: AssignmentRevoke,
    db: DBSession,
) -> AssignmentRead:
    return AssignmentRead.model_validate(
        volunteer_service.revoke_assignment(db, assignment_id, payload)
    )
