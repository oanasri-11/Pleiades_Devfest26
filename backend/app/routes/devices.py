"""Device identity and credential provisioning/revocation routes."""

import uuid

from fastapi import APIRouter, status

from app.crud import device as device_crud
from app.models.enums import DeviceRole, KeyPurpose
from app.routes.deps import DBSession, Pagination, build_page
from app.schemas.common import Page
from app.schemas.device import (
    DeviceCredentialCreate,
    DeviceCredentialRead,
    DeviceCredentialRevoke,
    DeviceIdentityCreate,
    DeviceIdentityRead,
    DeviceIdentityUpdate,
)
from app.services import devices as device_service

router = APIRouter(tags=["devices"])


@router.post("/devices", response_model=DeviceIdentityRead, status_code=status.HTTP_201_CREATED)
def create_device(payload: DeviceIdentityCreate, db: DBSession) -> DeviceIdentityRead:
    return DeviceIdentityRead.model_validate(device_crud.create_device(db, payload))


@router.get("/devices", response_model=Page[DeviceIdentityRead])
def list_devices(
    db: DBSession,
    page: Pagination,
    organization_id: uuid.UUID | None = None,
    region_id: uuid.UUID | None = None,
    device_role: DeviceRole | None = None,
    is_active: bool | None = None,
) -> Page[DeviceIdentityRead]:
    items, next_cursor = device_crud.list_devices(
        db,
        organization_id=organization_id,
        region_id=region_id,
        device_role=device_role,
        is_active=is_active,
        cursor=page.cursor,
        limit=page.limit,
    )
    return build_page(items, next_cursor, DeviceIdentityRead)


@router.get("/devices/{device_id}", response_model=DeviceIdentityRead)
def get_device(device_id: uuid.UUID, db: DBSession) -> DeviceIdentityRead:
    return DeviceIdentityRead.model_validate(device_crud.get_device(db, device_id))


@router.patch("/devices/{device_id}", response_model=DeviceIdentityRead)
def update_device(
    device_id: uuid.UUID,
    payload: DeviceIdentityUpdate,
    db: DBSession,
) -> DeviceIdentityRead:
    return DeviceIdentityRead.model_validate(device_crud.update_device(db, device_id, payload))


@router.post(
    "/devices/{device_id}/credentials",
    response_model=DeviceCredentialRead,
    status_code=status.HTTP_201_CREATED,
)
def create_device_credential(
    device_id: uuid.UUID,
    payload: DeviceCredentialCreate,
    db: DBSession,
) -> DeviceCredentialRead:
    return DeviceCredentialRead.model_validate(
        device_crud.create_credential(db, device_id, payload)
    )


@router.get("/devices/{device_id}/credentials", response_model=Page[DeviceCredentialRead])
def list_device_credentials(
    device_id: uuid.UUID,
    db: DBSession,
    page: Pagination,
    purpose: KeyPurpose | None = None,
    is_revoked: bool | None = None,
) -> Page[DeviceCredentialRead]:
    items, next_cursor = device_crud.list_device_credentials(
        db,
        device_id,
        purpose=purpose,
        is_revoked=is_revoked,
        cursor=page.cursor,
        limit=page.limit,
    )
    return build_page(items, next_cursor, DeviceCredentialRead)


@router.get("/device-credentials/{credential_id}", response_model=DeviceCredentialRead)
def get_device_credential(credential_id: uuid.UUID, db: DBSession) -> DeviceCredentialRead:
    return DeviceCredentialRead.model_validate(device_crud.get_credential(db, credential_id))


@router.post("/device-credentials/{credential_id}/revoke", response_model=DeviceCredentialRead)
def revoke_device_credential(
    credential_id: uuid.UUID,
    payload: DeviceCredentialRevoke,
    db: DBSession,
) -> DeviceCredentialRead:
    return DeviceCredentialRead.model_validate(
        device_service.revoke_credential(db, credential_id, payload)
    )
