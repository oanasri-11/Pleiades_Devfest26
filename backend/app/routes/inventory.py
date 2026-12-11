"""Inventory catalog, stock locations, lots, balances, movements, receipts, and adjustments routes."""

import uuid

from fastapi import APIRouter, Response, status
from sqlalchemy import or_

from app.core.authz import (
    ORG_CASE_READ_ROLES,
    ORG_STOCK_WRITE_ROLES,
    AuthContext,
)
from app.core.errors import ForbiddenError, NotFoundError
from app.crud import donation as donation_crud
from app.crud import inventory as inventory_crud
from app.models.enums import (
    InventoryMovementType,
    ItemCategory,
    LotEligibilityStatus,
    ScopeResourceType,
    StockLocationType,
)
from app.models.inventory import InventoryMovement, Lot, LotBalance, StockLocation
from app.routes.deps import CurrentAuth, DBSession, IdempotencyKey, Pagination, build_page
from app.schemas.common import Page
from app.schemas.donation import ReceiptCreate, ReceiptRead
from app.schemas.inventory import (
    InventoryMovementRead,
    ItemCreate,
    ItemRead,
    ItemUpdate,
    LotBalanceRead,
    LotRead,
    LotUpdate,
    StockAdjustmentCreate,
    StockLocationCreate,
    StockLocationRead,
    StockLocationUpdate,
)
from app.services import donations as donation_service
from app.services import inventory as inventory_service
from app.services.idempotency import execute_idempotent

router = APIRouter(tags=["inventory"])


def _stock_loc_filter(auth: AuthContext):
    org_ids = auth.org_ids(ORG_CASE_READ_ROLES) | auth.grant_ids(ScopeResourceType.ORGANIZATION)
    grant_loc_ids = auth.grant_ids(ScopeResourceType.STOCK_LOCATION)
    clauses = []
    if org_ids:
        clauses.append(StockLocation.organization_id.in_(org_ids))
    if grant_loc_ids:
        clauses.append(StockLocation.id.in_(grant_loc_ids))
    return or_(*clauses) if clauses else StockLocation.id.is_(None)


def _balance_filter(auth: AuthContext):
    org_ids = auth.org_ids(ORG_CASE_READ_ROLES) | auth.grant_ids(ScopeResourceType.ORGANIZATION)
    grant_loc_ids = auth.grant_ids(ScopeResourceType.STOCK_LOCATION)
    clauses = []
    if org_ids:
        clauses.append(LotBalance.organization_id.in_(org_ids))
    if grant_loc_ids:
        clauses.append(LotBalance.location_id.in_(grant_loc_ids))
    return or_(*clauses) if clauses else LotBalance.id.is_(None)


@router.post("/items", response_model=ItemRead, status_code=status.HTTP_201_CREATED)
def create_item(
    payload: ItemCreate,
    db: DBSession,
    auth: CurrentAuth,
    idempotency_key: IdempotencyKey = None,
):
    auth.require_platform_admin("Administrator role required to manage item catalog")
    return execute_idempotent(
        db,
        principal_scope=f"user:{auth.user.id}",
        action="POST /items",
        idempotency_key=idempotency_key,
        request_payload=payload.model_dump(mode="json"),
        status_code=status.HTTP_201_CREATED,
        response_model=ItemRead,
        fn=lambda: inventory_crud.create_item(db, payload),
    )


@router.get("/items", response_model=Page[ItemRead])
def list_items(
    db: DBSession,
    page: Pagination,
    _auth: CurrentAuth,
    category: ItemCategory | None = None,
    is_active: bool | None = None,
) -> Page[ItemRead]:
    items, next_cursor = inventory_crud.list_items(
        db,
        category=category,
        is_active=is_active,
        cursor=page.cursor,
        limit=page.limit,
    )
    return build_page(items, next_cursor, ItemRead)


@router.get("/items/{item_id}", response_model=ItemRead)
def get_item(item_id: uuid.UUID, db: DBSession, _auth: CurrentAuth) -> ItemRead:
    return ItemRead.model_validate(inventory_crud.get_item(db, item_id))


