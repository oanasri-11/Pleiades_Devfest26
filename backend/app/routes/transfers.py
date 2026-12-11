"""Inter-location stock transfer routes."""

import uuid

from fastapi import APIRouter, status
from sqlalchemy import or_

from app.core.authz import (
    ORG_CASE_READ_ROLES,
    ORG_OPS_WRITE_ROLES,
    ORG_STOCK_WRITE_ROLES,
    AuthContext,
)
from app.core.errors import ForbiddenError, NotFoundError
from app.crud import inventory as inventory_crud
from app.crud import transfer as transfer_crud
from app.models.enums import ScopeResourceType, TransferStatus
from app.models.transfer import Transfer
from app.routes.deps import CurrentAuth, DBSession, IdempotencyKey, Pagination, build_page
from app.schemas.common import Page
from app.schemas.transfer import TransferActionRequest, TransferCreate, TransferRead
from app.services import transfers as transfer_service
from app.services.idempotency import execute_idempotent

router = APIRouter(tags=["transfers"])


def _transfer_scope_filter(auth: AuthContext):
    org_ids = auth.org_ids(ORG_CASE_READ_ROLES) | auth.grant_ids(ScopeResourceType.ORGANIZATION)
    grant_loc_ids = auth.grant_ids(ScopeResourceType.STOCK_LOCATION)
    clauses = []
    if org_ids:
        clauses.append(Transfer.origin_organization_id.in_(org_ids))
        clauses.append(Transfer.destination_organization_id.in_(org_ids))
    if grant_loc_ids:
        clauses.append(Transfer.origin_location_id.in_(grant_loc_ids))
        clauses.append(Transfer.destination_location_id.in_(grant_loc_ids))
    return or_(*clauses) if clauses else Transfer.id.is_(None)


def _can_read_transfer(auth: AuthContext, tr: Transfer) -> bool:
    return (
        auth.has_org_any_role(tr.origin_organization_id, ORG_CASE_READ_ROLES)
        or auth.has_org_any_role(tr.destination_organization_id, ORG_CASE_READ_ROLES)
        or auth.has_grant(ScopeResourceType.ORGANIZATION, tr.origin_organization_id)
        or auth.has_grant(ScopeResourceType.ORGANIZATION, tr.destination_organization_id)
        or auth.has_grant(ScopeResourceType.STOCK_LOCATION, tr.origin_location_id)
        or auth.has_grant(ScopeResourceType.STOCK_LOCATION, tr.destination_location_id)
    )


@router.post("/transfers", response_model=TransferRead, status_code=status.HTTP_201_CREATED)
def create_transfer(
    payload: TransferCreate,
    db: DBSession,
    auth: CurrentAuth,
    idempotency_key: IdempotencyKey = None,
):
    auth.require_any_operational_role(
        ORG_OPS_WRITE_ROLES,
        grant_types=(ScopeResourceType.STOCK_LOCATION,),
        detail="Coordinator or stock manager role required to propose transfers",
    )
    dest_loc = inventory_crud.get_stock_location(db, payload.destination_location_id)
    has_dest = auth.has_org_role(
        dest_loc.organization_id, ORG_OPS_WRITE_ROLES, region_id=dest_loc.region_id
    ) or auth.can_manage_stock_location(dest_loc)

    origin_accessible = True
    for line in payload.lines:
        bal = inventory_crud.get_lot_balance(db, line.source_lot_balance_id)
        if not (
            auth.can_read_lot_balance(db, bal)
            or has_dest
        ):
            origin_accessible = False
            break
    if not origin_accessible:
        raise NotFoundError("LotBalance")

    # Proposing requires operational write membership on either origin or destination
    src_bal0 = inventory_crud.get_lot_balance(db, payload.lines[0].source_lot_balance_id)
    orig_loc = inventory_crud.get_stock_location(db, src_bal0.location_id)
    has_orig = auth.has_org_role(
        orig_loc.organization_id, ORG_OPS_WRITE_ROLES, region_id=orig_loc.region_id
    ) or auth.can_manage_stock_location(orig_loc)
    if not (has_orig or has_dest):
        raise ForbiddenError("Not authorized to propose transfers for these locations")

    return execute_idempotent(
        db,
        principal_scope=f"user:{auth.user.id}",
        action="POST /transfers",
        idempotency_key=idempotency_key,
        request_payload=payload.model_dump(mode="json"),
        status_code=status.HTTP_201_CREATED,
        response_model=TransferRead,
        fn=lambda: transfer_service.create_transfer(
            db, payload, proposed_by_id=auth.user.id
        ),
    )


