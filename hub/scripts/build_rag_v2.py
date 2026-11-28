# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.

from __future__ import annotations

import argparse
import gzip
import json
import os
import re
import sqlite3
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))
from importers.foundry_pf1e_v2 import iter_documents as pf1e_documents
from importers.foundry_pf2e_v2 import iter_documents as pf2e_documents

EXTERNAL = Path("hub/scripts/external")
SCHEMA = SCRIPT_DIR / "schema_rag_v2.sql"
MANIFEST = EXTERNAL / "UPSTREAM_MANIFEST.json"
SLUG_RE = re.compile(r"[^a-z0-9]+")
TAG_RE = re.compile(r"<[^>]+>")
MECHANICS_KEEP = {
    "level", "rarity", "actions", "actionType", "traditions", "prerequisites",
    "range", "area", "duration", "defense",
    "hp", "ac", "saves", "perception", "speed", "strikes", "iwr",
}
ATTRIBUTES_KEEP = {
    "hp", "ac", "saves", "perception", "speed",
    "immunities", "weaknesses", "resistances",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    parser.add_argument("--profile", choices=("hub", "spoke"), default="hub")
    parser.add_argument("--validate", action="store_true")
    parser.add_argument("--report")
    return parser.parse_args()


def slugify(value: str) -> str:
    text = SLUG_RE.sub("-", str(value or "").strip().lower()).strip("-")
    return text or "unnamed"


def slim_mechanics(mechanics: dict[str, Any]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key in MECHANICS_KEEP:
        if key not in mechanics:
            continue
        value = mechanics[key]
        if isinstance(value, list):
            value = value[:3]
        if isinstance(value, (str, int, float, bool)) or isinstance(value, (list, dict)):
            result[key] = value
    attributes = mechanics.get("attributes")
    if isinstance(attributes, dict):
        result["attributes"] = {
            key: value for key, value in attributes.items() if key in ATTRIBUTES_KEEP
        }
    return result


def slim_raw_text(text: str) -> str:
    cleaned = " ".join(TAG_RE.sub(" ", str(text or "")).split())
    return cleaned[:70]


def git_commit(path: Path) -> str:
    result = subprocess.run(
        ["git", "-C", str(path), "rev-parse", "HEAD"],
        capture_output=True,
        text=True,
    )
    return result.stdout.strip() if result.returncode == 0 else ""


def jsonb_supported(conn: sqlite3.Connection) -> bool:
    try:
        conn.execute("select jsonb(?)", ('{"a":1}',)).fetchone()
        return True
    except sqlite3.OperationalError:
        return False


def encoded(conn: sqlite3.Connection, value: dict[str, Any] | None, use_jsonb: bool) -> Any:
    if value is None:
        return None
    text = json.dumps(value, separators=(",", ":"), ensure_ascii=False)
    if use_jsonb:
        return conn.execute("select jsonb(?)", (text,)).fetchone()[0]
    return text.encode("utf-8")


def build(out: Path, profile: str = "hub") -> dict[str, Any]:
    if not EXTERNAL.is_dir():
        raise SystemExit(f"missing upstream directory: {EXTERNAL}")
    tmp = out.with_name(out.name + ".tmp")
    for suffix in ("", "-wal", "-shm"):
        path = Path(str(tmp) + suffix)
        if path.exists():
            path.unlink()
    out.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(tmp))
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA.read_text(encoding="utf-8"))
    if profile == "spoke":
        conn.execute("DROP TABLE rules_fts")
        conn.execute(
            "CREATE VIRTUAL TABLE rules_fts USING fts5("
            "system, category, name, source_book, raw_text, "
            "content='entities', content_rowid='rowid', "
            "tokenize='unicode61', detail=none)"
        )
    use_jsonb = jsonb_supported(conn)
    mechanics_expr = "jsonb(?)" if use_jsonb else "?"

    docs: list[dict[str, Any]] = []
    docs.extend(pf2e_documents(EXTERNAL))
    docs.extend(pf1e_documents(EXTERNAL))
    if profile == "spoke":
        docs = [
            doc
            for doc in docs
            if not (
                doc["entity"]["system"] == "1E"
                and doc["entity"]["category"] == "other"
            )
        ]
        for doc in docs:
            doc["entity"]["mechanics"] = slim_mechanics(doc["entity"]["mechanics"])
            doc["entity"]["raw_text"] = slim_raw_text(doc["entity"]["raw_text"])

    groups: dict[str, list[int]] = defaultdict(list)
    for index, doc in enumerate(docs):
        groups[str(doc["entity"]["id"])].append(index)
    assignment: dict[int, str] = {}
    assigned: set[str] = set()
    for base_id, indices in groups.items():
        remastered = [i for i in indices if docs[i]["entity"]["is_remaster"] == 1]
        primary = remastered[0] if remastered else indices[0]
        assignment[primary] = base_id
        assigned.add(base_id)
        for index in indices:
            if index == primary:
                continue
            suffix = slugify(str(docs[index]["entity"]["source_book"]))
            candidate = f"{base_id}:{suffix}"
            counter = 2
            while candidate in assigned:
                candidate = f"{base_id}:{suffix}-{counter}"
                counter += 1
            assignment[index] = candidate
            assigned.add(candidate)

    insert_entity = (
        "INSERT INTO entities (id, system, category, slug, name, level, rarity, "
        "source_book, license, is_remaster, upstream_uuid, mechanics_jsonb, raw_text) "
        f"VALUES (?,?,?,?,?,?,?,?,?,?,?,{mechanics_expr},?)"
    )
    insert_trait = "INSERT OR IGNORE INTO entity_traits (entity_id, trait) VALUES (?,?)"
    insert_edge = (
        "INSERT INTO entity_edges (src_id, rel_type, dst_raw, meta_jsonb) "
        f"VALUES (?,?,?,{mechanics_expr})"
    )
    for index, doc in enumerate(docs):
        final_id = assignment[index]
        entity = dict(doc["entity"])
        entity["id"] = final_id
        mechanics_text = json.dumps(entity["mechanics"], separators=(",", ":"), ensure_ascii=False)
        conn.execute(
            insert_entity,
            (
                entity["id"],
                entity["system"],
                entity["category"],
                entity["slug"],
                entity["name"],
                entity["level"],
                entity["rarity"],
                entity["source_book"],
                entity["license"],
                entity["is_remaster"],
                entity["upstream_uuid"],
                mechanics_text,
                entity["raw_text"],
            ),
        )
        for trait in doc["traits"]:
            conn.execute(insert_trait, (final_id, trait))
        for edge in doc["edges"]:
            edge_meta = None if profile == "spoke" else edge["meta"]
            if edge_meta is not None:
                edge_meta = json.dumps(edge_meta, separators=(",", ":"), ensure_ascii=False)
            conn.execute(
                insert_edge,
                (final_id, edge["rel_type"], edge["dst_raw"], edge_meta),
            )
    conn.commit()

    uuid_to_id: dict[str, str] = {}
    tail_to_id: dict[str, str] = {}
    slug_to_id: dict[tuple[str, str, str], str] = {}
    name_to_id: dict[tuple[str, str, str], str] = {}
    sysname_to_id: dict[tuple[str, str], str] = {}
    system_by_id: dict[str, str] = {}
    for entity_id, system, category, slug, name, upstream_uuid in conn.execute(
        "SELECT id, system, category, slug, name, upstream_uuid FROM entities"
    ):
        system_by_id[entity_id] = system
        if upstream_uuid:
            uuid_to_id[upstream_uuid] = entity_id
            tail_to_id[upstream_uuid.rsplit(".", 1)[-1]] = entity_id
        slug_to_id[(system, category, slug)] = entity_id
        name_to_id[(system, category, str(name).lower())] = entity_id
        sysname_to_id.setdefault((system, str(name).lower()), entity_id)

    def resolve(rel_type: str, dst_raw: str, system: str) -> str | None:
        if rel_type == "UUID_REF":
            candidates = [dst_raw]
            if not dst_raw.startswith("Compendium."):
                candidates.append("Compendium." + dst_raw)
            for candidate in candidates:
                if candidate in uuid_to_id:
                    return uuid_to_id[candidate]
            tail = dst_raw.rsplit(".", 1)[-1]
            if tail in tail_to_id:
                return tail_to_id[tail]
            tail_slug = slugify(tail)
            for category in ("spell", "feat", "bestiary", "equipment", "condition", "action", "class", "class_feature", "hazard", "effect", "other"):
                found = slug_to_id.get((system, category, tail_slug))
                if found:
                    return found
            return None
        target_category = "spell" if rel_type == "CASTS_SPELL" else "feat"
        lowered = dst_raw.strip().lower()
        found = name_to_id.get((system, target_category, lowered))
        if found:
            return found
        target_slug = slugify(dst_raw)
        found = slug_to_id.get((system, target_category, target_slug))
        if found:
            return found
        if dst_raw in uuid_to_id:
            return uuid_to_id[dst_raw]
        return sysname_to_id.get((system, lowered))

    updates: list[tuple[str | None, int]] = []
    for edge_id, src_id, rel_type, dst_raw in conn.execute(
        "SELECT id, src_id, rel_type, dst_raw FROM entity_edges"
    ):
        updates.append((resolve(rel_type, dst_raw, system_by_id[src_id]), edge_id))
    conn.executemany("UPDATE entity_edges SET dst_id = ? WHERE id = ?", updates)
    conn.commit()
    if profile == "spoke":
        conn.execute("DELETE FROM entity_edges WHERE dst_id IS NULL")
        conn.execute("UPDATE entities SET upstream_uuid = NULL")
        for index in (
            "idx_entities_name_nocase",
            "idx_entities_uuid",
            "idx_entities_license",
            "idx_entities_slug",
            "idx_edges_dst_rel",
            "idx_edges_src_rel",
            "idx_traits_trait",
        ):
            conn.execute(f"DROP INDEX IF EXISTS {index}")
        conn.commit()

    conn.execute("INSERT INTO rules_fts(rules_fts) VALUES('rebuild')")
    conn.commit()

    manifest = {}
    if MANIFEST.is_file():
        manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    pf2_info = manifest.get("sources", {}).get("foundryvtt/pf2e", {})
    pf1_url = "https://gitlab.com/foundryvtt_pathfinder1e/foundryvtt-pathfinder1.git"
    content_url = "https://gitlab.com/foundryvtt_pathfinder1e/pf1-content.git"
    meta = {
        "schema_version": "2",
        "build_profile": profile,
        "pf2e_tag": pf2_info.get("tag", "pf2e-8.7.1"),
        "pf2e_commit": git_commit(EXTERNAL / "pf2e-git"),
        "pf1e_commit": git_commit(EXTERNAL / "pf1e-git"),
        "pf1e_content_commit": git_commit(EXTERNAL / "pf1e-content-git"),
        "sqlite_version": sqlite3.sqlite_version,
        "mechanics_encoding": "jsonb" if use_jsonb else "json_text",
        "entity_count": str(conn.execute("SELECT COUNT(*) FROM entities").fetchone()[0]),
        "trait_count": str(conn.execute("SELECT COUNT(*) FROM entity_traits").fetchone()[0]),
        "edge_count": str(conn.execute("SELECT COUNT(*) FROM entity_edges").fetchone()[0]),
        "built_at_utc": datetime.now(timezone.utc).isoformat(),
    }
    conn.executemany("INSERT INTO meta (key, value) VALUES (?,?)", meta.items())
    conn.commit()
    conn.execute("VACUUM")
    conn.commit()
    conn.execute("ANALYZE")
    conn.commit()
    integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
    conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    conn.commit()
    conn.close()
    for suffix in ("-wal", "-shm"):
        path = Path(str(tmp) + suffix)
        if path.exists():
            path.unlink()
    os.replace(tmp, out)
    return {"meta": meta, "integrity": integrity, "docs": len(docs)}