@router.patch("/items/{item_id}", response_model=ItemRead)
def update_item(
    item_id: uuid.UUID,
    payload: ItemUpdate,
    db: DBSession,
    auth: CurrentAuth,
    idempotency_key: IdempotencyKey = None,
):
    auth.require_platform_admin("Administrator role required to manage item catalog")
    return execute_idempotent(
        db,
        principal_scope=f"user:{auth.user.id}",
        action="PATCH /items/{id}",
        idempotency_key=idempotency_key,
        request_payload={"item_id": str(item_id), **payload.model_dump(mode="json", exclude_unset=True)},
        status_code=status.HTTP_200_OK,
        response_model=ItemRead,
        fn=lambda: inventory_crud.update_item(db, item_id, payload),
    )


@router.delete("/items/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_item(item_id: uuid.UUID, db: DBSession, auth: CurrentAuth) -> Response:
    auth.require_platform_admin("Administrator role required to manage item catalog")
    inventory_crud.delete_item(db, item_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/stock-locations",
    response_model=StockLocationRead,
    status_code=status.HTTP_201_CREATED,
)
def create_stock_location(
    payload: StockLocationCreate,
    db: DBSession,
    auth: CurrentAuth,
    idempotency_key: IdempotencyKey = None,
):
    auth.resolve_target_organization_id(
        payload.organization_id,
        roles=ORG_STOCK_WRITE_ROLES,
        region_id=payload.region_id,
    )
    return execute_idempotent(
        db,
        principal_scope=f"user:{auth.user.id}",
        action="POST /stock-locations",
        idempotency_key=idempotency_key,
        request_payload=payload.model_dump(mode="json"),
        status_code=status.HTTP_201_CREATED,
        response_model=StockLocationRead,
        fn=lambda: inventory_crud.create_stock_location(db, payload),
    )


@router.get("/stock-locations", response_model=Page[StockLocationRead])
def list_stock_locations(
    db: DBSession,
    page: Pagination,
    auth: CurrentAuth,
    organization_id: uuid.UUID | None = None,
    region_id: uuid.UUID | None = None,
    location_type: StockLocationType | None = None,
    is_active: bool | None = None,
) -> Page[StockLocationRead]:
    auth.require_any_operational_role(
        ORG_CASE_READ_ROLES,
        grant_types=(ScopeResourceType.ORGANIZATION, ScopeResourceType.STOCK_LOCATION),
    )
    auth.validate_org_query_filter(organization_id, roles=ORG_CASE_READ_ROLES)
    items, next_cursor = inventory_crud.list_stock_locations(
        db,
        organization_id=organization_id,
        region_id=region_id,
        location_type=location_type,
        is_active=is_active,
        extra_filter=_stock_loc_filter(auth),
        cursor=page.cursor,
        limit=page.limit,
    )
    return build_page(items, next_cursor, StockLocationRead)


@router.get("/stock-locations/{location_id}", response_model=StockLocationRead)
def get_stock_location(
    location_id: uuid.UUID,
    db: DBSession,
    auth: CurrentAuth,
) -> StockLocationRead:
    loc = inventory_crud.get_stock_location(db, location_id)
    if not auth.can_read_stock_location(loc):
        raise NotFoundError("StockLocation")
    return StockLocationRead.model_validate(loc)


@router.patch("/stock-locations/{location_id}", response_model=StockLocationRead)
def update_stock_location(
    location_id: uuid.UUID,
    payload: StockLocationUpdate,
    db: DBSession,
    auth: CurrentAuth,
    idempotency_key: IdempotencyKey = None,
):
    loc = inventory_crud.get_stock_location(db, location_id)
    if not auth.can_read_stock_location(loc):
        raise NotFoundError("StockLocation")
    if not auth.can_manage_stock_location(loc):
        raise ForbiddenError("Stock manager permission required to update stock locations")
    return execute_idempotent(
        db,
        principal_scope=f"user:{auth.user.id}",
        action="PATCH /stock-locations/{id}",
        idempotency_key=idempotency_key,
        request_payload={
            "location_id": str(location_id),
            **payload.model_dump(mode="json", exclude_unset=True),
        },
        status_code=status.HTTP_200_OK,
        response_model=StockLocationRead,
        fn=lambda: inventory_crud.update_stock_location(db, location_id, payload),
    )


@router.get("/lots", response_model=Page[LotRead])
def list_lots(
    db: DBSession,
    page: Pagination,
    auth: CurrentAuth,
    item_id: uuid.UUID | None = None,
    eligibility_status: LotEligibilityStatus | None = None,
) -> Page[LotRead]:
    auth.require_any_operational_role(
        ORG_CASE_READ_ROLES,
        grant_types=(ScopeResourceType.ORGANIZATION, ScopeResourceType.STOCK_LOCATION),
    )
    items, next_cursor = inventory_crud.list_lots(
        db,
        item_id=item_id,
        eligibility_status=eligibility_status,
        extra_filter=Lot.balances.any(_balance_filter(auth)),
        cursor=page.cursor,
        limit=page.limit,
    )
    return build_page(items, next_cursor, LotRead)


@router.get("/lots/{lot_id}", response_model=LotRead)
def get_lot(lot_id: uuid.UUID, db: DBSession, auth: CurrentAuth) -> LotRead:
    lot = inventory_crud.get_lot(db, lot_id)
    if not any(auth.can_read_lot_balance(db, bal) for bal in lot.balances):
        raise NotFoundError("Lot")
    return LotRead.model_validate(lot)


@router.patch("/lots/{lot_id}", response_model=LotRead)
def update_lot(
    lot_id: uuid.UUID,
    payload: LotUpdate,
    db: DBSession,
    auth: CurrentAuth,
    idempotency_key: IdempotencyKey = None,
):
    lot = inventory_crud.get_lot(db, lot_id)
    if not any(auth.can_read_lot_balance(db, bal) for bal in lot.balances):
        raise NotFoundError("Lot")
    if not any(auth.can_manage_lot_balance(db, bal) for bal in lot.balances):
        raise ForbiddenError("Stock manager permission required to update lots")
    return execute_idempotent(
        db,
        principal_scope=f"user:{auth.user.id}",
        action="PATCH /lots/{id}",
        idempotency_key=idempotency_key,
        request_payload={"lot_id": str(lot_id), **payload.model_dump(mode="json", exclude_unset=True)},
        status_code=status.HTTP_200_OK,
        response_model=LotRead,
        fn=lambda: inventory_service.update_lot(db, lot_id, payload),
    )


@router.get("/stock", response_model=Page[LotBalanceRead])
def list_stock(
    db: DBSession,
    page: Pagination,
    auth: CurrentAuth,
    location_id: uuid.UUID | None = None,
    organization_id: uuid.UUID | None = None,
    item_id: uuid.UUID | None = None,
    available_only: bool = False,
) -> Page[LotBalanceRead]:
    auth.require_any_operational_role(
        ORG_CASE_READ_ROLES,
        grant_types=(ScopeResourceType.ORGANIZATION, ScopeResourceType.STOCK_LOCATION),
    )
    auth.validate_org_query_filter(organization_id, roles=ORG_CASE_READ_ROLES)
    items, next_cursor = inventory_crud.list_lot_balances(
        db,
        location_id=location_id,
        organization_id=organization_id,
        item_id=item_id,
        available_only=available_only,
        extra_filter=_balance_filter(auth),
        cursor=page.cursor,
        limit=page.limit,
    )
    return build_page(items, next_cursor, LotBalanceRead)


@router.get("/stock/movements", response_model=Page[InventoryMovementRead])
def list_stock_movements(
    db: DBSession,
    page: Pagination,
    auth: CurrentAuth,
    lot_id: uuid.UUID | None = None,
    location_id: uuid.UUID | None = None,
    movement_type: InventoryMovementType | None = None,
    operation_id: uuid.UUID | None = None,
) -> Page[InventoryMovementRead]:
    auth.require_any_operational_role(
        ORG_CASE_READ_ROLES,
        grant_types=(ScopeResourceType.ORGANIZATION, ScopeResourceType.STOCK_LOCATION),
    )
    items, next_cursor = inventory_crud.list_inventory_movements(
        db,
        lot_id=lot_id,
        location_id=location_id,
        movement_type=movement_type,
        operation_id=operation_id,
        extra_filter=InventoryMovement.location.has(_stock_loc_filter(auth)),
        cursor=page.cursor,
        limit=page.limit,
    )
    return build_page(items, next_cursor, InventoryMovementRead)


@router.get("/stock/movements/{movement_id}", response_model=InventoryMovementRead)
def get_stock_movement(
    movement_id: uuid.UUID,
    db: DBSession,
    auth: CurrentAuth,
) -> InventoryMovementRead:
    mv = inventory_crud.get_inventory_movement(db, movement_id)
    loc = inventory_crud.get_stock_location(db, mv.location_id)
    if not auth.can_read_stock_location(loc):
        raise NotFoundError("InventoryMovement")
    return InventoryMovementRead.model_validate(mv)


@router.post("/stock/receipts", response_model=ReceiptRead, status_code=status.HTTP_201_CREATED)
def record_stock_receipt(
    payload: ReceiptCreate,
    db: DBSession,
    auth: CurrentAuth,
    idempotency_key: IdempotencyKey = None,
):
    auth.require_any_operational_role(
        ORG_STOCK_WRITE_ROLES,
        grant_types=(ScopeResourceType.STOCK_LOCATION,),
        detail="Stock manager role required to record stock receipts",
    )
    cp = donation_crud.get_collection_point(db, payload.collection_point_id)
    target_loc_id = payload.stock_location_id or cp.stock_location_id
    if not (
        auth.has_org_role(cp.organization_id, ORG_STOCK_WRITE_ROLES, region_id=cp.region_id)
        or (
            target_loc_id is not None
            and auth.can_manage_stock_location(inventory_crud.get_stock_location(db, target_loc_id))
        )
    ):
        raise NotFoundError("CollectionPoint")
    return execute_idempotent(
        db,
        principal_scope=f"user:{auth.user.id}",
        action="POST /stock/receipts",
        idempotency_key=idempotency_key,
        request_payload=payload.model_dump(mode="json"),
        status_code=status.HTTP_201_CREATED,
        response_model=ReceiptRead,
        fn=lambda: donation_service.process_receipt(
            db, payload, received_by_id=auth.user.id
        ),
    )


@router.post("/stock/adjustments", response_model=LotBalanceRead)
def record_stock_adjustment(
    payload: StockAdjustmentCreate,
    db: DBSession,
    auth: CurrentAuth,
    idempotency_key: IdempotencyKey = None,
):
    auth.require_any_operational_role(
        ORG_STOCK_WRITE_ROLES,
        grant_types=(ScopeResourceType.STOCK_LOCATION,),
        detail="Stock manager role required to adjust inventory",
    )
    bal = inventory_crud.get_lot_balance(db, payload.lot_balance_id)
    loc = inventory_crud.get_stock_location(db, bal.location_id)
    if not auth.can_read_stock_location(loc):
        raise NotFoundError("LotBalance")
    if not auth.can_manage_stock_location(loc):
        raise ForbiddenError("Stock manager permission required for this location")
    return execute_idempotent(
        db,
        principal_scope=f"user:{auth.user.id}",
        action="POST /stock/adjustments",
        idempotency_key=idempotency_key,
        request_payload=payload.model_dump(mode="json"),
        status_code=status.HTTP_200_OK,
        response_model=LotBalanceRead,
        fn=lambda: inventory_service.adjust_stock(
            db, payload, recorded_by_id=auth.user.id
        ),
    )
