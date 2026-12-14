# ============================================================
# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.
# ============================================================

"""WO-08: bounded storage and quiet ops endpoints (audit M6, M7, M11, L7).

The miss log grew without limit and hid its own write errors, imports read
whole uploads into memory before checking size, /health/detailed handed out
filesystem paths and the Ollama address, and /version invented a build date
on every call. All data here is synthetic.
"""

from __future__ import annotations

import asyncio
import logging
import sqlite3
from pathlib import Path

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

import app.config
from app.api import monitoring
from app.rag import misslog

MIB = 1024 * 1024


def _settings():
    return app.config.get_settings()


# ---------------------------------------------------------------- miss log


def test_miss_log_rotates_at_its_size_cap(authenticated_client: TestClient) -> None:
    _settings().misslog_max_bytes = 10_000
    for batch in range(10):
        queries = [{"q": f"SAMPLE missing rule {batch}-{n} " + "x" * 120} for n in range(50)]
        res = authenticated_client.post("/rules/missed", json={"queries": queries})
        assert res.status_code == 200, res.text

    path = misslog.miss_path()
    longest = max(len(line.encode()) for line in path.read_text().splitlines(keepends=True))
    assert path.stat().st_size <= 10_000 + longest
    rotated = path.with_name("misses.jsonl.1")
    assert rotated.exists()
    assert not path.with_name("misses.jsonl.2").exists()


def test_miss_log_batch_is_capped_at_50(authenticated_client: TestClient) -> None:
    queries = [{"q": f"SAMPLE rule {n}"} for n in range(51)]
    res = authenticated_client.post("/rules/missed", json={"queries": queries})
    assert res.status_code == 422


