"""Inter-location stock transfer routes."""

import uuid

from fastapi import APIRouter, status

from app.crud import transfer as transfer_crud
from app.models.enums import TransferStatus
from app.routes.deps import DBSession, Pagination, build_page
from app.schemas.common import Page
from app.schemas.transfer import TransferActionRequest, TransferCreate, TransferRead
from app.services import transfers as transfer_service

router = APIRouter(tags=["transfers"])


@router.post("/transfers", response_model=TransferRead, status_code=status.HTTP_201_CREATED)
def create_transfer(payload: TransferCreate, db: DBSession) -> TransferRead:
    return TransferRead.model_validate(transfer_service.create_transfer(db, payload))


@router.get("/transfers", response_model=Page[TransferRead])
def list_transfers(
    db: DBSession,
    page: Pagination,
    origin_organization_id: uuid.UUID | None = None,
    destination_organization_id: uuid.UUID | None = None,
    transfer_status: TransferStatus | None = None,
) -> Page[TransferRead]:
    items, next_cursor = transfer_crud.list_transfers(
        db,
        origin_organization_id=origin_organization_id,
        destination_organization_id=destination_organization_id,
        status=transfer_status,
        cursor=page.cursor,
        limit=page.limit,
    )
    return build_page(items, next_cursor, TransferRead)


@router.get("/transfers/{transfer_id}", response_model=TransferRead)
def get_transfer(transfer_id: uuid.UUID, db: DBSession) -> TransferRead:
    return TransferRead.model_validate(transfer_crud.get_transfer(db, transfer_id))


@router.post("/transfers/{transfer_id}/actions", response_model=TransferRead)
def transfer_action(
    transfer_id: uuid.UUID,
    payload: TransferActionRequest,
    db: DBSession,
) -> TransferRead:
    return TransferRead.model_validate(
        transfer_service.perform_transfer_action(db, transfer_id, payload)
    )
