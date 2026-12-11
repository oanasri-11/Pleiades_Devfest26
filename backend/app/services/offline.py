"""Transactional service commands for GAITH offline rescue evidence review and conflict decisions."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError
from app.crud.base import transaction
from app.database.base import utc_now
from app.models.enums import ConflictResolutionStatus, VerificationStatus
from app.models.offline import Conflict, RescueEvidence
from app.schemas.offline import ConflictDecision, RescueEvidenceReview
from app.services.audit import record_audit


def review_rescue_evidence(
    db: Session,
    evidence_id: uuid.UUID,
    payload: RescueEvidenceReview,
    *,
    reviewed_by_id: uuid.UUID | None = None,
) -> RescueEvidence:
    """Verify or reject provisionally submitted offline rescue evidence."""
    with transaction(db):
        evidence = db.scalars(
            select(RescueEvidence)
            .where(RescueEvidence.id == evidence_id)
            .with_for_update()
        ).first()
        if evidence is None:
            raise NotFoundError("RescueEvidence")
        if evidence.review_status != VerificationStatus.REPORTED:
            raise ConflictError(
                code="INVALID_STATE",
                detail="Only reported rescue evidence can be reviewed",
            )
        evidence.review_status = payload.review_status
        evidence.reviewed_at = utc_now()
        if reviewed_by_id is not None:
            evidence.reviewed_by_id = reviewed_by_id
        record_audit(
            db,
            action="rescue_evidence.review",
            change_code=f"RESCUE_EVIDENCE_{payload.review_status.value.upper()}",
            entity_domain="offline",
            entity_id=evidence.id,
            actor_user_id=reviewed_by_id,
        )
    db.refresh(evidence)
    return evidence


def decide_conflict(
    db: Session,
    conflict_id: uuid.UUID,
    payload: ConflictDecision,
    *,
    resolved_by_id: uuid.UUID | None = None,
) -> Conflict:
    """Record an explicit human resolution decision on an open or under-review offline conflict."""
    with transaction(db):
        conflict = db.scalars(
            select(Conflict).where(Conflict.id == conflict_id).with_for_update()
        ).first()
        if conflict is None:
            raise NotFoundError("Conflict")
        if conflict.resolution_status not in (
            ConflictResolutionStatus.OPEN,
            ConflictResolutionStatus.UNDER_REVIEW,
        ):
            raise ConflictError(
                code="INVALID_STATE",
                detail=f"Conflict is already finalized ('{conflict.resolution_status.value}')",
            )
        conflict.resolution_status = payload.resolution_status
        conflict.resolution_notes = payload.resolution_notes
        if resolved_by_id is not None:
            conflict.resolved_by_id = resolved_by_id
        if payload.resolution_status != ConflictResolutionStatus.UNDER_REVIEW:
            conflict.resolved_at = utc_now()
        record_audit(
            db,
            action="conflict.decide",
            change_code=f"CONFLICT_{payload.resolution_status.value.upper()}",
            entity_domain="offline",
            entity_id=conflict.id,
            reason=payload.resolution_notes,
            actor_user_id=resolved_by_id,
        )
    db.refresh(conflict)
    return conflict
