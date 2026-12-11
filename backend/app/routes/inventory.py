"""Inventory catalog, stock locations, lots, balances, movements, receipts, and adjustments routes."""

import uuid

from fastapi import APIRouter, Response, status

from app.crud import inventory as inventory_crud
from app.models.enums import (
    InventoryMovementType,
    ItemCategory,
    LotEligibilityStatus,
    StockLocationType,
)
from app.routes.deps import DBSession, Pagination, build_page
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

router = APIRouter(tags=["inventory"])


@router.post("/items", response_model=ItemRead, status_code=status.HTTP_201_CREATED)
def create_item(payload: ItemCreate, db: DBSession) -> ItemRead:
    return ItemRead.model_validate(inventory_crud.create_item(db, payload))


@router.get("/items", response_model=Page[ItemRead])
def list_items(
    db: DBSession,
    page: Pagination,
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
def get_item(item_id: uuid.UUID, db: DBSession) -> ItemRead:
    return ItemRead.model_validate(inventory_crud.get_item(db, item_id))


@router.patch("/items/{item_id}", response_model=ItemRead)
def update_item(item_id: uuid.UUID, payload: ItemUpdate, db: DBSession) -> ItemRead:
    return ItemRead.model_validate(inventory_crud.update_item(db, item_id, payload))


@router.delete("/items/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_item(item_id: uuid.UUID, db: DBSession) -> Response:
    inventory_crud.delete_item(db, item_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/stock-locations",
    response_model=StockLocationRead,
    status_code=status.HTTP_201_CREATED,
)
def create_stock_location(payload: StockLocationCreate, db: DBSession) -> StockLocationRead:
    return StockLocationRead.model_validate(inventory_crud.create_stock_location(db, payload))


@router.get("/stock-locations", response_model=Page[StockLocationRead])
def list_stock_locations(
    db: DBSession,
    page: Pagination,
    organization_id: uuid.UUID | None = None,
    region_id: uuid.UUID | None = None,
    location_type: StockLocationType | None = None,
    is_active: bool | None = None,
) -> Page[StockLocationRead]:
    items, next_cursor = inventory_crud.list_stock_locations(
        db,
        organization_id=organization_id,
        region_id=region_id,
        location_type=location_type,
        is_active=is_active,
        cursor=page.cursor,
        limit=page.limit,
    )
    return build_page(items, next_cursor, StockLocationRead)


@router.get("/stock-locations/{location_id}", response_model=StockLocationRead)
def get_stock_location(location_id: uuid.UUID, db: DBSession) -> StockLocationRead:
    return StockLocationRead.model_validate(inventory_crud.get_stock_location(db, location_id))


@router.patch("/stock-locations/{location_id}", response_model=StockLocationRead)
def update_stock_location(
    location_id: uuid.UUID,
    payload: StockLocationUpdate,
    db: DBSession,
) -> StockLocationRead:
    return StockLocationRead.model_validate(
        inventory_crud.update_stock_location(db, location_id, payload)
    )


@router.get("/lots", response_model=Page[LotRead])
def list_lots(
    db: DBSession,
    page: Pagination,
    item_id: uuid.UUID | None = None,
    eligibility_status: LotEligibilityStatus | None = None,
) -> Page[LotRead]:
    items, next_cursor = inventory_crud.list_lots(
        db,
        item_id=item_id,
        eligibility_status=eligibility_status,
        cursor=page.cursor,
        limit=page.limit,
    )
    return build_page(items, next_cursor, LotRead)


@router.get("/lots/{lot_id}", response_model=LotRead)
def get_lot(lot_id: uuid.UUID, db: DBSession) -> LotRead:
    return LotRead.model_validate(inventory_crud.get_lot(db, lot_id))


@router.patch("/lots/{lot_id}", response_model=LotRead)
def update_lot(lot_id: uuid.UUID, payload: LotUpdate, db: DBSession) -> LotRead:
    return LotRead.model_validate(inventory_service.update_lot(db, lot_id, payload))


@router.get("/stock", response_model=Page[LotBalanceRead])
def list_stock(
    db: DBSession,
    page: Pagination,
    location_id: uuid.UUID | None = None,
    organization_id: uuid.UUID | None = None,
    item_id: uuid.UUID | None = None,
    available_only: bool = False,
) -> Page[LotBalanceRead]:
    items, next_cursor = inventory_crud.list_lot_balances(
        db,
        location_id=location_id,
        organization_id=organization_id,
        item_id=item_id,
        available_only=available_only,
        cursor=page.cursor,
        limit=page.limit,
    )
    return build_page(items, next_cursor, LotBalanceRead)


@router.get("/stock/movements", response_model=Page[InventoryMovementRead])
def list_stock_movements(
    db: DBSession,
    page: Pagination,
    lot_id: uuid.UUID | None = None,
    location_id: uuid.UUID | None = None,
    movement_type: InventoryMovementType | None = None,
    operation_id: uuid.UUID | None = None,
) -> Page[InventoryMovementRead]:
    items, next_cursor = inventory_crud.list_inventory_movements(
        db,
        lot_id=lot_id,
        location_id=location_id,
        movement_type=movement_type,
        operation_id=operation_id,
        cursor=page.cursor,
        limit=page.limit,
    )
    return build_page(items, next_cursor, InventoryMovementRead)


@router.get("/stock/movements/{movement_id}", response_model=InventoryMovementRead)
def get_stock_movement(movement_id: uuid.UUID, db: DBSession) -> InventoryMovementRead:
    return InventoryMovementRead.model_validate(
        inventory_crud.get_inventory_movement(db, movement_id)
    )


@router.post("/stock/receipts", response_model=ReceiptRead, status_code=status.HTTP_201_CREATED)
def record_stock_receipt(payload: ReceiptCreate, db: DBSession) -> ReceiptRead:
    return ReceiptRead.model_validate(donation_service.process_receipt(db, payload))


@router.post("/stock/adjustments", response_model=LotBalanceRead)
def record_stock_adjustment(payload: StockAdjustmentCreate, db: DBSession) -> LotBalanceRead:
    return LotBalanceRead.model_validate(inventory_service.adjust_stock(db, payload))
