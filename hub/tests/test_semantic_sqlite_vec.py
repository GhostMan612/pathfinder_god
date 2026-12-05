# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.

import sqlite3
import time
from pathlib import Path

import pytest
import sqlite_vec

from app.rag.search import hybrid_search_v2
from app.rag.semantic_spine import RankedRule, RuleRecord

SCHEMA = Path(__file__).resolve().parents[1] / "scripts" / "schema_rag_v2.sql"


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


def test_hybrid_search_v2_fuses_lexical_and_vector(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    db = tmp_path / "rules_v2.db"
    conn = sqlite3.connect(str(db))
    conn.executescript(SCHEMA.read_text(encoding="utf-8"))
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
    conn.commit()
    conn.close()
    monkeypatch.setenv("PFGOD_RAG_DB", str(db))

    lexical_only = hybrid_search_v2("Blinded")
    assert lexical_only and lexical_only[0].name == "Blinded"

    from app.rag.semantic_spine import store as store_module

    def fake_vector(self, vector, edition, limit=10):
        return [
            RankedRule(
                record=RuleRecord(
                    system="2E",
                    category="spell",
                    name="Fireball",
                    source_book="Core Rulebook",
                    content="Fireball spell text",
                ),
                score=0.9,
                chunk_index=0,
                total_chunks=1,
                chunk_text="Fireball spell text",
            )
        ]

    monkeypatch.setattr(store_module.SemanticStore, "search_vector", fake_vector)
    monkeypatch.setattr(
        "app.config.settings.semantic_index_path", tmp_path / "missing.sqlite3"
    )
    fused = hybrid_search_v2("Blinded", query_embedding=[0.1] * 256, limit=10)
    names = {hit.name for hit in fused}
    assert {"Blinded", "Fireball"}.issubset(names)
