"""Skills, qualifications, volunteer availability, and assignment response routes."""

import uuid

from fastapi import APIRouter, Response, status
from sqlalchemy import or_

from app.core.authz import (
    ORG_ADMIN_ROLES,
    ORG_CASE_READ_ROLES,
    ORG_COORD_ROLES,
    ORG_OPS_WRITE_ROLES,
    ORG_VOLUNTEER_ROLES,
    AuthContext,
)
from app.core.errors import ForbiddenError, NotFoundError
from app.crud import mission as mission_crud
from app.crud import volunteer as volunteer_crud
from app.models.enums import (
    AssignmentStatus,
    CredentialVerificationStatus,
    MembershipStatus,
    ScopeResourceType,
)
from app.models.mission import Mission
from app.models.organization import Membership
from app.models.volunteer import Assignment, Qualification
from app.routes.deps import CurrentAuth, DBSession, IdempotencyKey, Pagination, build_page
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
from app.services.idempotency import execute_idempotent

router = APIRouter(tags=["volunteers"])


def _shares_org_with_user(db, auth: AuthContext, target_user_id: uuid.UUID) -> bool:
    if auth.is_platform_admin or target_user_id == auth.user.id:
        return True
    coord_org_ids = auth.org_ids(ORG_CASE_READ_ROLES)
    if not coord_org_ids:
        return False
    return (
        db.query(Membership.id)
        .filter(
            Membership.user_id == target_user_id,
            Membership.organization_id.in_(coord_org_ids),
            Membership.status == MembershipStatus.ACTIVE,
        )
        .first()
        is not None
    )


def _can_manage_user_qual_or_avail(db, auth: AuthContext, target_user_id: uuid.UUID) -> bool:
    if auth.is_platform_admin or target_user_id == auth.user.id:
        return True
    coord_org_ids = auth.org_ids(ORG_COORD_ROLES)
    if not coord_org_ids:
        return False
    return (
        db.query(Membership.id)
        .filter(
            Membership.user_id == target_user_id,
            Membership.organization_id.in_(coord_org_ids),
            Membership.status == MembershipStatus.ACTIVE,
        )
        .first()
        is not None
    )


@router.post("/skills", response_model=SkillRead, status_code=status.HTTP_201_CREATED)
def create_skill(
    payload: SkillCreate,
    db: DBSession,
    auth: CurrentAuth,
    idempotency_key: IdempotencyKey = None,
):
    auth.require_platform_admin("Administrator role required to create skills")
    return execute_idempotent(
        db,
        principal_scope=f"user:{auth.user.id}",
        action="POST /skills",
        idempotency_key=idempotency_key,
        request_payload=payload.model_dump(mode="json"),
        status_code=status.HTTP_201_CREATED,
        response_model=SkillRead,
        fn=lambda: volunteer_crud.create_skill(db, payload),
    )


@router.get("/skills", response_model=Page[SkillRead])
def list_skills(
    db: DBSession,
    page: Pagination,
    _auth: CurrentAuth,
    category: str | None = None,
) -> Page[SkillRead]:
    items, next_cursor = volunteer_crud.list_skills(
        db, category=category, cursor=page.cursor, limit=page.limit
    )
    return build_page(items, next_cursor, SkillRead)


@router.get("/skills/{skill_id}", response_model=SkillRead)
def get_skill(skill_id: uuid.UUID, db: DBSession, _auth: CurrentAuth) -> SkillRead:
    return SkillRead.model_validate(volunteer_crud.get_skill(db, skill_id))


@router.patch("/skills/{skill_id}", response_model=SkillRead)
def update_skill(
    skill_id: uuid.UUID,
    payload: SkillUpdate,
    db: DBSession,
    auth: CurrentAuth,
    idempotency_key: IdempotencyKey = None,
):
    auth.require_platform_admin("Administrator role required to update skills")
    return execute_idempotent(
        db,
        principal_scope=f"user:{auth.user.id}",
        action="PATCH /skills/{id}",
        idempotency_key=idempotency_key,
        request_payload={"skill_id": str(skill_id), **payload.model_dump(mode="json", exclude_unset=True)},
        status_code=status.HTTP_200_OK,
        response_model=SkillRead,
        fn=lambda: volunteer_crud.update_skill(db, skill_id, payload),
    )


