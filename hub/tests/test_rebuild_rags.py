# ============================================================
# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.
# ============================================================
"""Tests for the v2 rebuild driver (hub/scripts/rebuild_rags.py).

Covers the wiring D-M3 fixed: the driver runs build_rag_v2.py (not the
superseded v1 builders), validates v2 shape before publishing, and
rotates the live DB to .bak. No real rebuild runs here — the builder
needs the upstream Foundry data in hub/scripts/external/ and produces
real .db artifacts, so these tests use tiny synthetic DBs.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

from scripts import rebuild_rags
from scripts.rebuild_rags import (
    V1_BUILDERS,
    V2_BUILDER,
    build_profile,
    builder_argv,
    publish,
    upstream_present,
    validate_v2_db,
)


def _make_db(path: Path, *, schema_version: str | None, v2: bool) -> None:
    conn = sqlite3.connect(str(path))
    try:
        if v2:
            conn.execute(
                "CREATE TABLE entities (id TEXT PRIMARY KEY, name TEXT)"
            )
            conn.execute("CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT)")
            conn.execute("INSERT INTO entities VALUES ('x', 'Flanking')")
            if schema_version is not None:
                conn.execute(
                    "INSERT INTO meta VALUES ('schema_version', ?)",
                    (schema_version,),
                )
        else:
            conn.execute(
                "CREATE VIRTUAL TABLE rules USING fts5("
                "name, raw_content, system, category, source_book)"
            )
            conn.execute(
                "INSERT INTO rules VALUES "
                "('Flanking', 'text', '2E', 'action', 'Core Rulebook')"
            )
        conn.commit()
    finally:
        conn.close()


def test_builder_argv_runs_v2_builder_only(tmp_path: Path) -> None:
    argv = builder_argv("hub", tmp_path / "out.db.new", tmp_path / "report.md")
    assert V2_BUILDER in argv[1]
    assert all(v1 not in " ".join(argv) for v1 in V1_BUILDERS)
    assert "--profile" in argv and "hub" in argv
    assert "--validate" in argv


def test_validate_v2_db_accepts_v2_shape(tmp_path: Path) -> None:
    path = tmp_path / "v2.db"
    _make_db(path, schema_version="2", v2=True)
    ok, detail = validate_v2_db(path)
    assert ok
    assert "entities=1" in detail
    assert "schema_version=2" in detail


def test_validate_v2_db_rejects_v1_shape(tmp_path: Path) -> None:
    path = tmp_path / "v1.db"
    _make_db(path, schema_version=None, v2=False)
    ok, detail = validate_v2_db(path)
    assert not ok
    assert "entities" in detail


def test_validate_v2_db_rejects_wrong_schema_version(tmp_path: Path) -> None:
    path = tmp_path / "v2old.db"
    _make_db(path, schema_version="1", v2=True)
    ok, detail = validate_v2_db(path)
    assert not ok
    assert "schema_version='1'" in detail


def test_validate_v2_db_rejects_missing_file(tmp_path: Path) -> None:
    ok, _detail = validate_v2_db(tmp_path / "nope.db")
    assert not ok


def test_publish_rotates_live_to_bak(tmp_path: Path) -> None:
    live = tmp_path / "live.db"
    new = tmp_path / "live.db.new"
    bak = tmp_path / "live.db.bak"
    live.write_bytes(b"old")
    new.write_bytes(b"new")
    publish(new, live, bak)
    assert live.read_bytes() == b"new"
    assert bak.read_bytes() == b"old"
    assert not new.exists()


def test_publish_without_live_db(tmp_path: Path) -> None:
    live = tmp_path / "live.db"
    new = tmp_path / "live.db.new"
    bak = tmp_path / "live.db.bak"
    new.write_bytes(b"new")
    publish(new, live, bak)
    assert live.read_bytes() == b"new"
    assert not bak.exists()


def test_upstream_present_respects_external_dir(
    tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.setattr(rebuild_rags, "EXTERNAL_DIR", tmp_path / "missing")
    assert not upstream_present()
    present = tmp_path / "external"
    present.mkdir()
    monkeypatch.setattr(rebuild_rags, "EXTERNAL_DIR", present)
    assert upstream_present()


def test_build_profile_aborts_when_builder_fails(
    tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.setattr(
        rebuild_rags, "run_builder", lambda *args: 2
    )
    new_db = tmp_path / "v2.db.new"
    live_db = tmp_path / "v2.db"
    bak_db = tmp_path / "v2.db.bak"
    live_db.write_bytes(b"old")
    code = build_profile("hub", new_db, live_db, bak_db, tmp_path / "r.md")
    assert code == 2
    assert live_db.read_bytes() == b"old"
    assert not bak_db.exists()
