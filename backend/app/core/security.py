"""Password hashing, opaque token utilities, and pinned HS256 JWT helpers."""

from dataclasses import dataclass
from datetime import datetime, timedelta
import hashlib
import hmac
import secrets
import uuid

import bcrypt
from jose import JWTError, jwt

from app.core.config import settings
from app.core.errors import BusinessRuleError, UnauthorizedError
from app.database.base import ensure_aware, utc_now

MAX_BCRYPT_PASSWORD_BYTES = 72
PINNED_JWT_ALGORITHM = "HS256"

# Runtime-only bcrypt hash used to equalize timing when a login email does not exist.
_DUMMY_BCRYPT_HASH = bcrypt.hashpw(b"gaith-timing-guard", bcrypt.gensalt()).decode("ascii")


@dataclass(frozen=True, slots=True)
class AccessTokenClaims:
    """Validated identity and session claims extracted from an access JWT."""

    user_id: uuid.UUID
    session_id: uuid.UUID
    expires_at: datetime


def hash_password(password: str) -> str:
    """Hash a password using bcrypt, enforcing bcrypt's 72-byte UTF-8 ceiling."""
    raw = password.encode("utf-8")
    if len(raw) > MAX_BCRYPT_PASSWORD_BYTES:
        raise BusinessRuleError(
            code="PASSWORD_TOO_LONG",
            detail="Password must not exceed 72 UTF-8 bytes",
        )
    hashed = bcrypt.hashpw(raw, bcrypt.gensalt())
    return hashed.decode("ascii")


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a plaintext password against a stored bcrypt hash."""
    raw = password.encode("utf-8")
    if len(raw) > MAX_BCRYPT_PASSWORD_BYTES:
        return False
    try:
        return bcrypt.checkpw(raw, password_hash.encode("ascii"))
    except ValueError:
        return False


def verify_password_constant_time(password: str, password_hash: str | None) -> bool:
    """Verify password with a dummy bcrypt comparison when password_hash is absent."""
    target_hash = password_hash if password_hash else _DUMMY_BCRYPT_HASH
    matched = verify_password(password, target_hash)
    return bool(password_hash) and matched


def generate_token() -> str:
    """Generate a high-entropy URL-safe opaque token."""
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    """Compute the SHA-256 hex digest of an opaque bearer or management token."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def tokens_match(token: str, digest: str) -> bool:
    """Constant-time comparison between a raw token and a stored SHA-256 hex digest."""
    return hmac.compare_digest(hash_token(token), digest)


def create_access_token(
    *,
    user_id: uuid.UUID,
    session_id: uuid.UUID,
    expires_at: datetime | None = None,
) -> tuple[str, datetime]:
    """Sign a pinned-HS256 JWT bound to a persisted UserSession identifier."""
    if settings.AUTH_JWT_ALGORITHM != PINNED_JWT_ALGORITHM:
        raise RuntimeError(f"Unsupported JWT algorithm configured: {settings.AUTH_JWT_ALGORITHM}")
    now = utc_now()
    exp = ensure_aware(expires_at) if expires_at is not None else now + timedelta(
        minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES
    )
    claims = {
        "sub": str(user_id),
        "jti": str(session_id),
        "iss": settings.AUTH_JWT_ISSUER,
        "aud": settings.AUTH_JWT_AUDIENCE,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    token = jwt.encode(claims, settings.jwt_signing_key, algorithm=PINNED_JWT_ALGORITHM)
    return token, exp


def decode_access_token(token: str) -> AccessTokenClaims:
    """Validate JWT header, signature, issuer, audience, expiration, subject, and session ID."""
    if not token or token.count(".") != 2:
        raise UnauthorizedError(code="INVALID_TOKEN", detail="Invalid or expired authentication token")
    try:
        header = jwt.get_unverified_header(token)
        if header.get("alg") != PINNED_JWT_ALGORITHM:
            raise UnauthorizedError(
                code="INVALID_TOKEN",
                detail="Invalid or expired authentication token",
            )
        payload = jwt.decode(
            token,
            settings.jwt_signing_key,
            algorithms=[PINNED_JWT_ALGORITHM],
            issuer=settings.AUTH_JWT_ISSUER,
            audience=settings.AUTH_JWT_AUDIENCE,
            options={
                "verify_signature": True,
                "verify_exp": True,
                "verify_aud": True,
                "verify_iss": True,
                "require_exp": True,
                "require_sub": True,
                "require_jti": True,
            },
        )
        user_id = uuid.UUID(str(payload["sub"]))
        session_id = uuid.UUID(str(payload["jti"]))
        exp_ts = payload["exp"]
        expires_at = datetime.fromtimestamp(float(exp_ts), tz=utc_now().tzinfo)
    except UnauthorizedError:
        raise
    except (JWTError, ValueError, TypeError, KeyError) as exc:
        raise UnauthorizedError(
            code="INVALID_TOKEN",
            detail="Invalid or expired authentication token",
        ) from exc

    return AccessTokenClaims(
        user_id=user_id,
        session_id=session_id,
        expires_at=ensure_aware(expires_at),
    )
