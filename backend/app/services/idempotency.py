"""Transactional online Idempotency-Key enforcement backed by IdempotencyRecord."""

from collections.abc import Callable
from datetime import timedelta
import hashlib
import json
import re
from typing import Any

from fastapi.responses import JSONResponse
from pydantic import BaseModel, TypeAdapter
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import BadRequestError, ConflictError
from app.database.base import ensure_aware, utc_now
from app.models.audit import IdempotencyRecord

_IDEMPOTENCY_KEY_RE = re.compile(r"^[\x21-\x7e]{1,128}$")


def validate_idempotency_key(raw_key: str | None) -> str | None:
    """Validate optional Idempotency-Key header format (1..128 visible ASCII chars)."""
    if raw_key is None:
        return None
    if not _IDEMPOTENCY_KEY_RE.fullmatch(raw_key):
        raise BadRequestError(
            code="INVALID_IDEMPOTENCY_KEY",
            detail="Idempotency-Key must be 1 to 128 visible ASCII characters",
        )
    return raw_key


def compute_request_digest(payload: Any) -> str:
    """Compute a deterministic SHA-256 digest of a canonical JSON request representation."""
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _serialize_response_body(result: Any, response_model: Any | None) -> Any:
    if response_model is None:
        if isinstance(result, BaseModel):
            return result.model_dump(mode="json")
        return result
    adapter = TypeAdapter(response_model)
    validated = adapter.validate_python(result, from_attributes=True)
    return adapter.dump_python(validated, mode="json")


def _check_existing_record(
    existing: IdempotencyRecord,
    digest: str,
) -> JSONResponse | None:
    if existing.request_digest != digest:
        raise ConflictError(
            code="IDEMPOTENCY_KEY_CONFLICT",
            detail="Idempotency-Key has already been used with a different request payload",
        )
    if existing.response_status > 0:
        return JSONResponse(
            status_code=existing.response_status,
            content=existing.response_body,
        )
    return None


def execute_idempotent(
    db: Session,
    *,
    principal_scope: str,
    action: str,
    idempotency_key: str | None,
    request_payload: Any,
    status_code: int,
    response_model: Any | None,
    fn: Callable[[], Any],
) -> Any:
    """Execute a mutating domain command with claim-first transactional idempotency.

    Must be invoked *after* authentication and authorization checks so unauthorized
    principals cannot replay or probe another principal's idempotency records.
    """
    key = validate_idempotency_key(idempotency_key)
    if key is None:
        result = fn()
        if response_model is not None:
            return TypeAdapter(response_model).validate_python(result, from_attributes=True)
        return result

    now = utc_now()
    digest = compute_request_digest(request_payload)

    existing = db.scalars(
        select(IdempotencyRecord).where(
            IdempotencyRecord.principal_scope == principal_scope,
            IdempotencyRecord.action == action,
            IdempotencyRecord.idempotency_key == key,
        )
    ).first()
    if existing is not None:
        if existing.expires_at is not None and ensure_aware(existing.expires_at) <= now:
            db.delete(existing)
            db.commit()
            existing = None
        else:
            replay = _check_existing_record(existing, digest)
            if replay is not None:
                return replay
            raise ConflictError(
                code="IDEMPOTENCY_IN_PROGRESS",
                detail="A concurrent request with this Idempotency-Key is currently in progress",
                retryable=True,
            )

    claim = IdempotencyRecord(
        principal_scope=principal_scope,
        action=action,
        idempotency_key=key,
        request_digest=digest,
        response_status=0,
        response_body=None,
        expires_at=now + timedelta(hours=settings.IDEMPOTENCY_TTL_HOURS),
    )

    try:
        db.add(claim)
        db.flush()
    except IntegrityError:
        db.rollback()
        winner = db.scalars(
            select(IdempotencyRecord).where(
                IdempotencyRecord.principal_scope == principal_scope,
                IdempotencyRecord.action == action,
                IdempotencyRecord.idempotency_key == key,
            )
        ).first()
        if winner is None:
            raise ConflictError(
                code="IDEMPOTENCY_IN_PROGRESS",
                detail="Concurrent idempotent request could not be resolved; retry",
                retryable=True,
            )
        replay = _check_existing_record(winner, digest)
        if replay is not None:
            return replay
        raise ConflictError(
            code="IDEMPOTENCY_IN_PROGRESS",
            detail="A concurrent request with this Idempotency-Key is currently in progress",
            retryable=True,
        )

    prev_defer = db.info.get("defer_commit")
    db.info["defer_commit"] = True
    try:
        result = fn()
        body_json = _serialize_response_body(result, response_model)
        claim.response_status = status_code
        claim.response_body = body_json
        db.flush()
        db.commit()
        return JSONResponse(status_code=status_code, content=body_json)
    except Exception:
        db.rollback()
        raise
    finally:
        if prev_defer is None:
            db.info.pop("defer_commit", None)
        else:
            db.info["defer_commit"] = prev_defer
