"""Delivery review and feedback routes (restricted feedback narrative omitted)."""

import uuid

from fastapi import APIRouter, status

from app.crud import delivery as delivery_crud
from app.models.enums import DeliveryReviewStatus
from app.routes.deps import DBSession, Pagination, build_page
from app.schemas.common import Page
from app.schemas.delivery import DeliveryRead, DeliveryReview, FeedbackCreate, FeedbackRead
from app.services import deliveries as delivery_service

router = APIRouter(tags=["deliveries"])


@router.get("/deliveries", response_model=Page[DeliveryRead])
def list_deliveries(
    db: DBSession,
    page: Pagination,
    mission_id: uuid.UUID | None = None,
    review_status: DeliveryReviewStatus | None = None,
) -> Page[DeliveryRead]:
    items, next_cursor = delivery_crud.list_deliveries(
        db,
        mission_id=mission_id,
        review_status=review_status,
        cursor=page.cursor,
        limit=page.limit,
    )
    return build_page(items, next_cursor, DeliveryRead)


@router.get("/deliveries/{delivery_id}", response_model=DeliveryRead)
def get_delivery(delivery_id: uuid.UUID, db: DBSession) -> DeliveryRead:
    return DeliveryRead.model_validate(delivery_crud.get_delivery(db, delivery_id))


@router.post("/deliveries/{delivery_id}/review", response_model=DeliveryRead)
def review_delivery(
    delivery_id: uuid.UUID,
    payload: DeliveryReview,
    db: DBSession,
) -> DeliveryRead:
    return DeliveryRead.model_validate(
        delivery_service.review_delivery(db, delivery_id, payload)
    )


@router.post("/feedback", response_model=FeedbackRead, status_code=status.HTTP_201_CREATED)
def create_feedback(payload: FeedbackCreate, db: DBSession) -> FeedbackRead:
    return FeedbackRead.model_validate(delivery_crud.create_feedback(db, payload))


@router.get("/feedback", response_model=Page[FeedbackRead])
def list_feedback(
    db: DBSession,
    page: Pagination,
    incident_id: uuid.UUID | None = None,
    mission_id: uuid.UUID | None = None,
) -> Page[FeedbackRead]:
    items, next_cursor = delivery_crud.list_feedback(
        db,
        incident_id=incident_id,
        mission_id=mission_id,
        cursor=page.cursor,
        limit=page.limit,
    )
    return build_page(items, next_cursor, FeedbackRead)


@router.get("/feedback/{feedback_id}", response_model=FeedbackRead)
def get_feedback(feedback_id: uuid.UUID, db: DBSession) -> FeedbackRead:
    return FeedbackRead.model_validate(delivery_crud.get_feedback(db, feedback_id))
