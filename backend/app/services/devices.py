"""Transactional service commands for device credential revocation."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError
from app.crud.base import transaction
from app.database.base import utc_now
from app.models.device import DeviceCredential
from app.schemas.device import DeviceCredentialRevoke
from app.services.audit import record_audit


def revoke_credential(
    db: Session,
    credential_id: uuid.UUID,
    payload: DeviceCredentialRevoke,
) -> DeviceCredential:
    """Revoke an active device credential."""
    with transaction(db):
        cred = db.scalars(
            select(DeviceCredential)
            .where(DeviceCredential.id == credential_id)
            .with_for_update()
        ).first()
        if cred is None:
            raise NotFoundError("DeviceCredential")
        if cred.is_revoked:
            raise ConflictError(
                code="ALREADY_REVOKED",
                detail="Device credential is already revoked",
            )
        cred.is_revoked = True
        cred.revoked_at = payload.revoked_at or utc_now()
        cred.revocation_reason = payload.revocation_reason
        record_audit(
            db,
            action="device_credential.revoke",
            change_code="DEVICE_CREDENTIAL_REVOKED",
            entity_domain="device",
            entity_id=cred.id,
            reason=payload.revocation_reason,
            organization_id=cred.organization_id,
        )
    db.refresh(cred)
    return cred
