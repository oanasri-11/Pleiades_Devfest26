"""CRUD operations for Delivery and Feedback."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.errors import BusinessRuleError, NotFoundError
from app.crud.base import create_record, get_or_404, paginate
from app.models.delivery import Delivery, Feedback
from app.models.enums import DeliveryReviewStatus
from app.models.geography import Incident
from app.models.mission import Mission
from app.schemas.delivery import FeedbackCreate


def get_delivery(db: Session, delivery_id: uuid.UUID) -> Delivery:
    stmt = (
        select(Delivery)
        .options(selectinload(Delivery.lines))
        .where(Delivery.id == delivery_id)
    )
    delivery = db.scalars(stmt).first()
    if delivery is None:
        raise NotFoundError("Delivery")
    return delivery


def list_deliveries(
    db: Session,
    *,
    mission_id: uuid.UUID | None = None,
    review_status: DeliveryReviewStatus | None = None,
    cursor: str | None = None,
    limit: int = 50,
) -> tuple[list[Delivery], str | None]:
    stmt = select(Delivery).options(selectinload(Delivery.lines))
    if mission_id is not None:
        stmt = stmt.where(Delivery.mission_id == mission_id)
    if review_status is not None:
        stmt = stmt.where(Delivery.review_status == review_status)
    return paginate(db, stmt, Delivery.id, cursor=cursor, limit=limit)


def create_feedback(db: Session, payload: FeedbackCreate) -> Feedback:
    get_or_404(db, Incident, payload.incident_id, "Incident")
    if payload.mission_id is not None:
        mission = get_or_404(db, Mission, payload.mission_id, "Mission")
        if mission.incident_id != payload.incident_id:
            raise BusinessRuleError(
                code="INCIDENT_MISMATCH",
                detail="Mission does not belong to the specified incident",
            )
    if payload.delivery_id is not None:
        delivery = get_delivery(db, payload.delivery_id)
        mission = get_or_404(db, Mission, delivery.mission_id, "Mission")
        if mission.incident_id != payload.incident_id:
            raise BusinessRuleError(
                code="INCIDENT_MISMATCH",
                detail="Delivery does not belong to the specified incident",
            )
        if payload.mission_id is not None and delivery.mission_id != payload.mission_id:
            raise BusinessRuleError(
                code="MISSION_MISMATCH",
                detail="Delivery does not belong to the specified mission",
            )
    return create_record(db, Feedback, payload.model_dump())


def get_feedback(db: Session, feedback_id: uuid.UUID) -> Feedback:
    return get_or_404(db, Feedback, feedback_id, "Feedback")


def list_feedback(
    db: Session,
    *,
    incident_id: uuid.UUID | None = None,
    mission_id: uuid.UUID | None = None,
    cursor: str | None = None,
    limit: int = 50,
) -> tuple[list[Feedback], str | None]:
    stmt = select(Feedback)
    if incident_id is not None:
        stmt = stmt.where(Feedback.incident_id == incident_id)
    if mission_id is not None:
        stmt = stmt.where(Feedback.mission_id == mission_id)
    return paginate(db, stmt, Feedback.id, cursor=cursor, limit=limit)
