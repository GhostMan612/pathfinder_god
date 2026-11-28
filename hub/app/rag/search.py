# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.

from __future__ import annotations

import json
import os
import re
import sqlite3
from dataclasses import dataclass
from pathlib import Path

from app.rag._fts import build_match_query as _safe_match_query

_1E_ALIASES = {"1e", "pf1", "pf1e", "pathfinder 1e", "pathfinder1", "pathfinder first edition"}
_2E_ALIASES = {"2e", "pf2", "pf2e", "pathfinder 2e", "pathfinder2", "pathfinder second edition"}
_BOTH_ALIASES = {"both", "all", "any", "default", ""}
_EDITION_DB_HINTS = {
    "1e": {"pathfinder_god.db", "pathfinder_rag.db", "pathfinder_rag_v2.db", "pathfinder_rag_v2_spoke.db", "pathfinder_1e_rag.db"},
    "2e": {"pathfinder_god.db", "pathfinder_rag.db", "pathfinder_rag_v2.db", "pathfinder_rag_v2_spoke.db", "pathfinder_2e_rag.db"},
}
_V2_TABLES = {"entities", "rules_fts", "entity_traits", "entity_edges"}
_BM25_WEIGHTS = (1.0, 1.0, 10.0, 1.0, 1.0)


def normalize_edition(raw_edition: str | None) -> str:
    if raw_edition is None:
        return "both"
    cleaned = str(raw_edition).strip().lower()
    if cleaned in _1E_ALIASES:
        return "1e"
    if cleaned in _2E_ALIASES:
        return "2e"
    if cleaned in _BOTH_ALIASES:
        return "both"
    return cleaned


def _data_dir() -> Path:
    return Path(os.environ.get("PFGOD_DATA_DIR", "data"))


def resolve_rag_db_path() -> Path:
    override = os.environ.get("PFGOD_RAG_DB")
    if override:
        return Path(override)
    data = _data_dir()
    for name in (
        "pathfinder_rag_v2.db",
        "pathfinder_rag_v2_spoke.db",
        "pathfinder_rag.db",
        "pathfinder_god.db",
    ):
        candidate = data / name
        if candidate.is_file():
            return candidate
    return data / "pathfinder_rag_v2.db"


def discover_db_paths() -> list[Path]:
    paths: list[Path] = []
    primary = resolve_rag_db_path()
    if primary.is_file():
        paths.append(primary)
    data = _data_dir()
    for name in ("pathfinder_rag.db", "pathfinder_rag_v2_spoke.db", "pathfinder_1e_rag.db", "pathfinder_2e_rag.db"):
        candidate = data / name
        if candidate.is_file() and candidate not in paths:
            paths.append(candidate)
    return paths


@dataclass(frozen=True)
class RuleHit:
    name: str
    content: str
    system: str = ""
    category: str = ""
    source_book: str = ""
    origin: str = "core"
    entity_id: str = ""

    def as_context_block(self, max_chars: int = 1200) -> str:
        header = self.name or "Rule"
        if self.system:
            header = f"{self.system.upper()} | {header}"
        body = self.content[:max_chars]
        return f"[{header}]\n{body}"


def _build_match_query(search_term: str) -> str:
    clean = re.sub(r"[^\w\s]", " ", search_term)
    words = [w for w in clean.split() if len(w) > 3]
    return " OR ".join(words) if words else (clean.strip() or search_term)


def _connect(path: Path) -> sqlite3.Connection | None:
    if not path.is_file():
        return None
    try:
        conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=10.0)
        conn.execute("PRAGMA busy_timeout = 10000")
        return conn
    except sqlite3.Error:
        return None


