"""Transactional service commands for public offers, pledges, expiry, and receipts."""

import base64
from datetime import timedelta
import re
import secrets
import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import BusinessRuleError, ConflictError, NotFoundError
from app.core.security import generate_token, hash_token, tokens_match
from app.crud.base import get_or_404, transaction
from app.database.base import ensure_aware, utc_now
from app.models.donation import CollectionPoint, Pledge, PledgeGroup, Receipt
from app.models.enums import (
    CollectionPointStatus,
    InventoryMovementType,
    ItemCondition,
    LotEligibilityStatus,
    NeedFulfillmentStatus,
    NeedPriority,
    NeedVerificationStatus,
    OrganizationVerificationStatus,
    PledgeStatus,
)
from app.models.geography import Region
from app.models.inventory import InventoryMovement, Item, Lot, LotBalance, StockLocation
from app.models.need import Need
from app.models.organization import Organization
from app.schemas.donation import (
    PublicOfferRead,
    PublicPledgeCreate,
    PublicPledgeCreated,
    PublicPledgeStatusRead,
    PublicStatisticsRead,
    ReceiptCreate,
)
from app.services.audit import record_audit
from app.services.needs import recompute_reconciliation_hold, uncovered_quantity

_OFFER_B64URL_RE = re.compile(r"^[A-Za-z0-9_-]+={0,2}$")

PRIORITY_RANK = {
    NeedPriority.CRITICAL: 0,
    NeedPriority.URGENT: 1,
    NeedPriority.ROUTINE: 2,
}


def _encode_offer_ref(region_id: uuid.UUID, item_id: uuid.UUID) -> str:
    raw = f"{region_id}:{item_id}".encode("utf-8")
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _decode_offer_ref(offer_ref: str) -> tuple[uuid.UUID, uuid.UUID]:
    if (
        not offer_ref
        or not _OFFER_B64URL_RE.fullmatch(offer_ref)
        or len(offer_ref.rstrip("=")) % 4 == 1
    ):
        raise BusinessRuleError(code="INVALID_OFFER", detail="Invalid offer reference")
    try:
        padded = offer_ref + "=" * (-len(offer_ref) % 4)
        decoded = base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8")
        region_str, item_str = decoded.split(":", 1)
        return uuid.UUID(region_str), uuid.UUID(item_str)
    except Exception as exc:
        raise BusinessRuleError(
            code="INVALID_OFFER",
            detail="Invalid offer reference",
        ) from exc


def _quantity_band(units: int) -> str:
    if units < 50:
        return "10-49"
    if units < 200:
        return "50-199"
    if units < 1000:
        return "200-999"
    return "1000+"


def expire_due_pledges(
    db: Session,
    *,
    need_ids: list[uuid.UUID] | None = None,
) -> int:
    """Expire overdue active/partial pledges within the current transaction and release Need totals."""
    now = utc_now()
    stmt = select(PledgeGroup).where(
        PledgeGroup.status.in_([PledgeStatus.ACTIVE, PledgeStatus.PARTIALLY_RECEIVED]),
        PledgeGroup.expires_at <= now,
    )
    if need_ids is not None:
        if not need_ids:
            return 0
        stmt = stmt.where(
            PledgeGroup.id.in_(
                select(Pledge.pledge_group_id).where(Pledge.need_id.in_(need_ids))
            )
        )
    groups = list(db.scalars(stmt.order_by(PledgeGroup.id.asc()).with_for_update()).all())
    if not groups:
        return 0

    group_ids = [g.id for g in groups]
    pledges = list(
        db.scalars(
            select(Pledge)
            .where(
                Pledge.pledge_group_id.in_(group_ids),
                Pledge.status.in_([PledgeStatus.ACTIVE, PledgeStatus.PARTIALLY_RECEIVED]),
            )
            .order_by(Pledge.id.asc())
            .with_for_update()
        ).all()
    )
    affected_need_ids = sorted({p.need_id for p in pledges})
    needs_by_id: dict[uuid.UUID, Need] = {}
    if affected_need_ids:
        locked_needs = list(
            db.scalars(
                select(Need)
                .where(Need.id.in_(affected_need_ids))
                .order_by(Need.id.asc())
                .with_for_update()
            ).all()
        )
        needs_by_id = {n.id: n for n in locked_needs}

    for pledge in pledges:
        remainder = pledge.pledged_quantity - pledge.applied_receipt_quantity
        if remainder > 0 and pledge.need_id in needs_by_id:
            need = needs_by_id[pledge.need_id]
            need.pledged_quantity = max(0, need.pledged_quantity - remainder)
            recompute_reconciliation_hold(db, need)
        pledge.status = PledgeStatus.EXPIRED

    for group in groups:
        group.status = PledgeStatus.EXPIRED
        group.row_version += 1

    return len(groups)


