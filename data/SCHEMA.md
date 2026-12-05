# Rules database schema

The Pathfinder rules live in SQLite databases under this `data/` directory on the
**laptop hub only**. They are 500MB+ and are **git-ignored** — never committed, never
shipped in the APK. This file documents their shape so the hub, tests, and the rebuild
scripts all agree.

## Files (searched in this order; first match wins per edition)

| File | Contents |
|---|---|
| `pathfinder_rag_v2.db` | **v2 — the primary DB** (hub serves this first). `entities` + `rules_fts` + `entity_traits` + `entity_edges`, `schema_version` 2 in `meta`. Built by `hub/scripts/build_rag_v2.py` via `rebuild_rags.py`. Full v2 schema: [`../hub/scripts/schema_rag_v2.sql`](../hub/scripts/schema_rag_v2.sql). |
| `pathfinder_rag_v2_spoke.db` | v2 spoke profile (slimmed, no 1E `other`, no unresolved edges) — the source for the gzipped device asset. |
| `pathfinder_rag.db` | **Legacy v1** — unified 1e + 2e, single FTS5 `rules` table. Read only when no v2 file exists; built by the superseded `build_rag.py` / `build_2e_rag.py`. |
| `pathfinder_god.db` | Combined "everything" DB (either edition). |
| `pathfinder_1e_rag.db` | Pathfinder 1e only. |
| `pathfinder_2e_rag.db` | Pathfinder 2e only. |

Configure a different directory with `PFGOD_DATA_DIR` (see `hub/.env.example`).

## Primary shape — the `rules` FTS5 table

The main schema is a single FTS5 table named `rules`:

| Column | Meaning |
|---|---|
| `system` | `"1E"` or `"2E"` (UPPERCASE — both hub and Spoke compare uppercase). |
| `category` | Canonical lowercase: `feat`, `spell`, `equipment`, `bestiary`, `action`, `background`, `ancestry`, `class`, `classfeature`, `ancestryfeature`, `heritage`, `archetype`, `deity`, `condition`, `skill`, `ritual`, `trait`, `hazard`, `boon`, `rule`, `affliction`, `technology`, `familiar abilities`, `campaign effects`. Book names are NEVER categories (they go in `source_book`). |
| `name` | The rule/entry name (e.g. `Flanking`, `Goblin Warrior`). |
| `source_book` | Where it came from (e.g. `Core Rulebook`, `Bestiary`). `Unknown Source` = legacy import, ranked last. |
| `raw_content` | Plain text (HTML stripped) — what RAG retrieves and feeds the LLM. |

Search ranking (hub `app/rag/search.py`, `app/rag/retriever.py`,
`app/rag/raw_fallback.py`; spoke `spoke_kt/.../data/repository/RuleRepository.kt`):
exact `name` match → FTS5 `rank` over known-source rows → FTS5 over `Unknown Source` rows,
deduped by lowercase name, 2E-first then 1E fallback.

Queried as full text:

```sql
SELECT system, category, name, source_book, raw_content
FROM rules
WHERE system = ?           -- '2E' first, then '1E' (the edition fallback)
  AND rules MATCH ?        -- FTS5 match expression
LIMIT ?;
```

**The bound value is UPPERCASE.** `hub/app/rag/search.py:200` binds
`edition.upper()`. Binding the raw lowercase `edition` returns **zero** hits
against the real 58MB DB, because the column stores `'1E'`/`'2E'` — this was a
live bug in `/ask`'s rule-context path and is fixed.

## Alternate shapes the hub also understands

`hub/app/rag/search.py` auto-detects the table layout, so older/alternate builds keep working:

- **`rules_fts` + `rules`** — separate FTS index joined to a content table on `rules.id`.
- **`chunks(source, content)`** — a generic chunked-text FTS table.
- **`items(name, content)`** — a generic named-entry FTS table.
- A non-FTS `rules` table falls back to `LIKE` matching.

## Rebuilding

```bash
C:\venv-hub\venv\Scripts\python.exe hub/scripts/rebuild_rags.py
```

Pipeline (`hub/scripts/`, all Genesis-headed):
- `build_rag_v2.py` — the current builder: upstream Foundry data in
  `external/` → v2 DB (`entities` + `rules_fts`), with validation gates
  (`--validate`) and a build report (`--report`).
- `rebuild_rags.py` — runs the v2 builder into
  `data/pathfinder_rag_v2.db.new`, re-checks (`integrity_check`, entity
  count, `schema_version` 2), backs the live DB up to `.bak`, and swaps.
  `--spoke` also builds the spoke profile and re-gzips the device asset.
- `build_rag.py` / `build_2e_rag.py` — SUPERSEDED Oct 2026 v1 builders
  (legacy `data/pathfinder_rag.db`, table `rules`); kept on disk for
  fallback only, no longer run by `rebuild_rags.py`.
- `db_normalize.py` — shared cleanup used by the v1 builders (canonical
  categories, book-like category repair, HTML strip, longest-wins dedupe
  preferring known sources).
- `importers/pf2ools_importer.py` — Pf2ools MIT JSON (`external/pf2ools-data`,
  backgrounds/conditions/skills with real sources; inserts + upgrades Unknown).
- `importers/psrd_importer.py` — official 1e PRD JSON (`external/psrd1e`,
  from devonjones/PSRD-Data tarball skipping Windows-illegal names).
- `importers/pathfinder_2_sqlite_importer.py` — jrmiller82 YAML (2e OGL).
- `scrapers/aon_2e_scraper.py`, `aon_1e_scraper.py`, `d20pfsrd_scraper.py` —
  rate-limited AoN/d20pfsrd fetchers (run targeted, not full-site).
- `sources.yaml` — source registry (priority, license, URLs).

After rebuilding the DB, re-bundle the phone asset with
`rebuild_rags.py --spoke` (gzips the spoke-profile v2 DB to
`spoke_kt/app/src/main/assets/rules/pathfinder_rag_rules.bin`) and bump
`DatabaseAssetManager.BUNDLE_VERSION` in
`spoke_kt/app/src/main/java/com/pathfindergod/spoke/data/local/DatabaseAssetManager.kt`.
