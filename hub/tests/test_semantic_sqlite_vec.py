# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.

import logging
import sqlite3
import time
from contextlib import closing
from pathlib import Path

import pytest
import sqlite_vec

import app.config
from app.api.monitoring import check_semantic_sidecar
from app.config import Settings
from app.rag.search import hybrid_search_v2
from app.rag.semantic_spine import SemanticStore, hybrid_search, normalize_vector
from app.rag.semantic_spine import store as store_module

SCHEMA = Path(__file__).resolve().parents[1] / "scripts" / "schema_rag_v2.sql"


class VecFakeEmbedder:
    """Deterministic 128-d embedder: each rule name maps to one basis vector."""

    dimensions = 128

    def identity(self) -> str:
        return "test:vec-fake:d128"

    def embed(self, texts: list[str], *, query: bool = False) -> list[tuple[float, ...]]:
        output = []
        for text in texts:
            values = [0.0] * self.dimensions
            if "Name: Fireball" in text:
                values[0] = 1.0
            elif "Name: Blinded" in text:
                values[1] = 1.0
            else:
                values[2] = 1.0
            output.append(normalize_vector(values, self.dimensions))
        return output


def _build_source_db(path: Path) -> None:
    """One DB serving both halves: v2 schema for lexical, `rules` for the spine.

    Named ``rules_v2.db``: the autouse hermetic fixture already creates a
    ``pathfinder_rag.db`` with its own ``rules`` table in the same tmp dir.
    Journal mode is reset to DELETE after the schema load: the v2 schema
    sets WAL, and a WAL source's -shm file appears mid-build, tripping the
    build's source-stamp check (pre-existing, outside this fix's scope).
    """
    conn = sqlite3.connect(str(path))
    conn.executescript(SCHEMA.read_text(encoding="utf-8"))
    conn.execute("PRAGMA journal_mode=DELETE")
    conn.execute(
        "INSERT INTO entities (id, system, category, slug, name, level, rarity, source_book, "
        "license, is_remaster, mechanics_jsonb, raw_text) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,jsonb(?),?)",
        ("2E:condition:blinded", "2E", "condition", "blinded", "Blinded", None,
         "common", "Pathfinder Player Core", "ORC", 1, "{}", "Blinded condition text"),
    )
    conn.execute(
        "INSERT INTO entities (id, system, category, slug, name, level, rarity, source_book, "
        "license, is_remaster, mechanics_jsonb, raw_text) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,jsonb(?),?)",
        ("2E:spell:fireball", "2E", "spell", "fireball", "Fireball", 3,
         "common", "Core Rulebook", "OGL", 0, "{}", "Fireball spell text"),
    )
    conn.execute("INSERT INTO rules_fts(rules_fts) VALUES('rebuild')")
    conn.execute(
        "CREATE VIRTUAL TABLE rules USING fts5(system, category, name, source_book, raw_content)"
    )
    conn.executemany(
        "INSERT INTO rules (system, category, name, source_book, raw_content) VALUES (?,?,?,?,?)",
        [
            ("2E", "condition", "Blinded", "Pathfinder Player Core", "Blinded condition text"),
            ("2E", "spell", "Fireball", "Core Rulebook", "Fireball spell text"),
        ],
    )
    conn.commit()
    conn.close()


def test_sqlite_vec_loads_and_reports_version() -> None:
    conn = sqlite3.connect(":memory:")
    conn.enable_load_extension(True)
    sqlite_vec.load(conn)
    conn.enable_load_extension(False)
    version = conn.execute("SELECT vec_version()").fetchone()[0]
    conn.close()
    assert isinstance(version, str) and version.startswith("v")