def public_offers(
    db: Session,
    *,
    region_id: uuid.UUID | None = None,
    item_id: uuid.UUID | None = None,
) -> list[PublicOfferRead]:
    """Return coarse aggregate shortage offers per verified collection point."""
    with transaction(db):
        expire_due_pledges(db)

    stmt = select(Need).where(
        Need.verification_status == NeedVerificationStatus.VERIFIED,
        Need.reconciliation_hold.is_(False),
        Need.fulfillment_status.in_(
            [NeedFulfillmentStatus.OPEN, NeedFulfillmentStatus.PARTIAL]
        ),
        Need.item_id.is_not(None),
        Need.required_quantity.is_not(None),
    )
    if region_id is not None:
        stmt = stmt.where(Need.region_id == region_id)
    if item_id is not None:
        stmt = stmt.where(Need.item_id == item_id)

    needs = list(db.scalars(stmt).all())
    buckets: dict[tuple[uuid.UUID, uuid.UUID], int] = {}
    for need in needs:
        if need.item_id is None:
            continue
        rem = uncovered_quantity(need)
        if rem is not None and rem > 0:
            key = (need.region_id, need.item_id)
            buckets[key] = buckets.get(key, 0) + rem

    eligible_buckets = {
        key: total
        for key, total in buckets.items()
        if total >= settings.PUBLIC_MIN_BUCKET_UNITS
    }
    if not eligible_buckets:
        return []

    bucket_item_ids = {item for _, item in eligible_buckets}
    bucket_region_ids = {reg for reg, _ in eligible_buckets}

    items = {
        item.id: item
        for item in db.scalars(
            select(Item).where(Item.id.in_(bucket_item_ids), Item.is_active.is_(True))
        ).all()
    }
    regions = {
        reg.id: reg.name
        for reg in db.scalars(
            select(Region).where(Region.id.in_(bucket_region_ids))
        ).all()
    }
    cps = list(
        db.scalars(
            select(CollectionPoint)
            .join(Organization, CollectionPoint.organization_id == Organization.id)
            .where(
                CollectionPoint.region_id.in_(bucket_region_ids),
                CollectionPoint.status == CollectionPointStatus.ACTIVE,
                CollectionPoint.is_verified.is_(True),
                Organization.verification_status == OrganizationVerificationStatus.VERIFIED,
                Organization.is_active.is_(True),
            )
        ).all()
    )
    cps_by_region: dict[uuid.UUID, list[CollectionPoint]] = {}
    for cp in cps:
        cps_by_region.setdefault(cp.region_id, []).append(cp)

    as_of = utc_now().replace(minute=0, second=0, microsecond=0)
    offers: list[PublicOfferRead] = []
    for (reg_id, itm_id), total in sorted(
        eligible_buckets.items(), key=lambda entry: (str(entry[0][0]), str(entry[0][1]))
    ):
        item = items.get(itm_id)
        if item is None:
            continue
        reg_name = regions.get(reg_id, str(reg_id)[:8])
        for cp in sorted(cps_by_region.get(reg_id, []), key=lambda c: str(c.id)):
            offers.append(
                PublicOfferRead(
                    offer_ref=_encode_offer_ref(reg_id, itm_id),
                    region_id=reg_id,
                    region_name=reg_name,
                    item_id=itm_id,
                    item_name=item.name,
                    canonical_unit=item.canonical_unit,
                    quantity_band=_quantity_band(total),
                    collection_point_id=cp.id,
                    collection_point_name=cp.name,
                    public_address=cp.public_address,
                    operating_hours=cp.operating_hours,
                    handling_instructions=cp.handling_instructions,
                    as_of=as_of,
                )
            )
            if len(offers) >= 200:
                return offers
    return offers


