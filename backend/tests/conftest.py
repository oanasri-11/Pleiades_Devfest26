"""Shared pytest fixtures for GAITH backend tests with isolated per-test SQLite databases."""

from collections.abc import Generator
import hashlib
from pathlib import Path
import sys

from fastapi.testclient import TestClient
import pytest
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.database import Base, create_configured_engine, get_db  # noqa: E402
import app.models  # noqa: E402, F401
from app.main import app  # noqa: E402


def _sha256_file(path: Path) -> str | None:
    if not path.exists():
        return None
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


@pytest.fixture(scope="session", autouse=True)
def verify_dev_database_untouched() -> Generator[None, None, None]:
    """Ensure the development database backend/gaith.db is never modified by tests."""
    dev_db = BACKEND_DIR / "gaith.db"
    before = _sha256_file(dev_db)
    yield
    after = _sha256_file(dev_db)
    assert before == after, "Development database backend/gaith.db was modified during tests!"


@pytest.fixture()
def db_engine(tmp_path: Path) -> Generator[Engine, None, None]:
    """Create an isolated temporary SQLite engine with all ORM tables and FK enforcement."""
    db_file = tmp_path / "test_gaith.db"
    engine = create_configured_engine(f"sqlite:///{db_file.as_posix()}")
    Base.metadata.create_all(bind=engine)
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture()
def db_session(db_engine: Engine) -> Generator[Session, None, None]:
    """Provide an isolated SQLAlchemy session bound to the per-test temporary database."""
    TestingSession = sessionmaker(
        bind=db_engine,
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,
    )
    session = TestingSession()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def client(db_engine: Engine) -> Generator[TestClient, None, None]:
    """Provide a FastAPI TestClient overriding get_db with the isolated per-test database."""
    TestingSession = sessionmaker(
        bind=db_engine,
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,
    )

    def _override_get_db() -> Generator[Session, None, None]:
        db = TestingSession()
        try:
            yield db
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
