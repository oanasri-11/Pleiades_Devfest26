"""Transactional service commands for user creation, invitations, and enrollment."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import BusinessRuleError, ConflictError, DomainError
from app.core.security import generate_token, hash_password, hash_token
from app.crud.base import get_or_404, transaction
from app.database.base import ensure_aware, utc_now
from app.models.enums import MembershipStatus
from app.models.geography import Region
from app.models.identity import EnrollmentInvitation, Role, User, UserRole
from app.models.organization import Membership, Organization
from app.schemas.identity import (
    EnrollRequest,
    EnrollmentInvitationCreate,
    EnrollmentInvitationCreated,
    UserCreate,
)
from app.services.audit import record_audit


def create_user(db: Session, payload: UserCreate) -> User:
    """Create a user account with a bcrypt-hashed password."""
    password_hash = hash_password(payload.password)
    user = User(
        email=str(payload.email),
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
        )
    db.refresh(user)
    return user


def create_invitation(
    db: Session,
    payload: EnrollmentInvitationCreate,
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
        email=str(payload.email),
        approved_global_role=payload.approved_global_role,
        approved_org_role=payload.approved_org_role,
        token_hash=hash_token(raw_token),
        expires_at=ensure_aware(payload.expires_at),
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
            select(User).where(User.email == invitation.email)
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
            db.add(UserRole(user_id=user.id, role_id=role.id))

        invitation.consumed_at = now
        invitation.consumed_by_user_id = user.id

        record_audit(
            db,
            action="session.enroll",
            change_code="USER_ENROLLED",
            entity_domain="identity",
            entity_id=user.id,
            organization_id=invitation.organization_id,
        )
    db.refresh(user)
    return user