def public_statistics(db: Session) -> list[PublicStatisticsRead]:
    """Return coarse per-region verified need counts with small-count suppression."""
    rows = db.execute(
        select(
            Need.region_id,
            Need.fulfillment_status,
            func.count(Need.id),
        )
        .where(
            Need.verification_status == NeedVerificationStatus.VERIFIED,
            Need.fulfillment_status.in_(
                [
                    NeedFulfillmentStatus.OPEN,
                    NeedFulfillmentStatus.PARTIAL,
                    NeedFulfillmentStatus.FULFILLED,
                ]
            ),
        )
        .group_by(Need.region_id, Need.fulfillment_status)
    ).all()

    by_region: dict[uuid.UUID, dict[NeedFulfillmentStatus, int]] = {}
    for reg_id, status_val, cnt in rows:
        by_region.setdefault(reg_id, {})[status_val] = int(cnt)

    regions = (
        {
            reg.id: reg.name
            for reg in db.scalars(select(Region).where(Region.id.in_(by_region.keys()))).all()
        }
        if by_region
        else {}
    )
    as_of = utc_now().replace(minute=0, second=0, microsecond=0)
    min_count = settings.PUBLIC_MIN_COUNT

    def _suppress(val: int) -> int | None:
        return val if val >= min_count else None

    return [
        PublicStatisticsRead(
            region_id=reg_id,
            region_name=regions.get(reg_id, str(reg_id)[:8]),
            verified_open=_suppress(counts.get(NeedFulfillmentStatus.OPEN, 0)),
            verified_partial=_suppress(counts.get(NeedFulfillmentStatus.PARTIAL, 0)),
            verified_fulfilled=_suppress(counts.get(NeedFulfillmentStatus.FULFILLED, 0)),
            as_of=as_of,
        )
        for reg_id, counts in sorted(by_region.items(), key=lambda entry: str(entry[0]))
    ]


