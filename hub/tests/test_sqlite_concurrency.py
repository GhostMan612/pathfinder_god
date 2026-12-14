# ============================================================
# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.
# ============================================================
"""WO-09: SQLite WAL, busy timeout, and repo work kept off the event loop."""
from __future__ import annotations

import sqlite3
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing

import pytest
from fastapi.testclient import TestClient

from app import config, main
from app.api.deps import get_repo
from app.db.homebrew_repo import HomebrewRepository
from app.db.repository import CampaignRepository

API_KEY = "pfg_test_key_12345"


def _sync_body(uuid: str = "uuid-wal-1") -> dict:
    return {
        "uuid": uuid,
        "name": "Seela",
        "player_name": "Player 1",
        "class": "Champion",
        "level": 1,
        "ancestry": "Human",
        "background": "Acolyte",
        "stats": {"hp": 18},
    }


@pytest.fixture
def repo(tmp_path):
    instance = CampaignRepository(str(tmp_path / "campaign.db"))
    instance.get_or_create_campaign(1, "Campaign 1")
    return instance


@pytest.fixture
def client(repo):
    main.app.dependency_overrides[get_repo] = lambda: repo
    test_client = TestClient(
        main.app, base_url="http://127.0.0.1:8000", raise_server_exceptions=False
    )
    test_client.headers["X-API-Key"] = API_KEY
    yield test_client
    main.app.dependency_overrides.clear()


def _hold_write_lock(db_path: str, seconds: float, started: threading.Event) -> None:
    conn = sqlite3.connect(db_path, timeout=30)
    try:
        conn.execute("BEGIN IMMEDIATE")
        started.set()
        time.sleep(seconds)
        conn.commit()
    finally:
        conn.close()


def test_fresh_campaign_db_uses_wal(tmp_path):
    repo = CampaignRepository(str(tmp_path / "campaign.db"))
    with repo._conn() as conn:
        assert conn.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
    with closing(sqlite3.connect(repo.db_path)) as raw:
        # WAL is a property of the file, not just of one connection.
        assert raw.execute("PRAGMA journal_mode").fetchone()[0] == "wal"


def test_repo_connection_uses_configured_busy_timeout(tmp_path):
    config.get_settings().sqlite_busy_ms = 4321
    repo = CampaignRepository(str(tmp_path / "campaign.db"))
    with repo._conn() as conn:
        assert conn.execute("PRAGMA busy_timeout").fetchone()[0] == 4321
        assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    with repo.transaction(), repo._conn() as conn:
        assert conn.execute("PRAGMA busy_timeout").fetchone()[0] == 4321


def test_homebrew_connection_uses_configured_busy_timeout(tmp_path):
    config.get_settings().sqlite_busy_ms = 2345
    homebrew = HomebrewRepository(tmp_path / "campaign.db")
    with homebrew._connection() as conn:
        assert conn.execute("PRAGMA busy_timeout").fetchone()[0] == 2345
        assert conn.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
        assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1


def test_party_sync_waits_out_a_held_write_lock(client, repo):
    config.get_settings().sqlite_busy_ms = 5000
    started = threading.Event()
    holder = threading.Thread(target=_hold_write_lock, args=(repo.db_path, 2.0, started))
    holder.start()
    try:
        assert started.wait(5)
        response = client.post("/campaign/1/party/sync", json=_sync_body())
    finally:
        holder.join()
    assert response.status_code == 200, response.text
    assert response.json()["revision"] == 1


def test_busy_setting_bounds_the_wait_and_answers_503(client, repo):
    # With a short configured timeout the request must give up quickly and
    # say so, rather than wait Python's built-in 5 s default or answer 500.
    config.get_settings().sqlite_busy_ms = 300
    started = threading.Event()
    holder = threading.Thread(target=_hold_write_lock, args=(repo.db_path, 2.0, started))
    holder.start()
    try:
        assert started.wait(5)
        t0 = time.monotonic()
        response = client.post("/campaign/1/party/sync", json=_sync_body("uuid-wal-2"))
        elapsed = time.monotonic() - t0
    finally:
        holder.join()
    assert response.status_code == 503, response.text
    assert response.json()["detail"] == "database busy"
    assert elapsed < 1.8


