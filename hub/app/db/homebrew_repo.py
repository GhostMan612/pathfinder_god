# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterable
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.config import settings

HOMEBREW_DDL = """
CREATE TABLE IF NOT EXISTS homebrew_entities (
    id TEXT PRIMARY KEY,
    system TEXT NOT NULL CHECK (system IN ('1E', '2E')),
    category TEXT NOT NULL,
    slug TEXT NOT NULL,
    name TEXT NOT NULL,
    level INTEGER,
    rarity TEXT NOT NULL DEFAULT 'common',
    source_book TEXT NOT NULL DEFAULT 'Homebrew',
    license TEXT NOT NULL DEFAULT 'HOMEBREW',
    is_remaster INTEGER NOT NULL DEFAULT 1 CHECK (is_remaster IN (0, 1)),
    mechanics_json TEXT NOT NULL DEFAULT '{}',
    raw_text TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS homebrew_traits (
    entity_id TEXT NOT NULL REFERENCES homebrew_entities(id) ON DELETE CASCADE,
    trait TEXT NOT NULL,
    PRIMARY KEY (entity_id, trait)
);
CREATE TABLE IF NOT EXISTS campaign_rule_overrides (
    campaign_id TEXT NOT NULL,
    target_entity_id TEXT NOT NULL,
    override_mode TEXT NOT NULL CHECK (override_mode IN ('REPLACE', 'PATCH', 'DISABLE')),
    homebrew_entity_id TEXT REFERENCES homebrew_entities(id) ON DELETE SET NULL,
    patch_json TEXT,
    notes TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (campaign_id, target_entity_id)
);
CREATE INDEX IF NOT EXISTS idx_hb_sys_cat ON homebrew_entities(system, category, level);
CREATE INDEX IF NOT EXISTS idx_hb_name_nocase ON homebrew_entities(name COLLATE NOCASE);
CREATE INDEX IF NOT EXISTS idx_hb_traits ON homebrew_traits(trait);
CREATE INDEX IF NOT EXISTS idx_cro_campaign ON campaign_rule_overrides(campaign_id);
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _slug(value: str) -> str:
    cleaned = "".join(ch.lower() if ch.isalnum() else "-" for ch in str(value or ""))
    return "-".join(part for part in cleaned.split("-") if part) or "unnamed"


def ensure_homebrew_schema(target: sqlite3.Connection | Path | str | None = None) -> None:
    if isinstance(target, sqlite3.Connection):
        target.executescript(HOMEBREW_DDL)
        target.commit()
        return
    path = Path(target) if target is not None else Path(settings.data_dir) / "campaign.db"
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.executescript(HOMEBREW_DDL)
        conn.commit()
    finally:
        conn.close()


def _deep_merge(base: dict[str, Any], patch: dict[str, Any]) -> dict[str, Any]:
    result = dict(base)
    for key, value in patch.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = value
    return result


def _as_dict(item: Any) -> dict[str, Any]:
    if isinstance(item, dict):
        return dict(item)
    if hasattr(item, "__dict__"):
        return dict(vars(item))
    return {}


class HomebrewRepository:
    def __init__(self, db_path: str | Path | None = None) -> None:
        self.db_path = Path(db_path) if db_path is not None else Path(settings.data_dir) / "campaign.db"
        ensure_homebrew_schema(self.db_path)

    @contextmanager
    def _connection(self):
        conn = sqlite3.connect(str(self.db_path), timeout=10.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def upsert_entity(self, payload: dict[str, Any]) -> dict[str, Any]:
        system = str(payload.get("system") or "2E").upper()
        if system not in ("1E", "2E"):
            raise ValueError("system must be 1E or 2E")
        category = str(payload.get("category") or "other")
        name = str(payload.get("name") or "").strip()
        if not name:
            raise ValueError("name is required")
        slug = _slug(payload.get("slug") or name)
        entity_id = str(payload.get("id") or f"HB:{system}:{category}:{slug}")
        traits = [str(value) for value in payload.get("traits") or [] if value]
        mechanics = payload.get("mechanics_json")
        if not isinstance(mechanics, str):
            mechanics = json.dumps(mechanics or {}, separators=(",", ":"), ensure_ascii=False)
        raw_text = str(payload.get("raw_text") or f"{name} | {system} {category} | Homebrew")
        now = _now()
        with self._connection() as conn:
            conn.execute(
                "INSERT INTO homebrew_entities (id, system, category, slug, name, level, rarity, "
                "source_book, license, is_remaster, mechanics_json, raw_text, created_at, updated_at) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?) "
                "ON CONFLICT(id) DO UPDATE SET system=excluded.system, category=excluded.category, "
                "slug=excluded.slug, name=excluded.name, level=excluded.level, rarity=excluded.rarity, "
                "source_book=excluded.source_book, license=excluded.license, "
                "is_remaster=excluded.is_remaster, mechanics_json=excluded.mechanics_json, "
                "raw_text=excluded.raw_text, updated_at=excluded.updated_at",
                (
                    entity_id,
                    system,
                    category,
                    slug,
                    name,
                    payload.get("level"),
                    str(payload.get("rarity") or "common"),
                    str(payload.get("source_book") or "Homebrew"),
                    str(payload.get("license") or "HOMEBREW"),
                    1 if payload.get("is_remaster", 1) else 0,
                    mechanics,
                    raw_text,
                    now,
                    now,
                ),
            )
            conn.execute("DELETE FROM homebrew_traits WHERE entity_id = ?", (entity_id,))
            conn.executemany(
                "INSERT OR IGNORE INTO homebrew_traits (entity_id, trait) VALUES (?,?)",
                [(entity_id, trait) for trait in traits],
            )
        return self.get_entity(entity_id) or {}

    def get_entity(self, entity_id: str) -> dict[str, Any] | None:
        with self._connection() as conn:
            row = conn.execute(
                "SELECT * FROM homebrew_entities WHERE id = ?", (entity_id,)
            ).fetchone()
            if row is None:
                return None
            result = dict(row)
            result["traits"] = [
                r[0]
                for r in conn.execute(
                    "SELECT trait FROM homebrew_traits WHERE entity_id = ? ORDER BY trait",
                    (entity_id,),
                )
            ]
            return result

    def list_entities(self, system: str | None = None, category: str | None = None) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if system:
            clauses.append("system = ?")
            params.append(system.upper())
        if category:
            clauses.append("category = ?")
            params.append(category)
        where = " AND ".join(clauses)
        sql = "SELECT id FROM homebrew_entities"
        if where:
            sql += f" WHERE {where}"
        sql += " ORDER BY name"
        with self._connection() as conn:
            return [self.get_entity(str(r[0])) or {} for r in conn.execute(sql, params)]

    def delete_entity(self, entity_id: str) -> bool:
        with self._connection() as conn:
            cursor = conn.execute("DELETE FROM homebrew_entities WHERE id = ?", (entity_id,))
            return cursor.rowcount > 0

    def set_override(
        self,
        campaign_id: str,
        target_entity_id: str,
        override_mode: str,
        homebrew_entity_id: str | None = None,
        patch_json: dict[str, Any] | str | None = None,
        notes: str = "",
    ) -> dict[str, Any]:
        if override_mode not in ("REPLACE", "PATCH", "DISABLE"):
            raise ValueError("override_mode must be REPLACE, PATCH or DISABLE")
        if override_mode == "REPLACE" and not homebrew_entity_id:
            raise ValueError("REPLACE requires homebrew_entity_id")
        patch = patch_json if isinstance(patch_json, str) else json.dumps(
            patch_json or {}, separators=(",", ":"), ensure_ascii=False
        )
        now = _now()
        with self._connection() as conn:
            conn.execute(
                "INSERT INTO campaign_rule_overrides (campaign_id, target_entity_id, override_mode, "
                "homebrew_entity_id, patch_json, notes, created_at, updated_at) "
                "VALUES (?,?,?,?,?,?,?,?) ON CONFLICT(campaign_id, target_entity_id) DO UPDATE SET "
                "override_mode=excluded.override_mode, homebrew_entity_id=excluded.homebrew_entity_id, "
                "patch_json=excluded.patch_json, notes=excluded.notes, updated_at=excluded.updated_at",
                (campaign_id, target_entity_id, override_mode, homebrew_entity_id, patch, notes, now, now),
            )
        return self.get_override(campaign_id, target_entity_id) or {}

    def get_override(self, campaign_id: str, target_entity_id: str) -> dict[str, Any] | None:
        with self._connection() as conn:
            row = conn.execute(
                "SELECT * FROM campaign_rule_overrides WHERE campaign_id = ? AND target_entity_id = ?",
                (campaign_id, target_entity_id),
            ).fetchone()
            return dict(row) if row is not None else None

    def list_overrides(self, campaign_id: str) -> list[dict[str, Any]]:
        with self._connection() as conn:
            return [
                dict(row)
                for row in conn.execute(
                    "SELECT * FROM campaign_rule_overrides WHERE campaign_id = ? ORDER BY target_entity_id",
                    (campaign_id,),
                )
            ]

    def delete_override(self, campaign_id: str, target_entity_id: str) -> bool:
        with self._connection() as conn:
            cursor = conn.execute(
                "DELETE FROM campaign_rule_overrides WHERE campaign_id = ? AND target_entity_id = ?",
                (campaign_id, target_entity_id),
            )
            return cursor.rowcount > 0

    def resolve_overlays(
        self,
        core_results: Iterable[Any],
        campaign_id: str | None = None,
        query: str | None = None,
        filters: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        overrides: dict[str, dict[str, Any]] = {}
        if campaign_id:
            overrides = {
                str(row["target_entity_id"]): dict(row)
                for row in self.list_overrides(campaign_id)
            }
        output: list[dict[str, Any]] = []
        for item in core_results:
            row = _as_dict(item)
            entity_id = str(row.get("id") or "")
            override = overrides.get(entity_id)
            if override is not None and override["override_mode"] == "DISABLE":
                continue
            if override is not None and override["override_mode"] == "REPLACE":
                replacement = self.get_entity(str(override.get("homebrew_entity_id") or ""))
                if replacement is not None:
                    output.append(self._to_result(replacement, "campaign_override"))
                    continue
            if override is not None and override["override_mode"] == "PATCH":
                patch = override.get("patch_json") or "{}"
                try:
                    patch_data = json.loads(patch) if isinstance(patch, str) else dict(patch)
                except (ValueError, TypeError):
                    patch_data = {}
                mechanics = row.get("mechanics")
                if isinstance(mechanics, str):
                    try:
                        mechanics = json.loads(mechanics)
                    except ValueError:
                        mechanics = {}
                elif not isinstance(mechanics, dict):
                    mechanics = {}
                for field in ("mechanics", "raw_text", "source_book"):
                    if field in patch_data:
                        row[field] = patch_data[field]
                row["mechanics"] = _deep_merge(mechanics, patch_data.get("mechanics", {}))
                row["origin"] = "campaign_patch"
            else:
                row.setdefault("origin", "core")
            output.append(row)
        active_targets = set(overrides)
        for homebrew in self.list_entities():
            if homebrew["id"] in active_targets:
                continue
            if not self._matches(homebrew, query, filters or {}):
                continue
            output.append(self._to_result(homebrew, "homebrew"))
        return output

    def _to_result(self, entity: dict[str, Any], origin: str) -> dict[str, Any]:
        try:
            mechanics = json.loads(entity.get("mechanics_json") or "{}")
        except (ValueError, TypeError):
            mechanics = {}
        return {
            "id": entity["id"],
            "name": entity["name"],
            "system": entity["system"],
            "category": entity["category"],
            "source_book": entity["source_book"],
            "license": entity["license"],
            "level": entity.get("level"),
            "rarity": entity.get("rarity"),
            "mechanics": mechanics,
            "content": entity.get("raw_text") or "",
            "raw_text": entity.get("raw_text") or "",
            "traits": entity.get("traits") or [],
            "origin": origin,
        }

    def _matches(self, entity: dict[str, Any], query: str | None, filters: dict[str, Any]) -> bool:
        if filters.get("system") and entity.get("system") != str(filters["system"]).upper():
            return False
        if filters.get("category") and entity.get("category") != filters["category"]:
            return False
        level = entity.get("level")
        min_level = filters.get("min_level")
        max_level = filters.get("max_level")
        if min_level is not None and (level is None or level < min_level):
            return False
        if max_level is not None and (level is None or level > max_level):
            return False
        if filters.get("remaster_only") and not entity.get("is_remaster"):
            return False
        traits = set(entity.get("traits") or [])
        for wanted in filters.get("traits") or []:
            if wanted in traits or f"tradition:{wanted}" in traits or f"class_spell:{wanted}" in traits:
                continue
            return False
        if query and query.strip().lower() not in str(entity.get("name") or "").lower():
            if query.strip().lower() not in str(entity.get("raw_text") or "").lower():
                return False
        return True