@router.delete("/skills/{skill_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_skill(skill_id: uuid.UUID, db: DBSession, auth: CurrentAuth) -> Response:
    auth.require_platform_admin("Administrator role required to delete skills")
    volunteer_crud.delete_skill(db, skill_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/qualifications",
    response_model=QualificationRead,
    status_code=status.HTTP_201_CREATED,
)
def create_qualification(
    payload: QualificationCreate,
    db: DBSession,
    auth: CurrentAuth,
    idempotency_key: IdempotencyKey = None,
):
    if payload.user_id != auth.user.id and not _can_manage_user_qual_or_avail(
        db, auth, payload.user_id
    ):
        raise ForbiddenError("Not authorized to register qualifications for another user")
    return execute_idempotent(
        db,
        principal_scope=f"user:{auth.user.id}",
        action="POST /qualifications",
        idempotency_key=idempotency_key,
        request_payload=payload.model_dump(mode="json"),
        status_code=status.HTTP_201_CREATED,
        response_model=QualificationRead,
        fn=lambda: volunteer_crud.create_qualification(db, payload),
    )


@router.get("/qualifications", response_model=Page[QualificationRead])
def list_qualifications(
    db: DBSession,
    page: Pagination,
    auth: CurrentAuth,
    user_id: uuid.UUID | None = None,
    skill_id: uuid.UUID | None = None,
    verification_status: CredentialVerificationStatus | None = None,
) -> Page[QualificationRead]:
    extra_filter = None
    if not auth.is_platform_admin:
        read_orgs = auth.org_ids(ORG_CASE_READ_ROLES)
        if read_orgs:
            extra_filter = or_(
                Qualification.user_id == auth.user.id,
                Qualification.user_id.in_(
                    db.query(Membership.user_id).filter(
                        Membership.organization_id.in_(read_orgs),
                        Membership.status == MembershipStatus.ACTIVE,
                    )
                ),
            )
        else:
            extra_filter = Qualification.user_id == auth.user.id
    items, next_cursor = volunteer_crud.list_qualifications(
        db,
        user_id=user_id,
        skill_id=skill_id,
        verification_status=verification_status,
        extra_filter=extra_filter,
        cursor=page.cursor,
        limit=page.limit,
    )
    return build_page(items, next_cursor, QualificationRead)


@router.get("/qualifications/{qualification_id}", response_model=QualificationRead)
def get_qualification(
    qualification_id: uuid.UUID,
    db: DBSession,
    auth: CurrentAuth,
) -> QualificationRead:
    qual = volunteer_crud.get_qualification(db, qualification_id)
    if not _shares_org_with_user(db, auth, qual.user_id):
        raise NotFoundError("Qualification")
    return QualificationRead.model_validate(qual)


@router.patch("/qualifications/{qualification_id}", response_model=QualificationRead)
def update_qualification(
    qualification_id: uuid.UUID,
    payload: QualificationUpdate,
    db: DBSession,
    auth: CurrentAuth,
    idempotency_key: IdempotencyKey = None,
):
    qual = volunteer_crud.get_qualification(db, qualification_id)
    if not _shares_org_with_user(db, auth, qual.user_id):
        raise NotFoundError("Qualification")

    changing_status = payload.verification_status is not None
    if changing_status:
        if not (
            auth.is_platform_admin
            or (
                qual.user_id != auth.user.id
                and _can_manage_user_qual_or_avail(db, auth, qual.user_id)
            )
        ):
            if qual.user_id == auth.user.id:
                raise ForbiddenError(
                    code="SELF_APPROVAL_FORBIDDEN",
                    detail="Volunteers cannot self-verify or alter their own qualification status",
                )
            raise ForbiddenError("Administrator or coordinator role required to verify qualifications")
        if qual.user_id == auth.user.id:
            raise ForbiddenError(
                code="SELF_APPROVAL_FORBIDDEN",
                detail="Volunteers cannot self-verify or alter their own qualification status",
            )
    elif not _can_manage_user_qual_or_avail(db, auth, qual.user_id):
        raise ForbiddenError("Not authorized to update this qualification")

    return execute_idempotent(
        db,
        principal_scope=f"user:{auth.user.id}",
        action="PATCH /qualifications/{id}",
        idempotency_key=idempotency_key,
        request_payload={
            "qualification_id": str(qualification_id),
            **payload.model_dump(mode="json", exclude_unset=True),
        },
        status_code=status.HTTP_200_OK,
        response_model=QualificationRead,
        fn=lambda: volunteer_crud.update_qualification(
            db,
            qualification_id,
            payload,
            verified_by_id=auth.user.id if changing_status else None,
        ),
    )


@router.post("/volunteers/me", response_model=AvailabilityRead)
def upsert_my_availability(
    payload: AvailabilityUpsert,
    db: DBSession,
    auth: CurrentAuth,
    idempotency_key: IdempotencyKey = None,
):
    return execute_idempotent(
        db,
        principal_scope=f"user:{auth.user.id}",
        action="POST /volunteers/me",
        idempotency_key=idempotency_key,
        request_payload=payload.model_dump(mode="json"),
        status_code=status.HTTP_200_OK,
        response_model=AvailabilityRead,
        fn=lambda: volunteer_service.upsert_availability(db, auth.user.id, payload),
    )


@router.put("/volunteers/{user_id}/availability", response_model=AvailabilityRead)
def upsert_availability(
    user_id: uuid.UUID,
    payload: AvailabilityUpsert,
    db: DBSession,
    auth: CurrentAuth,
    idempotency_key: IdempotencyKey = None,
):
    if user_id != auth.user.id and not (
        auth.is_platform_admin or _can_manage_user_qual_or_avail(db, auth, user_id)
    ):
        raise ForbiddenError("Not authorized to update another volunteer's availability")
    return execute_idempotent(
        db,
        principal_scope=f"user:{auth.user.id}",
        action="PUT /volunteers/{id}/availability",
        idempotency_key=idempotency_key,
        request_payload={"user_id": str(user_id), **payload.model_dump(mode="json")},
        status_code=status.HTTP_200_OK,
        response_model=AvailabilityRead,
        fn=lambda: volunteer_service.upsert_availability(db, user_id, payload),
    )


@router.get("/volunteers/{user_id}/availability", response_model=AvailabilityRead)
def get_availability(
    user_id: uuid.UUID,
    db: DBSession,
    auth: CurrentAuth,
) -> AvailabilityRead:
    if not _shares_org_with_user(db, auth, user_id):
        raise NotFoundError("Availability")
    return AvailabilityRead.model_validate(volunteer_crud.get_availability(db, user_id))


@router.get("/assignments", response_model=Page[AssignmentRead])
def list_assignments(
    db: DBSession,
    page: Pagination,
    auth: CurrentAuth,
    mission_id: uuid.UUID | None = None,
    user_id: uuid.UUID | None = None,
    assignment_status: AssignmentStatus | None = None,
) -> Page[AssignmentRead]:
    read_orgs = auth.org_ids(ORG_CASE_READ_ROLES) | auth.grant_ids(ScopeResourceType.ORGANIZATION)
    clauses = [Assignment.user_id == auth.user.id]
    if read_orgs:
        clauses.append(Assignment.mission.has(Mission.organization_id.in_(read_orgs)))
    grant_missions = auth.grant_ids(ScopeResourceType.MISSION)
    if grant_missions:
        clauses.append(Assignment.mission_id.in_(grant_missions))

    items, next_cursor = volunteer_crud.list_assignments(
        db,
        mission_id=mission_id,
        user_id=user_id,
        status=assignment_status,
        extra_filter=or_(*clauses),
        cursor=page.cursor,
        limit=page.limit,
    )
    return build_page(items, next_cursor, AssignmentRead)


@router.get("/assignments/{assignment_id}", response_model=AssignmentRead)
def get_assignment(assignment_id: uuid.UUID, db: DBSession, auth: CurrentAuth) -> AssignmentRead:
    asgn = volunteer_crud.get_assignment(db, assignment_id)
    if asgn.user_id != auth.user.id:
        mission = mission_crud.get_mission(db, asgn.mission_id)
        if not auth.can_read_mission(db, mission):
            raise NotFoundError("Assignment")
    return AssignmentRead.model_validate(asgn)


@router.post("/assignments/{assignment_id}/respond", response_model=AssignmentRead)
def respond_assignment(
    assignment_id: uuid.UUID,
    payload: AssignmentRespond,
    db: DBSession,
    auth: CurrentAuth,
    idempotency_key: IdempotencyKey = None,
):
    asgn = volunteer_crud.get_assignment(db, assignment_id)
    if asgn.user_id != auth.user.id:
        mission = mission_crud.get_mission(db, asgn.mission_id)
        if not auth.can_read_mission(db, mission):
            raise NotFoundError("Assignment")
        raise ForbiddenError("Only the assigned volunteer can respond to their assignment")
    return execute_idempotent(
        db,
        principal_scope=f"user:{auth.user.id}",
        action="POST /assignments/{id}/respond",
        idempotency_key=idempotency_key,
        request_payload={"assignment_id": str(assignment_id), **payload.model_dump(mode="json")},
        status_code=status.HTTP_200_OK,
        response_model=AssignmentRead,
        fn=lambda: volunteer_service.respond_assignment(db, assignment_id, payload),
    )


@router.post("/assignments/{assignment_id}/revoke", response_model=AssignmentRead)
def revoke_assignment(
    assignment_id: uuid.UUID,
    payload: AssignmentRevoke,
    db: DBSession,
    auth: CurrentAuth,
    idempotency_key: IdempotencyKey = None,
):
    asgn = volunteer_crud.get_assignment(db, assignment_id)
    mission = mission_crud.get_mission(db, asgn.mission_id)
    if not auth.can_read_mission(db, mission):
        if asgn.user_id == auth.user.id:
            raise ForbiddenError("Coordinator or operator permission required to revoke assignments")
        raise NotFoundError("Assignment")
    if not auth.can_write_mission(mission):
        raise ForbiddenError("Coordinator or operator permission required to revoke assignments")
    return execute_idempotent(
        db,
        principal_scope=f"user:{auth.user.id}",
        action="POST /assignments/{id}/revoke",
        idempotency_key=idempotency_key,
        request_payload={"assignment_id": str(assignment_id), **payload.model_dump(mode="json")},
        status_code=status.HTTP_200_OK,
        response_model=AssignmentRead,
        fn=lambda: volunteer_service.revoke_assignment(db, assignment_id, payload),
    )
