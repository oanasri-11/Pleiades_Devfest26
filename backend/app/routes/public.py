"""Public aggregate offers, statistics, and donor self-service pledge routes."""

import uuid

from fastapi import APIRouter, status

from app.routes.deps import DBSession
from app.schemas.donation import (
    PledgeManageRequest,
    PublicOfferRead,
    PublicPledgeCreate,
    PublicPledgeCreated,
    PublicPledgeStatusRead,
    PublicStatisticsRead,
)
from app.services import donations as donation_service

router = APIRouter(prefix="/public", tags=["public"])


@router.get("/offers", response_model=list[PublicOfferRead])
def list_public_offers(
    db: DBSession,
    region_id: uuid.UUID | None = None,
    item_id: uuid.UUID | None = None,
) -> list[PublicOfferRead]:
    return donation_service.public_offers(db, region_id=region_id, item_id=item_id)


@router.get("/statistics", response_model=list[PublicStatisticsRead])
def get_public_statistics(db: DBSession) -> list[PublicStatisticsRead]:
    return donation_service.public_statistics(db)


@router.post(
    "/pledges",
    response_model=PublicPledgeCreated,
    status_code=status.HTTP_201_CREATED,
)
def create_public_pledge(payload: PublicPledgeCreate, db: DBSession) -> PublicPledgeCreated:
    return donation_service.create_public_pledge(db, payload)


@router.post("/pledges/{pledge_id}/cancel", response_model=PublicPledgeStatusRead)
def cancel_public_pledge(
    pledge_id: uuid.UUID,
    payload: PledgeManageRequest,
    db: DBSession,
) -> PublicPledgeStatusRead:
    return donation_service.cancel_pledge(db, pledge_id, payload.management_token)


@router.post("/pledges/{pledge_id}/status", response_model=PublicPledgeStatusRead)
def public_pledge_status(
    pledge_id: uuid.UUID,
    payload: PledgeManageRequest,
    db: DBSession,
) -> PublicPledgeStatusRead:
    return donation_service.pledge_status(db, pledge_id, payload.management_token)