def test_vec0_knn_top_k_under_50ms(tmp_path: Path) -> None:
    db = tmp_path / "vec.db"
    conn = sqlite3.connect(str(db))
    conn.enable_load_extension(True)
    sqlite_vec.load(conn)
    conn.enable_load_extension(False)
    conn.execute("CREATE VIRTUAL TABLE vectors USING vec0(embedding float[4])")
    vectors = [
        (1, [1.0, 0.0, 0.0, 0.0]),
        (2, [0.0, 1.0, 0.0, 0.0]),
        (3, [0.9, 0.1, 0.0, 0.0]),
    ]
    for rowid, values in vectors:
        conn.execute(
            "INSERT INTO vectors(rowid, embedding) VALUES (?,?)",
            (rowid, sqlite_vec.serialize_float32(values)),
        )
    conn.commit()
    started = time.perf_counter()
    rows = conn.execute(
        "SELECT rowid, distance FROM vectors WHERE embedding MATCH ? AND k = ? ORDER BY distance",
        (sqlite_vec.serialize_float32([1.0, 0.0, 0.0, 0.0]), 2),
    ).fetchall()
    elapsed_ms = (time.perf_counter() - started) * 1000.0
    conn.close()
    assert [row[0] for row in rows] == [1, 3]
    assert elapsed_ms < 50.0


