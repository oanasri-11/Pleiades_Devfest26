"""Public aggregate offers, statistics, and donor self-service pledge routes."""

import uuid

from fastapi import APIRouter, status

from app.routes.deps import DBSession, IdempotencyKey, OptionalAuth
from app.schemas.donation import (
    PledgeManageRequest,
    PublicOfferRead,
    PublicPledgeCreate,
    PublicPledgeCreated,
    PublicPledgeStatusRead,
    PublicStatisticsRead,
)
from app.services import donations as donation_service
from app.services.idempotency import execute_idempotent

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
def create_public_pledge(
    payload: PublicPledgeCreate,
    db: DBSession,
    auth: OptionalAuth,
    idempotency_key: IdempotencyKey = None,
):
    principal_scope = f"user:{auth.user.id}" if auth is not None else "public:donor"
    donor_user_id = auth.user.id if auth is not None else None
    return execute_idempotent(
        db,
        principal_scope=principal_scope,
        action="POST /public/pledges",
        idempotency_key=idempotency_key,
        request_payload=payload.model_dump(mode="json"),
        status_code=status.HTTP_201_CREATED,
        response_model=PublicPledgeCreated,
        fn=lambda: donation_service.create_public_pledge(
            db, payload, donor_user_id=donor_user_id
        ),
    )


@router.post("/pledges/{pledge_id}/cancel", response_model=PublicPledgeStatusRead)
def cancel_public_pledge(
    pledge_id: uuid.UUID,
    payload: PledgeManageRequest,
    db: DBSession,
    idempotency_key: IdempotencyKey = None,
):
    return execute_idempotent(
        db,
        principal_scope=f"pledge:{pledge_id}",
        action="POST /public/pledges/{id}/cancel",
        idempotency_key=idempotency_key,
        request_payload={"pledge_id": str(pledge_id)},
        status_code=status.HTTP_200_OK,
        response_model=PublicPledgeStatusRead,
        fn=lambda: donation_service.cancel_pledge(db, pledge_id, payload.management_token),
    )


@router.post("/pledges/{pledge_id}/status", response_model=PublicPledgeStatusRead)
def public_pledge_status(
    pledge_id: uuid.UUID,
    payload: PledgeManageRequest,
    db: DBSession,
) -> PublicPledgeStatusRead:
    return donation_service.pledge_status(db, pledge_id, payload.management_token)