def test_party_sync_does_not_block_the_event_loop(client, repo):
    # While one sync waits on the lock, another request on the same loop
    # must still be served promptly.
    config.get_settings().sqlite_busy_ms = 5000
    started = threading.Event()
    holder = threading.Thread(target=_hold_write_lock, args=(repo.db_path, 2.0, started))
    holder.start()
    try:
        assert started.wait(5)
        with ThreadPoolExecutor(max_workers=1) as pool:
            sync_future = pool.submit(
                client.post, "/campaign/1/party/sync", json=_sync_body("uuid-wal-3")
            )
            time.sleep(0.3)
            t0 = time.monotonic()
            health = client.get("/health")
            health_elapsed = time.monotonic() - t0
            sync_response = sync_future.result(timeout=10)
    finally:
        holder.join()
    assert health.status_code == 200
    assert health_elapsed < 1.0, f"/health took {health_elapsed:.2f}s behind a blocked sync"
    assert sync_response.status_code == 200, sync_response.text


def _backup_module():
    import importlib.util
    from pathlib import Path

    path = Path(__file__).resolve().parents[1] / "scripts" / "backup_campaign.py"
    spec = importlib.util.spec_from_file_location("backup_campaign_wal", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def wal_repo_with_pending_rows(tmp_path):
    """A WAL campaign.db whose newest rows still sit in the -wal file.

    The keeper connection stays open so no close checkpoints the WAL back
    into the main file before backup or export reads it.
    """
    repo = CampaignRepository(str(tmp_path / "campaign.db"))
    keeper = sqlite3.connect(repo.db_path)
    keeper.execute("SELECT count(*) FROM sqlite_master").fetchone()
    campaign = repo.create_campaign("SAMPLE WAL CAMPAIGN")
    wal = tmp_path / "campaign.db-wal"
    assert wal.exists() and wal.stat().st_size > 0
    yield repo, campaign
    keeper.close()


def test_backup_includes_rows_still_in_the_wal(wal_repo_with_pending_rows, tmp_path):
    repo, campaign = wal_repo_with_pending_rows
    target = _backup_module().backup_once(
        __import__("pathlib").Path(repo.db_path), tmp_path / "backups"
    )
    with closing(sqlite3.connect(f"file:{target}?mode=ro", uri=True)) as check:
        names = [row[0] for row in check.execute("SELECT name FROM campaigns")]
        # The snapshot is one self-contained file, not a WAL database that
        # needs sidecar files to be read correctly.
        mode = check.execute("PRAGMA journal_mode").fetchone()[0]
    assert campaign.name in names
    assert mode == "delete"
    assert not (target.parent / (target.name + "-wal")).exists()


def test_export_includes_rows_still_in_the_wal(wal_repo_with_pending_rows, tmp_path):
    from app.db.portability import export_campaign_db

    repo, campaign = wal_repo_with_pending_rows
    payload = export_campaign_db(repo, campaign.id)
    exported = tmp_path / "exported.db"
    exported.write_bytes(payload)
    with closing(sqlite3.connect(f"file:{exported}?mode=ro", uri=True)) as check:
        names = [row[0] for row in check.execute("SELECT name FROM campaigns")]
        mode = check.execute("PRAGMA journal_mode").fetchone()[0]
    assert names == [campaign.name]
    assert mode == "delete"


def test_import_waits_on_the_configured_busy_timeout(tmp_path, monkeypatch):
    from app.db import portability

    config.get_settings().sqlite_busy_ms = 3210
    seen: list[int] = []
    real_open = portability.open_db

    def spy(path):
        conn = real_open(path)
        seen.append(conn.execute("PRAGMA busy_timeout").fetchone()[0])
        return conn

    monkeypatch.setattr(portability, "open_db", spy)
    source = CampaignRepository(str(tmp_path / "source.db"))
    campaign = source.create_campaign("SAMPLE IMPORT CAMPAIGN")
    payload = portability.export_campaign_db(source, campaign.id)
    upload = tmp_path / "upload.db"
    upload.write_bytes(payload)
    dest = CampaignRepository(str(tmp_path / "dest.db"))
    portability.import_campaign_db(dest, upload)
    assert seen and all(value == 3210 for value in seen)