def collect(conn: sqlite3.Connection) -> dict[str, Any]:
    result: dict[str, Any] = {}
    result["by_system_category"] = conn.execute(
        "SELECT system, category, COUNT(*) FROM entities GROUP BY 1,2 ORDER BY 1,3 DESC"
    ).fetchall()
    result["by_license"] = conn.execute(
        "SELECT system, license, is_remaster, COUNT(*) FROM entities GROUP BY 1,2,3 ORDER BY 1,4 DESC"
    ).fetchall()
    result["unknown"] = conn.execute(
        "SELECT system, category, SUM(CASE WHEN source_book='Unknown Source' THEN 1 ELSE 0 END), "
        "COUNT(*) FROM entities GROUP BY 1,2 ORDER BY 1,4 DESC"
    ).fetchall()
    result["edges"] = conn.execute(
        "SELECT rel_type, COUNT(*), SUM(CASE WHEN dst_id IS NOT NULL THEN 1 ELSE 0 END) "
        "FROM entity_edges GROUP BY 1 ORDER BY 2 DESC"
    ).fetchall()
    result["unresolved_prefixes"] = conn.execute(
        "SELECT substr(dst_raw,1,60), COUNT(*) FROM entity_edges "
        "WHERE dst_id IS NULL AND rel_type='UUID_REF' GROUP BY 1 ORDER BY 2 DESC LIMIT 10"
    ).fetchall()
    samples: dict[str, Any] = {}

    def ranked_sample(query: str) -> list[tuple[Any, ...]]:
        rows = conn.execute(
            "SELECT e.name, e.system, e.category, e.source_book, e.license "
            "FROM entities AS e WHERE e.name COLLATE NOCASE = ? "
            "ORDER BY (e.system = '2E' AND e.is_remaster = 1) DESC, "
            "(e.source_book != 'Unknown Source') DESC LIMIT ?",
            (query, 5),
        ).fetchall()
        seen = {str(row[0]).lower() for row in rows}
        extra = conn.execute(
            "SELECT e.name, e.system, e.category, e.source_book, e.license "
            "FROM rules_fts JOIN entities AS e ON rules_fts.rowid = e.rowid "
            "WHERE rules_fts MATCH ? AND e.source_book != 'Unknown Source' "
            "ORDER BY bm25(rules_fts, 1.0, 1.0, 10.0, 1.0, 1.0) LIMIT ?",
            (" OR ".join(f'"{token}"' for token in query.split()), 10),
        ).fetchall()
        for row in extra:
            key = str(row[0]).lower()
            if key in seen:
                continue
            seen.add(key)
            rows.append(row)
            if len(rows) >= 5:
                break
        return rows[:5]

    for label in ("Blinded", "Caustic Blast", "Acid Splash", "Power Attack", "Alchemical Assessment"):
        samples[label] = ranked_sample(label)
    samples["Monster Core"] = conn.execute(
        "SELECT name, system, category, source_book, license FROM entities "
        "WHERE system='2E' AND category='bestiary' AND name LIKE '%Aapoph%' LIMIT 5"
    ).fetchall()
    samples["PF1e Spell"] = conn.execute(
        "SELECT name, system, category, source_book, license FROM entities "
        "WHERE system='1E' AND category='spell' LIMIT 3"
    ).fetchall()
    samples["PF1e Feat"] = conn.execute(
        "SELECT name, system, category, source_book, license FROM entities "
        "WHERE system='1E' AND category='feat' LIMIT 3"
    ).fetchall()
    result["samples"] = samples
    return result


