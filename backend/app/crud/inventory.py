"""CRUD operations for Item, StockLocation, Lot, LotBalance, InventoryMovement, and Allocation."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import BusinessRuleError
from app.crud.base import create_record, delete_record, get_or_404, paginate, update_record
from app.models.enums import (
    AllocationStatus,
    InventoryMovementType,
    ItemCategory,
    LotEligibilityStatus,
    OrganizationVerificationStatus,
    StockLocationType,
)
from app.models.geography import Region
from app.models.inventory import (
    Allocation,
    InventoryMovement,
    Item,
    Lot,
    LotBalance,
    StockLocation,
)
from app.models.organization import Organization
from app.schemas.inventory import ItemCreate, ItemUpdate, StockLocationCreate, StockLocationUpdate


def create_item(db: Session, payload: ItemCreate) -> Item:
    return create_record(db, Item, payload.model_dump())


def get_item(db: Session, item_id: uuid.UUID) -> Item:
    return get_or_404(db, Item, item_id, "Item")


def list_items(
    db: Session,
    *,
    category: ItemCategory | None = None,
    is_active: bool | None = None,
    cursor: str | None = None,
    limit: int = 50,
) -> tuple[list[Item], str | None]:
    stmt = select(Item)
    if category is not None:
        stmt = stmt.where(Item.category == category)
    if is_active is not None:
        stmt = stmt.where(Item.is_active == is_active)
    return paginate(db, stmt, Item.id, cursor=cursor, limit=limit)


def update_item(db: Session, item_id: uuid.UUID, payload: ItemUpdate) -> Item:
    item = get_item(db, item_id)
    return update_record(db, item, payload.model_dump(exclude_unset=True))


def delete_item(db: Session, item_id: uuid.UUID) -> None:
    item = get_item(db, item_id)
    delete_record(db, item)


def create_stock_location(db: Session, payload: StockLocationCreate) -> StockLocation:
    org = get_or_404(db, Organization, payload.organization_id, "Organization")
    if not org.is_active or org.verification_status != OrganizationVerificationStatus.VERIFIED:
        raise BusinessRuleError(
            code="ORG_NOT_VERIFIED",
            detail="Organization must be active and verified",
        )
    get_or_404(db, Region, payload.region_id, "Region")
    return create_record(db, StockLocation, payload.model_dump())


def get_stock_location(db: Session, location_id: uuid.UUID) -> StockLocation:
    return get_or_404(db, StockLocation, location_id, "StockLocation")


def list_stock_locations(
    db: Session,
    *,
    organization_id: uuid.UUID | None = None,
    region_id: uuid.UUID | None = None,
    location_type: StockLocationType | None = None,
    is_active: bool | None = None,
    extra_filter=None,
    cursor: str | None = None,
    limit: int = 50,
) -> tuple[list[StockLocation], str | None]:
    stmt = select(StockLocation)
    if organization_id is not None:
        stmt = stmt.where(StockLocation.organization_id == organization_id)
    if region_id is not None:
        stmt = stmt.where(StockLocation.region_id == region_id)
    if location_type is not None:
        stmt = stmt.where(StockLocation.location_type == location_type)
    if is_active is not None:
        stmt = stmt.where(StockLocation.is_active == is_active)
    if extra_filter is not None:
        stmt = stmt.where(extra_filter)
    return paginate(db, stmt, StockLocation.id, cursor=cursor, limit=limit)


def update_stock_location(
    db: Session,
    location_id: uuid.UUID,
    payload: StockLocationUpdate,
) -> StockLocation:
    location = get_stock_location(db, location_id)
    return update_record(db, location, payload.model_dump(exclude_unset=True))


def get_lot(db: Session, lot_id: uuid.UUID) -> Lot:
    return get_or_404(db, Lot, lot_id, "Lot")


def list_lots(
    db: Session,
    *,
    item_id: uuid.UUID | None = None,
    eligibility_status: LotEligibilityStatus | None = None,
    extra_filter=None,
    cursor: str | None = None,
    limit: int = 50,
) -> tuple[list[Lot], str | None]:
    stmt = select(Lot)
    if item_id is not None:
        stmt = stmt.where(Lot.item_id == item_id)
    if eligibility_status is not None:
        stmt = stmt.where(Lot.eligibility_status == eligibility_status)
    if extra_filter is not None:
        stmt = stmt.where(extra_filter)
    return paginate(db, stmt, Lot.id, cursor=cursor, limit=limit)


def get_lot_balance(db: Session, balance_id: uuid.UUID) -> LotBalance:
    return get_or_404(db, LotBalance, balance_id, "LotBalance")


def list_lot_balances(
    db: Session,
    *,
    location_id: uuid.UUID | None = None,
    organization_id: uuid.UUID | None = None,
    item_id: uuid.UUID | None = None,
    available_only: bool = False,
    extra_filter=None,
    cursor: str | None = None,
    limit: int = 50,
) -> tuple[list[LotBalance], str | None]:
    stmt = select(LotBalance)
    if item_id is not None:
        stmt = stmt.join(Lot, LotBalance.lot_id == Lot.id).where(Lot.item_id == item_id)
    if location_id is not None:
        stmt = stmt.where(LotBalance.location_id == location_id)
    if organization_id is not None:
        stmt = stmt.where(LotBalance.organization_id == organization_id)
    if available_only:
        stmt = stmt.where(LotBalance.on_hand > LotBalance.reserved)
    if extra_filter is not None:
        stmt = stmt.where(extra_filter)
    return paginate(db, stmt, LotBalance.id, cursor=cursor, limit=limit)


def get_inventory_movement(db: Session, movement_id: uuid.UUID) -> InventoryMovement:
    return get_or_404(db, InventoryMovement, movement_id, "InventoryMovement")


def list_inventory_movements(
    db: Session,
    *,
    lot_id: uuid.UUID | None = None,
    location_id: uuid.UUID | None = None,
    movement_type: InventoryMovementType | None = None,
    operation_id: uuid.UUID | None = None,
    extra_filter=None,
    cursor: str | None = None,
    limit: int = 50,
) -> tuple[list[InventoryMovement], str | None]:
    stmt = select(InventoryMovement)
    if lot_id is not None:
        stmt = stmt.where(InventoryMovement.lot_id == lot_id)
    if location_id is not None:
        stmt = stmt.where(InventoryMovement.location_id == location_id)
    if movement_type is not None:
        stmt = stmt.where(InventoryMovement.movement_type == movement_type)
    if operation_id is not None:
        stmt = stmt.where(InventoryMovement.operation_id == operation_id)
    if extra_filter is not None:
        stmt = stmt.where(extra_filter)
    return paginate(db, stmt, InventoryMovement.id, cursor=cursor, limit=limit)


def get_allocation(db: Session, allocation_id: uuid.UUID) -> Allocation:
    return get_or_404(db, Allocation, allocation_id, "Allocation")


def list_allocations(
    db: Session,
    *,
    mission_id: uuid.UUID | None = None,
    need_id: uuid.UUID | None = None,
    status: AllocationStatus | None = None,
    cursor: str | None = None,
    limit: int = 50,
) -> tuple[list[Allocation], str | None]:
    stmt = select(Allocation)
    if mission_id is not None:
        stmt = stmt.where(Allocation.mission_id == mission_id)
    if need_id is not None:
        stmt = stmt.where(Allocation.need_id == need_id)
    if status is not None:
        stmt = stmt.where(Allocation.status == status)
    return paginate(db, stmt, Allocation.id, cursor=cursor, limit=limit)
