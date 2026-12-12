"""Humanitarian Discovery Map API: zone coverage, blind-spot ranking, discovery missions and field submissions."""

from datetime import datetime
import uuid

from fastapi import APIRouter, status
from pydantic import BaseModel, Field

from app.core.authz import ORG_OPS_WRITE_ROLES
from app.core.errors import ForbiddenError, NotFoundError
from app.models import Incident
from app.routes.deps import CurrentAuth, DBSession
from app.services import discovery as svc

router = APIRouter(prefix="/discovery", tags=["discovery"])


class MissionCreateIn(BaseModel):
    zone_id: uuid.UUID
    objective: str = Field(min_length=3, max_length=500)
    organization_id: uuid.UUID | None = None
    assigned_user_id: uuid.UUID | None = None
    allow_duplicate: bool = False


class TransitionIn(BaseModel):
    action: str = Field(max_length=16)
    assigned_user_id: uuid.UUID | None = None
    reason: str | None = Field(default=None, max_length=200)


class ObservationIn(BaseModel):
    kind: str = Field(max_length=24)
    observed_at: datetime
    lat: float | None = None
    lon: float | None = None
    request_count: int = Field(default=0, ge=0, le=1000)
    outcome: str | None = Field(default=None, max_length=32)
    note: str | None = Field(default=None, max_length=500)


class SubmissionIn(BaseModel):
    observations: list[ObservationIn] = Field(min_length=1, max_length=100)


def _incident(db, auth, incident_id):
    inc = db.get(Incident, incident_id)
    if inc is None or not auth.can_read_incident(inc):
        raise NotFoundError("Incident")
    return inc


@router.get("/map")
def discovery_map(incident_id: uuid.UUID, db: DBSession, auth: CurrentAuth) -> dict:
    return svc.build_map(db, _incident(db, auth, incident_id))


@router.get("/teams")
def teams(incident_id: uuid.UUID, db: DBSession, auth: CurrentAuth) -> list[dict]:
    inc = _incident(db, auth, incident_id)
    if not auth.org_ids(ORG_OPS_WRITE_ROLES):
        raise ForbiddenError(detail="Coordinator or operator role required")
    return svc.available_teams(db, inc)


@router.post("/missions", status_code=status.HTTP_201_CREATED)
def create_mission(payload: MissionCreateIn, db: DBSession, auth: CurrentAuth) -> dict:
    return svc.create_mission(db, auth, **payload.model_dump())


@router.post("/missions/{mission_id}/transition")
def transition(mission_id: uuid.UUID, payload: TransitionIn, db: DBSession, auth: CurrentAuth) -> dict:
    return svc.transition(db, auth, mission_id, **payload.model_dump())


@router.post("/missions/{mission_id}/observations", status_code=status.HTTP_201_CREATED)
def submit(mission_id: uuid.UUID, payload: SubmissionIn, db: DBSession, auth: CurrentAuth) -> dict:
    return svc.submit_observations(db, auth, mission_id, [o.model_dump() for o in payload.observations])