class _CountingWriter:
    def __init__(self) -> None:
        self.total = 0

    def write(self, data: bytes) -> int:
        self.total += len(data)
        return len(data)

    def flush(self) -> None:
        return None

    def tell(self) -> int:
        return self.total


def validate(result: dict[str, Any], build_info: dict[str, Any], out: Path, profile: str = "hub") -> tuple[list[tuple[int, bool, str]], str]:
    gates: list[tuple[int, bool, str]] = []
    gates.append((1, build_info["integrity"] == "ok", f"integrity_check={build_info['integrity']}"))
    total_pf2 = 0
    unknown_pf2 = 0
    total_bestiary = 0
    unknown_bestiary = 0
    for system, category, unknown, total in result["unknown"]:
        if system != "2E":
            continue
        total_pf2 += total
        unknown_pf2 += unknown
        if category == "bestiary":
            total_bestiary += total
            unknown_bestiary += unknown
    overall_rate = unknown_pf2 / total_pf2 if total_pf2 else 1.0
    bestiary_rate = unknown_bestiary / total_bestiary if total_bestiary else 1.0
    gates.append(
        (
            2,
            overall_rate < 0.01 and bestiary_rate < 0.01,
            f"pf2e unknown overall={overall_rate:.4%} bestiary={bestiary_rate:.4%}",
        )
    )
    uuid_total = 0
    uuid_resolved = 0
    for rel_type, total, resolved in result["edges"]:
        if rel_type == "UUID_REF":
            uuid_total = total
            uuid_resolved = resolved or 0
    uuid_rate = uuid_resolved / uuid_total if uuid_total else 0.0
    gates.append((3, uuid_rate >= 0.95, f"UUID_REF resolved={uuid_rate:.4%} ({uuid_resolved}/{uuid_total})"))
    acid = len(result["samples"]["Acid Splash"])
    power = len(result["samples"]["Power Attack"])
    gates.append((4, acid > 0 and power > 0, f"sample acid_splash={acid} power_attack={power}"))

    raw_size = out.stat().st_size
    counter = _CountingWriter()
    with gzip.GzipFile(fileobj=counter, mode="wb", mtime=0) as target:
        with out.open("rb") as source:
            for chunk in iter(lambda: source.read(1024 * 1024), b""):
                target.write(chunk)
    gz_size = counter.total
    if profile == "spoke":
        gates.append(
            (
                5,
                raw_size < 50 * 1024 * 1024 and gz_size < 18 * 1024 * 1024,
                f"spoke raw={raw_size} gzip={gz_size}",
            )
        )
    total_pf1 = sum(total for system, _, _, total in result["unknown"] if system == "1E")
    unknown_pf1 = sum(unknown for system, _, unknown, _ in result["unknown"] if system == "1E")
    other_pf1 = sum(
        count
        for system, category, count in result["by_system_category"]
        if system == "1E" and category == "other"
    )
    pf1_unknown_rate = unknown_pf1 / total_pf1 if total_pf1 else 1.0
    pf1_other_rate = other_pf1 / total_pf1 if total_pf1 else 1.0
    gates.append(
        (
            6,
            pf1_other_rate < 0.05 and pf1_unknown_rate < 0.10,
            f"pf1e other={pf1_other_rate:.4%} unknown={pf1_unknown_rate:.4%}",
        )
    )
    lines = [
        "# RAG v2 build report",
        "",
        f"- built_at_utc: {build_info['meta']['built_at_utc']}",
        f"- schema_version: {build_info['meta']['schema_version']}",
        f"- build_profile: {build_info['meta'].get('build_profile', 'hub')}",
        f"- sqlite_version: {build_info['meta']['sqlite_version']}",
        f"- mechanics_encoding: {build_info['meta']['mechanics_encoding']}",
        f"- pf2e_tag: {build_info['meta']['pf2e_tag']}",
        f"- pf2e_commit: {build_info['meta']['pf2e_commit']}",
        f"- pf1e_commit: {build_info['meta']['pf1e_commit']}",
        f"- pf1e_content_commit: {build_info['meta']['pf1e_content_commit']}",
        f"- raw_bytes: {raw_size}",
        f"- gzipped_bytes: {gz_size}",
        f"- documents_seen: {build_info['docs']}",
        "",
        "## Gate summary",
        "",
    ]
    for number, passed, detail in gates:
        lines.append(f"- Gate {number}: {'PASS' if passed else 'FAIL'} — {detail}")
    lines.extend(["", "## counts by (system, category)", "", "| system | category | count |", "|---|---|---|"])
    for system, category, count in result["by_system_category"]:
        lines.append(f"| {system} | {category} | {count} |")
    lines.extend(["", "## counts by (system, license, is_remaster)", "", "| system | license | remaster | count |", "|---|---|---|---|"])
    for system, license_id, remaster, count in result["by_license"]:
        lines.append(f"| {system} | {license_id} | {remaster} | {count} |")
    lines.extend(
        [
            "",
            "## Unknown Source rates",
            "",
            f"- PF2e overall: {unknown_pf2}/{total_pf2} = {overall_rate:.4%}",
            f"- PF2e bestiary: {unknown_bestiary}/{total_bestiary} = {bestiary_rate:.4%}",
            f"- PF1e other: {other_pf1}/{total_pf1} = {pf1_other_rate:.4%}",
            f"- PF1e unknown: {unknown_pf1}/{total_pf1} = {pf1_unknown_rate:.4%}",
            "",
            "## edge resolution",
            "",
            "| rel_type | total | resolved | rate |",
            "|---|---|---|---|",
        ]
    )
    for rel_type, total, resolved in result["edges"]:
        resolved = resolved or 0
        rate = resolved / total if total else 0.0
        lines.append(f"| {rel_type} | {total} | {resolved} | {rate:.4%} |")
    lines.extend(["", "## top unresolved UUID_REF prefixes", ""])
    for prefix, count in result["unresolved_prefixes"]:
        lines.append(f"- {count} x {prefix}")
    lines.extend(["", "## sample queries", ""])
    for label, rows in result["samples"].items():
        lines.append(f"### {label}")
        lines.append("")
        for row in rows:
            lines.append(f"- {row}")
        lines.append("")
    return gates, "\n".join(lines) + "\n"


def main() -> None:
    args = parse_args()
    out = Path(args.out)
    build_info = build(out, args.profile)
    conn = sqlite3.connect(f"file:{out}?mode=ro", uri=True)
    result = collect(conn)
    conn.close()
    gates, report = validate(result, build_info, out, args.profile)
    if args.report:
        report_path = Path(args.report)
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(report, encoding="utf-8")
        print(f"report: {report_path}")
    for number, passed, detail in gates:
        print(f"Gate {number}: {'PASS' if passed else 'FAIL'} - {detail}")
    if args.validate and any(not passed for _, passed, _ in gates):
        raise SystemExit(2)


if __name__ == "__main__":
    main()
