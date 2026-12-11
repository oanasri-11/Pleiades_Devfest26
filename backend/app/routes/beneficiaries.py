"""Beneficiary and identity-link routes (summary non-restricted and restricted views)."""

import uuid

from fastapi import APIRouter, status
from sqlalchemy import and_, or_
from sqlalchemy.orm import aliased

from app.core.authz import (
    ORG_ASSESS_WRITE_ROLES,
    ORG_CASE_READ_ROLES,
    ORG_OPS_WRITE_ROLES,
    WRITE_GRANT_PERMISSIONS,
    AuthContext,
)
from app.core.errors import ForbiddenError, NotFoundError
from app.crud import beneficiary as beneficiary_crud
from app.crud.base import transaction
from app.models.beneficiary import Beneficiary, IdentityLink
from app.models.enums import BeneficiaryType, IdentityLinkType, ScopeResourceType
from app.routes.deps import CurrentAuth, DBSession, IdempotencyKey, Pagination, build_page
from app.schemas.beneficiary import (
    BeneficiaryCreate,
    BeneficiaryRestrictedRead,
    BeneficiarySummaryRead,
    BeneficiaryUpdate,
    DuplicateCandidateRead,
    IdentityLinkCreate,
    IdentityLinkRead,
)
from app.schemas.common import Page
from app.services import beneficiaries as beneficiary_service
from app.services.audit import record_audit
from app.services.idempotency import execute_idempotent

router = APIRouter(tags=["beneficiaries"])


def _beneficiary_list_filter(auth: AuthContext):
    org_ids = auth.org_ids(ORG_CASE_READ_ROLES) | auth.grant_ids(ScopeResourceType.ORGANIZATION)
    grant_reg_ids = auth.granted_regions()
    clauses = []
    if org_ids:
        clauses.append(Beneficiary.organization_id.in_(org_ids))
    if grant_reg_ids:
        clauses.append(Beneficiary.region_id.in_(grant_reg_ids))
    return or_(*clauses) if clauses else Beneficiary.id.is_(None)


@router.post(
    "/beneficiaries",
    response_model=BeneficiarySummaryRead,
    status_code=status.HTTP_201_CREATED,
)
def create_beneficiary(
    payload: BeneficiaryCreate,
    db: DBSession,
    auth: CurrentAuth,
    idempotency_key: IdempotencyKey = None,
):
    target_org_id = auth.resolve_target_organization_id(
        payload.organization_id,
        roles=ORG_ASSESS_WRITE_ROLES,
        region_id=payload.region_id,
    )
    if payload.household_id is not None:
        household = beneficiary_crud.get_beneficiary(db, payload.household_id)
        if not auth.can_read_beneficiary(household) or household.organization_id != target_org_id:
            raise NotFoundError("Household")
    return execute_idempotent(
        db,
        principal_scope=f"user:{auth.user.id}",
        action="POST /beneficiaries",
        idempotency_key=idempotency_key,
        request_payload=payload.model_dump(mode="json"),
        status_code=status.HTTP_201_CREATED,
        response_model=BeneficiarySummaryRead,
        fn=lambda: beneficiary_crud.create_beneficiary(
            db,
            payload,
            organization_id=target_org_id,
            created_by_user_id=auth.user.id,
        ),
    )


@router.get("/beneficiaries", response_model=Page[BeneficiarySummaryRead])
def list_beneficiaries(
    db: DBSession,
    page: Pagination,
    auth: CurrentAuth,
    beneficiary_type: BeneficiaryType | None = None,
    region_id: uuid.UUID | None = None,
    is_active: bool | None = None,
) -> Page[BeneficiarySummaryRead]:
    auth.require_any_operational_role(
        ORG_CASE_READ_ROLES,
        grant_types=(ScopeResourceType.ORGANIZATION, ScopeResourceType.REGION),
        detail="Operational case role required to list beneficiaries",
    )
    items, next_cursor = beneficiary_crud.list_beneficiaries(
        db,
        beneficiary_type=beneficiary_type,
        region_id=region_id,
        is_active=is_active,
        extra_filter=_beneficiary_list_filter(auth),
        cursor=page.cursor,
        limit=page.limit,
    )
    return build_page(items, next_cursor, BeneficiarySummaryRead)


