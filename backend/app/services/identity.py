"""Transactional service commands for identity, authentication sessions, and enrollment."""

import uuid

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.errors import BusinessRuleError, ConflictError, DomainError, UnauthorizedError
from app.core.security import (
    create_access_token,
    generate_token,
    hash_password,
    hash_token,
    verify_password_constant_time,
)
from app.crud.base import check_version, get_or_404, transaction
from app.database.base import ensure_aware, utc_now
from app.models.enums import MembershipStatus
from app.models.geography import Region
from app.models.identity import EnrollmentInvitation, Role, User, UserRole, UserSession
from app.models.organization import Membership, Organization
from app.schemas.identity import (
    EnrollRequest,
    EnrollmentInvitationCreate,
    EnrollmentInvitationCreated,
    LoginRequest,
    LoginResponse,
    UserCreate,
    UserRead,
    UserUpdate,
)
from app.services.audit import record_audit


def create_user(
    db: Session,
    payload: UserCreate,
    *,
    actor_user_id: uuid.UUID | None = None,
) -> User:
    """Create a user account with a bcrypt-hashed password."""
    normalized_email = str(payload.email).strip().lower()
    existing_user = db.scalars(
        select(User).where(func.lower(User.email) == normalized_email)
    ).first()
    if existing_user is not None:
        raise ConflictError(
            code="ACCOUNT_EXISTS",
            detail="An account with this email already exists",
        )
    password_hash = hash_password(payload.password)
    user = User(
        email=normalized_email,
        phone=payload.phone,
        full_name=payload.full_name,
        password_hash=password_hash,
    )
    with transaction(db):
        db.add(user)
        db.flush()
        record_audit(
            db,
            action="user.create",
            change_code="USER_CREATED",
            entity_domain="identity",
            entity_id=user.id,
            actor_user_id=actor_user_id,
        )
    db.refresh(user)
    return user


def update_user(
    db: Session,
    user_id: uuid.UUID,
    payload: UserUpdate,
    *,
    actor_user_id: uuid.UUID | None = None,
) -> User:
    """Update a user account and revoke active sessions if the user is deactivated."""
    now = utc_now()
    with transaction(db):
        user = db.scalars(select(User).where(User.id == user_id).with_for_update()).first()
        if user is None:
            from app.core.errors import NotFoundError

            raise NotFoundError("User")
        check_version(user, payload.expected_version)
        data = payload.model_dump(exclude_unset=True, exclude={"expected_version"})
        for key, value in data.items():
            if value is None and key in ("full_name", "is_active"):
                raise BusinessRuleError(
                    code="NULL_NOT_ALLOWED",
                    detail=f"Field '{key}' cannot be null",
                )
            setattr(user, key, value)
        if data.get("is_active") is False:
            db.execute(
                update(UserSession)
                .where(UserSession.user_id == user.id, UserSession.revoked_at.is_(None))
                .values(revoked_at=now)
            )
            record_audit(
                db,
                action="user.deactivate",
                change_code="USER_DEACTIVATED",
                entity_domain="identity",
                entity_id=user.id,
                actor_user_id=actor_user_id,
            )
    db.refresh(user)
    return user


def login(db: Session, payload: LoginRequest) -> LoginResponse:
    """Authenticate email/password and establish a revocable UserSession + HS256 JWT."""
    normalized_email = str(payload.email).strip().lower()
    user = db.scalars(select(User).where(func.lower(User.email) == normalized_email)).first()
    password_ok = verify_password_constant_time(
        payload.password,
        user.password_hash if user is not None else None,
    )
    if user is None or not password_ok or not user.is_active:
        # Generic error prevents user enumeration or active-status oracle leaks.
        raise UnauthorizedError(
            code="INVALID_CREDENTIALS",
            detail="Invalid email or password",
        )

    now = utc_now()
    session_id = uuid.uuid4()
    raw_token, expires_at = create_access_token(user_id=user.id, session_id=session_id)
    session_row = UserSession(
        id=session_id,
        user_id=user.id,
        token_digest=hash_token(raw_token),
        expires_at=expires_at,
    )
    with transaction(db):
        db.add(session_row)
        user.last_login_at = now
        db.flush()
        record_audit(
            db,
            action="session.login",
            change_code="SESSION_ESTABLISHED",
            entity_domain="identity",
            entity_id=session_row.id,
            actor_user_id=user.id,
        )
    db.refresh(user)
    return LoginResponse(
        access_token=raw_token,
        expires_at=expires_at,
        session_id=session_row.id,
        user=UserRead.model_validate(user),
    )


def logout(db: Session, session: UserSession) -> None:
    """Invalidate the current authenticated session server-side."""
    now = utc_now()
    with transaction(db):
        locked = db.scalars(
            select(UserSession).where(UserSession.id == session.id).with_for_update()
        ).first()
        if locked is None or locked.revoked_at is not None:
            raise UnauthorizedError(
                code="SESSION_REVOKED",
                detail="Session is no longer active",
            )
        locked.revoked_at = now
        record_audit(
            db,
            action="session.logout",
            change_code="SESSION_REVOKED",
            entity_domain="identity",
            entity_id=locked.id,
            actor_user_id=locked.user_id,
        )