def create_public_pledge(
    db: Session,
    payload: PublicPledgeCreate,
    *,
    donor_user_id: uuid.UUID | None = None,
) -> PublicPledgeCreated:
    """Resolve an opaque offer_ref to eligible private needs under lock and issue a PledgeGroup."""
    region_id, item_id = _decode_offer_ref(payload.offer_ref)

    with transaction(db):
        cp = db.scalars(
            select(CollectionPoint)
            .where(CollectionPoint.id == payload.collection_point_id)
            .with_for_update()
        ).first()
        if cp is None:
            raise BusinessRuleError(code="INVALID_OFFER", detail="Invalid collection point or offer")
        org = db.get(Organization, cp.organization_id)
        if (
            cp.status != CollectionPointStatus.ACTIVE
            or not cp.is_verified
            or cp.region_id != region_id
            or org is None
            or not org.is_active
            or org.verification_status != OrganizationVerificationStatus.VERIFIED
        ):
            raise BusinessRuleError(code="INVALID_OFFER", detail="Invalid collection point or offer")

        item = db.get(Item, item_id)
        if item is None or not item.is_active:
            raise BusinessRuleError(code="INVALID_OFFER", detail="Offer item is not active")

        expire_due_pledges(db)

        if cp.max_capacity_units is not None:
            active_cp_pledged = (
                db.scalar(
                    select(
                        func.coalesce(
                            func.sum(Pledge.pledged_quantity - Pledge.applied_receipt_quantity),
                            0,
                        )
                    )
                    .join(PledgeGroup, Pledge.pledge_group_id == PledgeGroup.id)
                    .where(
                        PledgeGroup.collection_point_id == cp.id,
                        Pledge.status.in_(
                            [PledgeStatus.ACTIVE, PledgeStatus.PARTIALLY_RECEIVED]
                        ),
                    )
                )
                or 0
            )
            remaining_cap = max(0, cp.max_capacity_units - int(active_cp_pledged))
            if remaining_cap <= 0 or payload.quantity > remaining_cap:
                raise ConflictError(
                    code="CAPACITY_EXCEEDED",
                    detail="Requested pledge exceeds collection point capacity",
                )

        candidate_ids = sorted(
            db.scalars(
                select(Need.id).where(
                    Need.region_id == region_id,
                    Need.item_id == item_id,
                    Need.verification_status == NeedVerificationStatus.VERIFIED,
                    Need.reconciliation_hold.is_(False),
                    Need.fulfillment_status.in_(
                        [NeedFulfillmentStatus.OPEN, NeedFulfillmentStatus.PARTIAL]
                    ),
                    Need.required_quantity.is_not(None),
                )
            ).all()
        )

        if not candidate_ids:
            raise ConflictError(
                code="OFFER_UNAVAILABLE",
                detail="Requested offer has no eligible uncovered demand",
            )

        locked_needs = list(
            db.scalars(
                select(Need)
                .where(Need.id.in_(candidate_ids))
                .order_by(Need.id.asc())
                .with_for_update()
            ).all()
        )

        ordered_needs = sorted(
            locked_needs,
            key=lambda n: (PRIORITY_RANK.get(n.priority, 99), ensure_aware(n.created_at), str(n.id)),
        )

        allocations: list[tuple[Need, int]] = []
        remaining_to_pledge = payload.quantity
        for need in ordered_needs:
            if remaining_to_pledge <= 0:
                break
            uncovered = uncovered_quantity(need)
            if uncovered is None or uncovered <= 0:
                continue
            take = min(remaining_to_pledge, uncovered)
            allocations.append((need, take))
            remaining_to_pledge -= take

        accepted_quantity = sum(take for _, take in allocations)
        if accepted_quantity <= 0:
            raise ConflictError(
                code="OFFER_UNAVAILABLE",
                detail="Requested offer has no eligible uncovered demand",
            )

        management_token = generate_token()
        expires_at = utc_now() + timedelta(hours=settings.PLEDGE_EXPIRY_HOURS)
        drop_off_ref = f"DO-{secrets.token_hex(4).upper()}"

        group = PledgeGroup(
            collection_point_id=cp.id,
            item_id=item.id,
            donor_user_id=donor_user_id,
            management_token_hash=hash_token(management_token),
            drop_off_ref=drop_off_ref,
            offer_ref=payload.offer_ref,
            status=PledgeStatus.ACTIVE,
            expires_at=expires_at,
        )
        db.add(group)
        db.flush()

        for need, take in allocations:
            db.add(
                Pledge(
                    pledge_group_id=group.id,
                    need_id=need.id,
                    pledged_quantity=take,
                    applied_receipt_quantity=0,
                    status=PledgeStatus.ACTIVE,
                )
            )
            need.pledged_quantity += take

        record_audit(
            db,
            action="public_pledge.create",
            change_code="PLEDGE_CREATED",
            entity_domain="donation",
            entity_id=group.id,
            organization_id=cp.organization_id,
        )

    db.refresh(group)
    return PublicPledgeCreated(
        pledge_id=group.id,
        accepted_quantity=accepted_quantity,
        expires_at=group.expires_at,
        drop_off_ref=group.drop_off_ref,
        management_token=management_token,
    )


def _authorize_pledge_group(db: Session, pledge_group_id: uuid.UUID, token: str) -> PledgeGroup:
    group = db.scalars(
        select(PledgeGroup).where(PledgeGroup.id == pledge_group_id).with_for_update()
    ).first()
    if (
        group is None
        or group.management_token_hash is None
        or not tokens_match(token, group.management_token_hash)
    ):
        raise NotFoundError("PledgeGroup")
    return group


