# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.

import json
import sqlite3
from pathlib import Path

import pytest

from app.rag.search import Retriever, get_entity_with_graph, search_rules_v2

SCHEMA = Path(__file__).resolve().parents[1] / "scripts" / "schema_rag_v2.sql"


def insert_entity(conn, entity_id, name, system, category, source_book, license_id, remaster, level, traits):
    mechanics = json.dumps({"level": {"value": level}, "traditions": traits}, separators=(",", ":"))
    conn.execute(
        "INSERT INTO entities (id, system, category, slug, name, level, rarity, "
        "source_book, license, is_remaster, upstream_uuid, mechanics_jsonb, raw_text) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,jsonb(?),?)",
        (
            entity_id,
            system,
            category,
            name.lower().replace(" ", "-"),
            name,
            level,
            "common",
            source_book,
            license_id,
            remaster,
            f"Compendium.test.{category}.Item.{entity_id}",
            mechanics,
            f"{name} | {system} {category} | Level {level} | {', '.join(traits)} | {source_book}",
        ),
    )
    for trait in traits:
        conn.execute(
            "INSERT INTO entity_traits (entity_id, trait) VALUES (?,?)",
            (entity_id, trait),
        )


@pytest.fixture
def v2_db(tmp_path, monkeypatch):
    db = tmp_path / "v2.db"
    conn = sqlite3.connect(str(db))
    conn.executescript(SCHEMA.read_text(encoding="utf-8"))
    insert_entity(conn, "2E:condition:blinded", "Blinded", "2E", "condition", "Pathfinder Player Core", "ORC", 1, None, [])
    insert_entity(conn, "2E:action:power-attack", "Power Attack", "2E", "action", "Bestiary Ability Glossary", "OGL", 0, 1, [])
    insert_entity(conn, "2E:spell:caustic-blast", "Caustic Blast", "2E", "spell", "Pathfinder Player Core", "ORC", 1, 1, ["tradition:arcane"])
    insert_entity(conn, "2E:spell:acid-splash", "Acid Splash", "2E", "spell", "Core Rulebook", "OGL", 0, 1, ["tradition:arcane"])
    insert_entity(conn, "1E:spell:acid-splash", "Acid Splash", "1E", "spell", "Core Rulebook", "OGL", 0, 1, ["class_spell:wizard"])
    insert_entity(conn, "2E:bestiary:test-dragon", "Test Dragon", "2E", "bestiary", "Pathfinder Monster Core", "ORC", 1, 8, [])
    conn.execute(
        "INSERT INTO entity_edges (src_id, rel_type, dst_id, dst_raw) VALUES (?,?,?,?)",
        ("2E:bestiary:test-dragon", "CASTS_SPELL", "2E:spell:caustic-blast", "Caustic Blast"),
    )
    conn.execute(
        "INSERT INTO entity_edges (src_id, rel_type, dst_id, dst_raw) VALUES (?,?,?,?)",
        ("2E:condition:blinded", "UUID_REF", "2E:spell:caustic-blast", "Compendium.pf2e.spells.Item.caustic-blast"),
    )
    conn.execute("INSERT INTO rules_fts(rules_fts) VALUES('rebuild')")
    conn.commit()
    conn.close()
    monkeypatch.setenv("PFGOD_RAG_DB", str(db))
    return db


def test_tier1_exact_name_ranking(v2_db):
    blinded = search_rules_v2("Blinded")
    assert blinded and blinded[0].name == "Blinded"
    assert blinded[0].system == "2E"
    power = search_rules_v2("Power Attack")
    assert power and power[0].name == "Power Attack"
    retriever = Retriever([v2_db])
    hits = retriever.search("Blinded", edition="2e")
    assert hits and hits[0].name == "Blinded"


def test_trait_level_remaster_filtering(v2_db):
    hits = search_rules_v2(
        "blast",
        category="spell",
        traits=["arcane"],
        min_level=1,
        max_level=2,
        remaster_only=True,
    )
    assert hits and hits[0].name == "Caustic Blast"
    assert all(hit.system == "2E" and hit.category == "spell" for hit in hits)


def test_graph_retrieval(v2_db):
    entity = get_entity_with_graph("2E:spell:caustic-blast", max_edges=10)
    assert entity["id"] == "2E:spell:caustic-blast"
    assert entity["name"] == "Caustic Blast"
    assert entity["traits"] == ["tradition:arcane"]
    assert isinstance(entity["mechanics"], dict)
    kinds = {edge["rel_type"] for edge in entity["incoming_edges"]}
    assert {"CASTS_SPELL", "UUID_REF"}.issubset(kinds)


def test_legacy_v1_backward_compatibility(tmp_path, monkeypatch):
    db = tmp_path / "v1.db"
    conn = sqlite3.connect(str(db))
    conn.execute(
        "CREATE VIRTUAL TABLE rules USING fts5(name, raw_content, system, category, source_book)"
    )
    conn.execute(
        "INSERT INTO rules (name, raw_content, system, category, source_book) "
        "VALUES (?,?,?,?,?)",
        ("Blinded", "You can't see", "2E", "condition", "Core Rulebook"),
    )
    conn.commit()
    conn.close()
    monkeypatch.setenv("PFGOD_RAG_DB", str(db))
    hits = Retriever([db]).search("Blinded", edition="2e")
    assert hits and hits[0].name == "Blinded"
    assert search_rules_v2("Blinded") == []