def create_invitation(
    db: Session,
    payload: EnrollmentInvitationCreate,
    *,
    created_by_id: uuid.UUID | None = None,
) -> EnrollmentInvitationCreated:
    """Create a hashed single-use expiring enrollment invitation and return the raw token once."""
    get_or_404(db, Organization, payload.organization_id, "Organization")
    if payload.region_id is not None:
        get_or_404(db, Region, payload.region_id, "Region")
    if payload.approved_global_role is not None:
        role = db.scalars(
            select(Role).where(Role.name == payload.approved_global_role)
        ).first()
        if role is None:
            raise BusinessRuleError(
                code="INVALID_ROLE",
                detail=f"Global role '{payload.approved_global_role}' does not exist",
            )
    if ensure_aware(payload.expires_at) <= utc_now():
        raise BusinessRuleError(
            code="INVALID_EXPIRY",
            detail="Invitation expires_at must be in the future",
        )

    raw_token = generate_token()
    invitation = EnrollmentInvitation(
        organization_id=payload.organization_id,
        region_id=payload.region_id,
        email=str(payload.email).strip().lower(),
        approved_global_role=payload.approved_global_role,
        approved_org_role=payload.approved_org_role,
        token_hash=hash_token(raw_token),
        expires_at=ensure_aware(payload.expires_at),
        created_by_id=created_by_id,
    )
    with transaction(db):
        db.add(invitation)
        db.flush()
        record_audit(
            db,
            action="invitation.create",
            change_code="INVITATION_CREATED",
            entity_domain="identity",
            entity_id=invitation.id,
            organization_id=invitation.organization_id,
            actor_user_id=created_by_id,
        )
    db.refresh(invitation)
    return EnrollmentInvitationCreated(
        id=invitation.id,
        organization_id=invitation.organization_id,
        region_id=invitation.region_id,
        email=invitation.email,
        approved_global_role=invitation.approved_global_role,
        approved_org_role=invitation.approved_org_role,
        expires_at=invitation.expires_at,
        consumed_at=invitation.consumed_at,
        created_at=invitation.created_at,
        token=raw_token,
    )


def enroll(db: Session, payload: EnrollRequest) -> User:
    """Consume an unexpired single-use invitation and provision User + Membership atomically."""
    password_hash = hash_password(payload.password)
    digest = hash_token(payload.token)
    now = utc_now()

    with transaction(db):
        invitation = db.scalars(
            select(EnrollmentInvitation)
            .where(EnrollmentInvitation.token_hash == digest)
            .with_for_update()
        ).first()
        if (
            invitation is None
            or invitation.consumed_at is not None
            or ensure_aware(invitation.expires_at) <= now
        ):
            raise DomainError(
                status_code=404,
                code="INVITATION_INVALID",
                detail="Invitation token is invalid, expired, or already consumed",
            )

        existing_user = db.scalars(
            select(User).where(func.lower(User.email) == invitation.email.lower())
        ).first()
        if existing_user is not None:
            raise ConflictError(
                code="ACCOUNT_EXISTS",
                detail="An account for this invitation email already exists",
            )

        org = get_or_404(db, Organization, invitation.organization_id, "Organization")
        region_id = invitation.region_id or org.primary_region_id
        if region_id is None:
            raise BusinessRuleError(
                code="REGION_REQUIRED",
                detail="Invitation has no region_id and organization has no primary_region_id",
            )

        user = User(
            email=invitation.email,
            phone=payload.phone,
            full_name=payload.full_name,
            password_hash=password_hash,
            is_active=True,
            is_verified=True,
        )
        db.add(user)
        db.flush()

        membership = Membership(
            user_id=user.id,
            organization_id=invitation.organization_id,
            region_id=region_id,
            org_role=invitation.approved_org_role,
            status=MembershipStatus.ACTIVE,
            joined_at=now,
            invited_by_id=invitation.created_by_id,
        )
        db.add(membership)

        if invitation.approved_global_role is not None:
            role = db.scalars(
                select(Role).where(Role.name == invitation.approved_global_role)
            ).first()
            if role is None:
                raise BusinessRuleError(
                    code="INVALID_ROLE",
                    detail=f"Approved global role '{invitation.approved_global_role}' no longer exists",
                )
            db.add(
                UserRole(
                    user_id=user.id,
                    role_id=role.id,
                    assigned_by_id=invitation.created_by_id,
                )
            )

        invitation.consumed_at = now
        invitation.consumed_by_user_id = user.id

        record_audit(
            db,
            action="session.enroll",
            change_code="USER_ENROLLED",
            entity_domain="identity",
            entity_id=user.id,
            organization_id=invitation.organization_id,
            actor_user_id=user.id,
        )
    db.refresh(user)
    return user