def _build_pledge_status(db: Session, group: PledgeGroup) -> PublicPledgeStatusRead:
    cp = get_or_404(db, CollectionPoint, group.collection_point_id, "CollectionPoint")
    pledges = list(
        db.scalars(select(Pledge).where(Pledge.pledge_group_id == group.id)).all()
    )
    pledged_total = sum(p.pledged_quantity for p in pledges)
    received_total = sum(p.applied_receipt_quantity for p in pledges)
    if group.status in (PledgeStatus.CANCELLED, PledgeStatus.EXPIRED, PledgeStatus.RECEIVED):
        outstanding_total = 0
    else:
        outstanding_total = max(0, pledged_total - received_total)
    return PublicPledgeStatusRead(
        pledge_id=group.id,
        status=group.status,
        pledged_total=pledged_total,
        received_total=received_total,
        outstanding_total=outstanding_total,
        expires_at=group.expires_at,
        drop_off_ref=group.drop_off_ref,
        collection_point_name=cp.name,
        public_address=cp.public_address,
        handling_instructions=cp.handling_instructions,
    )


def pledge_status(
    db: Session,
    pledge_group_id: uuid.UUID,
    management_token: str,
) -> PublicPledgeStatusRead:
    """Return donor self-service pledge totals without exposing underlying private needs."""
    with transaction(db):
        group = _authorize_pledge_group(db, pledge_group_id, management_token)
        if (
            group.status in (PledgeStatus.ACTIVE, PledgeStatus.PARTIALLY_RECEIVED)
            and ensure_aware(group.expires_at) <= utc_now()
        ):
            expire_due_pledges(db)
            db.refresh(group)
        result = _build_pledge_status(db, group)
    return result


def cancel_pledge(
    db: Session,
    pledge_group_id: uuid.UUID,
    management_token: str,
) -> PublicPledgeStatusRead:
    """Cancel the unreceived remainder of an active or partially received pledge group."""
    now = utc_now()
    with transaction(db):
        group = _authorize_pledge_group(db, pledge_group_id, management_token)
        if (
            group.status in (PledgeStatus.ACTIVE, PledgeStatus.PARTIALLY_RECEIVED)
            and ensure_aware(group.expires_at) <= now
        ):
            expire_due_pledges(db)
            db.refresh(group)

        if group.status in (PledgeStatus.CANCELLED, PledgeStatus.EXPIRED, PledgeStatus.RECEIVED):
            raise ConflictError(
                code="INVALID_STATE",
                detail=f"Pledge cannot be cancelled in '{group.status.value}' status",
            )

        open_pledges = list(
            db.scalars(
                select(Pledge)
                .where(
                    Pledge.pledge_group_id == group.id,
                    Pledge.status.in_([PledgeStatus.ACTIVE, PledgeStatus.PARTIALLY_RECEIVED]),
                )
                .order_by(Pledge.id.asc())
                .with_for_update()
            ).all()
        )
        need_ids = sorted({p.need_id for p in open_pledges})
        needs_by_id: dict[uuid.UUID, Need] = {}
        if need_ids:
            needs_by_id = {
                n.id: n
                for n in db.scalars(
                    select(Need)
                    .where(Need.id.in_(need_ids))
                    .order_by(Need.id.asc())
                    .with_for_update()
                ).all()
            }

        for pledge in open_pledges:
            remainder = pledge.pledged_quantity - pledge.applied_receipt_quantity
            if remainder > 0 and pledge.need_id in needs_by_id:
                need = needs_by_id[pledge.need_id]
                need.pledged_quantity = max(0, need.pledged_quantity - remainder)
                recompute_reconciliation_hold(db, need)
            pledge.status = PledgeStatus.CANCELLED
            pledge.cancelled_at = now

        group.status = PledgeStatus.CANCELLED
        group.row_version += 1
        cp = get_or_404(db, CollectionPoint, group.collection_point_id, "CollectionPoint")
        record_audit(
            db,
            action="public_pledge.cancel",
            change_code="PLEDGE_CANCELLED",
            entity_domain="donation",
            entity_id=group.id,
            organization_id=cp.organization_id,
        )
        result = _build_pledge_status(db, group)
    return result


