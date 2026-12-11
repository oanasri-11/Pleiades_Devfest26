"""Identity, authentication session, roles, invitations, and enrollment routes."""

import uuid

from fastapi import APIRouter, Response, status

from app.core.authz import ORG_ADMIN_ROLES
from app.core.errors import ForbiddenError, NotFoundError
from app.crud import identity as identity_crud
from app.models.identity import EnrollmentInvitation
from app.routes.deps import (
    CurrentAuth,
    CurrentSession,
    DBSession,
    IdempotencyKey,
    Pagination,
    build_page,
)
from app.schemas.common import Page
from app.schemas.identity import (
    EnrollRequest,
    EnrollmentInvitationCreate,
    EnrollmentInvitationCreated,
    EnrollmentInvitationRead,
    LoginRequest,
    LoginResponse,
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
from app.services.idempotency import execute_idempotent

router = APIRouter(tags=["identity"])


@router.post("/session/login", response_model=LoginResponse)
def login(payload: LoginRequest, db: DBSession) -> LoginResponse:
    return identity_service.login(db, payload)


@router.post("/session/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(session: CurrentSession, db: DBSession) -> Response:
    identity_service.logout(db, session)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/users", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreate,
    db: DBSession,
    auth: CurrentAuth,
    idempotency_key: IdempotencyKey = None,
):
    auth.require_platform_admin("Administrator role required to create users")
    return execute_idempotent(
        db,
        principal_scope=f"user:{auth.user.id}",
        action="POST /users",
        idempotency_key=idempotency_key,
        request_payload=payload.model_dump(mode="json", exclude={"password"}),
        status_code=status.HTTP_201_CREATED,
        response_model=UserRead,
        fn=lambda: identity_service.create_user(db, payload, actor_user_id=auth.user.id),
    )


@router.get("/users", response_model=Page[UserRead])
def list_users(
    db: DBSession,
    page: Pagination,
    auth: CurrentAuth,
    is_active: bool | None = None,
) -> Page[UserRead]:
    auth.require_platform_admin("Administrator role required to list users")
    items, next_cursor = identity_crud.list_users(
        db, is_active=is_active, cursor=page.cursor, limit=page.limit
    )
    return build_page(items, next_cursor, UserRead)


@router.get("/users/{user_id}", response_model=UserRead)
def get_user(user_id: uuid.UUID, db: DBSession, auth: CurrentAuth) -> UserRead:
    if not auth.is_platform_admin and user_id != auth.user.id:
        raise NotFoundError("User")
    return UserRead.model_validate(identity_crud.get_user(db, user_id))


@router.patch("/users/{user_id}", response_model=UserRead)
def update_user(
    user_id: uuid.UUID,
    payload: UserUpdate,
    db: DBSession,
    auth: CurrentAuth,
    idempotency_key: IdempotencyKey = None,
):
    auth.require_platform_admin("Administrator role required to update users")
    return execute_idempotent(
        db,
        principal_scope=f"user:{auth.user.id}",
        action="PATCH /users/{id}",
        idempotency_key=idempotency_key,
        request_payload={"user_id": str(user_id), **payload.model_dump(mode="json", exclude_unset=True)},
        status_code=status.HTTP_200_OK,
        response_model=UserRead,
        fn=lambda: identity_service.update_user(
            db, user_id, payload, actor_user_id=auth.user.id
        ),
    )


@router.post("/roles", response_model=RoleRead, status_code=status.HTTP_201_CREATED)
def create_role(
    payload: RoleCreate,
    db: DBSession,
    auth: CurrentAuth,
    idempotency_key: IdempotencyKey = None,
):
    auth.require_platform_admin("Administrator role required to manage global roles")
    return execute_idempotent(
        db,
        principal_scope=f"user:{auth.user.id}",
        action="POST /roles",
        idempotency_key=idempotency_key,
        request_payload=payload.model_dump(mode="json"),
        status_code=status.HTTP_201_CREATED,
        response_model=RoleRead,
        fn=lambda: identity_crud.create_role(db, payload),
    )


@router.get("/roles", response_model=Page[RoleRead])
def list_roles(db: DBSession, page: Pagination, auth: CurrentAuth) -> Page[RoleRead]:
    auth.require_platform_admin("Administrator role required to view global roles")
    items, next_cursor = identity_crud.list_roles(db, cursor=page.cursor, limit=page.limit)
    return build_page(items, next_cursor, RoleRead)


@router.get("/roles/{role_id}", response_model=RoleRead)
def get_role(role_id: uuid.UUID, db: DBSession, auth: CurrentAuth) -> RoleRead:
    auth.require_platform_admin("Administrator role required to view global roles")
    return RoleRead.model_validate(identity_crud.get_role(db, role_id))


@router.patch("/roles/{role_id}", response_model=RoleRead)
def update_role(
    role_id: uuid.UUID,
    payload: RoleUpdate,
    db: DBSession,
    auth: CurrentAuth,
    idempotency_key: IdempotencyKey = None,
):
    auth.require_platform_admin("Administrator role required to manage global roles")
    return execute_idempotent(
        db,
        principal_scope=f"user:{auth.user.id}",
        action="PATCH /roles/{id}",
        idempotency_key=idempotency_key,
        request_payload={"role_id": str(role_id), **payload.model_dump(mode="json", exclude_unset=True)},
        status_code=status.HTTP_200_OK,
        response_model=RoleRead,
        fn=lambda: identity_crud.update_role(db, role_id, payload),
    )


@router.delete("/roles/{role_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_role(role_id: uuid.UUID, db: DBSession, auth: CurrentAuth) -> Response:
    auth.require_platform_admin("Administrator role required to manage global roles")
    identity_crud.delete_role(db, role_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/users/{user_id}/roles",
    response_model=UserRoleRead,
    status_code=status.HTTP_201_CREATED,
)
def assign_user_role(
    user_id: uuid.UUID,
    payload: UserRoleCreate,
    db: DBSession,
    auth: CurrentAuth,
    idempotency_key: IdempotencyKey = None,
):
    auth.require_platform_admin("Administrator role required to assign global roles")
    return execute_idempotent(
        db,
        principal_scope=f"user:{auth.user.id}",
        action="POST /users/{id}/roles",
        idempotency_key=idempotency_key,
        request_payload={"user_id": str(user_id), **payload.model_dump(mode="json")},
        status_code=status.HTTP_201_CREATED,
        response_model=UserRoleRead,
        fn=lambda: identity_crud.assign_user_role(
            db, user_id, payload.role_id, assigned_by_id=auth.user.id
        ),
    )


@router.get("/users/{user_id}/roles", response_model=list[UserRoleRead])
def list_user_roles(user_id: uuid.UUID, db: DBSession, auth: CurrentAuth) -> list[UserRoleRead]:
    if not auth.is_platform_admin and user_id != auth.user.id:
        raise NotFoundError("User")
    return [UserRoleRead.model_validate(r) for r in identity_crud.list_user_roles(db, user_id)]


@router.delete("/users/{user_id}/roles/{role_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_user_role(
    user_id: uuid.UUID,
    role_id: uuid.UUID,
    db: DBSession,
    auth: CurrentAuth,
) -> Response:
    auth.require_platform_admin("Administrator role required to remove global roles")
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
    auth: CurrentAuth,
    idempotency_key: IdempotencyKey = None,
):
    auth.require_org_admin_or_platform(payload.organization_id)
    if payload.approved_global_role is not None and not auth.is_platform_admin:
        raise ForbiddenError("Only platform administrators may grant global roles in invitations")
    return execute_idempotent(
        db,
        principal_scope=f"user:{auth.user.id}",
        action="POST /enrollment-invitations",
        idempotency_key=idempotency_key,
        request_payload=payload.model_dump(mode="json"),
        status_code=status.HTTP_201_CREATED,
        response_model=EnrollmentInvitationCreated,
        fn=lambda: identity_service.create_invitation(
            db, payload, created_by_id=auth.user.id
        ),
    )


@router.get("/enrollment-invitations", response_model=Page[EnrollmentInvitationRead])
def list_invitations(
    db: DBSession,
    page: Pagination,
    auth: CurrentAuth,
    organization_id: uuid.UUID | None = None,
) -> Page[EnrollmentInvitationRead]:
    if not auth.is_platform_admin:
        admin_org_ids = auth.org_ids(ORG_ADMIN_ROLES)
        if not admin_org_ids:
            raise ForbiddenError("Organization administrator permission required")
        if organization_id is not None and organization_id not in admin_org_ids:
            raise ForbiddenError("Not authorized to view invitations for this organization")
        extra_filter = EnrollmentInvitation.organization_id.in_(admin_org_ids)
    else:
        extra_filter = None

    items, next_cursor = identity_crud.list_invitations(
        db,
        organization_id=organization_id,
        extra_filter=extra_filter,
        cursor=page.cursor,
        limit=page.limit,
    )
    return build_page(items, next_cursor, EnrollmentInvitationRead)


@router.get("/enrollment-invitations/{invitation_id}", response_model=EnrollmentInvitationRead)
def get_invitation(
    invitation_id: uuid.UUID,
    db: DBSession,
    auth: CurrentAuth,
) -> EnrollmentInvitationRead:
    if not auth.is_platform_admin:
        admin_org_ids = auth.org_ids(ORG_ADMIN_ROLES)
        if not admin_org_ids:
            raise ForbiddenError("Organization administrator permission required")
    inv = identity_crud.get_invitation(db, invitation_id)
    if not auth.is_platform_admin and inv.organization_id not in auth.org_ids(ORG_ADMIN_ROLES):
        raise NotFoundError("EnrollmentInvitation")
    return EnrollmentInvitationRead.model_validate(inv)


@router.post("/session/enroll", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def enroll(
    payload: EnrollRequest,
    db: DBSession,
    idempotency_key: IdempotencyKey = None,
):
    return execute_idempotent(
        db,
        principal_scope="public:enroll",
        action="POST /session/enroll",
        idempotency_key=idempotency_key,
        request_payload={"token": payload.token, "full_name": payload.full_name, "phone": payload.phone},
        status_code=status.HTTP_201_CREATED,
        response_model=UserRead,
        fn=lambda: identity_service.enroll(db, payload),
    )
