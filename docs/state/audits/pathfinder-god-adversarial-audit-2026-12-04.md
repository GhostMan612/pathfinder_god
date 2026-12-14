# Pathfinder God — Adversarial Deep-Audit, 4 December 2026

**Repo:** GhostMan612/pathfinder_god
**Baseline:** main `f9d2a2c` (verified via `git rev-parse HEAD`, tree clean, local clone synced)
**Method:** 5 parallel read-only tracks + coordinator track (Track 5 ran 4 sub-tracks), handbook lens:
- Python API handbook — `~/workspace/research_notes/python-api-master-handbook-notes.md` (477 lines)
- SQL/SQLite handbook — `~/workspace/research_notes/sql-sqlite-master-handbook-notes.md` (297 lines)
- Jetpack Compose handbook — `~/workspace/knowledge/jetpack-compose-handbook-notes.md` (404 lines)
- Local AI models deep dive, 3 Dec 2026 — artifact `local-ai-models-december-2026`
- No edits, commits, pushes, or PRs were made during the audit. Hub test suite NOT run (standing execution-risk hold on `b5cdad8` content still applies; Glenn's go-ahead still outstanding). Ruff was run read-only; `check-chain.sh` was executed (checker, not repo code).

## Verdict: NOT RECONCILED — no green light

Main CI is red at HEAD, and the audit found real faults, not just nits. The hub suite itself is green in CI, the one-active-encounter invariant and instant-trap carve-out are genuinely implemented, the sync outbox / 409 machinery is wired end to end, and zero TODO/FIXME/HACK markers exist in production code — but the handbook's single highest-value rule (WAL + 5-PRAGMA block on every SQLite connect) is missed on the one database that matters most, the vector half of RAG v2 "hybrid" search silently degrades to a seconds-per-query full scan in the pinned environment, monster HP in the encounter builder is non-deterministic, and a production Summarize button summarizes hardcoded fake events into the real campaign chronicle.

## Counts (deduplicated across tracks)

| Severity | Count |
|---|---|
| MAJOR (unique, deduplicated) | 21 |
| MINOR (unique, deduplicated) | ~60 |
| Verified stubs | 2 |
| Verified dead code findings | ~25 findings covering ~75 dead symbols/files |
| Verified clean areas | ~30 |

Track raw counts: T1 5 MAJOR / 24 MINOR; T2 5 MAJOR / 12 MINOR; T3 4 MAJOR / 9 MINOR; T4 3 MAJOR / 15 MINOR; T5 11 MAJOR / 33 MINOR (with overlaps to T1–T4, deduplicated above).

## Phoenix spot-checks (verified independently, 4 Dec)

- `ruff check app/ tests/` from `hub/` → **14 errors, all fixable** — confirms T1-M4 / T5-W2.
- `grep -rn journal_mode hub/app hub/tests` → **0 hits** — confirms T2-M1 / T3-M1.
- `ci.yml:37,61` still test `app/src/main/assets/rules/pathfinder_rag.db` = "SQLite format 3" — confirms T5-W1.
- `hub/app/agents/solo_loop.py:97-103` — `HERO_ATTACK_BONUS_BASE = 4`, `HERO_DAMAGE_DICE = "1d8+2"`, `HERO_SKILL_MODIFIER = 3`, `SKILL_CHECK_DC = 15`, `REST_HEAL_DICE = "1d8"`, `HERO_INITIATIVE_BONUS = 2` — confirms T5-H1.
- `hub/app/agents/encounter_builder.py:406` — `base_hp = self.roll_hp(match["content"]) or 0`, no RNG passed; `roll_hp` defaults to `SystemRandom` — confirms T5-H2.
- `CampaignScreen.kt:67,108,176` — `rememberMockCombatEvents()` hardcoded goblin/cleric/crypt lines passed to real `summarizeRecentEvents` — confirms T1-M1.
- `encounter_stage.py:63` — `"SAMPLE LOCATION"` fallback — confirms T1-m6.
- `hub/scripts/rebuild_rags.py:27` — `BUILDERS = ["build_rag.py", "build_2e_rag.py"]` (v1 only) — confirms T1-M3.
- `hub/openapi_client/` — references only inside itself — confirms T1-M2.
- `spoke_kt/app/src/main/assets/rules/pathfinder_rag_rules.bin` — 132 bytes, Git LFS pointer (`oid sha256:8e8a966c…`, size 9698327), `git lfs` not installed on this VM — confirms T5-S2.

---

## MAJOR findings (deduplicated, 21)

### CI — turns main green (2)

**W1 — Stale `pathfinder_rag.db` check still in `ci.yml`, deterministically fails both spoke jobs — VERIFIED.**
`.github/workflows/ci.yml:37` (spoke-test) and `:61` (spoke-build): `test "$(head -c 15 app/src/main/assets/rules/pathfinder_rag.db)" = "SQLite format 3"`. CI log run 46338396849 (`f9d2a2c`): `head: cannot open '...' for reading: No such file or directory`. RAG v2 commit `1ada0b4` (27 Nov) deleted the `.db`, updated `DatabaseAssetManager.kt` (`ASSET_PATH = "rules/pathfinder_rag_rules.bin"`) and `build.gradle.kts` (which already guards the `.bin`: existence + gzip magic `0x1F 0x8B`), but never touched `ci.yml` (last changed `e05eeaf`, 11 Nov). Main CI red on `ca71121`, `857fe67`, `b5cdad8`, `f9d2a2c` with the identical pattern (Hub-Lint fail, Spoke Unit Tests fail, Hub Tests pass, Spoke Build skipped, Docker pass); last green main run was `36fb532` (20 Nov). Stale refs also in AGENTS.md:65, RULES.md:184, docs/architecture.md:63, NOTICE.md:22. Fix: replace both steps with the `.bin` gzip-magic check, or delete them as redundant.

**W2 — Hub-Lint fails at HEAD on real ruff violations — VERIFIED.**
14× F401 unused imports: `hub/app/db/repos/base.py:10,11,14,18,19,22,23,24,25,28` (10 — `hashlib`, `json`, `struct`, `dataclasses.fields`, `Path`, `encounter_state.TERMINAL_STATUSES`/`validate_*`, `app.rag._fts.build_match_query`), plus `hub/app/db/repository.py:11`, `hub/app/db/homebrew_repo.py:11`, `hub/tests/test_llm_budget.py:8`, `hub/tests/test_semantic_sqlite_vec.py:4`. Leftovers of the `ca71121` repository decomposition (28 Nov). Worse than clutter: `base.py:413` builds `__all__` dynamically from `globals()`, so `repository.py:11`'s `from .repos.base import *` re-exports all ten dead imports into the facade namespace. Fix order: W1 + W2 alone turn main CI green.

### Hub — SQLite / handbook (4)

**M1 — The live `campaign.db` never gets WAL or any of the 5 PRAGMAs except FK — VERIFIED.**
`hub/app/db/repos/base.py:341,371` (`_conn`, `transaction` — only `PRAGMA foreign_keys = ON`); same gap in `homebrew_repo.py:71,105`, `portability.py:112,171,226,379,641,769`, `rag/search.py:101`, `rag/retriever.py:73`, `rag/raw_fallback.py:59`, `rag/fetch_one.py:91,111`, `rag/semantic_spine/store.py:101,158`. Zero `journal_mode` hits across `app/` + `tests/`. A fresh `sqlite3.connect` defaults to `journal_mode=delete`, `foreign_keys=0`, `synchronous=FULL`, `cache_size=-2000`. The hub's one live database runs in rollback-journal mode while FastAPI serves concurrent threads — a writer blocks all readers, concurrent writes fail `database is locked` after 5 s. Fix shape: one shared `connect()` helper applying WAL + the 5-PRAGMA block, used by all 19 sites — **together with N7**, since raw-byte exports break under WAL.

**M2 — Legacy rules DB built with `journal_mode=OFF` / `synchronous=OFF`, never reset, and the hub writes to it from a request path — VERIFIED in code; SUSPECTED on the artifact (no `.db` in this clone).**
`hub/scripts/build_rag.py:44-48` (`tune()`); `journal_mode` is a persistent per-file property, so the shipped 58 MB DB carries `OFF` forward. `hub/app/rag/fetch_one.py:111` (`_store`) opens that shared file read-write with plain `sqlite3.connect` and INSERT/UPDATEs it from `POST /rules/fetch` — a crash mid-write has no rollback journal. Contrast `build_rag_v2.py:303-314` (WAL in schema, `VACUUM`, `ANALYZE`, `integrity_check`, `wal_checkpoint(TRUNCATE)`, `os.replace` of a temp file) — the model the campaign DB should copy. Mitigating: `resolve_rag_db_path` prefers the v2 DB; v1 is fallback only.

**M3 — sqlite-vec: silent no-vec build + silent per-query fallback to a full-corpus scan; numpy absent from the pinned environment; no vec0 on the spoke at all — VERIFIED.**
`hub/app/rag/semantic_spine/store.py:56-67,76,101,158,315,388-393,458`; `hub/requirements.txt:23` (`sqlite-vec==0.1.9`, no numpy anywhere). `build()` ignores `_ensure_vec_index`'s return value; `_load_vec` swallows all exceptions and returns `False`. A sidecar built without working `sqlite_vec` publishes as `state: ready` with no `chunk_vectors` table and no warning. Every query re-attempts vec on a read-only connection (`CREATE VIRTUAL TABLE IF NOT EXISTS` on a read-only DB raises when the table is missing) → silent fallthrough to `_system_candidates`, which without numpy does a full-edition SELECT + per-row pure-Python cosine over ~24k chunks/edition ("costs seconds per query" per the code's own docstring). No test asserts the vec branch was taken (`test_semantic_sqlite_vec.py:101` monkeypatches `search_vector` with a fake). Spoke: zero vec0 wiring — on-device "hybrid search" is lexical-only, silently.