@router.get("/transfers", response_model=Page[TransferRead])
def list_transfers(
    db: DBSession,
    page: Pagination,
    auth: CurrentAuth,
    origin_organization_id: uuid.UUID | None = None,
    destination_organization_id: uuid.UUID | None = None,
    transfer_status: TransferStatus | None = None,
) -> Page[TransferRead]:
    auth.require_any_operational_role(
        ORG_CASE_READ_ROLES,
        grant_types=(ScopeResourceType.ORGANIZATION, ScopeResourceType.STOCK_LOCATION),
    )
    items, next_cursor = transfer_crud.list_transfers(
        db,
        origin_organization_id=origin_organization_id,
        destination_organization_id=destination_organization_id,
        status=transfer_status,
        extra_filter=_transfer_scope_filter(auth),
        cursor=page.cursor,
        limit=page.limit,
    )
    return build_page(items, next_cursor, TransferRead)


@router.get("/transfers/{transfer_id}", response_model=TransferRead)
def get_transfer(transfer_id: uuid.UUID, db: DBSession, auth: CurrentAuth) -> TransferRead:
    tr = transfer_crud.get_transfer(db, transfer_id)
    if not _can_read_transfer(auth, tr):
        raise NotFoundError("Transfer")
    return TransferRead.model_validate(tr)


@router.post("/transfers/{transfer_id}/actions", response_model=TransferRead)
def transfer_action(
    transfer_id: uuid.UUID,
    payload: TransferActionRequest,
    db: DBSession,
    auth: CurrentAuth,
    idempotency_key: IdempotencyKey = None,
):
    tr = transfer_crud.get_transfer(db, transfer_id)
    if not _can_read_transfer(auth, tr):
        raise NotFoundError("Transfer")

    orig_loc = inventory_crud.get_stock_location(db, tr.origin_location_id)
    dest_loc = inventory_crud.get_stock_location(db, tr.destination_location_id)
    orig_mgr = auth.can_manage_stock_location(orig_loc)
    dest_mgr = auth.can_manage_stock_location(dest_loc)

    if payload.action == "accept":
        if payload.side == "origin" and not orig_mgr:
            raise ForbiddenError("Origin stock manager permission required to accept origin side")
        if payload.side == "destination" and not dest_mgr:
            raise ForbiddenError(
                "Destination stock manager permission required to accept destination side"
            )
    elif payload.action in ("reserve", "dispatch"):
        if not orig_mgr:
            raise ForbiddenError("Origin stock manager permission required")
    elif payload.action in ("receive", "reconcile"):
        if not dest_mgr:
            raise ForbiddenError("Destination stock manager permission required")
    elif payload.action == "cancel":
        can_cancel = (
            orig_mgr
            or dest_mgr
            or auth.has_org_role(tr.origin_organization_id, ORG_OPS_WRITE_ROLES)
            or auth.has_org_role(tr.destination_organization_id, ORG_OPS_WRITE_ROLES)
        )
        if not can_cancel:
            raise ForbiddenError("Not authorized to cancel this transfer")

    return execute_idempotent(
        db,
        principal_scope=f"user:{auth.user.id}",
        action="POST /transfers/{id}/actions",
        idempotency_key=idempotency_key,
        request_payload={"transfer_id": str(transfer_id), **payload.model_dump(mode="json")},
        status_code=status.HTTP_200_OK,
        response_model=TransferRead,
        fn=lambda: transfer_service.perform_transfer_action(
            db, transfer_id, payload, actor_user_id=auth.user.id
        ),
    )
