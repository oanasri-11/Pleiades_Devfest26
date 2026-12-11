"""CRUD operations for Beneficiary and IdentityLink."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import BusinessRuleError
from app.crud.base import create_record, get_or_404, paginate, update_record
from app.models.beneficiary import Beneficiary, IdentityLink
from app.models.enums import BeneficiaryType, IdentityLinkType
from app.models.geography import Region
from app.schemas.beneficiary import BeneficiaryCreate, BeneficiaryUpdate


def _normalize_name(name: str | None) -> str | None:
    if name is None:
        return None
    collapsed = " ".join(name.split()).casefold()
    return collapsed or None


def _normalize_phone(phone: str | None) -> str | None:
    if phone is None:
        return None
    digits = "".join(ch for ch in phone if ch.isdigit())
    return digits or None


def create_beneficiary(db: Session, payload: BeneficiaryCreate) -> Beneficiary:
    if payload.region_id is not None:
        get_or_404(db, Region, payload.region_id, "Region")
    if payload.household_id is not None:
        get_or_404(db, Beneficiary, payload.household_id, "Household")
    data = payload.model_dump()
    data["normalized_name"] = _normalize_name(payload.full_name)
    data["normalized_phone"] = _normalize_phone(payload.contact_phone)
    return create_record(db, Beneficiary, data)


def get_beneficiary(db: Session, beneficiary_id: uuid.UUID) -> Beneficiary:
    return get_or_404(db, Beneficiary, beneficiary_id, "Beneficiary")


def list_beneficiaries(
    db: Session,
    *,
    beneficiary_type: BeneficiaryType | None = None,
    region_id: uuid.UUID | None = None,
    is_active: bool | None = None,
    cursor: str | None = None,
    limit: int = 50,
) -> tuple[list[Beneficiary], str | None]:
    stmt = select(Beneficiary)
    if beneficiary_type is not None:
        stmt = stmt.where(Beneficiary.beneficiary_type == beneficiary_type)
    if region_id is not None:
        stmt = stmt.where(Beneficiary.region_id == region_id)
    if is_active is not None:
        stmt = stmt.where(Beneficiary.is_active == is_active)
    return paginate(db, stmt, Beneficiary.id, cursor=cursor, limit=limit)


def update_beneficiary(
    db: Session,
    beneficiary_id: uuid.UUID,
    payload: BeneficiaryUpdate,
) -> Beneficiary:
    beneficiary = get_beneficiary(db, beneficiary_id)
    data = payload.model_dump(exclude_unset=True, exclude={"expected_version"})
    if data.get("region_id") is not None:
        get_or_404(db, Region, data["region_id"], "Region")
    if data.get("household_id") is not None:
        if data["household_id"] == beneficiary_id:
            raise BusinessRuleError(
                code="INVALID_HOUSEHOLD",
                detail="Beneficiary cannot reference itself as household",
            )
        get_or_404(db, Beneficiary, data["household_id"], "Household")
    if "full_name" in data:
        data["normalized_name"] = _normalize_name(data["full_name"])
    if "contact_phone" in data:
        data["normalized_phone"] = _normalize_phone(data["contact_phone"])
    return update_record(db, beneficiary, data, expected_version=payload.expected_version)


def get_identity_link(db: Session, link_id: uuid.UUID) -> IdentityLink:
    return get_or_404(db, IdentityLink, link_id, "IdentityLink")


def list_identity_links(
    db: Session,
    *,
    beneficiary_id: uuid.UUID | None = None,
    link_type: IdentityLinkType | None = None,
    cursor: str | None = None,
    limit: int = 50,
) -> tuple[list[IdentityLink], str | None]:
    stmt = select(IdentityLink)
    if beneficiary_id is not None:
        stmt = stmt.where(
            (IdentityLink.source_beneficiary_id == beneficiary_id)
            | (IdentityLink.target_beneficiary_id == beneficiary_id)
        )
    if link_type is not None:
        stmt = stmt.where(IdentityLink.link_type == link_type)
    return paginate(db, stmt, IdentityLink.id, cursor=cursor, limit=limit)