**M4 — Hub has no versioned migration path: `user_version` is a constant stamp, upgrades are exception-swallowed ALTERs — VERIFIED.**
`hub/app/db/repository.py:35` (`PRAGMA user_version = 1` on every `_init_db`); `portability.py:127,615` (same stamp); `repository.py:40-200` (try/except `ALTER TABLE … ADD COLUMN`, `except sqlite3.OperationalError: pass`). Version never steps; `meta.schema_version="1"` and `user_version=1` are two parallel constant sources. Latent fault (suspected): the `combatants` table rebuild (`:143-200`) does `ALTER TABLE combatants RENAME TO combatants_legacy` inside the swallowed try — if a prior crashed run left `combatants_legacy` behind, the RENAME fails, is swallowed, and the old `UNIQUE(campaign_id, name)` table stays while code proceeds as if fixed. Partial mitigation: `_init_db` runs inside `_conn`'s single implicit transaction, so a mid-upgrade crash rolls back.

### Hub — determinism, bounds, provenance (4)

**H1 — Hero combat constants still hardcoded; only AC (and HP) got sheet readers — VERIFIED.**
`hub/app/agents/solo_loop.py:97-103` (see spot-check). Live uses with no sheet reader: `:1796` attack bonus, `:1799` damage dice, `:1851` skill modifier, `:1846/:1868` DC default, `:2179/:2215` initiative. Comment at `:90-96` admits "deterministic provisional house rules"; `_sheet_ac_from_stats` (`:140-170`) / `_hero_hp_from_stats` (`:172-179`) prove the pattern exists — never extended. `SKILL_CHECK_DC` also reused by `processors.py:176`. Design for the fix was worked out 17 Nov 2026 (gap-4): mirror PR #3 with sheet readers + safe fallbacks, thread `party` through the NPC resolver, tests mirroring `test_hero_ac_uses_valid_sheet_values_and_safe_fallbacks`.