def process_receipt(
    db: Session,
    payload: ReceiptCreate,
    *,
    received_by_id: uuid.UUID | None = None,
) -> Receipt:
    """Record physical goods receipt, consume optional pledge lines, and create Lot/LotBalance/Movement."""
    now = utc_now()
    with transaction(db):
        cp = get_or_404(db, CollectionPoint, payload.collection_point_id, "CollectionPoint")
        if cp.status != CollectionPointStatus.ACTIVE:
            raise ConflictError(
                code="COLLECTION_POINT_INACTIVE",
                detail="Collection point is not active",
            )

        location_id = payload.stock_location_id or cp.stock_location_id
        if location_id is None:
            raise BusinessRuleError(
                code="STOCK_LOCATION_REQUIRED",
                detail="stock_location_id is required when collection point has no default stock location",
            )
        if cp.stock_location_id is not None and location_id != cp.stock_location_id:
            raise BusinessRuleError(
                code="STOCK_LOCATION_MISMATCH",
                detail="stock_location_id does not match the collection point's configured stock location",
            )

        location = get_or_404(db, StockLocation, location_id, "StockLocation")
        if not location.is_active or location.organization_id != cp.organization_id:
            raise BusinessRuleError(
                code="INVALID_STOCK_LOCATION",
                detail="Stock location must be active and belong to the collection point's organization",
            )

        item = get_or_404(db, Item, payload.item_id, "Item")
        if not item.is_active:
            raise BusinessRuleError(code="ITEM_INACTIVE", detail="Item is not active")

        expire_due_pledges(db)

        target_group: PledgeGroup | None = None
        target_pledges: list[Pledge] = []

        if payload.pledge_id is not None:
            single_pledge = db.scalars(
                select(Pledge).where(Pledge.id == payload.pledge_id).with_for_update()
            ).first()
            if single_pledge is None:
                raise NotFoundError("Pledge")
            if payload.pledge_group_id is not None and single_pledge.pledge_group_id != payload.pledge_group_id:
                raise BusinessRuleError(
                    code="PLEDGE_GROUP_MISMATCH",
                    detail="pledge_id does not belong to pledge_group_id",
                )
            target_group = db.scalars(
                select(PledgeGroup)
                .where(PledgeGroup.id == single_pledge.pledge_group_id)
                .with_for_update()
            ).first()
            target_pledges = [single_pledge]
        elif payload.pledge_group_id is not None:
            target_group = db.scalars(
                select(PledgeGroup)
                .where(PledgeGroup.id == payload.pledge_group_id)
                .with_for_update()
            ).first()
            if target_group is None:
                raise NotFoundError("PledgeGroup")
            target_pledges = list(
                db.scalars(
                    select(Pledge)
                    .where(Pledge.pledge_group_id == target_group.id)
                    .order_by(Pledge.created_at.asc(), Pledge.id.asc())
                    .with_for_update()
                ).all()
            )

        if target_group is not None:
            if target_group.collection_point_id != cp.id:
                raise BusinessRuleError(
                    code="COLLECTION_POINT_MISMATCH",
                    detail="Pledge group belongs to a different collection point",
                )
            if target_group.item_id != item.id:
                raise BusinessRuleError(
                    code="ITEM_MISMATCH",
                    detail="Pledge group item does not match receipt item",
                )

        consumed_total = 0
        if target_group is not None and target_group.status in (
            PledgeStatus.ACTIVE,
            PledgeStatus.PARTIALLY_RECEIVED,
        ):
            open_lines = [
                p
                for p in target_pledges
                if p.status in (PledgeStatus.ACTIVE, PledgeStatus.PARTIALLY_RECEIVED)
            ]
            need_ids = sorted({p.need_id for p in open_lines})
            needs_by_id: dict[uuid.UUID, Need] = {}
            if need_ids:
                needs_by_id = {
                    n.id: n
                    for n in db.scalars(
                        select(Need)
                        .where(Need.id.in_(need_ids))
                        .order_by(Need.id.asc())
                        .with_for_update()
                    ).all()
                }
            remaining_qty = payload.received_quantity
            for pledge in open_lines:
                if remaining_qty <= 0:
                    break
                available_on_line = pledge.pledged_quantity - pledge.applied_receipt_quantity
                if available_on_line <= 0:
                    continue
                apply = min(remaining_qty, available_on_line)
                pledge.applied_receipt_quantity += apply
                remaining_qty -= apply
                consumed_total += apply
                if pledge.need_id in needs_by_id:
                    need = needs_by_id[pledge.need_id]
                    need.pledged_quantity = max(0, need.pledged_quantity - apply)
                pledge.status = (
                    PledgeStatus.RECEIVED
                    if pledge.applied_receipt_quantity >= pledge.pledged_quantity
                    else PledgeStatus.PARTIALLY_RECEIVED
                )

            if consumed_total > 0:
                all_group_pledges = list(
                    db.scalars(
                        select(Pledge).where(Pledge.pledge_group_id == target_group.id)
                    ).all()
                )
                if all(p.status == PledgeStatus.RECEIVED for p in all_group_pledges):
                    target_group.status = PledgeStatus.RECEIVED
                else:
                    target_group.status = PledgeStatus.PARTIALLY_RECEIVED
                target_group.row_version += 1

        unassigned = payload.received_quantity - consumed_total
        receipt = Receipt(
            collection_point_id=cp.id,
            pledge_group_id=target_group.id if target_group is not None else None,
            pledge_id=payload.pledge_id,
            handoff_reference=payload.handoff_reference,
            item_id=item.id,
            received_quantity=payload.received_quantity,
            unassigned_quantity=unassigned,
            condition=payload.condition,
            received_by_id=received_by_id,
            received_at=now,
            notes=payload.notes,
        )
        db.add(receipt)
        db.flush()

        is_eligible_condition = payload.condition in (
            ItemCondition.NEW,
            ItemCondition.GOOD,
            ItemCondition.FAIR,
        )
        is_unexpired = payload.expiry_date is None or payload.expiry_date >= now.date()
        eligibility = (
            LotEligibilityStatus.ELIGIBLE
            if (is_eligible_condition and is_unexpired)
            else LotEligibilityStatus.QUARANTINED
        )

        lot = Lot(
            item_id=item.id,
            batch_code=payload.batch_code,
            source_receipt_id=receipt.id,
            expiry_date=payload.expiry_date,
            condition=payload.condition,
            eligibility_status=eligibility,
            received_at=now,
            notes=payload.notes,
        )
        db.add(lot)
        db.flush()

        balance = LotBalance(
            lot_id=lot.id,
            location_id=location.id,
            organization_id=location.organization_id,
            on_hand=payload.received_quantity,
            reserved=0,
        )
        db.add(balance)
        db.flush()

        op_id = uuid.uuid4()
        db.add(
            InventoryMovement(
                lot_id=lot.id,
                location_id=location.id,
                movement_type=InventoryMovementType.RECEIPT,
                quantity=payload.received_quantity,
                source_custody="donor",
                destination_custody=f"warehouse:{location.id}",
                operation_id=op_id,
                line_number=1,
                receipt_id=receipt.id,
                recorded_by_id=received_by_id,
                reason=f"Receipt {payload.handoff_reference}",
                occurred_at=now,
            )
        )
        record_audit(
            db,
            action="stock.receipt",
            change_code="STOCK_RECEIVED",
            entity_domain="inventory",
            entity_id=receipt.id,
            operation_id=op_id,
            organization_id=location.organization_id,
            actor_user_id=received_by_id,
        )
    db.refresh(receipt)
    return receipt