def test_hybrid_search_v2_uses_real_vec_branch(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The vec branch is asserted for real: no monkeypatched search_vector.

    The query embedding points at Fireball, which lexical search for
    "Blinded" cannot find. Fusion can only surface Fireball if the real
    vec0 query ran, and spies prove the vec path ran and the slow
    stored-embedding scan did not.
    """
    db = tmp_path / "rules_v2.db"
    _build_source_db(db)
    index_db = tmp_path / "semantic_rules.sqlite3"
    store = SemanticStore(index_db, db)
    result = store.build(VecFakeEmbedder())
    assert result["state"] == "ready"
    assert result["vec_available"] == "true"
    with closing(sqlite3.connect(index_db)) as conn:
        assert (
            conn.execute(
                "SELECT COUNT(*) FROM sqlite_master WHERE type = 'table' AND name = 'chunk_vectors'"
            ).fetchone()[0]
            == 1
        )

    monkeypatch.setenv("PFGOD_RAG_DB", str(db))
    monkeypatch.setattr("app.config.settings.semantic_index_path", index_db)

    vec_calls: list[bool] = []
    system_calls: list[str] = []
    orig_vec = SemanticStore._vec_candidates
    orig_system = SemanticStore._system_candidates

    def spy_vec(*args, **kwargs):
        vec_calls.append(True)
        return orig_vec(*args, **kwargs)

    def spy_system(conn, system, *args, **kwargs):
        system_calls.append(system)
        return orig_system(conn, system, *args, **kwargs)

    monkeypatch.setattr(SemanticStore, "_vec_candidates", staticmethod(spy_vec))
    monkeypatch.setattr(SemanticStore, "_system_candidates", staticmethod(spy_system))

    fused = hybrid_search_v2("Blinded", query_embedding=[1.0] + [0.0] * 127, limit=10)
    names = {hit.name for hit in fused}
    assert {"Blinded", "Fireball"}.issubset(names)
    assert vec_calls, "the vec0 branch was never taken"
    # The 1E pass legitimately falls through (vec returns no 1E chunk for this
    # query); the point is the 2E hits came from vec0, not the slow scan.
    assert "2E" not in system_calls, "2E hits fell through to the stored-embedding scan"


def test_build_without_vec_publishes_degraded(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    db = tmp_path / "rules_v2.db"
    _build_source_db(db)
    index_db = tmp_path / "semantic_rules.sqlite3"
    monkeypatch.setattr(store_module, "sqlite_vec", None)
    store = SemanticStore(index_db, db)
    with caplog.at_level(logging.WARNING, logger="app.rag.semantic_spine.store"):
        result = store.build(VecFakeEmbedder())
    assert result["state"] == "degraded"
    assert result["vec_available"] == "false"
    assert result["vec_reason"]
    assert "publishing as degraded" in caplog.text
    status = store.status()
    assert status["state"] == "degraded"
    assert status["vec_reason"] == result["vec_reason"]
    with closing(sqlite3.connect(index_db)) as conn:
        assert (
            conn.execute(
                "SELECT COUNT(*) FROM sqlite_master WHERE type = 'table' AND name = 'chunk_vectors'"
            ).fetchone()[0]
            == 0
        )


def test_degraded_sidecar_search_skips_vec_attempt(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db = tmp_path / "rules_v2.db"
    _build_source_db(db)
    index_db = tmp_path / "semantic_rules.sqlite3"
    monkeypatch.setattr(store_module, "sqlite_vec", None)
    store = SemanticStore(index_db, db)
    store.build(VecFakeEmbedder())
    assert store.status(deep=False)["state"] == "degraded"

    def _boom(*args, **kwargs):
        raise AssertionError("vec re-attempted on a degraded sidecar")

    monkeypatch.setattr(store_module, "_ensure_vec_index", _boom)
    hits = store.search_vector([1.0] + [0.0] * 127, "both", limit=10)
    assert hits
    assert hits[0].record.name == "Fireball"


def test_status_reports_degraded_for_legacy_sidecar_without_vec_table(tmp_path: Path) -> None:
    db = tmp_path / "rules_v2.db"
    _build_source_db(db)
    index_db = tmp_path / "semantic_rules.sqlite3"
    store = SemanticStore(index_db, db)
    result = store.build(VecFakeEmbedder())
    assert result["state"] == "ready"
    with closing(sqlite3.connect(index_db)) as conn:
        conn.enable_load_extension(True)
        sqlite_vec.load(conn)
        conn.enable_load_extension(False)
        conn.execute("DROP TABLE chunk_vectors")
        conn.execute("DELETE FROM manifest WHERE key = 'vec_available'")
        conn.commit()
    status = store.status()
    assert status["state"] == "degraded"
    assert "before vec availability was recorded" in status["vec_reason"]


async def test_adapter_falls_back_to_lexical_on_degraded_sidecar(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    db = tmp_path / "rules_v2.db"
    _build_source_db(db)
    index_db = tmp_path / "semantic_rules.sqlite3"
    monkeypatch.setattr(store_module, "sqlite_vec", None)
    SemanticStore(index_db, db).build(VecFakeEmbedder())
    test_settings = Settings(
        data_dir=tmp_path,
        semantic_enabled=True,
        semantic_index_path=index_db,
    )
    monkeypatch.setattr(app.config, "get_settings", lambda: test_settings)
    lexical_rows = [
        {
            "system": "2E",
            "category": "spell",
            "name": "Fireball",
            "source_book": "Core Rulebook",
            "content": "Fireball spell text",
        }
    ]
    with caplog.at_level(logging.WARNING, logger="app.rag.semantic_spine.adapter"):
        res = await hybrid_search(
            "fireball", "2e", 2, lexical_rows, source_path=db, embedder=VecFakeEmbedder()
        )
    assert res == lexical_rows
    assert "degraded" in caplog.text


async def test_ready_check_surfaces_degraded_sidecar(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db = tmp_path / "rules_v2.db"
    _build_source_db(db)
    index_db = tmp_path / "semantic_rules.sqlite3"
    monkeypatch.setattr(store_module, "sqlite_vec", None)
    SemanticStore(index_db, db).build(VecFakeEmbedder())
    test_settings = Settings(
        data_dir=tmp_path,
        db_filenames=("rules_v2.db",),
        semantic_enabled=True,
        semantic_index_path=index_db,
    )
    ok, message = await check_semantic_sidecar(test_settings)
    assert ok is True
    assert message.startswith("degraded (")
    assert "lexical fallback" in message


async def test_ready_check_reports_ready_sidecar(tmp_path: Path) -> None:
    db = tmp_path / "rules_v2.db"
    _build_source_db(db)
    index_db = tmp_path / "semantic_rules.sqlite3"
    SemanticStore(index_db, db).build(VecFakeEmbedder())
    test_settings = Settings(
        data_dir=tmp_path,
        db_filenames=("rules_v2.db",),
        semantic_enabled=True,
        semantic_index_path=index_db,
    )
    ok, message = await check_semantic_sidecar(test_settings)
    assert (ok, message) == (True, "ok")


async def test_ready_check_reports_disabled_when_semantic_off(tmp_path: Path) -> None:
    test_settings = Settings(data_dir=tmp_path, semantic_enabled=False)
    ok, message = await check_semantic_sidecar(test_settings)
    assert (ok, message) == (True, "disabled")
