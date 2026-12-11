"""CRUD operations for Transfer."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.errors import NotFoundError
from app.crud.base import paginate
from app.models.enums import TransferStatus
from app.models.transfer import Transfer


def get_transfer(db: Session, transfer_id: uuid.UUID) -> Transfer:
    stmt = (
        select(Transfer)
        .options(selectinload(Transfer.lines))
        .where(Transfer.id == transfer_id)
    )
    transfer = db.scalars(stmt).first()
    if transfer is None:
        raise NotFoundError("Transfer")
    return transfer


def list_transfers(
    db: Session,
    *,
    origin_organization_id: uuid.UUID | None = None,
    destination_organization_id: uuid.UUID | None = None,
    status: TransferStatus | None = None,
    extra_filter=None,
    cursor: str | None = None,
    limit: int = 50,
) -> tuple[list[Transfer], str | None]:
    stmt = select(Transfer).options(selectinload(Transfer.lines))
    if origin_organization_id is not None:
        stmt = stmt.where(Transfer.origin_organization_id == origin_organization_id)
    if destination_organization_id is not None:
        stmt = stmt.where(Transfer.destination_organization_id == destination_organization_id)
    if status is not None:
        stmt = stmt.where(Transfer.status == status)
    if extra_filter is not None:
        stmt = stmt.where(extra_filter)
    return paginate(db, stmt, Transfer.id, cursor=cursor, limit=limit)
