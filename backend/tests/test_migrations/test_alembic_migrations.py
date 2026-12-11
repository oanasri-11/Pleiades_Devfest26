"""Alembic migration chain, schema parity, and data-preservation guard tests."""

from pathlib import Path

from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
import pytest
from sqlalchemy import inspect, text

from app.core.config import settings
from app.database import Base, create_configured_engine
import app.models  # noqa: F401

BACKEND_DIR = Path(__file__).resolve().parents[2]


def _make_alembic_config(db_url: str) -> Config:
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    cfg.set_main_option("sqlalchemy.url", db_url)
    return cfg


def test_alembic_full_upgrade_schema_parity_and_data_guard(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    mig_db = tmp_path / "test_migrations.db"
    db_url = f"sqlite:///{mig_db.as_posix()}"
    monkeypatch.setattr(settings, "DATABASE_URL", db_url)
    cfg = _make_alembic_config(db_url)

    # Upgrade from empty base -> d7878b99467c -> 88997b7f002b -> 91c875e78ce5 (head)
    command.upgrade(cfg, "head")

    engine = create_configured_engine(db_url)
    try:
        inspector = inspect(engine)
        table_names = set(inspector.get_table_names())
        assert "alembic_version" in table_names
        assert set(Base.metadata.tables.keys()).issubset(table_names)

        # Verify zero schema drift against current SQLAlchemy ORM metadata
        with engine.connect() as conn:
            ver = conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
            assert ver == "9713fc913dd9"

            mc = MigrationContext.configure(conn)
            diffs = compare_metadata(mc, Base.metadata)
            assert diffs == [], f"Unexpected Alembic schema drift: {diffs}"

        # Verify key constraints on migrated tables
        transfer_fks = {fk["referred_table"] for fk in inspector.get_foreign_keys("transfers")}
        assert {"organizations", "stock_locations"}.issubset(transfer_fks)
        assert "user_sessions" in table_names
        ben_fks = {fk["referred_table"] for fk in inspector.get_foreign_keys("beneficiaries")}
        assert {"organizations", "users"}.issubset(ben_fks)
    finally:
        engine.dispose()

    # Empty downgrade -> upgrade round-trip succeeds cleanly
    command.downgrade(cfg, "d7878b99467c")
    command.upgrade(cfg, "head")

    # Data-preservation guard: inserting a row aborts destructive downgrade to d7878b99467c
    engine = create_configured_engine(db_url)
    try:
        with engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO roles (id, name, created_at, updated_at) "
                    "VALUES ('00000000000040008000000000000001', 'guard_test', '2026-12-11T00:00:00Z', '2026-12-11T00:00:00Z')"
                )
            )
    finally:
        engine.dispose()

    with pytest.raises(RuntimeError, match="Refusing destructive schema transition"):
        command.downgrade(cfg, "d7878b99467c")
