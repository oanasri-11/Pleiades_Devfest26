"""Password hashing and opaque token utilities."""

import hashlib
import hmac
import secrets

import bcrypt

from app.core.errors import BusinessRuleError

MAX_BCRYPT_PASSWORD_BYTES = 72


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


def generate_token() -> str:
    """Generate a high-entropy URL-safe opaque token."""
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    """Compute the SHA-256 hex digest of an opaque bearer or management token."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def tokens_match(token: str, digest: str) -> bool:
    """Constant-time comparison between a raw token and a stored SHA-256 hex digest."""
    return hmac.compare_digest(hash_token(token), digest)
