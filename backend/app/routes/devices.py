"""Device identity and credential provisioning/revocation routes."""

import uuid

from fastapi import APIRouter, status

from app.core.authz import ORG_ADMIN_ROLES, ORG_COORD_ROLES, AuthContext
from app.core.errors import ForbiddenError, NotFoundError
from app.crud import device as device_crud
from app.models.device import DeviceIdentity
from app.models.enums import DeviceRole, KeyPurpose
from app.routes.deps import CurrentAuth, DBSession, IdempotencyKey, Pagination, build_page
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
from app.services.idempotency import execute_idempotent

router = APIRouter(tags=["devices"])


def _can_read_device(auth: AuthContext, dev: DeviceIdentity) -> bool:
    if auth.is_platform_admin:
        return True
    if dev.organization_id is not None and auth.has_org_any_role(
        dev.organization_id, ORG_COORD_ROLES
    ):
        return True
    return dev.user_id == auth.user.id


def _can_manage_device(auth: AuthContext, dev: DeviceIdentity) -> bool:
    if auth.is_platform_admin:
        return True
    return dev.organization_id is not None and auth.has_org_any_role(
        dev.organization_id, ORG_ADMIN_ROLES
    )


@router.post("/devices", response_model=DeviceIdentityRead, status_code=status.HTTP_201_CREATED)
def create_device(
    payload: DeviceIdentityCreate,
    db: DBSession,
    auth: CurrentAuth,
    idempotency_key: IdempotencyKey = None,
):
    if not auth.is_platform_admin:
        if payload.organization_id is None:
            raise ForbiddenError("Platform administrator required for un-scoped devices")
        auth.require_org_admin_or_platform(payload.organization_id)
    return execute_idempotent(
        db,
        principal_scope=f"user:{auth.user.id}",
        action="POST /devices",
        idempotency_key=idempotency_key,
        request_payload=payload.model_dump(mode="json"),
        status_code=status.HTTP_201_CREATED,
        response_model=DeviceIdentityRead,
        fn=lambda: device_crud.create_device(db, payload),
    )


@router.get("/devices", response_model=Page[DeviceIdentityRead])
def list_devices(
    db: DBSession,
    page: Pagination,
    auth: CurrentAuth,
    organization_id: uuid.UUID | None = None,
    region_id: uuid.UUID | None = None,
    device_role: DeviceRole | None = None,
    is_active: bool | None = None,
) -> Page[DeviceIdentityRead]:
    extra_filter = None
    if not auth.is_platform_admin:
        coord_orgs = auth.org_ids(ORG_COORD_ROLES)
        if organization_id is not None and organization_id not in coord_orgs:
            raise ForbiddenError("Not authorized to list devices for the specified organization")
        extra_filter = (
            DeviceIdentity.organization_id.in_(coord_orgs)
            if coord_orgs
            else DeviceIdentity.user_id == auth.user.id
        )
    items, next_cursor = device_crud.list_devices(
        db,
        organization_id=organization_id,
        region_id=region_id,
        device_role=device_role,
        is_active=is_active,
        extra_filter=extra_filter,
        cursor=page.cursor,
        limit=page.limit,
    )
    return build_page(items, next_cursor, DeviceIdentityRead)


@router.get("/devices/{device_id}", response_model=DeviceIdentityRead)
def get_device(device_id: uuid.UUID, db: DBSession, auth: CurrentAuth) -> DeviceIdentityRead:
    dev = device_crud.get_device(db, device_id)
    if not _can_read_device(auth, dev):
        raise NotFoundError("DeviceIdentity")
    return DeviceIdentityRead.model_validate(dev)