@router.get("/beneficiaries/{beneficiary_id}", response_model=BeneficiarySummaryRead)
def get_beneficiary(
    beneficiary_id: uuid.UUID,
    db: DBSession,
    auth: CurrentAuth,
) -> BeneficiarySummaryRead:
    ben = beneficiary_crud.get_beneficiary(db, beneficiary_id)
    if not auth.can_read_beneficiary(ben):
        raise NotFoundError("Beneficiary")
    return BeneficiarySummaryRead.model_validate(ben)


@router.get("/beneficiaries/{beneficiary_id}/restricted", response_model=BeneficiaryRestrictedRead)
def get_beneficiary_restricted(
    beneficiary_id: uuid.UUID,
    db: DBSession,
    auth: CurrentAuth,
) -> BeneficiaryRestrictedRead:
    ben = beneficiary_crud.get_beneficiary(db, beneficiary_id)
    if not auth.can_read_beneficiary(ben):
        if auth.is_platform_admin:
            raise ForbiddenError(
                "Separate purpose-scope grant required to view restricted beneficiary identity details"
            )
        raise NotFoundError("Beneficiary")
    if not auth.can_read_restricted_beneficiary(ben):
        raise ForbiddenError("Restricted case permission or read_restricted grant required")
    result = BeneficiaryRestrictedRead.model_validate(ben)
    with transaction(db):
        record_audit(
            db,
            action="beneficiary.read_restricted",
            change_code="RESTRICTED_BENEFICIARY_READ",
            entity_domain="beneficiary",
            entity_id=ben.id,
            organization_id=ben.organization_id,
            actor_user_id=auth.user.id,
        )
    return result


@router.patch("/beneficiaries/{beneficiary_id}", response_model=BeneficiarySummaryRead)
def update_beneficiary(
    beneficiary_id: uuid.UUID,
    payload: BeneficiaryUpdate,
    db: DBSession,
    auth: CurrentAuth,
    idempotency_key: IdempotencyKey = None,
):
    ben = beneficiary_crud.get_beneficiary(db, beneficiary_id)
    if not auth.can_read_beneficiary(ben):
        raise NotFoundError("Beneficiary")
    if not auth.can_write_beneficiary(ben):
        raise ForbiddenError("Not authorized to update this beneficiary")
    if payload.household_id is not None:
        household = beneficiary_crud.get_beneficiary(db, payload.household_id)
        if (
            not auth.can_read_beneficiary(household)
            or (ben.organization_id is not None and household.organization_id != ben.organization_id)
        ):
            raise NotFoundError("Household")
    return execute_idempotent(
        db,
        principal_scope=f"user:{auth.user.id}",
        action="PATCH /beneficiaries/{id}",
        idempotency_key=idempotency_key,
        request_payload={
            "beneficiary_id": str(beneficiary_id),
            **payload.model_dump(mode="json", exclude_unset=True),
        },
        status_code=status.HTTP_200_OK,
        response_model=BeneficiarySummaryRead,
        fn=lambda: beneficiary_crud.update_beneficiary(db, beneficiary_id, payload),
    )


@router.get(
    "/beneficiaries/{beneficiary_id}/duplicate-candidates",
    response_model=list[DuplicateCandidateRead],
)
def duplicate_candidates(
    beneficiary_id: uuid.UUID,
    db: DBSession,
    auth: CurrentAuth,
) -> list[DuplicateCandidateRead]:
    ben = beneficiary_crud.get_beneficiary(db, beneficiary_id)
    if not auth.can_read_beneficiary(ben):
        raise NotFoundError("Beneficiary")
    if not auth.can_write_beneficiary(ben):
        raise ForbiddenError("Not authorized to inspect beneficiary duplicate candidates")
    return beneficiary_service.duplicate_candidates(db, beneficiary_id)