**H2 — Encounter-builder monster HP is NON-deterministic (SystemRandom) — VERIFIED.**
`hub/app/agents/encounter_builder.py:406`: `base_hp = self.roll_hp(match["content"]) or 0` — no RNG passed. `roll_hp` (`:205-210`) defaults `rng=None` → `DiceRoller.__init__`: `self._rng = rng or random.SystemRandom()`. `build()` (`:212-218`) takes no seed/rng parameter; `solo_loop.py:_build_encounter_specs` calls `agent.build(...)` with none. Every theme-built encounter rolls monster HP from OS entropy — unreplayable, unseedable. The `dice_utils.py` comment claims the "stored RNG was dead" bug was fixed; fixed everywhere *except* this call site, its only caller. Fix: thread the turn RNG/seed through `build()` → `roll_hp()`.

**H3 — Session-continuity LLM calls are unbounded (up to 600 s each, 3× sequential) on a foreground request path — VERIFIED.**
`hub/app/agents/continuity.py:245-280`: `process_session` awaits `_extract_entities` → `_generate_summary` → `_extract_facts` → `_refresh_chronicle`, each a bare `self.llm.generate(...)` with no timeout/`wait_for`; each can hang up to the gateway httpx timeout `ollama_timeout_s = 600.0`. Awaited inline in `hub/app/api/campaign.py:188` (`/note` endpoint). Same for `summarize_session` (`:544-570`, called by `POST /campaign/summarize-session`). Ollama *down* fails fast; Ollama *wedged* stalls worst-case ~30 min. Also: builder LLM calls have no per-attempt timeout (`json_builder.py:54`, `attempt_timeout_s: None` default; all 7 builder callers pass none; `MAX_ATTEMPTS = 3` × 600 s = ~30 min for one `/generate/*` request); `POST /ask` awaits `orchestrator.generate()` with no `wait_for`; gateway queue admission blocks indefinitely when full (`maxsize=100`). Mitigations: solo-turn LLM phases *are* `wait_for`-bounded by `llm_turn_budget_s = 30.0` and regression-tested. Fix: wrap continuity / narration / builder calls in the same `wait_for(deadline)` pattern the turn path already uses.

**H4 — `process_session` GM tool persists LLM-fabricated session records into canonical state — VERIFIED.**
`hub/app/llm/orchestrator.py:1105-1110`: `tool_name == "process_session"` → `continuity_keeper.process_session(arguments["campaign_id"], arguments["session_num"], arguments["session_log"])` with no check that the session number is current/next or that `session_log` corresponds to real events; `process_session` then `save_session(...)` + `_refresh_chronicle` → `update_campaign_summary`. The model can invent a session log and have it written as the campaign's canonical session record and evergreen chronicle. Fix: validate session number (current/next) and log against real events before `save_session`.

### Hub — sync-sqlite scale, response leak (2)

