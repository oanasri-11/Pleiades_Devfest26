"""CRUD operations for Region, Incident, and Assessment."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import BusinessRuleError
from app.crud.base import create_record, delete_record, get_or_404, paginate, update_record
from app.database.base import utc_now
from app.models.device import DeviceIdentity
from app.models.enums import IncidentSeverity, IncidentStatus, VerificationStatus
from app.models.geography import Assessment, Incident, Region
from app.models.identity import User
from app.models.organization import Organization
from app.schemas.geography import (
    AssessmentCreate,
    AssessmentUpdate,
    IncidentCreate,
    IncidentUpdate,
    RegionCreate,
    RegionUpdate,
)


def create_region(db: Session, payload: RegionCreate) -> Region:
    if payload.parent_id is not None:
        get_or_404(db, Region, payload.parent_id, "ParentRegion")
    return create_record(db, Region, payload.model_dump())


def get_region(db: Session, region_id: uuid.UUID) -> Region:
    return get_or_404(db, Region, region_id, "Region")


def list_regions(
    db: Session,
    *,
    parent_id: uuid.UUID | None = None,
    level_type: str | None = None,
    cursor: str | None = None,
    limit: int = 50,
) -> tuple[list[Region], str | None]:
    stmt = select(Region)
    if parent_id is not None:
        stmt = stmt.where(Region.parent_id == parent_id)
    if level_type is not None:
        stmt = stmt.where(Region.level_type == level_type)
    return paginate(db, stmt, Region.id, cursor=cursor, limit=limit)


def update_region(db: Session, region_id: uuid.UUID, payload: RegionUpdate) -> Region:
    region = get_region(db, region_id)
    data = payload.model_dump(exclude_unset=True)
    if data.get("parent_id") is not None:
        if data["parent_id"] == region_id:
            raise BusinessRuleError(code="INVALID_PARENT", detail="Region cannot be its own parent")
        ancestor = get_or_404(db, Region, data["parent_id"], "ParentRegion")
        visited: set[uuid.UUID] = {region_id}
        curr: Region | None = ancestor
        while curr is not None:
            if curr.id in visited:
                raise BusinessRuleError(
                    code="CYCLIC_REGION_HIERARCHY",
                    detail="Cannot set a descendant region as parent",
                )
            visited.add(curr.id)
            curr = db.get(Region, curr.parent_id) if curr.parent_id is not None else None
    return update_record(db, region, data)


def delete_region(db: Session, region_id: uuid.UUID) -> None:
    region = get_region(db, region_id)
    delete_record(db, region)


def create_incident(
    db: Session,
    payload: IncidentCreate,
    *,
    owner_user_id: uuid.UUID | None = None,
    owner_organization_id: uuid.UUID | None = None,
) -> Incident:
    get_or_404(db, Region, payload.region_id, "Region")
    data = payload.model_dump()
    if owner_user_id is not None and data.get("owner_user_id") is None:
        data["owner_user_id"] = owner_user_id
    if owner_organization_id is not None:
        data["owner_organization_id"] = owner_organization_id
    if data.get("owner_user_id") is not None:
        get_or_404(db, User, data["owner_user_id"], "User")
    if data.get("owner_organization_id") is not None:
        get_or_404(db, Organization, data["owner_organization_id"], "Organization")
    return create_record(db, Incident, data)


def get_incident(db: Session, incident_id: uuid.UUID) -> Incident:
    return get_or_404(db, Incident, incident_id, "Incident")


def list_incidents(
    db: Session,
    *,
    region_id: uuid.UUID | None = None,
    status: IncidentStatus | None = None,
    severity: IncidentSeverity | None = None,
    extra_filter=None,
    cursor: str | None = None,
    limit: int = 50,
) -> tuple[list[Incident], str | None]:
    stmt = select(Incident)
    if region_id is not None:
        stmt = stmt.where(Incident.region_id == region_id)
    if status is not None:
        stmt = stmt.where(Incident.status == status)
    if severity is not None:
        stmt = stmt.where(Incident.severity == severity)
    if extra_filter is not None:
        stmt = stmt.where(extra_filter)
    return paginate(db, stmt, Incident.id, cursor=cursor, limit=limit)


def update_incident(db: Session, incident_id: uuid.UUID, payload: IncidentUpdate) -> Incident:
    incident = get_incident(db, incident_id)
    data = payload.model_dump(exclude_unset=True, exclude={"expected_version"})
    if data.get("owner_user_id") is not None:
        get_or_404(db, User, data["owner_user_id"], "User")
    if data.get("owner_organization_id") is not None:
        get_or_404(db, Organization, data["owner_organization_id"], "Organization")
    return update_record(db, incident, data, expected_version=payload.expected_version)


def create_assessment(
    db: Session,
    payload: AssessmentCreate,
    *,
    observer_user_id: uuid.UUID | None = None,
    observer_organization_id: uuid.UUID | None = None,
) -> Assessment:
    get_or_404(db, Region, payload.region_id, "Region")
    data = payload.model_dump()
    if observer_user_id is not None and data.get("observer_user_id") is None:
        data["observer_user_id"] = observer_user_id
    if observer_organization_id is not None:
        data["observer_organization_id"] = observer_organization_id
    if data.get("incident_id") is not None:
        get_or_404(db, Incident, data["incident_id"], "Incident")
    if data.get("observer_user_id") is not None:
        get_or_404(db, User, data["observer_user_id"], "User")
    if data.get("observer_organization_id") is not None:
        get_or_404(db, Organization, data["observer_organization_id"], "Organization")
    if data.get("observer_device_id") is not None:
        get_or_404(db, DeviceIdentity, data["observer_device_id"], "DeviceIdentity")
    return create_record(db, Assessment, data)


def get_assessment(db: Session, assessment_id: uuid.UUID) -> Assessment:
    return get_or_404(db, Assessment, assessment_id, "Assessment")


def list_assessments(
    db: Session,
    *,
    incident_id: uuid.UUID | None = None,
    region_id: uuid.UUID | None = None,
    verification_status: VerificationStatus | None = None,
    extra_filter=None,
    cursor: str | None = None,
    limit: int = 50,
) -> tuple[list[Assessment], str | None]:
    stmt = select(Assessment)
    if incident_id is not None:
        stmt = stmt.where(Assessment.incident_id == incident_id)
    if region_id is not None:
        stmt = stmt.where(Assessment.region_id == region_id)
    if verification_status is not None:
        stmt = stmt.where(Assessment.verification_status == verification_status)
    if extra_filter is not None:
        stmt = stmt.where(extra_filter)
    return paginate(db, stmt, Assessment.id, cursor=cursor, limit=limit)


def update_assessment(
    db: Session,
    assessment_id: uuid.UUID,
    payload: AssessmentUpdate,
    *,
    verified_by_id: uuid.UUID | None = None,
) -> Assessment:
    assessment = get_assessment(db, assessment_id)
    data = payload.model_dump(exclude_unset=True, exclude={"expected_version"})
    if data.get("verification_status") in (
        VerificationStatus.VERIFIED,
        VerificationStatus.REJECTED,
    ):
        if assessment.verified_at is None:
            data["verified_at"] = utc_now()
        if verified_by_id is not None:
            data["verified_by_id"] = verified_by_id
    return update_record(db, assessment, data, expected_version=payload.expected_version)
