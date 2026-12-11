"""CRUD operations for CollectionPoint, PledgeGroup, and Receipt."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.errors import BusinessRuleError, NotFoundError
from app.crud.base import create_record, get_or_404, paginate, update_record
from app.models.donation import CollectionPoint, PledgeGroup, Receipt
from app.models.enums import (
    CollectionPointStatus,
    OrganizationVerificationStatus,
    PledgeStatus,
)
from app.models.geography import Region
from app.models.inventory import StockLocation
from app.models.organization import Organization
from app.schemas.donation import CollectionPointCreate, CollectionPointUpdate


def _validate_stock_location_for_org(
    db: Session,
    stock_location_id: uuid.UUID,
    organization_id: uuid.UUID,
) -> None:
    location = get_or_404(db, StockLocation, stock_location_id, "StockLocation")
    if location.organization_id != organization_id:
        raise BusinessRuleError(
            code="ORG_MISMATCH",
            detail="StockLocation must belong to the same organization as the CollectionPoint",
        )


def create_collection_point(db: Session, payload: CollectionPointCreate) -> CollectionPoint:
    org = get_or_404(db, Organization, payload.organization_id, "Organization")
    if not org.is_active or org.verification_status != OrganizationVerificationStatus.VERIFIED:
        raise BusinessRuleError(
            code="ORG_NOT_VERIFIED",
            detail="Organization must be active and verified",
        )
    get_or_404(db, Region, payload.region_id, "Region")
    if payload.stock_location_id is not None:
        _validate_stock_location_for_org(db, payload.stock_location_id, payload.organization_id)
    return create_record(db, CollectionPoint, payload.model_dump())


def get_collection_point(db: Session, cp_id: uuid.UUID) -> CollectionPoint:
    return get_or_404(db, CollectionPoint, cp_id, "CollectionPoint")


def list_collection_points(
    db: Session,
    *,
    organization_id: uuid.UUID | None = None,
    region_id: uuid.UUID | None = None,
    status: CollectionPointStatus | None = None,
    is_verified: bool | None = None,
    extra_filter=None,
    cursor: str | None = None,
    limit: int = 50,
) -> tuple[list[CollectionPoint], str | None]:
    stmt = select(CollectionPoint)
    if organization_id is not None:
        stmt = stmt.where(CollectionPoint.organization_id == organization_id)
    if region_id is not None:
        stmt = stmt.where(CollectionPoint.region_id == region_id)
    if status is not None:
        stmt = stmt.where(CollectionPoint.status == status)
    if is_verified is not None:
        stmt = stmt.where(CollectionPoint.is_verified == is_verified)
    if extra_filter is not None:
        stmt = stmt.where(extra_filter)
    return paginate(db, stmt, CollectionPoint.id, cursor=cursor, limit=limit)


def update_collection_point(
    db: Session,
    cp_id: uuid.UUID,
    payload: CollectionPointUpdate,
) -> CollectionPoint:
    cp = get_collection_point(db, cp_id)
    data = payload.model_dump(exclude_unset=True)
    if data.get("stock_location_id") is not None:
        _validate_stock_location_for_org(db, data["stock_location_id"], cp.organization_id)
    return update_record(db, cp, data)


def get_pledge_group(db: Session, group_id: uuid.UUID) -> PledgeGroup:
    stmt = (
        select(PledgeGroup)
        .options(selectinload(PledgeGroup.pledges))
        .where(PledgeGroup.id == group_id)
    )
    group = db.scalars(stmt).first()
    if group is None:
        raise NotFoundError("PledgeGroup")
    return group


def get_pledge_group_by_drop_off(
    db: Session,
    collection_point_id: uuid.UUID,
    drop_off_ref: str,
) -> PledgeGroup:
    get_collection_point(db, collection_point_id)
    stmt = (
        select(PledgeGroup)
        .options(selectinload(PledgeGroup.pledges))
        .where(
            PledgeGroup.collection_point_id == collection_point_id,
            PledgeGroup.drop_off_ref == drop_off_ref,
        )
    )
    group = db.scalars(stmt).first()
    if group is None:
        raise NotFoundError("PledgeGroup")
    return group


def list_pledge_groups(
    db: Session,
    *,
    collection_point_id: uuid.UUID | None = None,
    item_id: uuid.UUID | None = None,
    status: PledgeStatus | None = None,
    extra_filter=None,
    cursor: str | None = None,
    limit: int = 50,
) -> tuple[list[PledgeGroup], str | None]:
    stmt = select(PledgeGroup).options(selectinload(PledgeGroup.pledges))
    if collection_point_id is not None:
        stmt = stmt.where(PledgeGroup.collection_point_id == collection_point_id)
    if item_id is not None:
        stmt = stmt.where(PledgeGroup.item_id == item_id)
    if status is not None:
        stmt = stmt.where(PledgeGroup.status == status)
    if extra_filter is not None:
        stmt = stmt.where(extra_filter)
    return paginate(db, stmt, PledgeGroup.id, cursor=cursor, limit=limit)


def get_receipt(db: Session, receipt_id: uuid.UUID) -> Receipt:
    return get_or_404(db, Receipt, receipt_id, "Receipt")


def list_receipts(
    db: Session,
    *,
    collection_point_id: uuid.UUID | None = None,
    pledge_group_id: uuid.UUID | None = None,
    item_id: uuid.UUID | None = None,
    extra_filter=None,
    cursor: str | None = None,
    limit: int = 50,
) -> tuple[list[Receipt], str | None]:
    stmt = select(Receipt)
    if collection_point_id is not None:
        stmt = stmt.where(Receipt.collection_point_id == collection_point_id)
    if pledge_group_id is not None:
        stmt = stmt.where(Receipt.pledge_group_id == pledge_group_id)
    if item_id is not None:
        stmt = stmt.where(Receipt.item_id == item_id)
    if extra_filter is not None:
        stmt = stmt.where(extra_filter)
    return paginate(db, stmt, Receipt.id, cursor=cursor, limit=limit)
