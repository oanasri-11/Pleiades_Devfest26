"""CRUD operations for Mission and ServiceOutcome."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import BusinessRuleError
from app.crud.base import create_record, get_or_404, paginate, update_record
from app.models.enums import MissionStatus, MissionType
from app.models.geography import Incident, Region
from app.models.identity import User
from app.models.mission import Mission, ServiceOutcome
from app.models.organization import Organization
from app.schemas.mission import MissionCreate, MissionUpdate


def create_mission(db: Session, payload: MissionCreate) -> Mission:
    get_or_404(db, Incident, payload.incident_id, "Incident")
    get_or_404(db, Organization, payload.organization_id, "Organization")
    get_or_404(db, Region, payload.region_id, "Region")
    if payload.lead_user_id is not None:
        get_or_404(db, User, payload.lead_user_id, "User")
    if payload.status != MissionStatus.OPEN:
        raise BusinessRuleError(
            code="INVALID_INITIAL_STATUS",
            detail="New missions must start in 'open' status",
        )
    return create_record(db, Mission, payload.model_dump())


def get_mission(db: Session, mission_id: uuid.UUID) -> Mission:
    return get_or_404(db, Mission, mission_id, "Mission")


def list_missions(
    db: Session,
    *,
    incident_id: uuid.UUID | None = None,
    organization_id: uuid.UUID | None = None,
    region_id: uuid.UUID | None = None,
    mission_type: MissionType | None = None,
    status: MissionStatus | None = None,
    extra_filter=None,
    cursor: str | None = None,
    limit: int = 50,
) -> tuple[list[Mission], str | None]:
    stmt = select(Mission)
    if incident_id is not None:
        stmt = stmt.where(Mission.incident_id == incident_id)
    if organization_id is not None:
        stmt = stmt.where(Mission.organization_id == organization_id)
    if region_id is not None:
        stmt = stmt.where(Mission.region_id == region_id)
    if mission_type is not None:
        stmt = stmt.where(Mission.mission_type == mission_type)
    if status is not None:
        stmt = stmt.where(Mission.status == status)
    if extra_filter is not None:
        stmt = stmt.where(extra_filter)
    return paginate(db, stmt, Mission.id, cursor=cursor, limit=limit)


def update_mission(db: Session, mission_id: uuid.UUID, payload: MissionUpdate) -> Mission:
    mission = get_mission(db, mission_id)
    data = payload.model_dump(exclude_unset=True, exclude={"expected_version"})
    if "status" in data:
        raise BusinessRuleError(
            code="USE_MISSION_ACTIONS",
            detail="Mission status transitions must use /missions/{id}/actions",
        )
    if data.get("lead_user_id") is not None:
        get_or_404(db, User, data["lead_user_id"], "User")
    return update_record(db, mission, data, expected_version=payload.expected_version)


def get_service_outcome(db: Session, outcome_id: uuid.UUID) -> ServiceOutcome:
    return get_or_404(db, ServiceOutcome, outcome_id, "ServiceOutcome")


def list_incident_outcomes(
    db: Session,
    incident_id: uuid.UUID,
    *,
    cursor: str | None = None,
    limit: int = 50,
) -> tuple[list[ServiceOutcome], str | None]:
    get_or_404(db, Incident, incident_id, "Incident")
    stmt = select(ServiceOutcome).where(ServiceOutcome.incident_id == incident_id)
    return paginate(db, stmt, ServiceOutcome.id, cursor=cursor, limit=limit)