@router.patch("/devices/{device_id}", response_model=DeviceIdentityRead)
def update_device(
    device_id: uuid.UUID,
    payload: DeviceIdentityUpdate,
    db: DBSession,
    auth: CurrentAuth,
    idempotency_key: IdempotencyKey = None,
):
    dev = device_crud.get_device(db, device_id)
    if not _can_read_device(auth, dev):
        raise NotFoundError("DeviceIdentity")
    if not _can_manage_device(auth, dev):
        raise ForbiddenError("Administrator permission required to update devices")
    if payload.organization_id is not None and not auth.is_platform_admin:
        auth.require_org_admin_or_platform(payload.organization_id)
    return execute_idempotent(
        db,
        principal_scope=f"user:{auth.user.id}",
        action="PATCH /devices/{id}",
        idempotency_key=idempotency_key,
        request_payload={"device_id": str(device_id), **payload.model_dump(mode="json", exclude_unset=True)},
        status_code=status.HTTP_200_OK,
        response_model=DeviceIdentityRead,
        fn=lambda: device_crud.update_device(db, device_id, payload),
    )


@router.post(
    "/devices/{device_id}/credentials",
    response_model=DeviceCredentialRead,
    status_code=status.HTTP_201_CREATED,
)
def create_device_credential(
    device_id: uuid.UUID,
    payload: DeviceCredentialCreate,
    db: DBSession,
    auth: CurrentAuth,
    idempotency_key: IdempotencyKey = None,
):
    dev = device_crud.get_device(db, device_id)
    if not _can_read_device(auth, dev):
        raise NotFoundError("DeviceIdentity")
    if not _can_manage_device(auth, dev):
        raise ForbiddenError("Administrator permission required to provision device credentials")
    return execute_idempotent(
        db,
        principal_scope=f"user:{auth.user.id}",
        action="POST /devices/{id}/credentials",
        idempotency_key=idempotency_key,
        request_payload={"device_id": str(device_id), **payload.model_dump(mode="json")},
        status_code=status.HTTP_201_CREATED,
        response_model=DeviceCredentialRead,
        fn=lambda: device_crud.create_credential(db, device_id, payload),
    )


@router.get("/devices/{device_id}/credentials", response_model=Page[DeviceCredentialRead])
def list_device_credentials(
    device_id: uuid.UUID,
    db: DBSession,
    page: Pagination,
    auth: CurrentAuth,
    purpose: KeyPurpose | None = None,
    is_revoked: bool | None = None,
) -> Page[DeviceCredentialRead]:
    dev = device_crud.get_device(db, device_id)
    if not _can_read_device(auth, dev):
        raise NotFoundError("DeviceIdentity")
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
def get_device_credential(
    credential_id: uuid.UUID,
    db: DBSession,
    auth: CurrentAuth,
) -> DeviceCredentialRead:
    cred = device_crud.get_credential(db, credential_id)
    dev = device_crud.get_device(db, cred.device_id)
    if not _can_read_device(auth, dev):
        raise NotFoundError("DeviceCredential")
    return DeviceCredentialRead.model_validate(cred)


@router.post("/device-credentials/{credential_id}/revoke", response_model=DeviceCredentialRead)
def revoke_device_credential(
    credential_id: uuid.UUID,
    payload: DeviceCredentialRevoke,
    db: DBSession,
    auth: CurrentAuth,
    idempotency_key: IdempotencyKey = None,
):
    cred = device_crud.get_credential(db, credential_id)
    dev = device_crud.get_device(db, cred.device_id)
    if not _can_read_device(auth, dev):
        raise NotFoundError("DeviceCredential")
    if not _can_manage_device(auth, dev):
        raise ForbiddenError("Administrator permission required to revoke device credentials")
    return execute_idempotent(
        db,
        principal_scope=f"user:{auth.user.id}",
        action="POST /device-credentials/{id}/revoke",
        idempotency_key=idempotency_key,
        request_payload={"credential_id": str(credential_id), **payload.model_dump(mode="json")},
        status_code=status.HTTP_200_OK,
        response_model=DeviceCredentialRead,
        fn=lambda: device_service.revoke_credential(db, credential_id, payload),
    )
