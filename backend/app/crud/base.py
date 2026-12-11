"""Shared synchronous SQLAlchemy CRUD helpers, transaction context, and keyset pagination."""

import base64
from collections.abc import Generator
from contextlib import contextmanager
import re
from typing import Any, TypeVar
import uuid

from sqlalchemy import Select, inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import InstrumentedAttribute, Session
from sqlalchemy.sql.sqltypes import LargeBinary, Uuid

from app.core.errors import (
    BusinessRuleError,
    ConflictError,
    InvalidCursorError,
    NotFoundError,
    StaleVersionError,
)
from app.database.base import Base

ModelT = TypeVar("ModelT", bound=Base)


@contextmanager
def transaction(db: Session) -> Generator[None, None, None]:
    """Commit the active session transaction or flush when deferred by outer idempotency."""
    defer = bool(db.info.get("defer_commit"))
    try:
        yield
        if defer:
            db.flush()
        else:
            db.commit()
    except IntegrityError as exc:
        if not defer:
            db.rollback()
        raise ConflictError(
            code="CONSTRAINT_VIOLATION",
            detail="Operation violates a database uniqueness or foreign-key constraint",
        ) from exc
    except Exception:
        if not defer:
            db.rollback()
        raise


def _encode_cursor(raw_pk: Any) -> str:
    if isinstance(raw_pk, (bytes, bytearray)):
        text = bytes(raw_pk).hex()
    else:
        text = str(raw_pk)
    return base64.urlsafe_b64encode(text.encode("utf-8")).rstrip(b"=").decode("ascii")


_CURSOR_B64URL_RE = re.compile(r"^[A-Za-z0-9_-]+={0,2}$")


def _decode_cursor(cursor: str, pk_col: InstrumentedAttribute[Any]) -> Any:
    if not cursor or not _CURSOR_B64URL_RE.fullmatch(cursor) or len(cursor.rstrip("=")) % 4 == 1:
        raise InvalidCursorError()
    try:
        padded = cursor + "=" * (-len(cursor) % 4)
        raw_str = base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8")
    except Exception as exc:
        raise InvalidCursorError() from exc

    if not raw_str:
        raise InvalidCursorError()

    col_type = pk_col.type
    if isinstance(col_type, Uuid):
        try:
            return uuid.UUID(raw_str)
        except ValueError as exc:
            raise InvalidCursorError() from exc
    if isinstance(col_type, LargeBinary):
        try:
            raw_bytes = bytes.fromhex(raw_str)
        except ValueError as exc:
            raise InvalidCursorError() from exc
        if not raw_bytes or (col_type.length is not None and len(raw_bytes) != col_type.length):
            raise InvalidCursorError()
        return raw_bytes
    return raw_str


def get_or_404(
    db: Session,
    model: type[ModelT],
    pk: Any,
    entity_name: str | None = None,
) -> ModelT:
    """Fetch an ORM instance by primary key or raise 404 NotFoundError."""
    obj = db.get(model, pk)
    if obj is None:
        raise NotFoundError(entity_name or model.__name__)
    return obj


def paginate(
    db: Session,
    stmt: Select[tuple[ModelT]],
    pk_col: InstrumentedAttribute[Any],
    *,
    cursor: str | None = None,
    limit: int = 50,
) -> tuple[list[ModelT], str | None]:
    """Execute deterministic keyset pagination ordered by primary key."""
    if cursor is not None:
        decoded_pk = _decode_cursor(cursor, pk_col)
        stmt = stmt.where(pk_col > decoded_pk)
    stmt = stmt.order_by(pk_col.asc()).limit(limit + 1)
    rows = list(db.scalars(stmt).all())
    if len(rows) > limit:
        page_rows = rows[:limit]
        last_pk = getattr(page_rows[-1], pk_col.key)
        return page_rows, _encode_cursor(last_pk)
    return rows, None


def check_version(obj: Any, expected_version: int) -> None:
    """Enforce optimistic row_version check and increment row_version."""
    if obj.row_version != expected_version:
        raise StaleVersionError()
    obj.row_version += 1


def apply_update(obj: Any, data: dict[str, Any]) -> None:
    """Apply partial updates while guarding against nulling non-nullable columns."""
    mapper = inspect(type(obj))
    columns = mapper.columns
    for key, value in data.items():
        if key in columns and value is None and not columns[key].nullable:
            raise BusinessRuleError(
                code="NULL_NOT_ALLOWED",
                detail=f"Field '{key}' cannot be null",
            )
        setattr(obj, key, value)


def create_record(
    db: Session,
    model: type[ModelT],
    data: dict[str, Any],
) -> ModelT:
    """Create and persist a single ORM record in a transaction."""
    obj = model(**data)
    with transaction(db):
        db.add(obj)
    db.refresh(obj)
    return obj


def update_record(
    db: Session,
    obj: ModelT,
    data: dict[str, Any],
    *,
    expected_version: int | None = None,
) -> ModelT:
    """Apply a partial update (with optional version check) and persist in a transaction."""
    with transaction(db):
        if expected_version is not None:
            check_version(obj, expected_version)
        apply_update(obj, data)
    db.refresh(obj)
    return obj


def delete_record(db: Session, obj: Any) -> None:
    """Hard-delete a record inside a transaction, mapping FK conflicts to 409."""
    with transaction(db):
        db.delete(obj)
