"""Application settings loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
import secrets

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
_EPHEMERAL_NON_PROD_AUTH_SECRET = secrets.token_urlsafe(48)


class Settings(BaseSettings):
    """Centralized configuration for the GAITH backend."""

    APP_NAME: str = "GAITH"
    ENVIRONMENT: str = "development"
    DEBUG: bool = False

    DATABASE_URL: str = "sqlite:///./gaith.db"
    TEST_DATABASE_URL: str | None = None
    SQL_ECHO: bool = False

    API_V1_PREFIX: str = "/api/v1"
    DEFAULT_PAGE_SIZE: int = 50
    MAX_PAGE_SIZE: int = 100
    PLEDGE_EXPIRY_HOURS: int = 72
    PUBLIC_MIN_BUCKET_UNITS: int = 10
    PUBLIC_MIN_COUNT: int = 5

    # Authentication & session security
    AUTH_SECRET_KEY: str | None = None
    AUTH_JWT_ALGORITHM: str = "HS256"
    AUTH_JWT_ISSUER: str = "gaith-api"
    AUTH_JWT_AUDIENCE: str = "gaith-online"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    IDEMPOTENCY_TTL_HOURS: int = 24

    model_config = SettingsConfigDict(
        env_file=(str(BACKEND_DIR / ".env"), ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=True,
    )

    @property
    def resolved_database_url(self) -> str:
        """Resolve relative SQLite paths against the backend directory.

        This keeps `sqlite:///./gaith.db` pointing to `backend/gaith.db`
        regardless of the current working directory.
        """
        prefix = "sqlite:///./"
        if self.DATABASE_URL.startswith(prefix):
            relative_path = self.DATABASE_URL[len(prefix) :]
            db_path = (BACKEND_DIR / relative_path).resolve()
            return f"sqlite:///{db_path.as_posix()}"
        return self.DATABASE_URL

    @property
    def is_sqlite(self) -> bool:
        """Return True when the configured database engine is SQLite."""
        return self.resolved_database_url.startswith("sqlite")

    @property
    def jwt_signing_key(self) -> str:
        """Return the configured JWT HMAC secret, enforcing non-empty high-entropy configuration."""
        if self.AUTH_SECRET_KEY is not None:
            key = self.AUTH_SECRET_KEY.strip()
            if len(key) < 32:
                raise RuntimeError("AUTH_SECRET_KEY must be at least 32 characters")
            return key
        if self.ENVIRONMENT.strip().lower() == "production":
            raise RuntimeError("AUTH_SECRET_KEY (>= 32 chars) must be set in production")
        return _EPHEMERAL_NON_PROD_AUTH_SECRET


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()


settings = get_settings()
