# Rules database

One FTS5 table, two editions, 44,620 rows. The laptop owns the master copy;
the phone ships a gzip of it inside the APK.

## Shape

`data/pathfinder_rag.db`, table `rules` (FTS5: `name, raw_content, system,
category, source_book`). Full column contract: [`../data/SCHEMA.md`](../data/SCHEMA.md).

| Fact (2026-09-14) | Value |
|---|---|
| Rows | 44,620 (1E 22,131 · 2E 22,489) |
| Size | 58MB (phone asset: 20MB gzip) |
| `system` | `1E`/`2E` UPPERCASE everywhere |
| Categories | canonical lowercase (`feat`, `spell`, `equipment`, `bestiary`, `action`, …) — never book names |
| `Unknown Source` rows | 8,926 legacy (ranked last, shrinking per import) |
| Content | plain text, HTML stripped |

## Sources (all open, all attributed per-row in `source_book`)

| Source | Edition | What | License |
|---|---|---|---|
| Paizo PRD JSON (via devonjones/PSRD-Data) | 1e | Core, Bestiaries 1–4, Ultimates, APG… (12,232 rows) | OGL |
| Pf2ools JSON | 2e | Backgrounds, conditions, skills, Player's Guides | MIT / CUP |
| pfsqlite YAML (jrmiller82) | 2e | OGL classes/spells/feats pipeline | Community Use |
| Archives of Nethys scrapes | both | Targeted gap-fills only | CUP |
| d20pfsrd scrapes | 1e | Targeted gap-fills only | OGL |

Fetched copies live under `hub/scripts/external/` (git-ignored, reproducible).
**Deliberately excluded:** adventure-path prose and Golarion lore (Product
Identity) — mechanics only.

### Redistribution terms

| Content origin | License | Commercial redistribution |
|---|---|---|
| Paizo PRD (mechanics) | OGL 1.0a | Permitted with attribution + OGL notice |
| Pf2ools JSON | MIT | Permitted |
| pfsqlite YAML | Community Use | **Not permitted without a Paizo commercial license** |
| AoN / d20pfsrd scrapes | CUP | **Not permitted without a Paizo commercial license** |

**Personal / non-commercial use is unrestricted.** Any *public or commercial*
distribution of a DB containing CUP-sourced rows requires either a commercial
license from Paizo or a rebuild that strips CUP-tagged rows. Build scripts
honor `sources.yaml` priorities, so a CUP-free DB can be produced by excluding
those sources during `rebuild_rags.py`.

## Search ranking (hub + phone, identical tiers)

1. Exact `name` match (`COLLATE NOCASE`) — `flanking` → *Flanking · Core Rulebook*.
2. FTS5 `rank` over known-source rows.
3. FTS5 over `Unknown Source` rows.

Deduped by lowercase name; 2E searched before 1E on `edition=both`.

## Rebuild pipeline

```powershell
C:\venv-hub\venv\Scripts\python.exe hub/scripts/rebuild_rags.py
```

- `hub/scripts/build_rag_v2.py` — the current builder: reads the upstream
  Foundry data in `hub/scripts/external/` and writes the v2 DB
  (`entities` + `rules_fts`, `schema_version` 2), with its own validation
  gates (`--validate`) and build report (`--report`).
- `rebuild_rags.py` — runs the v2 builder into
  `data/pathfinder_rag_v2.db.new`, re-checks (`integrity_check`, entity
  count, `schema_version` 2), backs the live DB up to `.bak`, and swaps.
  `--spoke` also builds the spoke profile and re-gzips the device asset.
- `hub/scripts/build_rag.py` / `build_2e_rag.py` — SUPERSEDED Oct 2026 v1
  builders (legacy `data/pathfinder_rag.db`, table `rules`); kept on disk
  for fallback only, no longer run by `rebuild_rags.py`.
- `hub/scripts/db_normalize.py` — shared cleanup used by the v1 builders
  (categories, source repair, HTML strip, longest-wins dedupe preferring
  known sources).
- `hub/scripts/importers/` — `psrd_importer.py` (1e PRD), `pf2ools_importer.py`
  (2e JSON, inserts + upgrades Unknown rows), `pathfinder_2_sqlite_importer.py`.
- `hub/scripts/scrapers/` — rate-limited AoN 2e / AoN 1e / d20pfsrd fetchers
  (run targeted, never full-site).
- `hub/scripts/sources.yaml` — source registry (priority, license, URLs).

The v2 builder takes `--out PATH --profile hub|spoke [--validate]
[--report PATH]`; the hub serves `data/pathfinder_rag_v2.db` (preferred
over the legacy v1 DB when both exist).

## Self-improvement loop (misses → fleet → permanent)

1. A search that finds nothing queues the query — on the phone
   (`MissQueue`, offline-safe) and on the hub (`data/misses.jsonl`).
2. `POST /rules/fetch` tries immediately for 1e terms (AoN 1e search, PRD
   spell-slug fallback) and stores hits; 2e misses stay queued.
3. `hub/scripts/probe_limits.py` measures each domain's safe speed first
   (current: 0.5s interval, ≤4 rps, no throttling seen; robots respected).
4. `hub/scripts/scrapers/*` share the fleet transport (`fleet.py`: rotating
   user-agents, per-domain throttle, Retry-After backoff) and run chunked:
   `--categories … --offset N --max-per-category M --resume` with
   `hub/scripts/checkpoints/` so a full site becomes many polite sittings.

In the app, an empty Rules result offers **Fetch from the web** — found entries
are saved permanently, including offline next time.

## Phone bundling

```powershell
C:\venv-hub\venv\Scripts\python.exe hub/scripts/rebuild_rags.py --spoke
```

`--spoke` builds the spoke-profile v2 DB and gzips it to
`spoke_kt\app\src\main\assets\rules\pathfinder_rag_rules.bin` (Git LFS).
Gzip is REQUIRED here — `DatabaseAssetManager` gunzips the asset on first
launch (the old raw-`.db` copy went away with the v1 pipeline).

Then bump `DatabaseAssetManager.BUNDLE_VERSION` in
`spoke_kt/app/src/main/java/com/pathfindergod/spoke/data/local/DatabaseAssetManager.kt`
or devices keep the stale extracted copy. Extraction is a gunzip on
`Dispatchers.IO` → temp file → `renameTo`, with a `pathfinder_rag.db.v<N>` marker file.