**M2-API — Sync sqlite3 inside `async def` at scale (Pitfall #1) — VERIFIED.**
`app/agents/solo_loop.py`: 113 `self.repo.*` calls inside `async def` methods, zero `to_thread`/`run_in_executor` in the file; every repo method is sync (`grep "async def" app/db/` → 0 hits). `app/api/*.py`: 90 `repo.` hits across async handlers (`campaign.py` 34 `async def`, `face.py` 14, `generate.py` 7, `ask.py` 4, `rules.py` 4). The measured slow paths ARE offloaded (`retriever.py:53`, `raw_fallback.py:128`, `fetch_one.py:235`, `orchestrator.py:1117`, `semantic_spine/adapter.py:73`, `map_maker.py:1069`) — the residual risk is the long tail of small (likely 1–5 ms) calls: latency/jitter under concurrency, not a proven stall. Fix gradually: `to_thread` for repo calls, starting with the solo-loop turn path.

**M6-API — `GET /party` returns `SELECT *` rows incl. internal sync tokens, no `response_model` — VERIFIED.**
`app/db/repos/party_repo.py:86-95` — `get_party` runs `SELECT * FROM party_members` and returns raw dicts; `party_members` carries `idempotency_key` / `idempotency_hash` (`repository.py:105,111`). `GET /party` and `GET /{campaign_id}/party` (`campaign.py:806,815`) return those dicts verbatim with no `response_model`. Same shape at `GET /npcs` (`:698`): `[dict(npc.__dict__) for npc in npcs]` dumps every dataclass field including internal FKs. Sensitivity honestly low (keys are client-supplied, no secrets/PII) — but any future column auto-leaks. `PartySyncResponse` already exists as the allow-listed shape. 35 routes lack `response_model` overall (7 JSON-returning groups matter; rest are HTML/File/Response passthroughs).

### Spoke (3)

**S-M1 — `CancellationException` swallowed in ViewModels (systematic, 18 sites) — VERIFIED.**
Every site is a `catch (_: Exception)` / `catch (e: Exception)` (or `runCatching`) wrapping a suspend call inside `viewModelScope.launch`, with no `CancellationException` catch ahead: `CampaignViewModel.kt:43,57`, `CombatViewModel.kt:209`, `EncounterViewModel.kt:77`, `LootViewModel.kt:66`, `MapViewModel.kt:69`, `CharacterViewModel.kt:153`, `RuleSearchViewModel.kt:144,163,192,235`, `GmChatViewModel.kt:152,290,317,362`, `DiceViewModel.kt:151,170,174`. Sharpest: `GmChatViewModel.kt:290` — the `catch` around the WS stream `collect` sets `completed = false`, and the fall-through at `:310` fires the REST `takeSoloTurn()` — cancelling the GM turn mid-stream submits a *second* turn over REST. The correct pattern already exists in five places (`CharacterRepository.kt:407,701`, `SyncRetryWorker.kt:89`, `CharacterViewModel.kt:229`, `RuleSearchViewModel.kt:291,329`, `HubForegroundService.kt:158`). Fix: `catch (e: CancellationException) { throw e }` ahead of the 18 sites, or a small `runCatchingCancellable` helper.

**S-M2 — `HubForegroundService.events` is dead wiring (live socket, zero consumers) — VERIFIED.**
`service/HubForegroundService.kt:202-203` declares `MutableSharedFlow<StreamEvent>(extraBufferCapacity = 64)` / `events`; the reconnect loop emits into it; repo-wide grep finds zero collectors. Only `status` is observed. A live WebSocket link held open whose events go nowhere — wasted radio/battery plus a dead public API surface.

**S-M3 — GM processor modal can trap the user (no dismiss, no cancel, dead submit) — VERIFIED.**
`ui/loot/GmChatScreen.kt:295-346`: pending-processor `AlertDialog` has `onDismissRequest = {}`, no DismissButton, confirm `enabled = pending.options.isNotEmpty()`. If the hub sends a `processor_state` with an empty options array, the dialog has no working button and no dismiss — clears only on stream `end` / `resume_error: timeout`. `submitProcessor()` (`GmChatViewModel.kt:381-383`) silently returns when `resumeSink == null`. No user cancel/decline for the GM's question; back is disabled. Reachability of the empty-options payload depends on the hub (suspected).

### Spoke — LAN / checkout (2, one suspected-mitigated)

**S1 — Real-device LAN flow cannot authenticate in debug, cannot connect at all in release — VERIFIED.**
`HubTransportSecurity.kt:12-26`: `isCleartextPermitted()` true for `http`/`ws` only on `10.0.2.2` / `localhost` / `127.0.0.1`; any other host (e.g. `192.168.x.x`) → `getAuthorizedApiKey()` returns null → `ApiKeyInterceptor.kt:23-30` sends the request with no `X-API-Key`. Release doubly blocked: `network_security_config.xml` sets cleartext false except `10.0.2.2`, and `SettingsScreen.kt:272-276` refuses a non-https LAN URL in release. Yet `AGENTS.md` still documents "Real device → hub at laptop's LAN IP (e.g. `http://192.168.4.144:8000`)" — that URL cannot authenticate in debug and cannot connect in release. Working path is LAN https + pinned cert, which nothing in Settings surfaces. Needs Glenn's call (doc fix vs Settings warning vs https+pin-only).

**S2 — Offline rules asset in this checkout is a Git LFS pointer, not the database — VERIFIED (checkout state, not a code bug).**
`spoke_kt/app/src/main/assets/rules/pathfinder_rag_rules.bin` is 132 bytes (LFS pointer, size 9698327); `git lfs` is not installed on this VM. Repo guards it loudly (`build.gradle.kts:10-32` throws on the pointer). Needs `git lfs pull` before any spoke build or Rules-tab verification from this checkout. Not a PR from this VM.

### Stubs / dead code (2 stubs + dead-code majors)

**D-M1 — Production "Summarize" button summarizes hardcoded fake events — VERIFIED STUB.**
`CampaignScreen.kt:67-70,108,176` + `strings.xml:177-179`: `rememberMockCombatEvents()` returns three hardcoded strings ("The fighter felled the goblin chief with a critical strike." / "The cleric stabilized the dying rogue." / "The party claimed the crypt vault.") and the Summarize button passes exactly those to `viewModel.summarizeRecentEvents(mockCombatEvents)`. The real notes (`ledgerNotes(campaign.sessionNotes)`, displayed in the same screen at ~line 148) are never passed. The pipeline is real: `CampaignRepository.summarizeRecentEvents` calls `api.summarizeSession(...)` and **appends the resulting summary as a genuine session note** — tapping Summarize writes a summary of events that never happened into the campaign chronicle. Fix: one line — pass the screen's real `notes`.

**D-m6 — Hardcoded dummy fallback name — VERIFIED STUB.**
`hub/app/agents/encounter_stage.py:64`: `name = location.name if location is not None else "SAMPLE LOCATION"`. When `get_location` returns None, the deterministic scene is built with the literal room name "SAMPLE LOCATION", user-visible on the 3D stage.

**D-M2 — Generated Python client is orphaned: 37 tracked files, zero importers — VERIFIED DEAD CODE.**
`hub/openapi_client/` (196K, 37 files). Repo-wide grep finds references only inside its own `README.md`/`pyproject.toml`. Its README still contains unedited generator template text (`Client(base_url="https://api.example.com")`, `MyDataModel`).

**D-M3 — RAG v2 builder is orphaned; the documented rebuild path still builds v1 — VERIFIED DEAD CODE + STALE WIRING.**
`hub/scripts/build_rag_v2.py` (added 27 Nov, `1ada0b4`) — zero references repo-wide outside itself. Meanwhile `hub/scripts/rebuild_rags.py:27` — the rebuild entry `AGENTS.md` documents — still runs only `BUILDERS = ["build_rag.py", "build_2e_rag.py"]`, the Oct 2026 v1 builders producing `data/pathfinder_rag.db.new`. A rebuild via the documented path produces a v1 DB while the app consumes the v2 asset (`pathfinder_rag_rules.bin`); v1 builders are superseded yet still wired, the current builder unwired.

**D-M5 — RAG v2 structured search has zero callers — VERIFIED DEAD CODE.**
`RuleRepository.kt:131-140` — `searchStructured(...)` is the structured-filter search added with RAG v2. The live search path is `searchWithOverlays` (`:54-62`), which calls `searchTiers` (plain FTS) and never `searchStructured`. Total textual references repo-wide: 1 — the declaration itself.

### Council chain / RSI (2)

**R1 — RSI baseline never started; the loop's only metric is unmeasurable for its own work — VERIFIED.**
`artifact-chain/evals/metrics/baseline.md`: "PRs in this batch (0 of 3)" — table entirely empty; `evals/metrics/` contains only README, `_template.md`, `baseline.md`; zero per-PR metrics files exist. After RSI approval (18 Nov), the reviewed work bypassed PRs entirely: only PRs #52–#55 merged since, while the three reviewed implementations landed as direct-to-main commits (`645e3fe`, `b5cdad8`, plus `857fe67`, `ca71121`, `f9d2a2c`). The pilot branch itself is stale — `council-chain-pilot` (1994212) is an ancestor of main, and RSI's "pilot branch only" guardrail is moot since chain artifacts and reviewed code now live on main.

**R2 — Metrics template contradicts the corrected rework-round definition — VERIFIED.**
`artifact-chain/evals/metrics/_template.md:8`: "one findings file + fix push that still leaves findings open = 1 round" — the old, undercounting definition that D-0002 and the corrected `RSI.md` explicitly replaced ("whether or not that push closes everything"). Any future metrics file copied from this template records the wrong number.

---

## MINOR findings (deduplicated highlights; full per-track lists in the track reports)

**SQL lens (9):** m1 legacy `_build_match_query` weaker sanitizer can return raw text into MATCH (`search.py:91-94,515`; `*` throws, callers catch — degraded results, not a crash); m2 `gm_local.py` unsanitized MATCH, read-write connect, leaky close (dev/legacy CLI only, zero other refs); m3 spoke no explicit journal mode/busy timeout/cache on either Room DB, FK via Room default through custom NGA factory (suspected, needs device check); m4 `RulesDatabase` V0→V2 / V1→V2 migrations are no-ops (safe only because `DatabaseAssetManager` replaces the asset wholesale); m5 no STRICT tables anywhere (zero hits repo-wide); m6 `LIKE '%term%'` scans in 3 places (mostly deliberate/small tables); m7 missing FK-column indexes (`items(location_id)`, `items(holder_id)`, `locations(parent_id)`); m8 no `WITH RECURSIVE` anywhere — graph access is 1-hop only, no traversal feature exists; m9 RRF vector side weighted 0.8× lexical in `sessions_repo.py:328-336` vs symmetric handbook `1/(60+r)` (deliberate, undocumented).

**Python API lens (12):** N1 bare mutable defaults on Pydantic models (verified non-bug — Pydantic v2 deep-copies; style drift); N2 35 routes without `response_model` (7 JSON groups matter); N3 secrets as plain `str`, no `SecretStr` (`config.py:127,129`); N4 gateway `CACHEABLE_TASKS` includes `"reasoning"` — no caller passes it, latent 10-min cached reasoning; N5 gateway close chain is dead plumbing (`get_gateway().close()` never called; `OllamaClient.close()` no-op; stale "three httpx clients" comment); N6 no STRICT / ALTER-by-exception migrations (see M4); N7 no `VACUUM INTO` anywhere — exports read raw live-file bytes (must land with M1, or WAL breaks exports); N8 dead module `app/api/health.py` (23-line re-export shim, zero importers); N9 sync file I/O on the loop in the miss queue (`rules.py:110-116`, up to 200 sync writes); N10 `print()` instead of logging in Ollama fallback (`backends.py`); N11 one test spins a real uvicorn server (`test_tls_smoke.py` — justified smoke test, only exception); N12 pause wait (290 s) sits outside the LLM budget and holds the campaign lock (fail-open by design).

**Compose lens (15):** m1 `Brush` + `Stroke` allocated inside `Canvas{}` every frame (`GodLoadingBook.kt:62-89`); m2 `Stroke` in `Canvas{}` (`DiceCanvas.kt:139-143`); m3 map pan/zoom recomposes per gesture frame (`MapViewerScreen.kt:318-324`, argument-form `graphicsLayer`); m4 stagger 70 ms/item, 560 ms cap vs handbook 30–40 ms / ~280 ms (`Motion.kt:33-36`); m5 zero `contentType` on lazy lists (17 items calls, keys all present); m6 splash: no `installSplashScreen()`, no readiness gate (`MainActivity.kt:20-31`); m7 release gate: R8 off, no ProGuard, no 16 KB packaging block, `targetSdk 34` vs `compileSdk 37` (deferred by house policy — "Native lane ends at `assembleDebug`"); m8 zero `@Preview`s, contrast unpinned (CritRed `#FF2D2D` ≈ 4.6:1, marginal pass); m9 GM socket never shut down (no `onCleared()` in any ViewModel — suspected leak); m10 FilamentPit duplicate install path + `catch (Throwable)`; m11 silent reconnect-loop catch (`HubForegroundService.kt:163`); m12 silent 409-body parse failure (`CharacterRepository.kt:429`); m13 pit flag is a one-shot prefs read in composition (suspected staleness); m14 FTS5 has no prefix search (`"term"*` missing); m15 journal mode implicit, unverified under the NGA factory (explicitly not claimed as a defect).

**Wiring / CI / hub / spoke minors (33 in T5, highlights):** w-m1 `notify` job can never fire (no `needs:`, no `DISCORD_WEBHOOK`); w-m2 `docker-build` not gated on `hub-lint` (lint-failing code gets pushed as `:latest`); w-m3 `deploy` job can never succeed (all three secrets absent, `production` environment absent); w-m4 `chain-eval.yaml` does not cover `main`, and its `paths` filter excludes the spec/plan files its live check protects; w-m5 stale `.gitignore` negation for the deleted `.db`; w-m6 unpinned `pip install ruff` / `pytest pytest-asyncio httpx`; h-m1 GM tools accept arbitrary LLM-supplied combat numbers (no RNG, no range/entity validation — returned to model, not persisted); h-m2 `battle` kind has no resolver (externally-activated battles sit `active` forever); h-m3 unreachable `else` branch in `_apply_encounter_detection`; h-m4 200-encounter cap can hide open encounters and create duplicates; h-m5 pending encounters never auto-abandoned; h-m6 REST/GM-tool encounter transitions bypass the turn lock (suspected); h-m7 processor pause holds the campaign turn lock up to 290 s; h-m8 opening narration in `create_campaign` is unbounded; h-m9 gateway permit-leak residuals (suspected, narrow — dispatcher cancelled while waiting on `queue.get()`; stream/chat generators hold slot until `aclose()`; queue-put blocks when full); h-m10 NPC-location fix is partial (`npc_compiler.py` has zero `location_id` refs); h-m11 breadcrumb graph has no traversal consumer, movement ignores connectivity; h-m12 `schema_version` written but never checked on live open; h-m13 `/ready` always returns HTTP 200 even when `not_ready`; h-m14 edition isolation has fallback holes, campaign edition not consulted; h-m15 OpenAPI drift one-directional (all 54 spec paths implemented, but WS `/ask/stream`, `/voice/asr-stream`, 7 `/homebrew/*`, `/stage`, ~10 `/play*` routes undocumented); h-m16 default network posture (`host 0.0.0.0`, `tls_enabled False`, empty secret/api-key — TLS fail-closed when enabled); s-m1 three dead `.filamat` r3 files ship in the APK (~1.2 MB), bake script still emits r3 names; s-m2 `overflowDestinations` dead code; s-m3 GM chat never enforces `HubEndpoint.isStreamPermitted`; s-m4 `DieAtlasTile.uvY` keeps pre-f9d2a2c flipped V (test-only caller); s-m5 `DieTexture.pyramid()` builds a full mip chain then discarded; s-m6 ad-hoc material versioning (`MapDioramaMaterial 1.76.0-r2` vs `PitMaterial 1.76.0-r4`, no shared constant); s-m7 `RulesDatabase` no-op migrations + marker-trust; s-m8 outbox backoff vs WorkManager 15-min floor (30s/2m steps only honored when one-time work runs); s-m9 hostname verification disabled on hub-only client (accepted risk, by design — SPKI pin is real); c-m1 stale chain status docs (`CHAIN.md`, `PILOT.md`, `plan/typed-resume-token.md`); c-m2 `opencode.jsonc` `python3` vs `python` inconsistency (self-documented, never fixed).

**Dead-code minors (T1 m1–m24, verified):** m1 three dead standalone tool wrappers (`rules_lawyer.py:587,593,599`); m2 dead duplicate Pydantic model `NoteRequest` (`campaign.py:74`); m3 dead dataclass `Decision` (`base.py:165`); m4 dead formatter `format_raw_excerpts` (`raw_fallback.py:131`); m5 exported-but-never-called auth helpers (`security.py:36,80,93`); m7 duplicated `normalize_edition` with divergent fallback (`_fts.py:88` vs `search.py:26`); m8 duplicated `Retriever`, both live (`retriever.py:24` vs `search.py:450`); m9 parallel miss-logging implementations (`misslog.py` vs `telemetry.py`); m10 duplicated `RuleHit`; m11 duplicated `LLMResult` (`backends.py:30` vs `orchestrator.py:46`); m12 orphaned Flutter-era generator script (`tools/generate_ui_placeholders.py` — writes to nonexistent `spoke/`); m13 dead SFX entry `AudioService.playSfx` (`:267`); m14 dead DAO search `HomebrewDao.searchEntities` (`:25`); m15 dead repository getters (`MapRepository.getMaps`, `CharacterRepository.getCharacter`); m16 dead wrapper `RuleRepository.searchInSystem` (`:115`); m17 dead quaternion helpers (`PitTransform.kt:44,90,141` — `isDirection`, `conjugate`, `yawPitch`); m18 dead combat ViewModel actions (`removeCombatant`, `clearEncounter`); m19 dead loot action `clearHoard()`; m20 dead character ViewModel helpers (`localCount`, `refreshSelectedCampaignFromPrefs`); m21 dead REPLACE override path (`RuleSearchViewModel.kt:173`); m22 dead GM-chat setter `setCampaignId`; m23 BOM in 7 `.py` + 3 `.kt` files; m24 stale comment asserting live code is dead (`security.py:193`).

---

## Verified clean (do not re-audit these)

- **FTS5:** external-content FTS5 + sync triggers (`sessions_fts`, `rules_fts` v2, `INSERT INTO rules_fts(rules_fts) VALUES('rebuild')` after bulk insert); sanitizers on all production paths (`_fts.py:48`, spoke `FtsQuerySanitizer`, 12-token cap); `rank == bm25()` with default weights (verified experimentally); weighted `bm25(..., 10.0 name)` deliberate; more-negative = better respected everywhere.
- **Backups:** `backup_campaign.py:51-55` uses the sqlite3 online backup API; no `shutil.copy` of a live `.db` anywhere; `portability.py` export builds a fresh temp file with `integrity_check` + `foreign_key_check`; `DatabaseAssetManager.kt` extracts to `.tmp` + rename (atomic publish).
- **Migrations safety:** zero `fallbackToDestructiveMigration`; Room migrations 1→8 additive; hub `ON CONFLICT … DO UPDATE … RETURNING` upserts throughout; bound parameters everywhere (only internal table names / validated fragments interpolated); no `WHERE col = NULL` pitfall.
- **RAG v2 indexes textbook:** `schema_rag_v2.sql:51-58` equality-first composites; `jsonb()` with text fallback.
- **Gateway (mostly):** permit-leak fix holds (`_slot` finally-release, cancellation release, dispatcher release, regression test `test_cancelled_gateway_call_releases_its_permit`); cache TTL 600 s, only builder/json/rules cached, never chat/GM/narration; single shared `httpx.AsyncClient`, no per-request client creation; Ollama default `http://127.0.0.1:11450`, zero `11434` in `app/`; CORS explicit origins, `allow_credentials=False`.
- **SSE / stream:** `/play/turn/stream` is `StreamingResponse`, `text/event-stream`, no-cache, keep-alive; turn runs in a task feeding an `asyncio.Queue`, cancelled cleanly in `finally`; typed pause/resume models, single-use resume tokens, `resume_error` frames.
- **Solo loop:** one-active-encounter invariant (DB unique index + app pre-check); instant-trap carve-out implemented; solo-turn LLM budget enforced (30.0 s, deadline threaded, deterministic dice/HP committed first); turn locking + numbering (`asyncio.Lock`, `reserve_turn_num` `BEGIN IMMEDIATE`); LLM proposal-only (`TurnOutcomeModel` has no HP/dice fields); turn-path dice determinism (seeded `random.Random` via `_turn_seed`); session recall degrades gracefully when Ollama is down.
- **Spoke:** 0 bare `collectAsState()` (32 `collectAsStateWithLifecycle()` sites); no sensors/GPS in the spoke; vault AES-256-GCM via AndroidKeyStore, no hardcoded passphrase; explicit Room `Migration` objects 1→8, `RoomMigrationSafetyTest` (7 tests, real upgrades); `GodCard.kt` `drawWithCache` done right; all 17 lazy lists keyed; `NavigationSuiteScaffold` adaptive; 48 dp touch floor enforced; one-shot events via `SharedFlow`; sync outbox one-pending-per-character, retryable vs non-retryable as claimed, 409 reconciliation UI live, handset probe wired end to end; SPKI pin real; pit stride/quaternion/atlas consistent after `f9d2a2c`; `AppDatabase` v8 explicit migrations.
- **Chain:** all 8 findings files exist and end closed/cleared; all three plans' headline claims verified wired to code; `check-chain.sh` live OK (exit 0), good fixture OK, broken fixture fails naming exactly `ORPHAN REQUIREMENT: R5` and `ORPHAN TASK: T2`; chain-mcp 6/6 tools implemented, 0 stubs, 651 lines.
- **Test suite scope:** 58 test files under `hub/tests/`, 597 `def test_` (175 async), **0 skips, 0 xfails, 0 `assert True`, 0 empty files**. No test depends on the gitignored 58 MB rules DB; no test needs live Ollama on 11450. Note: `AGENTS.md` claims "pytest hub/tests/ 107/107 green" — stale by ~5×, do not quote it. Spoke: 32 Kotlin unit-test files.
- **Marker sweep:** zero TODO/FIXME/HACK/XXX in code across hub/spoke/tools/artifact-chain/shared/docs.

---

## Fix order / PR-shaped candidates (audit only — nothing built, nothing pushed)

1. **PR-A — CI green (W1 + W2):** replace the two stale `.db` steps in `ci.yml:37,61` with the `.bin` gzip-magic check (or delete as redundant), clear the 14 F401s. Those two alone turn main CI green. *Note: `ci.yml` is a workflow file — the MCP GitHub integration cannot push it (403); it goes up via the browser web UI, as with `chain-eval.yaml` (PR #52).*
2. **PR-B — Fake Summarize + SAMPLE LOCATION (D-M1, D-m6):** pass the screen's real `notes` to `summarizeRecentEvents`; give `encounter_stage.py` a real fallback name / no-location handling.
3. **PR-C — WAL + 5-PRAGMA connect helper + VACUUM INTO exports (M1 + N7):** one shared `connect()` helper, all 19 sites; exports via `VACUUM INTO` / backup API. Must land together.
4. **PR-D — Determinism (H2):** thread the turn RNG/seed through `EncounterBuilderAgent.build()` → `roll_hp()`.
5. **PR-E — Bounded LLM (H3 + M4-API):** `wait_for(deadline)` on continuity / narration / builder calls; per-attempt timeouts on the 7 builders; queue-admission timeout.
6. **PR-F — Provenance (H4):** validate `process_session` arguments before `save_session`.
7. **PR-G — Hero constants (H1):** extend the `_sheet_ac_from_stats` pattern to attack/damage/skill/initiative/DC.
8. **PR-H — Spoke cancellation (S-M1):** `CancellationException` rethrow ahead of the 18 sites (or a `runCatchingCancellable` helper); plus S-M2 dead event bus and S-M3 modal dismiss/cancel.
9. **PR-I — Response models (M6-API + N2):** allow-listed response models for party/npc/homebrew/missed.
10. **PR-J — sqlite-vec honesty (M3):** fail loudly when vec fails to load (no silent `ready`); numpy or documented pure-Python cost; assert the vec branch in tests; spoke vec0 decision (lexical-only by design, documented).
11. **PR-K — RAG rebuild wiring (D-M3, D-M2, D-M5):** wire `build_rag_v2.py` into `rebuild_rags.py`, retire v1 builders or document them superseded; delete or document `hub/openapi_client/`; wire or delete `searchStructured`.
12. **PR-L — RSI repair (R1 + R2 + w-m4):** update the metrics template to the D-0002 definition, record the three direct-to-main implementations honestly (or restart the baseline at the next 3 PRs), widen chain-eval paths to `artifact-chain/spec/**` + `plan/**`, update stale CHAIN.md/PILOT.md boards.
13. **PR-M — Cleanup batch:** notify `needs:`, docker-build gated on hub-lint, deploy secrets/environment decision, gitignore + docs drift, pin ruff/pytest, dead `else` branch, `schema_version` check on live open, `/ready` 503, OpenAPI additions, dead r3 filamats + stale bake script, dead `overflowDestinations`, stale `uvY`, discarded mip chain, shared material version constant, `python3` → `python` in opencode.jsonc, dead code minors (m1–m22), `health.py` deletion, `SecretStr`, drop `"reasoning"` from `CACHEABLE_TASKS`.
14. **Not PRs from this VM:** S2 needs `git lfs pull` (git-lfs not installed here); S1's device verification and the pit glyph-orientation check need Glenn's phone; S-M1's m15/m7/m8 need a device / release build / screenshot pass (deferred by house policy).

## Decisions needed from Glenn

- **S1 (LAN auth):** fix the doc, warn in Settings when a debug LAN http URL is saved with a key configured, or accept the https+pin-only path?
- **M3 (sqlite-vec):** fail-loud on vec-load failure, or keep the silent lexical fallback and document it as the design?
- **D-M2 (openapi_client):** delete the 37-file orphaned generated client, or keep it as a documented reference?
- **PR batch order:** which of PR-A–PR-M goes first? Suggested first batch: A (CI green) + B (fake Summarize) — both small, both verified, A unblocks every other PR's CI signal.
- **Hub suite on `b5cdad8` / current main:** the execution-risk hold still stands — running the suite against the new content still needs Glenn's separate go-ahead. The audit did not run it.
