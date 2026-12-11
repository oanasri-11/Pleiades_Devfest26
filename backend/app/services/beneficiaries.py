"""Transactional service commands for Beneficiary duplicate matching and IdentityLink creation."""

import uuid

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.errors import BusinessRuleError, ConflictError
from app.crud.base import get_or_404, transaction
from app.models.beneficiary import Beneficiary, IdentityLink
from app.models.enums import IdentityLinkType
from app.schemas.beneficiary import DuplicateCandidateRead, IdentityLinkCreate
from app.services.audit import record_audit


def duplicate_candidates(db: Session, beneficiary_id: uuid.UUID) -> list[DuplicateCandidateRead]:
    """Return restricted duplicate candidate IDs and match reasons without exposing PII."""
    target = get_or_404(db, Beneficiary, beneficiary_id, "Beneficiary")
    if target.normalized_name is None and target.normalized_phone is None:
        return []

    match_clauses = []
    if target.normalized_name is not None:
        match_clauses.append(Beneficiary.normalized_name == target.normalized_name)
    if target.normalized_phone is not None:
        match_clauses.append(Beneficiary.normalized_phone == target.normalized_phone)

    stmt = (
        select(Beneficiary)
        .where(
            Beneficiary.is_active.is_(True),
            Beneficiary.id != beneficiary_id,
            or_(*match_clauses),
        )
        .order_by(Beneficiary.id.asc())
        .limit(20)
    )
    if target.region_id is not None:
        stmt = stmt.where(Beneficiary.region_id == target.region_id)
    if target.organization_id is not None:
        stmt = stmt.where(Beneficiary.organization_id == target.organization_id)

    candidates = list(db.scalars(stmt).all())
    results: list[DuplicateCandidateRead] = []
    for candidate in candidates:
        reasons: list[str] = []
        if target.normalized_name is not None and candidate.normalized_name == target.normalized_name:
            reasons.append("normalized_name")
        if target.normalized_phone is not None and candidate.normalized_phone == target.normalized_phone:
            reasons.append("normalized_phone")
        results.append(DuplicateCandidateRead(beneficiary_id=candidate.id, match_reasons=reasons))
    return results


def create_identity_link(
    db: Session,
    payload: IdentityLinkCreate,
    *,
    reviewer_user_id: uuid.UUID | None = None,
) -> IdentityLink:
    """Record an audited candidate, link, merge, or reversal without altering beneficiary rows."""
    with transaction(db):
        src = get_or_404(db, Beneficiary, payload.source_beneficiary_id, "SourceBeneficiary")
        get_or_404(db, Beneficiary, payload.target_beneficiary_id, "TargetBeneficiary")

        if payload.link_type == IdentityLinkType.REVERSAL:
            if payload.reverses_link_id is None:
                raise BusinessRuleError(
                    code="REVERSAL_TARGET_REQUIRED",
                    detail="reverses_link_id is required when link_type is 'reversal'",
                )
            prior_link = get_or_404(db, IdentityLink, payload.reverses_link_id, "IdentityLink")
            if prior_link.link_type == IdentityLinkType.REVERSAL:
                raise BusinessRuleError(
                    code="INVALID_REVERSAL",
                    detail="Cannot reverse another reversal link",
                )
            existing_reversal = db.scalars(
                select(IdentityLink).where(
                    IdentityLink.reverses_link_id == payload.reverses_link_id
                )
            ).first()
            if existing_reversal is not None:
                raise ConflictError(
                    code="ALREADY_REVERSED",
                    detail="Target identity link has already been reversed",
                )

        link = IdentityLink(
            **payload.model_dump(),
            reviewer_user_id=reviewer_user_id,
        )
        db.add(link)
        db.flush()
        record_audit(
            db,
            action="identity_link.create",
            change_code=f"IDENTITY_LINK_{payload.link_type.value.upper()}",
            entity_domain="beneficiary",
            entity_id=link.id,
            reason=payload.reason,
            organization_id=src.organization_id,
            actor_user_id=reviewer_user_id,
        )
    db.refresh(link)
    return link
