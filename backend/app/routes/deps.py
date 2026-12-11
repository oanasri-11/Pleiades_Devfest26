"""Shared FastAPI route dependencies, authentication guards, and pagination helpers."""

import hmac
from typing import Annotated, Any, TypeVar

from fastapi import Depends, Header, Query
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.authz import AuthContext
from app.core.config import settings
from app.core.errors import UnauthorizedError
from app.core.security import decode_access_token, hash_token
from app.database import get_db
from app.database.base import ensure_aware, utc_now
from app.models.identity import User, UserSession
from app.schemas.common import Page

SchemaT = TypeVar("SchemaT", bound=BaseModel)

# Authentication uses Authorization: Bearer <JWT> exclusively (never ambient cookies),
# so conventional browser CSRF tokens are not applicable to this transport.
_bearer_scheme = HTTPBearer(auto_error=False)


class PageParams:
    """Standard keyset pagination query parameters."""

    def __init__(
        self,
        cursor: str | None = Query(default=None),
        limit: int = Query(
            default=settings.DEFAULT_PAGE_SIZE,
            ge=1,
            le=settings.MAX_PAGE_SIZE,
        ),
    ) -> None:
        self.cursor = cursor
        self.limit = limit


DBSession = Annotated[Session, Depends(get_db)]
Pagination = Annotated[PageParams, Depends()]
IdempotencyKey = Annotated[str | None, Header(alias="Idempotency-Key")]


def _authenticate_bearer(db: Session, credentials: HTTPAuthorizationCredentials | None) -> tuple[UserSession, User]:
    if credentials is None or credentials.scheme.lower() != "bearer" or not credentials.credentials:
        raise UnauthorizedError(
            code="UNAUTHORIZED",
            detail="Authentication credentials were not provided",
        )
    raw_token = credentials.credentials
    claims = decode_access_token(raw_token)
    session_row = db.get(UserSession, claims.session_id)
    now = utc_now()
    if (
        session_row is None
        or session_row.user_id != claims.user_id
        or session_row.revoked_at is not None
        or ensure_aware(session_row.expires_at) <= now
        or not hmac.compare_digest(session_row.token_digest, hash_token(raw_token))
    ):
        raise UnauthorizedError(
            code="INVALID_TOKEN",
            detail="Authentication session is invalid, expired, or revoked",
        )
    user = db.get(User, session_row.user_id)
    if user is None or not user.is_active:
        raise UnauthorizedError(
            code="INVALID_TOKEN",
            detail="Authenticated account is inactive or unavailable",
        )
    db.info["actor_user_id"] = user.id
    return session_row, user


def get_current_session(
    db: DBSession,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
) -> UserSession:
    """Validate Bearer JWT against persisted UserSession and return the active session."""
    session_row, _user = _authenticate_bearer(db, credentials)
    return session_row


def get_current_user(
    db: DBSession,
    session: UserSession = Depends(get_current_session),
) -> User:
    """Return the active User owning the validated session."""
    user = db.get(User, session.user_id)
    if user is None or not user.is_active:
        raise UnauthorizedError(
            code="INVALID_TOKEN",
            detail="Authenticated account is inactive or unavailable",
        )
    return user


def require_authenticated_user(
    user: User = Depends(get_current_user),
) -> User:
    """Explicit alias requiring an active, authenticated human user."""
    return user


def get_auth_context(
    db: DBSession,
    session: UserSession = Depends(get_current_session),
) -> AuthContext:
    """Load the authenticated user's roles, active memberships, grants, and assignments."""
    user = db.get(User, session.user_id)
    if user is None or not user.is_active:
        raise UnauthorizedError(
            code="INVALID_TOKEN",
            detail="Authenticated account is inactive or unavailable",
        )
    return AuthContext.load(db, user=user, session=session)


def get_optional_auth_context(
    db: DBSession,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
) -> AuthContext | None:
    """Authenticate when a Bearer header is supplied on hybrid endpoints; allow None otherwise."""
    if credentials is None:
        return None
    session_row, user = _authenticate_bearer(db, credentials)
    return AuthContext.load(db, user=user, session=session_row)


CurrentSession = Annotated[UserSession, Depends(get_current_session)]
CurrentUser = Annotated[User, Depends(get_current_user)]
AuthenticatedUser = Annotated[User, Depends(require_authenticated_user)]
CurrentAuth = Annotated[AuthContext, Depends(get_auth_context)]
OptionalAuth = Annotated[AuthContext | None, Depends(get_optional_auth_context)]


def build_page(
    items: list[Any],
    next_cursor: str | None,
    schema_cls: type[SchemaT],
) -> Page[SchemaT]:
    """Validate ORM items into a typed Page response."""
    return Page(
        items=[schema_cls.model_validate(item) for item in items],
        next_cursor=next_cursor,
    )
