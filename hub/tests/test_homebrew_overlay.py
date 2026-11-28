# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.

import hashlib
import sqlite3
from pathlib import Path

import pytest

from app.db.homebrew_repo import HomebrewRepository, ensure_homebrew_schema
from app.rag.search import search_rules_v2

SCHEMA = Path(__file__).resolve().parents[1] / "scripts" / "schema_rag_v2.sql"


@pytest.fixture
def repo(tmp_path: Path) -> HomebrewRepository:
    return HomebrewRepository(tmp_path / "campaign.db")


def test_schema_migration_is_idempotent(tmp_path: Path) -> None:
    db = tmp_path / "campaign.db"
    conn = sqlite3.connect(str(db))
    conn.execute("CREATE TABLE campaigns (id INTEGER PRIMARY KEY, name TEXT)")
    conn.commit()
    conn.close()
    ensure_homebrew_schema(db)
    ensure_homebrew_schema(db)
    conn = sqlite3.connect(str(db))
    names = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    conn.close()
    assert {"homebrew_entities", "homebrew_traits", "campaign_rule_overrides"}.issubset(names)


def test_upsert_entity_and_traits(repo: HomebrewRepository) -> None:
    created = repo.upsert_entity(
        {
            "system": "2E",
            "category": "feat",
            "name": "My Power Attack",
            "level": 1,
            "traits": ["fighter", "tradition:arcane"],
            "mechanics_json": {"actions": {"value": 2}},
        }
    )
    assert created["id"] == "HB:2E:feat:my-power-attack"
    assert set(created["traits"]) == {"fighter", "tradition:arcane"}
    assert repo.get_entity(created["id"])["name"] == "My Power Attack"


def test_replace_patch_disable_precedence(repo: HomebrewRepository) -> None:
    core = [
        {
            "id": "2E:feat:power-attack",
            "name": "Power Attack",
            "system": "2E",
            "category": "feat",
            "source_book": "Core Rulebook",
            "content": "core text",
            "mechanics": {"actions": {"value": 1}},
        }
    ]
    replacement = repo.upsert_entity(
        {
            "system": "2E",
            "category": "feat",
            "name": "My Power Attack",
            "traits": ["fighter"],
        }
    )
    repo.set_override("camp-a", "2E:feat:power-attack", "REPLACE", replacement["id"])
    replaced = repo.resolve_overlays(core, campaign_id="camp-a")
    assert replaced[0]["origin"] == "campaign_override"
    assert replaced[0]["name"] == "My Power Attack"

    repo.set_override(
        "camp-b",
        "2E:feat:power-attack",
        "PATCH",
        patch_json={"source_book": "House Rules", "mechanics": {"actions": {"value": 3}}},
    )
    patched = repo.resolve_overlays(core, campaign_id="camp-b")
    assert patched[0]["origin"] == "campaign_patch"
    assert patched[0]["source_book"] == "House Rules"
    assert patched[0]["mechanics"]["actions"]["value"] == 3

    repo.set_override("camp-c", "2E:feat:power-attack", "DISABLE")
    disabled = repo.resolve_overlays(core, campaign_id="camp-c")
    assert all(item["id"] != "2E:feat:power-attack" for item in disabled)
    assert repo.resolve_overlays(core)[0]["origin"] == "core"


def test_standalone_homebrew_search_and_trait_filter(repo: HomebrewRepository) -> None:
    repo.upsert_entity(
        {
            "system": "2E",
            "category": "spell",
            "name": "Homebrew Fire Lance",
            "level": 2,
            "traits": ["tradition:arcane"],
        }
    )
    hits = repo.resolve_overlays(
        [],
        query="fire",
        filters={"system": "2E", "category": "spell", "traits": ["arcane"], "max_level": 3},
    )
    assert hits and hits[0]["origin"] == "homebrew"
    assert hits[0]["name"] == "Homebrew Fire Lance"
    assert repo.resolve_overlays([], query="fire", filters={"max_level": 1}) == []


def test_core_rules_db_never_modified(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    db = tmp_path / "rules_v2.db"
    conn = sqlite3.connect(str(db))
    conn.executescript(SCHEMA.read_text(encoding="utf-8"))
    conn.execute(
        "INSERT INTO entities (id, system, category, slug, name, level, rarity, source_book, "
        "license, is_remaster, mechanics_jsonb, raw_text) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,jsonb(?),?)",
        ("2E:feat:power-attack", "2E", "feat", "power-attack", "Power Attack", 1,
         "common", "Core Rulebook", "OGL", 0, "{}", "Power Attack core text"),
    )
    conn.execute("INSERT INTO rules_fts(rules_fts) VALUES('rebuild')")
    conn.commit()
    conn.close()
    before = hashlib.sha256(db.read_bytes()).hexdigest()
    monkeypatch.setenv("PFGOD_RAG_DB", str(db))
    repo = HomebrewRepository(tmp_path / "campaign.db")
    repo.upsert_entity({"system": "2E", "category": "feat", "name": "Homebrew Attack"})
    hits = search_rules_v2("Power Attack")
    assert hits and hits[0].name == "Power Attack"
    assert hashlib.sha256(db.read_bytes()).hexdigest() == before