def _tables(conn: sqlite3.Connection) -> set[str]:
    return {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type IN ('table','view')")}


def _has_column(conn: sqlite3.Connection, table: str, column: str) -> bool:
    return any(row[1] == column for row in conn.execute(f"PRAGMA table_info({table})"))


def _is_v2(conn: sqlite3.Connection) -> bool:
    tables = _tables(conn)
    return _V2_TABLES.issubset(tables)


def _v2_rows(conn: sqlite3.Connection, tier: int, match_query: str, raw_query: str, system: str | None, limit: int) -> list[RuleHit]:
    columns = "e.id, e.system, e.category, e.name, e.source_book, e.raw_text"
    order = f"bm25(rules_fts, {', '.join(str(w) for w in _BM25_WEIGHTS)})"
    params: list[object] = []
    system_clause = ""
    if system:
        system_clause = " AND e.system = ?"
        params.append(system)
    if tier == 1:
        params = [raw_query.strip()] + params + [limit]
        sql = (
            f"SELECT {columns} FROM entities AS e WHERE e.name COLLATE NOCASE = ?"
            f"{system_clause} ORDER BY (e.system = '2E' AND e.is_remaster = 1) DESC, "
            "(e.source_book != 'Unknown Source') DESC, e.name LIMIT ?"
        )
    else:
        source_clause = "!=" if tier == 2 else "="
        params = [match_query] + params + [limit]
        sql = (
            f"SELECT {columns} FROM rules_fts "
            "JOIN entities AS e ON rules_fts.rowid = e.rowid "
            f"WHERE rules_fts MATCH ? AND e.source_book {source_clause} 'Unknown Source'"
            f"{system_clause} ORDER BY {order} LIMIT ?"
        )
    try:
        rows = conn.execute(sql, params).fetchall()
    except sqlite3.Error:
        return []
    return [
        RuleHit(
            entity_id=str(r[0] or ""),
            system=str(r[1] or ""),
            category=str(r[2] or ""),
            name=str(r[3] or ""),
            source_book=str(r[4] or ""),
            content=str(r[5] or ""),
        )
        for r in rows
        if r and r[5]
    ]


def search_rules_v2(
    query: str,
    system: str | None = None,
    category: str | None = None,
    traits: list[str] | None = None,
    min_level: int | None = None,
    max_level: int | None = None,
    rarity: str | None = None,
    remaster_only: bool = False,
    license_filter: str | None = None,
    limit: int = 10,
    campaign_id: str | None = None,
    include_homebrew: bool = True,
) -> list[RuleHit]:
    conn = _connect(resolve_rag_db_path())
    if conn is None:
        return []
    try:
        if not _is_v2(conn):
            return []
        clauses: list[str] = []
        params: list[object] = []
        if system:
            normalized = normalize_edition(system)
            if normalized in ("1e", "2e"):
                clauses.append("e.system = ?")
                params.append(normalized.upper())
        if category:
            clauses.append("e.category = ?")
            params.append(category)
        if min_level is not None:
            clauses.append("e.level >= ?")
            params.append(min_level)
        if max_level is not None:
            clauses.append("e.level <= ?")
            params.append(max_level)
        if rarity:
            clauses.append("e.rarity = ?")
            params.append(rarity)
        if remaster_only:
            clauses.append("e.is_remaster = 1")
        if license_filter:
            clauses.append("e.license = ?")
            params.append(license_filter.upper())
        for trait in traits or []:
            clauses.append(
                "EXISTS (SELECT 1 FROM entity_traits AS et WHERE et.entity_id = e.id "
                "AND et.trait IN (?, ?, ?))"
            )
            params.extend((trait, f"tradition:{trait}", f"class_spell:{trait}"))
        match_query = _safe_match_query(query)
        if not match_query:
            return []
        where = " AND ".join(clauses)
        where_sql = f" AND {where}" if where else ""
        order = f"bm25(rules_fts, {', '.join(str(w) for w in _BM25_WEIGHTS)})"
        exact = str(query or "").strip()
        sql = (
            "SELECT e.id, e.system, e.category, e.name, e.source_book, e.raw_text "
            "FROM rules_fts JOIN entities AS e ON rules_fts.rowid = e.rowid "
            f"WHERE rules_fts MATCH ?{where_sql} "
            f"ORDER BY (e.name COLLATE NOCASE = ?) DESC, {order} LIMIT ?"
        )
        rows = conn.execute(sql, [match_query, *params, exact, limit]).fetchall()
        hits = [
            RuleHit(
                entity_id=str(r[0] or ""),
                system=str(r[1] or ""),
                category=str(r[2] or ""),
                name=str(r[3] or ""),
                source_book=str(r[4] or ""),
                content=str(r[5] or ""),
            )
            for r in rows
            if r and r[5]
        ]
    except sqlite3.Error:
        return []
    finally:
        conn.close()
    if not include_homebrew:
        return hits
    from app.db.homebrew_repo import HomebrewRepository

    try:
        resolved = HomebrewRepository().resolve_overlays(
            [
                {
                    "id": hit.entity_id,
                    "name": hit.name,
                    "system": hit.system,
                    "category": hit.category,
                    "source_book": hit.source_book,
                    "content": hit.content,
                    "raw_text": hit.content,
                    "license": "",
                    "level": None,
                    "mechanics": {},
                }
                for hit in hits
            ],
            campaign_id=campaign_id,
            query=query,
            filters={
                "system": system,
                "category": category,
                "traits": traits,
                "min_level": min_level,
                "max_level": max_level,
                "remaster_only": remaster_only,
            },
        )
    except (OSError, ValueError, sqlite3.Error):
        return hits
    return [
        RuleHit(
            name=str(row.get("name") or ""),
            content=str(row.get("content") or row.get("raw_text") or ""),
            system=str(row.get("system") or ""),
            category=str(row.get("category") or ""),
            source_book=str(row.get("source_book") or ""),
            origin=str(row.get("origin") or "core"),
            entity_id=str(row.get("id") or ""),
        )
        for row in resolved[:limit]
    ]


def get_entity_with_graph(
    entity_id: str,
    max_edges: int = 25,
    campaign_id: str | None = None,
    include_homebrew: bool = True,
) -> dict[str, object]:
    conn = _connect(resolve_rag_db_path())
    if conn is None:
        return {}
    try:
        if not _is_v2(conn):
            return {}
        row = conn.execute(
            "SELECT id, system, category, name, source_book, license, is_remaster, "
            "json(mechanics_jsonb) FROM entities WHERE id = ?",
            (entity_id,),
        ).fetchone()
        if row is None:
            return {}
        mechanics_text = row[7]
        mechanics = json.loads(mechanics_text) if mechanics_text else {}
        traits = [
            r[0]
            for r in conn.execute(
                "SELECT trait FROM entity_traits WHERE entity_id = ? ORDER BY trait",
                (entity_id,),
            )
        ]
        outgoing = [
            {"rel_type": r[0], "dst_id": r[1], "dst_raw": r[2]}
            for r in conn.execute(
                "SELECT rel_type, dst_id, dst_raw FROM entity_edges WHERE src_id = ? "
                "ORDER BY rel_type, dst_raw LIMIT ?",
                (entity_id, max_edges),
            )
        ]
        incoming = [
            {"rel_type": r[0], "src_id": r[1], "dst_raw": r[2]}
            for r in conn.execute(
                "SELECT rel_type, src_id, dst_raw FROM entity_edges WHERE dst_id = ? "
                "ORDER BY rel_type, dst_raw LIMIT ?",
                (entity_id, max_edges),
            )
        ]
        result: dict[str, object] = {
            "id": row[0],
            "system": row[1],
            "category": row[2],
            "name": row[3],
            "source_book": row[4],
            "license": row[5],
            "is_remaster": row[6],
            "mechanics": mechanics,
            "traits": traits,
            "outgoing_edges": outgoing,
            "incoming_edges": incoming,
            "origin": "core",
        }
        if campaign_id and include_homebrew:
            from app.db.homebrew_repo import HomebrewRepository

            override = HomebrewRepository().get_override(campaign_id, entity_id)
            if override is not None:
                mode = str(override.get("override_mode") or "")
                if mode == "DISABLE":
                    return {}
                if mode == "REPLACE":
                    replacement = HomebrewRepository().get_entity(
                        str(override.get("homebrew_entity_id") or "")
                    )
                    if replacement is not None:
                        try:
                            mechanics = json.loads(replacement.get("mechanics_json") or "{}")
                        except ValueError:
                            mechanics = {}
                        return {
                            "id": replacement["id"],
                            "system": replacement["system"],
                            "category": replacement["category"],
                            "name": replacement["name"],
                            "source_book": replacement["source_book"],
                            "license": replacement["license"],
                            "is_remaster": replacement["is_remaster"],
                            "mechanics": mechanics,
                            "traits": replacement.get("traits") or [],
                            "outgoing_edges": [],
                            "incoming_edges": [],
                            "origin": "campaign_override",
                        }
                if mode == "PATCH":
                    try:
                        patch = json.loads(override.get("patch_json") or "{}")
                    except ValueError:
                        patch = {}
                    if isinstance(patch, dict):
                        for field in ("source_book", "raw_text"):
                            if field in patch:
                                result[field] = patch[field]
                        if "mechanics" in patch and isinstance(patch["mechanics"], dict):
                            merged = dict(result.get("mechanics") or {})
                            merged.update(patch["mechanics"])
                            result["mechanics"] = merged
                        result["origin"] = "campaign_patch"
        return result
    except (sqlite3.Error, ValueError):
        return {}
    finally:
        conn.close()


def hybrid_search_v2(
    query: str,
    query_embedding: tuple[float, ...] | list[float] | None = None,
    campaign_id: str | None = None,
    include_homebrew: bool = True,
    limit: int = 10,
    **filters: object,
) -> list[RuleHit]:
    lexical = search_rules_v2(
        query,
        campaign_id=campaign_id,
        include_homebrew=include_homebrew,
        limit=max(limit * 2, limit),
        **filters,
    )
    if query_embedding is None:
        return lexical[:limit]
    try:
        from app.config import settings
        from app.rag.semantic_spine.store import SemanticStore

        store = SemanticStore(settings.semantic_index_path, resolve_rag_db_path())
        vector_hits = store.search_vector(query_embedding, "both", limit=max(limit * 2, limit))
    except Exception:
        return lexical[:limit]
    if not vector_hits:
        return lexical[:limit]
    k = 60
    scores: dict[str, float] = {}
    hits_by_key: dict[str, RuleHit] = {}
    for rank, hit in enumerate(lexical, start=1):
        key = hit.name.strip().lower()
        scores[key] = scores.get(key, 0.0) + 1.0 / (k + rank)
        hits_by_key.setdefault(key, hit)
    for rank, hit in enumerate(vector_hits, start=1):
        name = str(getattr(getattr(hit, "record", None), "name", "") or "")
        key = name.strip().lower()
        scores[key] = scores.get(key, 0.0) + 1.0 / (k + rank)
        if key not in hits_by_key:
            content = str(
                getattr(hit, "chunk_text", "")
                or getattr(getattr(hit, "record", None), "content", "")
                or ""
            )
            hits_by_key[key] = RuleHit(name=name, content=content)
    ordered = sorted(hits_by_key, key=lambda key: (-scores.get(key, 0.0), key))
    return [hits_by_key[key] for key in ordered[:limit]]


class Retriever:
    def __init__(self, db_paths: list[Path], rag_limit: int = 4) -> None:
        self._explicit = bool(db_paths)
        self._db_paths = list(db_paths) if db_paths else discover_db_paths()
        self._rag_limit = rag_limit

    @staticmethod
    def _connect(db_path: Path) -> sqlite3.Connection | None:
        return _connect(db_path)

    @staticmethod
    def _tables(conn: sqlite3.Connection) -> set[str]:
        return _tables(conn)

    @staticmethod
    def _has_column(conn: sqlite3.Connection, table: str, column: str) -> bool:
        return _has_column(conn, table, column)

    def search(self, query: str, edition: str = "both", limit: int | None = None) -> list[RuleHit]:
        limit = limit or self._rag_limit
        edition = normalize_edition(edition)
        if edition == "2e":
            return self._search_editions(query, ["2e"], limit)
        if edition == "1e":
            return self._search_editions(query, ["1e"], limit)
        return self._search_editions(query, ["2e", "1e", "both"], limit)

    def build_context(self, query: str, edition: str = "both", limit: int | None = None) -> str:
        hits = self.search(query, edition=edition, limit=limit)
        if hits:
            return "\n\n".join(h.as_context_block() for h in hits)
        edition_norm = normalize_edition(edition)
        edition_label = (
            "Pathfinder 2e"
            if edition_norm == "2e"
            else "Pathfinder 1e"
            if edition_norm == "1e"
            else "Pathfinder"
        )
        return (
            f"No local {edition_label} rule hit was found in the databases. Answer as a "
            "knowledgeable GM using broad Pathfinder principles and clearly state any "
            "assumptions."
        )

    def _search_editions(self, query: str, order: list[str], limit: int) -> list[RuleHit]:
        for edition in order:
            hits = self._search_one_edition(query, edition, limit)
            if hits:
                return hits
        return []

    def _candidate_dbs(self, edition: str) -> list[Path]:
        out: list[Path] = []
        seen: set[Path] = set()
        hint = _EDITION_DB_HINTS.get(edition)
        for path in self._db_paths:
            if path in seen or not path.exists():
                continue
            if hint is None or self._explicit or path.name in hint:
                out.append(path)
            seen.add(path)
        return out

    def _search_one_edition(self, query: str, edition: str, limit: int) -> list[RuleHit]:
        match_query = _safe_match_query(query) or _build_match_query(query)
        results: list[RuleHit] = []
        for db_path in self._candidate_dbs(edition):
            conn = _connect(db_path)
            if conn is None:
                continue
            try:
                results.extend(self._query_conn(conn, query, match_query, edition, limit))
            except sqlite3.Error as exc:
                print(f"[RAG] query failed for {db_path.name}: {exc}")
            finally:
                conn.close()
            if len(results) >= limit:
                break
        return results[:limit]

    def _query_conn(
        self,
        conn: sqlite3.Connection,
        raw_query: str,
        match_query: str,
        edition: str,
        limit: int,
    ) -> list[RuleHit]:
        tables = _tables(conn)
        if _is_v2(conn):
            system = edition.upper() if edition in ("1e", "2e") else None
            results: list[RuleHit] = []
            seen: set[tuple[str, str]] = set()
            for tier in (1, 2, 3):
                if len(results) >= limit:
                    break
                for hit in _v2_rows(conn, tier, match_query, raw_query, system, limit):
                    key = (hit.system.lower(), hit.name.lower())
                    if key in seen:
                        continue
                    seen.add(key)
                    results.append(hit)
                    if len(results) >= limit:
                        break
            return results[:limit]
        if "rules" in tables and _has_column(conn, "rules", "raw_content"):
            has_system = _has_column(conn, "rules", "system")
            try:
                if has_system and edition in ("1e", "2e"):
                    cur = conn.execute(
                        "SELECT system, category, name, source_book, raw_content "
                        "FROM rules WHERE system=? AND rules MATCH ? "
                        "ORDER BY rank LIMIT ?",
                        (edition.upper(), match_query, limit),
                    )
                else:
                    cur = conn.execute(
                        "SELECT system, category, name, source_book, raw_content "
                        "FROM rules WHERE rules MATCH ? ORDER BY rank LIMIT ?",
                        (match_query, limit),
                    )
                rows = cur.fetchall()
            except sqlite3.OperationalError:
                like = f"%{raw_query}%"
                cols = "system, category, name, source_book, raw_content" if has_system else \
                       "'' , '', name, '', raw_content"
                rows = conn.execute(
                    f"SELECT {cols} FROM rules WHERE name LIKE ? OR raw_content LIKE ? LIMIT ?",
                    (like, like, limit),
                ).fetchall()
            return [
                RuleHit(
                    system=str(r[0] or ""), category=str(r[1] or ""), name=str(r[2] or ""),
                    source_book=str(r[3] or ""), content=str(r[4] or ""),
                )
                for r in rows if r and r[4]
            ]
        if "rules_fts" in tables and "rules" in tables:
            cur = conn.execute(
                "SELECT rules.name, rules.raw_content FROM rules_fts "
                "JOIN rules ON rules_fts.rowid = rules.id "
                "WHERE rules_fts MATCH ? ORDER BY rank LIMIT ?",
                (match_query, limit),
            )
            return [RuleHit(name=str(r[0] or ""), content=str(r[1] or "")) for r in cur.fetchall() if r and r[1]]
        if "chunks" in tables:
            cur = conn.execute("SELECT source, content FROM chunks WHERE chunks MATCH ? LIMIT ?", (match_query, limit))
            return [RuleHit(name=str(r[0] or ""), content=str(r[1] or "")) for r in cur.fetchall() if r and r[1]]
        if "items" in tables:
            cur = conn.execute("SELECT name, content FROM items WHERE items MATCH ? LIMIT ?", (match_query, limit))
            return [RuleHit(name=str(r[0] or ""), content=str(r[1] or "")) for r in cur.fetchall() if r and r[1]]
        return []