@router.post(
    "/identity-links",
    response_model=IdentityLinkRead,
    status_code=status.HTTP_201_CREATED,
)
def create_identity_link(
    payload: IdentityLinkCreate,
    db: DBSession,
    auth: CurrentAuth,
    idempotency_key: IdempotencyKey = None,
):
    auth.require_any_operational_role(
        ORG_OPS_WRITE_ROLES,
        grant_types=(ScopeResourceType.ORGANIZATION,),
        grant_permissions=WRITE_GRANT_PERMISSIONS,
        detail="Coordinator or operator role required to create identity links",
    )
    src = beneficiary_crud.get_beneficiary(db, payload.source_beneficiary_id)
    tgt = beneficiary_crud.get_beneficiary(db, payload.target_beneficiary_id)
    if not auth.can_read_beneficiary(src) or not auth.can_read_beneficiary(tgt):
        raise NotFoundError("Beneficiary")
    if not auth.has_org_role(src.organization_id, ORG_OPS_WRITE_ROLES, region_id=src.region_id):
        raise ForbiddenError("Not authorized to link beneficiary records in source organization")
    if not auth.has_org_role(tgt.organization_id, ORG_OPS_WRITE_ROLES, region_id=tgt.region_id):
        raise ForbiddenError("Not authorized to link beneficiary records in target organization")
    return execute_idempotent(
        db,
        principal_scope=f"user:{auth.user.id}",
        action="POST /identity-links",
        idempotency_key=idempotency_key,
        request_payload=payload.model_dump(mode="json"),
        status_code=status.HTTP_201_CREATED,
        response_model=IdentityLinkRead,
        fn=lambda: beneficiary_service.create_identity_link(
            db, payload, reviewer_user_id=auth.user.id
        ),
    )


@router.get("/identity-links", response_model=Page[IdentityLinkRead])
def list_identity_links(
    db: DBSession,
    page: Pagination,
    auth: CurrentAuth,
    beneficiary_id: uuid.UUID | None = None,
    link_type: IdentityLinkType | None = None,
) -> Page[IdentityLinkRead]:
    auth.require_any_operational_role(
        ORG_CASE_READ_ROLES,
        grant_types=(ScopeResourceType.ORGANIZATION, ScopeResourceType.REGION),
        detail="Operational case role required to list identity links",
    )
    org_ids = auth.org_ids(ORG_CASE_READ_ROLES) | auth.grant_ids(ScopeResourceType.ORGANIZATION)
    src_b = aliased(Beneficiary)
    tgt_b = aliased(Beneficiary)
    if org_ids:
        extra_filter = and_(
            IdentityLink.source_beneficiary.has(Beneficiary.organization_id.in_(org_ids)),
            IdentityLink.target_beneficiary.has(Beneficiary.organization_id.in_(org_ids)),
        )
    else:
        extra_filter = IdentityLink.id.is_(None)
    _ = (src_b, tgt_b)
    items, next_cursor = beneficiary_crud.list_identity_links(
        db,
        beneficiary_id=beneficiary_id,
        link_type=link_type,
        extra_filter=extra_filter,
        cursor=page.cursor,
        limit=page.limit,
    )
    return build_page(items, next_cursor, IdentityLinkRead)


@router.get("/identity-links/{link_id}", response_model=IdentityLinkRead)
def get_identity_link(link_id: uuid.UUID, db: DBSession, auth: CurrentAuth) -> IdentityLinkRead:
    link = beneficiary_crud.get_identity_link(db, link_id)
    src = beneficiary_crud.get_beneficiary(db, link.source_beneficiary_id)
    tgt = beneficiary_crud.get_beneficiary(db, link.target_beneficiary_id)
    if not auth.can_read_beneficiary(src) or not auth.can_read_beneficiary(tgt):
        raise NotFoundError("IdentityLink")
    return IdentityLinkRead.model_validate(link)
