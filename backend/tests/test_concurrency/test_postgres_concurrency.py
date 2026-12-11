"""Isolated PostgreSQL row-lock and transaction concurrency tests.

Uses `TEST_DATABASE_URL` when supplied (must be an isolated PostgreSQL database),
or automatically starts a disposable local PostgreSQL cluster in a temporary
directory when `initdb` and `pg_ctl` are installed.
"""

from collections.abc import Generator
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import os
from pathlib import Path
import shutil
import socket
import subprocess
import threading
import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.core.errors import ConflictError
from app.database import Base, create_configured_engine
from app.models import Delivery, IdempotencyRecord, LotBalance, PledgeGroup
from app.models.enums import MissionStatus
from app.schemas.delivery import DeliveryCreate, DeliveryLineCreate
from app.schemas.donation import PublicPledgeCreate
from app.schemas.inventory import AllocationCreate
from app.services import deliveries as delivery_service
from app.services import donations as donation_service
from app.services import idempotency as idempotency_service
from app.services import inventory as inventory_service
from tests.factories import (
    make_collection_point,
    make_incident,
    make_item,
    make_mission,
    make_receipt_and_balance,
    make_region,
    make_stock_location,
    make_user,
    make_verified_need,
    make_verified_org,
)


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


@pytest.fixture(scope="module")
def pg_database_url(tmp_path_factory: pytest.TempPathFactory) -> Generator[str, None, None]:
    """Provide an isolated PostgreSQL URL via TEST_DATABASE_URL or a temporary local cluster."""
    explicit_url = os.getenv("TEST_DATABASE_URL", "").strip()
    if explicit_url:
        if not explicit_url.startswith("postgresql"):
            pytest.skip("TEST_DATABASE_URL must use a postgresql dialect")
        if explicit_url == settings.resolved_database_url:
            raise RuntimeError("TEST_DATABASE_URL must not match configured DATABASE_URL")
        yield explicit_url
        return

    initdb_bin = shutil.which("initdb")
    pg_ctl_bin = shutil.which("pg_ctl")
    createdb_bin = shutil.which("createdb")
    if not (initdb_bin and pg_ctl_bin and createdb_bin):
        pytest.skip("PostgreSQL binaries (initdb/pg_ctl/createdb) and TEST_DATABASE_URL unavailable")

    root = tmp_path_factory.mktemp("pg_gaith_cluster")
    data_dir = Path(root) / "data"
    sock_dir = Path(root) / "sock"
    log_file = Path(root) / "postgres.log"
    data_dir.mkdir(parents=True, exist_ok=True)
    sock_dir.mkdir(parents=True, exist_ok=True)
    port = _find_free_port()

    subprocess.run(
        [
            initdb_bin,
            "-D",
            str(data_dir),
            "-U",
            "postgres",
            "--auth=trust",
            "-E",
            "UTF8",
            "--no-sync",
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    subprocess.run(
        [
            pg_ctl_bin,
            "-D",
            str(data_dir),
            "-l",
            str(log_file),
            "-o",
            f"-k {sock_dir} -p {port} -h 127.0.0.1 -F",
            "start",
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    try:
        subprocess.run(
            [createdb_bin, "-h", "127.0.0.1", "-p", str(port), "-U", "postgres", "gaith_test"],
            check=True,
            capture_output=True,
            text=True,
        )
        yield f"postgresql+psycopg://postgres@127.0.0.1:{port}/gaith_test"
    finally:
        subprocess.run(
            [pg_ctl_bin, "-D", str(data_dir), "-m", "immediate", "stop"],
            check=False,
            capture_output=True,
            text=True,
        )


@pytest.fixture()
def pg_session_factory(
    pg_database_url: str,
) -> Generator[tuple[sessionmaker, str], None, None]:
    """Create an isolated PostgreSQL schema per test and drop it afterward."""
    schema_name = f"gaith_test_{uuid.uuid4().hex[:10]}"
    engine = create_configured_engine(pg_database_url)
    with engine.begin() as conn:
        conn.execute(text(f'CREATE SCHEMA "{schema_name}"'))
    scoped_engine = engine.execution_options(schema_translate_map={None: schema_name})
    Base.metadata.create_all(bind=scoped_engine)
    SessionLocal = sessionmaker(
        bind=scoped_engine,
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,
    )
    try:
        yield SessionLocal, schema_name
    finally:
        scoped_engine.dispose()
        with engine.begin() as conn:
            conn.execute(text(f'DROP SCHEMA IF EXISTS "{schema_name}" CASCADE'))
        engine.dispose()


def test_pg_concurrent_public_pledges_respect_collection_point_capacity(pg_session_factory) -> None:
    SessionLocal, _ = pg_session_factory
    with SessionLocal() as db:
        reg = make_region(db)
        org = make_verified_org(db, region=reg)
        item = make_item(db)
        loc = make_stock_location(db, org, reg)
        cp = make_collection_point(db, org, reg, stock_location=loc, max_capacity_units=15)
        inc = make_incident(db, reg, org=org)
        make_verified_need(db, inc, reg, item, required_quantity=100)
        db.commit()
        offer_ref = donation_service._encode_offer_ref(reg.id, item.id)
        cp_id = cp.id

    barrier = threading.Barrier(2)

    def _worker():
        barrier.wait()
        with SessionLocal() as s:
            return donation_service.create_public_pledge(
                s,
                PublicPledgeCreate(
                    offer_ref=offer_ref,
                    collection_point_id=cp_id,
                    quantity=10,
                ),
            )

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(_worker)
        f2 = pool.submit(_worker)
        results = []
        errors = []
        for f in (f1, f2):
            try:
                results.append(f.result())
            except ConflictError as exc:
                errors.append(exc.code)

    assert len(results) == 1
    assert errors == ["CAPACITY_EXCEEDED"]
    with SessionLocal() as db:
        assert db.query(PledgeGroup).count() == 1


def test_pg_concurrent_stock_allocations_cannot_overallocate(pg_session_factory) -> None:
    SessionLocal, _ = pg_session_factory
    with SessionLocal() as db:
        reg = make_region(db)
        org = make_verified_org(db, region=reg)
        item = make_item(db)
        loc = make_stock_location(db, org, reg)
        cp = make_collection_point(db, org, reg, stock_location=loc)
        inc = make_incident(db, reg, org=org)
        need = make_verified_need(db, inc, reg, item, required_quantity=100)
        _, _, bal = make_receipt_and_balance(db, cp, loc, item, quantity=15)
        m = make_mission(db, inc, org, reg)
        db.commit()
        m_id, need_id, bal_id = m.id, need.id, bal.id

    barrier = threading.Barrier(2)

    def _worker():
        barrier.wait()
        with SessionLocal() as s:
            return inventory_service.reserve_allocation(
                s, m_id, AllocationCreate(need_id=need_id, lot_balance_id=bal_id, quantity=10)
            )

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(_worker) for _ in range(2)]
        successes = 0
        failures = []
        for f in futures:
            try:
                f.result()
                successes += 1
            except ConflictError as exc:
                failures.append(exc.code)

    assert successes == 1
    assert failures == ["INSUFFICIENT_STOCK"]
    with SessionLocal() as db:
        refreshed = db.get(LotBalance, bal_id)
        assert refreshed is not None and refreshed.reserved == 10


def test_pg_concurrent_duplicate_deliveries_and_idempotency(pg_session_factory) -> None:
    SessionLocal, _ = pg_session_factory
    with SessionLocal() as db:
        reg = make_region(db)
        org = make_verified_org(db, region=reg)
        user = make_user(db)
        item = make_item(db)
        loc = make_stock_location(db, org, reg)
        cp = make_collection_point(db, org, reg, stock_location=loc)
        inc = make_incident(db, reg, org=org)
        need = make_verified_need(db, inc, reg, item, required_quantity=50)
        _, _, bal = make_receipt_and_balance(db, cp, loc, item, quantity=50)
        mission = make_mission(db, inc, org, reg)
        db.commit()

        alloc = inventory_service.reserve_allocation(
            db, mission.id, AllocationCreate(need_id=need.id, lot_balance_id=bal.id, quantity=20)
        )
        m_locked = db.get(type(mission), mission.id)
        assert m_locked is not None
        m_locked.status = MissionStatus.IN_PROGRESS
        db.commit()
        inventory_service.dispatch_allocation(
            db,
            alloc.id,
            type("Payload", (), {"expected_version": 1, "quantity": 20, "reason": "Dispatch"})(),
        )
        m_id, alloc_id, org_id, reg_id, u_id = mission.id, alloc.id, org.id, reg.id, user.id

    barrier = threading.Barrier(2)

    def _dup_delivery(idx: int):
        barrier.wait()
        with SessionLocal() as s:
            return delivery_service.create_delivery(
                s,
                m_id,
                DeliveryCreate(
                    client_observation_id="shared-obs-pg",
                    handoff_reference=f"HO-PG-{idx}",
                    evidence_type="signed_sheet",
                    delivered_at=datetime.now(timezone.utc),
                    lines=[DeliveryLineCreate(allocation_id=alloc_id, reported_quantity=5)],
                ),
            )

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(_dup_delivery, 1)
        f2 = pool.submit(_dup_delivery, 2)
        wins = 0
        conflicts = []
        for f in (f1, f2):
            try:
                f.result()
                wins += 1
            except ConflictError as exc:
                conflicts.append(exc.code)

    assert wins == 1
    assert len(conflicts) == 1
    with SessionLocal() as db:
        assert db.query(Delivery).filter(Delivery.mission_id == m_id).count() == 1

    # Concurrent identical Idempotency-Key produces exactly one persisted side effect
    idem_key = f"pg-idem-{uuid.uuid4()}"
    exec_count = 0
    count_lock = threading.Lock()
    barrier2 = threading.Barrier(2)

    def _idem_worker():
        nonlocal exec_count
        barrier2.wait()
        with SessionLocal() as s:

            def _action():
                nonlocal exec_count
                with count_lock:
                    exec_count += 1
                return {"created": True, "user_id": str(u_id)}

            return idempotency_service.execute_idempotent(
                s,
                principal_scope=f"user:{u_id}",
                action="POST /pg-test",
                idempotency_key=idem_key,
                request_payload={"org": str(org_id), "reg": str(reg_id)},
                status_code=201,
                response_model=None,
                fn=_action,
            )

    with ThreadPoolExecutor(max_workers=2) as pool:
        r1, r2 = [f.result() for f in (pool.submit(_idem_worker), pool.submit(_idem_worker))]
    assert r1.status_code == 201 and r2.status_code == 201
    assert exec_count == 1
    with SessionLocal() as db:
        assert (
            db.query(IdempotencyRecord)
            .filter(IdempotencyRecord.idempotency_key == idem_key)
            .count()
            == 1
        )
