"""Identity, roles, invitations, and enrollment routes."""

import uuid

from fastapi import APIRouter, Response, status

from app.crud import identity as identity_crud
from app.routes.deps import DBSession, Pagination, build_page
from app.schemas.common import Page
from app.schemas.identity import (
    EnrollRequest,
    EnrollmentInvitationCreate,
    EnrollmentInvitationCreated,
    EnrollmentInvitationRead,
    RoleCreate,
    RoleRead,
    RoleUpdate,
    UserCreate,
    UserRead,
    UserRoleCreate,
    UserRoleRead,
    UserUpdate,
)
from app.services import identity as identity_service

router = APIRouter(tags=["identity"])


@router.post("/users", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def create_user(payload: UserCreate, db: DBSession) -> UserRead:
    user = identity_service.create_user(db, payload)
    return UserRead.model_validate(user)


@router.get("/users", response_model=Page[UserRead])
def list_users(
    db: DBSession,
    page: Pagination,
    is_active: bool | None = None,
) -> Page[UserRead]:
    items, next_cursor = identity_crud.list_users(
        db, is_active=is_active, cursor=page.cursor, limit=page.limit
    )
    return build_page(items, next_cursor, UserRead)


@router.get("/users/{user_id}", response_model=UserRead)
def get_user(user_id: uuid.UUID, db: DBSession) -> UserRead:
    return UserRead.model_validate(identity_crud.get_user(db, user_id))


@router.patch("/users/{user_id}", response_model=UserRead)
def update_user(user_id: uuid.UUID, payload: UserUpdate, db: DBSession) -> UserRead:
    return UserRead.model_validate(identity_crud.update_user(db, user_id, payload))


@router.post("/roles", response_model=RoleRead, status_code=status.HTTP_201_CREATED)
def create_role(payload: RoleCreate, db: DBSession) -> RoleRead:
    return RoleRead.model_validate(identity_crud.create_role(db, payload))


@router.get("/roles", response_model=Page[RoleRead])
def list_roles(db: DBSession, page: Pagination) -> Page[RoleRead]:
    items, next_cursor = identity_crud.list_roles(db, cursor=page.cursor, limit=page.limit)
    return build_page(items, next_cursor, RoleRead)


@router.get("/roles/{role_id}", response_model=RoleRead)
def get_role(role_id: uuid.UUID, db: DBSession) -> RoleRead:
    return RoleRead.model_validate(identity_crud.get_role(db, role_id))


@router.patch("/roles/{role_id}", response_model=RoleRead)
def update_role(role_id: uuid.UUID, payload: RoleUpdate, db: DBSession) -> RoleRead:
    return RoleRead.model_validate(identity_crud.update_role(db, role_id, payload))


@router.delete("/roles/{role_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_role(role_id: uuid.UUID, db: DBSession) -> Response:
    identity_crud.delete_role(db, role_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/users/{user_id}/roles",
    response_model=UserRoleRead,
    status_code=status.HTTP_201_CREATED,
)
def assign_user_role(user_id: uuid.UUID, payload: UserRoleCreate, db: DBSession) -> UserRoleRead:
    return UserRoleRead.model_validate(
        identity_crud.assign_user_role(db, user_id, payload.role_id)
    )


@router.get("/users/{user_id}/roles", response_model=list[UserRoleRead])
def list_user_roles(user_id: uuid.UUID, db: DBSession) -> list[UserRoleRead]:
    return [UserRoleRead.model_validate(r) for r in identity_crud.list_user_roles(db, user_id)]


@router.delete("/users/{user_id}/roles/{role_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_user_role(user_id: uuid.UUID, role_id: uuid.UUID, db: DBSession) -> Response:
    identity_crud.remove_user_role(db, user_id, role_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/enrollment-invitations",
    response_model=EnrollmentInvitationCreated,
    status_code=status.HTTP_201_CREATED,
)
def create_invitation(
    payload: EnrollmentInvitationCreate,
    db: DBSession,
) -> EnrollmentInvitationCreated:
    return identity_service.create_invitation(db, payload)


@router.get("/enrollment-invitations", response_model=Page[EnrollmentInvitationRead])
def list_invitations(
    db: DBSession,
    page: Pagination,
    organization_id: uuid.UUID | None = None,
) -> Page[EnrollmentInvitationRead]:
    items, next_cursor = identity_crud.list_invitations(
        db,
        organization_id=organization_id,
        cursor=page.cursor,
        limit=page.limit,
    )
    return build_page(items, next_cursor, EnrollmentInvitationRead)


@router.get("/enrollment-invitations/{invitation_id}", response_model=EnrollmentInvitationRead)
def get_invitation(invitation_id: uuid.UUID, db: DBSession) -> EnrollmentInvitationRead:
    return EnrollmentInvitationRead.model_validate(
        identity_crud.get_invitation(db, invitation_id)
    )


@router.post("/session/enroll", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def enroll(payload: EnrollRequest, db: DBSession) -> UserRead:
    return UserRead.model_validate(identity_service.enroll(db, payload))
