"""CRUD operations for identity entities: User, Role, UserRole, EnrollmentInvitation."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.crud.base import (
    delete_record,
    get_or_404,
    paginate,
    transaction,
    update_record,
)
from app.models.identity import EnrollmentInvitation, Role, User, UserRole
from app.schemas.identity import RoleCreate, RoleUpdate, UserUpdate


def get_user(db: Session, user_id: uuid.UUID) -> User:
    return get_or_404(db, User, user_id, "User")


def list_users(
    db: Session,
    *,
    is_active: bool | None = None,
    cursor: str | None = None,
    limit: int = 50,
) -> tuple[list[User], str | None]:
    stmt = select(User)
    if is_active is not None:
        stmt = stmt.where(User.is_active == is_active)
    return paginate(db, stmt, User.id, cursor=cursor, limit=limit)


def update_user(db: Session, user_id: uuid.UUID, payload: UserUpdate) -> User:
    user = get_user(db, user_id)
    data = payload.model_dump(exclude_unset=True, exclude={"expected_version"})
    return update_record(db, user, data, expected_version=payload.expected_version)


def create_role(db: Session, payload: RoleCreate) -> Role:
    role = Role(**payload.model_dump())
    with transaction(db):
        db.add(role)
    db.refresh(role)
    return role


def get_role(db: Session, role_id: uuid.UUID) -> Role:
    return get_or_404(db, Role, role_id, "Role")


def list_roles(
    db: Session,
    *,
    cursor: str | None = None,
    limit: int = 50,
) -> tuple[list[Role], str | None]:
    return paginate(db, select(Role), Role.id, cursor=cursor, limit=limit)


def update_role(db: Session, role_id: uuid.UUID, payload: RoleUpdate) -> Role:
    role = get_role(db, role_id)
    data = payload.model_dump(exclude_unset=True)
    return update_record(db, role, data)


def delete_role(db: Session, role_id: uuid.UUID) -> None:
    role = get_role(db, role_id)
    delete_record(db, role)


def assign_user_role(
    db: Session,
    user_id: uuid.UUID,
    role_id: uuid.UUID,
    *,
    assigned_by_id: uuid.UUID | None = None,
) -> UserRole:
    get_user(db, user_id)
    get_role(db, role_id)
    assignment = UserRole(user_id=user_id, role_id=role_id, assigned_by_id=assigned_by_id)
    with transaction(db):
        db.add(assignment)
    db.refresh(assignment)
    return assignment


def list_user_roles(db: Session, user_id: uuid.UUID) -> list[UserRole]:
    get_user(db, user_id)
    stmt = select(UserRole).where(UserRole.user_id == user_id).order_by(UserRole.role_id.asc())
    return list(db.scalars(stmt).all())


def remove_user_role(db: Session, user_id: uuid.UUID, role_id: uuid.UUID) -> None:
    assignment = db.get(UserRole, (user_id, role_id))
    if assignment is None:
        from app.core.errors import NotFoundError

        raise NotFoundError("UserRole")
    delete_record(db, assignment)


def get_invitation(db: Session, invitation_id: uuid.UUID) -> EnrollmentInvitation:
    return get_or_404(db, EnrollmentInvitation, invitation_id, "EnrollmentInvitation")


def list_invitations(
    db: Session,
    *,
    organization_id: uuid.UUID | None = None,
    extra_filter=None,
    cursor: str | None = None,
    limit: int = 50,
) -> tuple[list[EnrollmentInvitation], str | None]:
    stmt = select(EnrollmentInvitation)
    if organization_id is not None:
        stmt = stmt.where(EnrollmentInvitation.organization_id == organization_id)
    if extra_filter is not None:
        stmt = stmt.where(extra_filter)
    return paginate(db, stmt, EnrollmentInvitation.id, cursor=cursor, limit=limit)
