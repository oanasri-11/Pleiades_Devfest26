"""Beneficiary and identity-link routes (summary non-restricted views)."""

import uuid

from fastapi import APIRouter, status

from app.crud import beneficiary as beneficiary_crud
from app.models.enums import BeneficiaryType, IdentityLinkType
from app.routes.deps import DBSession, Pagination, build_page
from app.schemas.beneficiary import (
    BeneficiaryCreate,
    BeneficiarySummaryRead,
    BeneficiaryUpdate,
    DuplicateCandidateRead,
    IdentityLinkCreate,
    IdentityLinkRead,
)
from app.schemas.common import Page
from app.services import beneficiaries as beneficiary_service

router = APIRouter(tags=["beneficiaries"])


@router.post(
    "/beneficiaries",
    response_model=BeneficiarySummaryRead,
    status_code=status.HTTP_201_CREATED,
)
def create_beneficiary(payload: BeneficiaryCreate, db: DBSession) -> BeneficiarySummaryRead:
    return BeneficiarySummaryRead.model_validate(beneficiary_crud.create_beneficiary(db, payload))


@router.get("/beneficiaries", response_model=Page[BeneficiarySummaryRead])
def list_beneficiaries(
    db: DBSession,
    page: Pagination,
    beneficiary_type: BeneficiaryType | None = None,
    region_id: uuid.UUID | None = None,
    is_active: bool | None = None,
) -> Page[BeneficiarySummaryRead]:
    items, next_cursor = beneficiary_crud.list_beneficiaries(
        db,
        beneficiary_type=beneficiary_type,
        region_id=region_id,
        is_active=is_active,
        cursor=page.cursor,
        limit=page.limit,
    )
    return build_page(items, next_cursor, BeneficiarySummaryRead)


@router.get("/beneficiaries/{beneficiary_id}", response_model=BeneficiarySummaryRead)
def get_beneficiary(beneficiary_id: uuid.UUID, db: DBSession) -> BeneficiarySummaryRead:
    return BeneficiarySummaryRead.model_validate(
        beneficiary_crud.get_beneficiary(db, beneficiary_id)
    )


@router.patch("/beneficiaries/{beneficiary_id}", response_model=BeneficiarySummaryRead)
def update_beneficiary(
    beneficiary_id: uuid.UUID,
    payload: BeneficiaryUpdate,
    db: DBSession,
) -> BeneficiarySummaryRead:
    return BeneficiarySummaryRead.model_validate(
        beneficiary_crud.update_beneficiary(db, beneficiary_id, payload)
    )


@router.get(
    "/beneficiaries/{beneficiary_id}/duplicate-candidates",
    response_model=list[DuplicateCandidateRead],
)
def duplicate_candidates(
    beneficiary_id: uuid.UUID,
    db: DBSession,
) -> list[DuplicateCandidateRead]:
    return beneficiary_service.duplicate_candidates(db, beneficiary_id)


@router.post(
    "/identity-links",
    response_model=IdentityLinkRead,
    status_code=status.HTTP_201_CREATED,
)
def create_identity_link(payload: IdentityLinkCreate, db: DBSession) -> IdentityLinkRead:
    return IdentityLinkRead.model_validate(
        beneficiary_service.create_identity_link(db, payload)
    )


@router.get("/identity-links", response_model=Page[IdentityLinkRead])
def list_identity_links(
    db: DBSession,
    page: Pagination,
    beneficiary_id: uuid.UUID | None = None,
    link_type: IdentityLinkType | None = None,
) -> Page[IdentityLinkRead]:
    items, next_cursor = beneficiary_crud.list_identity_links(
        db,
        beneficiary_id=beneficiary_id,
        link_type=link_type,
        cursor=page.cursor,
        limit=page.limit,
    )
    return build_page(items, next_cursor, IdentityLinkRead)


@router.get("/identity-links/{link_id}", response_model=IdentityLinkRead)
def get_identity_link(link_id: uuid.UUID, db: DBSession) -> IdentityLinkRead:
    return IdentityLinkRead.model_validate(beneficiary_crud.get_identity_link(db, link_id))
