"""CRUD operations for DeviceIdentity and DeviceCredential."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import BusinessRuleError
from app.crud.base import create_record, get_or_404, paginate, update_record
from app.database.base import ensure_aware
from app.models.device import DeviceCredential, DeviceIdentity
from app.models.enums import DeviceRole, KeyPurpose
from app.models.geography import Region
from app.models.identity import User
from app.models.organization import Organization
from app.schemas.device import DeviceCredentialCreate, DeviceIdentityCreate, DeviceIdentityUpdate


def create_device(db: Session, payload: DeviceIdentityCreate) -> DeviceIdentity:
    if payload.organization_id is not None:
        get_or_404(db, Organization, payload.organization_id, "Organization")
    if payload.region_id is not None:
        get_or_404(db, Region, payload.region_id, "Region")
    if payload.user_id is not None:
        get_or_404(db, User, payload.user_id, "User")
    return create_record(db, DeviceIdentity, payload.model_dump())


def get_device(db: Session, device_id: uuid.UUID) -> DeviceIdentity:
    return get_or_404(db, DeviceIdentity, device_id, "DeviceIdentity")


def list_devices(
    db: Session,
    *,
    organization_id: uuid.UUID | None = None,
    region_id: uuid.UUID | None = None,
    device_role: DeviceRole | None = None,
    is_active: bool | None = None,
    extra_filter=None,
    cursor: str | None = None,
    limit: int = 50,
) -> tuple[list[DeviceIdentity], str | None]:
    stmt = select(DeviceIdentity)
    if organization_id is not None:
        stmt = stmt.where(DeviceIdentity.organization_id == organization_id)
    if region_id is not None:
        stmt = stmt.where(DeviceIdentity.region_id == region_id)
    if device_role is not None:
        stmt = stmt.where(DeviceIdentity.device_role == device_role)
    if is_active is not None:
        stmt = stmt.where(DeviceIdentity.is_active == is_active)
    if extra_filter is not None:
        stmt = stmt.where(extra_filter)
    return paginate(db, stmt, DeviceIdentity.id, cursor=cursor, limit=limit)


def update_device(
    db: Session,
    device_id: uuid.UUID,
    payload: DeviceIdentityUpdate,
) -> DeviceIdentity:
    device = get_device(db, device_id)
    data = payload.model_dump(exclude_unset=True)
    if data.get("organization_id") is not None:
        get_or_404(db, Organization, data["organization_id"], "Organization")
    if data.get("region_id") is not None:
        get_or_404(db, Region, data["region_id"], "Region")
    if data.get("user_id") is not None:
        get_or_404(db, User, data["user_id"], "User")
    return update_record(db, device, data)


def create_credential(
    db: Session,
    device_id: uuid.UUID,
    payload: DeviceCredentialCreate,
) -> DeviceCredential:
    if payload.device_id != device_id:
        raise BusinessRuleError(
            code="DEVICE_ID_MISMATCH",
            detail="Path device_id does not match payload device_id",
        )
    get_device(db, device_id)
    if payload.organization_id is not None:
        get_or_404(db, Organization, payload.organization_id, "Organization")
    if payload.region_id is not None:
        get_or_404(db, Region, payload.region_id, "Region")
    if ensure_aware(payload.valid_until) <= ensure_aware(payload.valid_from):
        raise BusinessRuleError(
            code="INVALID_VALIDITY_WINDOW",
            detail="valid_until must be after valid_from",
        )
    return create_record(db, DeviceCredential, payload.model_dump())


def get_credential(db: Session, cred_id: uuid.UUID) -> DeviceCredential:
    return get_or_404(db, DeviceCredential, cred_id, "DeviceCredential")


def list_device_credentials(
    db: Session,
    device_id: uuid.UUID,
    *,
    purpose: KeyPurpose | None = None,
    is_revoked: bool | None = None,
    cursor: str | None = None,
    limit: int = 50,
) -> tuple[list[DeviceCredential], str | None]:
    get_device(db, device_id)
    stmt = select(DeviceCredential).where(DeviceCredential.device_id == device_id)
    if purpose is not None:
        stmt = stmt.where(DeviceCredential.purpose == purpose)
    if is_revoked is not None:
        stmt = stmt.where(DeviceCredential.is_revoked == is_revoked)
    return paginate(db, stmt, DeviceCredential.id, cursor=cursor, limit=limit)