def test_miss_log_write_failure_is_503_and_logged(
    authenticated_client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    blocker = tmp_path / "not_a_dir"
    blocker.write_text("SAMPLE")
    monkeypatch.setattr(misslog, "miss_path", lambda: blocker / "misses.jsonl")
    with caplog.at_level(logging.ERROR):
        res = authenticated_client.post("/rules/missed", json={"queries": [{"q": "SAMPLE"}]})
    assert res.status_code == 503
    assert any(r.name == "app.rag.misslog" and r.exc_info for r in caplog.records)


# ---------------------------------------------------------------- uploads


class _CountingUpload:
    def __init__(self, size: int) -> None:
        self.size = size
        self.read_bytes = 0
        self.filename = "sample.db"

    async def read(self, n: int = -1) -> bytes:
        left = self.size - self.read_bytes
        take = left if n is None or n < 0 else min(n, left)
        self.read_bytes += take
        return b"\x00" * take


async def test_read_upload_capped_stops_early() -> None:
    from app.api.uploads import read_upload_capped

    upload = _CountingUpload(5 * MIB)
    with pytest.raises(HTTPException) as err:
        await read_upload_capped(upload, max_bytes=MIB)
    assert err.value.status_code == 413
    assert upload.read_bytes <= 2 * MIB
    tmp_dir = _settings().data_dir / "tmp"
    assert not tmp_dir.exists() or list(tmp_dir.iterdir()) == []


async def test_read_upload_capped_rejects_on_content_length() -> None:
    from app.api.uploads import read_upload_capped

    upload = _CountingUpload(5 * MIB)
    with pytest.raises(HTTPException) as err:
        await read_upload_capped(upload, max_bytes=MIB, content_length=5 * MIB)
    assert err.value.status_code == 413
    assert upload.read_bytes == 0


async def test_read_upload_capped_keeps_a_small_file_under_data_dir() -> None:
    from app.api.uploads import read_upload_capped

    path = await read_upload_capped(_CountingUpload(1000), max_bytes=MIB)
    try:
        assert path.stat().st_size == 1000
        assert path.parent == _settings().data_dir / "tmp"
    finally:
        path.unlink()


@pytest.mark.parametrize(
    "url", ["/campaign/import-db", "/campaign/1/characters/import-db"]
)
def test_imports_refuse_files_over_the_cap(authenticated_client: TestClient, url: str) -> None:
    _settings().import_max_bytes = MIB
    res = authenticated_client.post(
        url, files={"file": ("sample.db", b"\x00" * (2 * MIB), "application/octet-stream")}
    )
    assert res.status_code == 413, res.text
    tmp_dir = _settings().data_dir / "tmp"
    assert not tmp_dir.exists() or list(tmp_dir.iterdir()) == []


def test_import_runs_off_the_event_loop(
    authenticated_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.api import campaign

    seen: list[bool] = []

    def fake_import(repo, campaign_id, path):
        try:
            asyncio.get_running_loop()
            seen.append(True)
        except RuntimeError:
            seen.append(False)
        return {"campaign_id": campaign_id, "name": "SAMPLE", "party_member_id": 1}

    monkeypatch.setattr(campaign, "import_character_db", fake_import)
    res = authenticated_client.post(
        "/campaign/1/characters/import-db",
        files={"file": ("sample.db", b"SQLite sample", "application/octet-stream")},
    )
    assert seen == [False], res.text


def test_uploaded_database_is_opened_read_only(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.db import portability

    db = tmp_path / "sample.db"
    sqlite3.connect(db).close()
    calls: list[tuple] = []
    real_connect = sqlite3.connect

    def spy(*args, **kwargs):
        calls.append((args, kwargs))
        return real_connect(*args, **kwargs)

    monkeypatch.setattr(portability.sqlite3, "connect", spy)
    with pytest.raises(portability.PortabilityError):
        portability._load_export(str(db))
    args, kwargs = calls[0]
    assert kwargs.get("uri") is True
    assert "mode=ro" in args[0]


# ---------------------------------------------------------------- ops endpoints


def test_detailed_health_names_no_paths_or_hosts(authenticated_client: TestClient) -> None:
    res = authenticated_client.get("/health/detailed")
    assert res.status_code == 200
    text = res.text
    settings = _settings()
    assert str(settings.data_dir) not in text
    assert settings.ollama_host not in text
    assert "host" not in res.json()["ollama"]
    assert isinstance(res.json()["ollama"]["reachable"], bool)


def test_cpu_is_never_sampled_with_a_blocking_interval(
    authenticated_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[tuple] = []

    def spy(*args, **kwargs):
        calls.append((args, kwargs))
        return 1.0

    monkeypatch.setattr(monitoring.psutil, "cpu_percent", spy)
    assert authenticated_client.get("/health/detailed").status_code == 200
    assert authenticated_client.get("/metrics").status_code == 200
    for args, kwargs in calls:
        interval = kwargs.get("interval", args[0] if args else None)
        assert interval is None or interval == 0


def test_ready_caches_the_ollama_probe(
    authenticated_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.llm import gateway

    probes: list[int] = []

    class FakeGateway:
        async def tags(self):
            probes.append(1)
            return {"models": []}

    monkeypatch.setattr(gateway, "get_gateway", lambda: FakeGateway())
    for _ in range(5):
        res = authenticated_client.get("/ready")
        assert res.json()["checks"]["ollama"] == "ok"
    assert len(probes) == 1


def test_ready_is_rate_limited_like_other_routes(authenticated_client: TestClient) -> None:
    res = authenticated_client.get("/ready")
    assert "X-RateLimit-Limit" in res.headers


def test_version_build_date_is_stable(authenticated_client: TestClient) -> None:
    import inspect

    from app import main

    first = authenticated_client.get("/version").json()["build_date"]
    second = authenticated_client.get("/version").json()["build_date"]
    assert first == second
    assert first is None

    # /version takes Settings through Depends(get_settings), which captured
    # the real function at import time; override that dependency directly.
    dep = inspect.signature(monitoring.version).parameters["settings"].default.dependency
    dated = _settings().model_copy(update={"build_date": "2026-12-01"})
    main.app.dependency_overrides[dep] = lambda: dated
    try:
        assert authenticated_client.get("/version").json()["build_date"] == "2026-12-01"
    finally:
        main.app.dependency_overrides.pop(dep, None)
