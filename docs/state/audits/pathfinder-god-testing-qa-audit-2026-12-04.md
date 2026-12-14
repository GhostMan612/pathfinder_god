# Pathfinder God — Adversarial Audit #16: Testing / QA 10-Pack Lens

**Date:** 5 December 2026 (audit run 01:12–01:35 CST)
**Baseline:** main `804b345f0b6c13c5fc0bc747cc0e1737a88d2af1` ("Merge pull request #56", PR-A ruff + ci.yml .bin fix; main CI fully green, all 7 jobs). Verified by `git fetch origin --prune` + rev-parse before and after.
**Lens:** Testing / QA 10-pack master handbook (notes `~/workspace/research_notes/qa-master-handbook-notes.md`, 1,611 lines; source `testing_qa_master_complete_masterbook_4_u7fo.pdf`, 21 pp, no date/version/metadata).
**Scope:** hub + spoke TEST SUITES and the CI gates around them — hub pytest suite (59 files, 597 tests), spoke unit tests (265 `@Test` / 32 files), instrumented tests (54 / 13 files), CI quality gates, missing eval/load/soak harnesses. Hub Python app code and spoke Kotlin app code audited ONLY through their tests (coverage, seams, determinism). The sqlite-vec/RRF spine was NOT re-audited (KG book owns it).
**Method:** 5 parallel read-only tracks (TQ1–TQ5) in a pristine worktree (`~/workspace/pfg-qa-audit-worktree`, detached at `804b345`), each reporting file:line evidence labelled VERIFIED or SUSPECTED. Coordinator spot-verified the load-bearing claims in the worktree (see "Coordinator spot-checks"). Hub suite NEVER run (execution-risk hold stands — no go-ahead). No edits, commits, pushes, or PRs. PR #81's branch (`docs/handbooks-testing-qa-10pack-2026-12-04`, head `f9bc076`) and PR-C #58's branch untouched.

## Verdict: NOT RECONCILED — no green light

**Counts (deduplicated, NEW only): 0 blockers, 9 NEW majors, 13 NEW minors.**

Every finding below is new under this lens or a verified correction to an earlier audit. Items already owned by an earlier plan are cited in "Cited, not counted", not re-filed.

---

## Headlines — the 9 majors

### TQ1-F1 — MAJOR, VERIFIED: No recall threshold gate — the only recall assertion is `> 0.0`
Pack 7's budget is Recall@5 ≥ 0.85. The hub never asserts it.
- `hub/tests/test_semantic_benchmark.py:43`: `assert report["recall_at_5"] > 0.0` — any non-zero recall passes.
- `hub/tests/test_semantic_harden.py:182-190` runs the 24-case golden set but asserts `exact_retention`, `edition_isolation`, `abstention_safety` == 1.0 and delta-preserved flags — **nothing about `recall_at_5` or `recall_gain`**, though the report computes both (`benchmark.py:396`, `:405`, `:420`).
- The metric machinery is correctly shaped (see Verified-clean); only the gate is missing. A retrieval regression that halves recall from 0.9 to 0.1 still passes the suite.

### TQ1-F2 — MAJOR, VERIFIED: No CI gate on the benchmark
- `grep -rni "benchmark|recall|golden" .github/` hits only `.github/workflows/chain-eval.yaml` — council chain-checker golden fixtures, not RAG.
- `.github/workflows/ci.yml:98` runs `python -m pytest tests/ -v --tb=short` on push/PR to main/develop, so the benchmark tests *execute* in CI — but there is no dedicated benchmark job/step and no threshold. The metric functions exist; the gate does not. (Workflow part of any fix is draft-from-here — token cannot touch `.github/workflows/*`.)

### TQ1-F6 — MAJOR, VERIFIED (NEW angle): No exact tool-call assertion for the hub agent's own tool loop
Pack 7 §7.2 Tool-Call Accuracy row ("did the agent pick the right MCP tool & valid args?"). The MCP audit's MP-F owns golden tool-selection evals for **chain-mcp's 6 tools + local_grunt's 1 tool only** — it does not cover the hub's in-process agent tools.
- `hub/app/agents/rules_lawyer.py:443` `run_with_tools`; tools at `:587` `lookup_rule_tool`, `:593` `calculate_dc_tool`, `:599` `validate_action_tool`.
- `hub/tests/test_tool_loop.py:26-90` calls tools directly and asserts execution results only (e.g. `:58` `assert result.get("saved") is True`, `:74` `assert result.get("leveled_up") is True`) — never selection.
- Zero hits for `lookup_rule_tool` / `validate_action_tool` / `calculate_dc_tool` in `hub/tests/`; no FastPathRouter test found (coordinator re-verified: zero hits). A schema change that breaks tool selection has no test to catch it.

### TQ2-M1 — MAJOR, VERIFIED: All 7 homebrew `/api/*` routes have zero HTTP contract tests (both sides)
Hub routes (`hub/app/routers/homebrew.py`, prefix `/api` at `:13`): `GET /api/homebrew/entities` (`:20`), `POST /api/homebrew/entities` (`:25`), `PUT /api/homebrew/entities/{entity_id}` (`:33`), `DELETE /api/homebrew/entities/{entity_id}` (`:43`), `GET /api/campaigns/{campaign_id}/rule-overrides` (`:48`), `PUT …/rule-overrides/{target_entity_id}` (`:53`), `DELETE …` (`:73`).
- `grep -rn '"/api/' hub/tests/` → **0 hits**. `grep -rn "homebrew/entities\|rule-overrides" hub/tests/` → 0 hits outside `test_homebrew_overlay.py`.
- `test_homebrew_overlay.py` contains **0** `TestClient` / `client.` references — it tests the repo layer only, via `sqlite3.connect` on tmp DBs (`:23,29,115`).
- All 7 routes carry `Depends(require_auth)` (`homebrew.py:21,26,34,44,49,58,77`), so there are also zero 401 tests for them.
- Spoke side: the 7 `HubApi` methods (`HubApi.kt:375-403`) are referenced in tests **only** by `FakeHubApiBase.kt:7-29` (echo/empty defaults); zero test files ever call them, and there is **no `HomebrewRepository` test at all** (0 hits in `src/test` + `src/androidTest`), although production `HomebrewRepository.kt:82-188` calls all 7.
- Q-M4's "14/60 routes untested" named none of these 7. (The spoke annotation missing the `/api` prefix while `HubEndpoint.normalize` forces a root-only base URL — `HubEndpoint.kt:37-39` — is K4-M1, already filed; cited, not re-filed. The new part is the double-sided zero coverage.)

### TQ2-M2 — MAJOR, VERIFIED: 3 more untested routes Q-M4 did not name
- `POST /encounter/generate` (`hub/app/api/encounter.py:49`) — keyless mutating POST (see TQ2-M3), zero hits in `hub/tests/`.
- `POST /combat/end-turn` (`hub/app/api/combat.py:72`) — only `/campaign/{id}/combat/end-turn` is tested (`test_solo_loop.py:895`); the standalone `/combat/end-turn` has zero hits. Keyless.
- `WS /voice/asr-stream` (`hub/app/api/voice.py:234`) — never exercised over a WebSocket connection. `test_voice_streaming.py:234` calls the handler directly with a hand-rolled `_FakeWebSocket` (`await asr_stream(ws)`); `grep websocket_connect` shows only `/stream` targets. This is the WS analogue of Q-M4's filed `/transcribe` seam-only point, but a different route.
- (Full route table built from all 15 router files + `main.py:128-141`: ~83 routes. Every other untested route matches Q-M4's list exactly.)

### TQ2-M3 — MAJOR, VERIFIED: Q-M4's auth claim is overbroad; the true keyless mutating-POST set is larger (and two routes it implies are keyless are actually gated)
Correction to Q-M4 (QA audit): it states "Auth tests exist only for `/campaign/*`, `/party/sync`, `/play/login`, `/play/turn/stream`" and "`/generate/*` accept keys silently". Both are wrong in part:
- `POST /generate/npc` and `POST /generate/world` **do** require auth (`hub/app/api/generate.py:142,211` — `user: dict = Depends(require_auth)`) and **do** have 401 tests: `test_npc_builder.py:203-211` (`test_generate_npc_requires_auth`, keyless POST → 401) and `test_world_builder.py:141-148` (`test_generate_world_requires_auth`). Coordinator re-verified both lines and both tests.
- Verified keyless mutating POSTs (zero `require_auth` anywhere in `ask.py`, `loot.py`, `combat.py`, `encounter.py`, `maps.py`, `voice.py`; `rules.py` only gates `/fetch` at `:79`): `POST /ask` (`ask.py:65`), `/generate/character` (`generate.py:111`), `/generate/monster` (`:190`), `/generate/boss/statblock` (`:198`), `/generate/{kind}` (`:275`, signature `:276-280` has no auth dep), `/generate/loot` (`loot.py:34`), `/combat/resolve-strike` (`combat.py:52`), `/combat/end-turn` (`:72`), `/combat/scene` (`:98`), `/encounter/generate` (`encounter.py:49`), `/map/generate` (`maps.py:147`), `/rules/missed` (`rules.py:109`), `/voice/transcribe` (`voice.py:360`), `/voice/speak` (`voice.py:407`). **14 routes.** Q-M4 named only `/ask`, `/loot`, `/generate/*`, `/resolve-strike`.
- Keyless-200 is silently pinned (no intent assertion) for three more routes than Q-M4 named: `/generate/loot` via a locally built keyless client (`test_loot_generator.py:167-169`, asserts 200), `/generate/monster` + `/generate/boss/statblock` (`test_monster_builder.py:143-160`, keyless clients, assert 200), in addition to Q-M4's filed `/ask` pin (`test_api.py:131-134`).
- Converse gap: `POST /rules/fetch` **is** auth-gated (`rules.py:79`) but has no test at all, so its 401 is unpinned. Still needs Glenn's D4 (Q-M4's decision) for the keyless set — now with the corrected 14-route list.

### TQ2-M4 — MAJOR, VERIFIED: 422 coverage, route-level map (extends Q-M4's aggregate count)
Q-M4 filed the count (2× 422 in the whole suite). The route-level picture is new: the only two 422 assertions are `test_api.py:123` (`GET /rules/search`, empty `q`) and `test_party_sync.py:437` (`POST /campaign/1/party/sync`, bad UUID). **Zero** 422 assertions exist on any other POST body in the suite — `/ask`, all six `/generate/*`, `/generate/loot`, `/combat/*`, `/encounter/generate`, `/map/generate`, `/rules/fetch`, `/rules/missed`, `/campaign/note|reset|import|create|{id}/turn|{id}/graph/edges|{id}/move|{id}/encounters|{id}/combat/*`, `/voice/transcribe|speak`, `/play/login|campaigns`. Pack 2 §2.2's own example is the 422 assertion (`client.post("/items", json={"name": ""}).status_code == 422`); ~30 POST routes have no equivalent. (201/500 counts re-verified: `== 201` → 0, `== 500` → 0.)

### TQ4-M1 — MAJOR, VERIFIED (NEW): No multi-threaded writer soak test for the SQ-M2 surface (Pack 6 §6.3)
- `grep -rniE 'SQLITE_BUSY|WAL'` in `hub/tests/` returns only false positives (`walkable`, `withdrawal`, etc.). Zero soak, zero `SQLITE_BUSY` assertion.
- The only `BEGIN IMMEDIATE` test is `hub/tests/test_solo_loop.py:466–487` (`test_repository_transaction_closes_connection_if_begin_fails`) — a **mocked single-connection** failure test (`FailedBegin.execute` raises on `"BEGIN IMMEDIATE"`), not a multi-threaded soak.
- Re-confirmed SQ-M2's structural claim in this worktree: zero `Lock|RLock|Queue|Semaphore` hits in `hub/app/db/`, and `get_repo()` builds a fresh `CampaignRepository` per request. SQ-M2 itself is **not** re-filed (owned by the SQL audit).
- **Guard most needing a barrier-forced race test:** the per-campaign turn lock, `hub/app/agents/solo_loop.py:112–122` (`def _campaign_turn_lock(campaign_id: int) -> asyncio.Lock`, per-loop dict). Used at `:677` (`take_turn`), `:2247`, `:2453`, `:2476`. Zero tests in `hub/tests/` reference `_campaign_turn_lock` (0 hits) — all `take_turn` calls in tests are sequential (`test_encounter_kinds.py:67,100,...`). The comment at `:106–108` admits `reserve_turn_num()` is the only DB-level guard, so a lock bypass or lock-dict race has no test. (Coordinator verified the lock code and the comment verbatim.)
- **Bypassing writers (file:line):** `hub/app/api/campaign.py:844–854` — `POST /{campaign_id}/party/sync` → `_handle_party_sync` → `repo.sync_party_member(...)` at `:770`, with no turn lock anywhere on that path (coordinator verified: only `take_turn` reference in `campaign.py` is `:1116`). Second example: the party-import write at `hub/app/api/campaign.py:360–372` (`repo._conn()` `DELETE FROM party_members` + `repo.upsert_party_batch(...)`), also lock-free. (Router layout differs from the SQL audit's citation — `hub/app/routers/` holds only `homebrew.py`; the campaign routes live in `hub/app/api/campaign.py`.)
- Correction to the task premise: the brief expected **zero** barrier/concurrency tests in `hub/tests/`. That is wrong — **three exist**, and one is a genuine barrier-forced race test: `hub/tests/test_party_sync.py:509` (`threading.Barrier(2)` + `ThreadPoolExecutor(max_workers=2)`, two `CampaignRepository` instances racing `sync_party_member` on the same UUID; asserts exactly 1 outcome + 1 `RevisionConflictError`, revision 1, party size 1, lines 506–540). The other two are read-only concurrent searches (`test_semantic_harden.py:174`, `test_semantic_spine.py:297`). What is still true: **no** barrier test targets the WAL/multi-writer surface or the turn lock, and **no** `asyncio.Barrier` exists anywhere in `hub/tests/` (0 hits).

### TQ4-M2 — MAJOR, VERIFIED (NEW): ADB smoke gate is a debug instrumented-suite runner, not the Pack 3 §3.2 release-APK smoke
`spoke_kt/scripts/device-test.ps1` read in full (184 lines — coordinator verified `wc -l` = 184 and `grep -c ""` = 184; TQ4's "190" is off by 6, finding unaffected). What it **does** cover:
- adb resolution + strict single-device serial handling (lines ~50–75, incl. the `@()` single-serial fix);
- wake/unlock preconditions: `svc power stayon true`, `KEYCODE_WAKEUP`, `cmd statusbar collapse`, `wm dismiss-keyguard`, verified via `dumpsys power` (`mWakefulness=Awake`) and `dumpsys window` (`mCurrentFocus` not Keyguard/NotificationShade);
- runs `:app:connectedDebugAndroidTest --no-daemon` with optional `-Filter` class (example in header: `LanHubSmokeTest`) and `ANDROID_SERIAL`, restores stay-on in `finally`, parses JUnit XML for test/failure/error/skipped counts.
What it does **not** cover — every step of the handbook shape is absent:
- No `adb logcat -c` (0 hits in file), no `install -r app-release.apk` — header states explicitly *"never touches release tasks"*;
- No `am start -W` cold start, no `sleep 3 + grep FATAL EXCEPTION` logcat check (0 `logcat`/`am start` hits in file — coordinator re-verified);
- Debug variant only; no release variant, no rotation, no screenshot capture.
- **Not wired into CI:** `grep -rniE 'adb|connectedAndroidTest|device-test' .github/` returns 0 hits — the script is manual-only, Windows-only (PowerShell, `gradlew.bat`, `C:\android\...` JDK default).
- The `-Filter` example target exists: `spoke_kt/app/src/androidTest/.../data/network/LanHubSmokeTest.kt:27` — an opt-in `/health` reachability check that `Assume`-skips when no hub is configured, so it can pass vacuously.

---

## Minors — 13 NEW

### TQ1-F3 — MINOR, VERIFIED (coordinator downgrade from TQ1's MAJOR): Negative-query share below Pack 7's 15–20%
- `GOLDEN_EVALUATION_QUERIES` (`benchmark.py:61-85`): 3 abstention cases of 24 = **12.5%** (`:83-85`: "Cybernetic Arm Enhancement", "Laser Rifle Battery", "Starship Hyperdrive Navigation" — all sci-fi out-of-domain; no in-domain unanswerable or empty-vault negatives).
- `SYNTHETIC_BENCHMARK_QUERIES` (`:48-59`): **0 of 10** negative — every case expects a hit.
- The abstention check itself is a weak proxy (`benchmark.py` ~`:370-377`): it passes if no returned rule name is a substring of the query; it never asserts empty hits / "not found".
- Re-grade rationale: the shortfall vs the 15–20% band is small (12.5%), the abstention mechanism exists, and the missing piece is corpus calibration (in-domain negatives), not a missing gate. The gate itself is TQ1-F1.

### TQ1-F4 — MINOR, VERIFIED: No committed golden JSONL; corpus is 10 synthetic rows, not 50–200 real queries
- `find hub -name '*.jsonl'` → **0 files**. `hub/tests/fixtures/` does not exist.
- `SYNTHETIC_BENCHMARK_CORPUS` (`benchmark.py:35-47`): 10 records; `SYNTHETIC_BENCHMARK_QUERIES` (`:48-59`): 10 cases. The 24-case golden set lives in code, not in a committed file.
- Qualification (TQ5): the notes' "no committed golden JSONL" is literally true, but a golden set exists in code (`GOLDEN_EVALUATION_QUERIES`, 24 `GoldenCase` entries, `benchmark.py:61`). The real gap is the Recall@5 assertion on real data + CI gate — owned by KG-M13 / KG-G, not a missing golden set.

### TQ1-F5 — MINOR, VERIFIED: Both benchmark tests run on fake hash embedders; the real spine is never exercised end-to-end in tests
- `hub/tests/test_semantic_benchmark.py:16-31` `FakeBenchEmbedder`: SHA-256 term-hash embedder, 128 dims, with a hardcoded fake identity — `return "ollama:embeddinggemma-2:270m@testdigest123456789012345678901234:d128:q'':p''"`. `HardenFakeEmbedder` (`hub/tests/test_semantic_harden.py:30-50`) is the same shape. Consequence: `test_semantic_benchmark.py:36` (`assert report["model_digest"].startswith("ollama:embeddinggemma-2:270m@")`) is tautological — it passes against the fake.
- Real spine confirmed: `hub/app/rag/semantic_spine/ollama.py:56` `endpoint: str = "http://127.0.0.1:11450"` (correction to the task brief: `:57` is the model line — `model: str = "embeddinggemma-2:270m"`; the endpoint is `:56`), `:146` `"/api/embed"`, and `hub/app/config.py:49` repeats the `11450` default.
- `OllamaEmbedder` tests (`hub/tests/test_semantic_spine.py:160-205`) are constructor/error-path only with monkeypatched `_request`; no test calls `embed()` against live Ollama or the real rules DB. (The real-DB/real-embedder half is KG-M13 — cited, not re-filed.)

### TQ1-F7 — MINOR, VERIFIED (NEW angle, KG audit did not name it): Campaign-sessions hybrid retrieval path has no golden set against real data or a real embedder
A second hybrid retrieval path, distinct from the rules DB that KG-M13 covers:
- `hub/app/db/repos/sessions_repo.py:190` `search_sessions_hybrid`.
- `hub/tests/test_campaign_semantic_recall.py:162` `test_benchmark_recall_quality_and_latency` asserts `hyb_recall_3 == 1.0` over 20 paraphrase pairs (`PARAPHRASE_EVAL_SET`, `:78`) — but with `DeterministicRecallEmbedder` (`:27-60`, a hand-built topic-keyword + SHA-256 hash embedder) against a synthetic `CAMPAIGN_CORPUS`. Unlike the rules path, this one *does* assert a recall number — only on synthetic data with a fake embedder. The KG audit never names this path, and the QA audit has zero hits for `sessions_hybrid` / `PARAPHRASE_EVAL`.

### TQ2-m1 — MINOR, VERIFIED: 2 more untested routes (low-risk shapes)
- `WS /ask/stream` (`ask.py:121`): `stream_endpoint` is registered twice — `/ask/stream` (router prefix) and `/stream` (`stream_router`, `:122`). Tests only ever `websocket_connect("/stream")` (`test_api.py:211,270`, `test_solo_ws_stream.py:146-385`); `grep -rn "ask/stream" hub/tests/ spoke_kt/` → 0 hits. The prefixed alias is dead weight or an untested duplicate.
- `GET /play/campaign/{campaign_id}` (`face.py:282-288`, 303 redirect to `/play?campaign_id=`): zero hits in tests; only its sibling `/play/campaign/{id}/dashboard` is tested (`face.py:290`).

### TQ2-m2 — MINOR, VERIFIED: Harness duplication extends beyond Q-m10's `test_api.py`
Q-m10 filed `test_api.py:69-86` shadowing conftest's fixtures. Three more files build their own `TestClient` harness instead of conftest's `client`/`authenticated_client`: `test_loot_generator.py:167` (`TestClient(app, raise_server_exceptions=False)`, own `create_app()` + `dependency_overrides`), `test_monster_builder.py:141` (same shape), `test_party_sync.py:35-44` (own `authed_client`/`unauthed_client` fixtures mutating `main.app.dependency_overrides` directly) plus inline constructions at `:670,673,701`. `test_api.py:17-67` additionally duplicates conftest's `_hermetic_settings` with its own autouse `_hermetic_hub` fixture. Same drift risk as Q-m10, new files.

### TQ3-m1 — MINOR, SUSPECTED: Timing-dependent tick assertion (blind sleep / wall clock)
`hub/tests/test_encounter_gm_tools.py:178,210,231` — `SlowEmbedder.embed()` does a real `time.sleep(0.3)` per call, and the test asserts `ticks >= 5` on a 0.05 s ticker (`:210`). The assertion's margin (~11 expected ticks vs 5 required) depends on the event loop staying live on a shared/loaded CI runner; ticker starvation under load fails it. Pack 9 §9.1 Blind-sleep row (passes on fast laptop, fails on busy CI). Not observed failing — no suite run permitted.

### TQ3-m2 — MINOR, SUSPECTED: Call-order assertion depends on a 0.02 s sleep
`hub/tests/test_llm_gateway.py:83,91` — `test_interactive_jumps_queued_background_job` creates `bg2`, then `await asyncio.sleep(0.02)`, then creates `interactive`, and asserts exact order `client.calls == ["bg1", "interactive", "bg2"]` (`:99`). bg2 being enqueued before `interactive` exists is guaranteed only by the sleep; on a slow loop the ordering premise breaks. Same §9.1 row. The other gateway sleeps (`:48` 0.01 s fake latency, `:200` 0.03 s cache-expiry wait, `:224/:266` 0.02 s) are timing-boundary waits of the same shape but with no exact-order assertion riding on them.

### TQ3-m3 — MINOR, SUSPECTED: Fixed TCP Ports (TOCTOU variant) — free-port reuse in TLS smoke test
`hub/tests/test_tls_smoke.py:24-27,44` — `_get_free_port()` binds `("127.0.0.1", 0)`, reads the port, then **closes the socket** and hands the bare port number to `uvicorn.Config` (`:44`). The port is unbound between the probe and the server bind, so a parallel process/CI job can steal it — the §9.1 Fixed-Ports failure mode despite the port-0 probe. (The `time.sleep(0.05)` poll loop at `:74` is condition polling with a 10 s timeout — the handbook's *cure*, not a blind sleep — verified clean pattern.)

### TQ3-m4 — MINOR, VERIFIED: Coverage ratchet's starting denominator is measurable today
The ratchet's starting denominator is measurable without running anything: 597 `def test` functions across 59 files in `hub/tests/`, 265 `@Test` in 31 files under `spoke_kt/app/src/test/` (TQ3 count; TQ5 re-counted 265 `@Test` / 32 unit files — the 31-vs-32 difference is one file with zero `@Test` annotations; both counts agree on 265 tests). The handbook's preferred metric is branch coverage (§9.1 "Branch Metric", §9.3: 75–85% *branch* on domain rules, ratcheted) — so the QP-E baseline should be recorded as `--cov-branch`, not line %, since the audit already showed mock call-count tests can hit 100% line with 0% real-SQL branch. No floor is proposed here.
- Related verified sub-point: `testDebugUnitTest` is the only spoke test execution in CI; `assembleDebugAndroidTest` only *compiles* androidTest sources (`ci.yml` comment: "only a connected device can run them"), so androidTest code coverage in CI is structurally zero — already inside QP-E's "Spoke JaCoCo is a follow-up" scope.

### TQ4-m1 — MINOR, VERIFIED: `PYTHONASYNCIODEBUG` never used (Pack 6 §6.3)
Whole-worktree grep: **0 hits** (workflows, scripts, docs included — coordinator re-verified). The handbook's zero-cost hub check ("run the hub suite once with it set") has never been run from this repo.

### TQ4-m2 — MINOR, VERIFIED: No tracemalloc 10x soak; no soak/stress test anywhere (Pack 8 §8.2)
- `tracemalloc` in `hub/`: **0 hits** (coordinator re-verified). `soak|stress|10x|repeated` in `hub/tests/`: only 2 hits, neither a soak — `test_campaign_semantic_recall.py:155` (`"repeated words " * 200` inside one huge query) and `test_semantic_spine.py:277` (`test_repeated_build_creates_backup_and_succeeds`, a rebuild/backup test). `spoke_kt/src/test/`: **0 hits**.

### TQ4-m3 — MINOR, VERIFIED: No golden-file/snapshot tooling (Pack 5 §5.2)
- `syrupy` in `hub/`: **0 hits**. `golden` in `hub/tests/` + `spoke_kt/src/test/`: exactly 1 hit — `hub/tests/test_semantic_harden.py:181` (`test_comparative_benchmark_golden_execution`), which asserts fields of a benchmark report dict, not a diff-checked snapshot. No golden JSON/PNG, no `--update-snapshots` flow.

---

## Corrections

### C1 — Pack 9 PR-B framing: "bug hunt needed" is DONE; "not a flake" survives
The QA notes (Pack 9 §9.1, §4) say PR-B "needs a bug hunt in the spoke unit tests… job logs are 403 unauthenticated — a signed-in browser read is the next step", and the reconciliation spec §12 leaves "#71 left open, red". Both are stale. Root cause was in fact found: orphaned `@Composable` above `CampaignVmFactory` in `CampaignScreen.kt` — a Kotlin COMPILE failure, fixed by one-line removal, branch head `5509b5a`. TQ3 verified live: `git show 5509b5a` diffs exactly one line (`-@Composable` above `private class CampaignVmFactory(`); at `5509b5a`, `CampaignScreen.kt:66` is `private class CampaignVmFactory(` with a blank line 65 above it; the surviving `@Composable` at `:69` belongs to `rememberCampaignViewModel()` and is legitimate. TQ5 verified via `git ls-remote` (`5509b5a72f6…`). Coordinator independently verified the file at `5509b5a` (imports run straight into `private class CampaignVmFactory`, no orphaned annotation).
- Survives: "not a flake" — deterministic failure on two heads (`bd50d12`, `081498f`, runs 47469765827 / re-run), matching none of Pack 9 §9.1's five non-determinism causes. The classification was right; the prescribed next step (bug hunt / browser log read) is now moot.
- Still open: CI on `5509b5a` has never been seen (do not claim it green). QP-K (VM factory-construction smoke tests) is the regression-test lesson already planned for this failure mode — do not re-file the hunt.
- The PR-B 24 h quarantine SLA framing (notes Pack 9 §9.1: "past the 24 h window, needs a tracked issue") is superseded by the above — the bug is found and fixed at `5509b5a`; what remains is a CI read on that head, not a new issue.

### C2 — SHA-pinned (Pack 9) vs tag-pinned (Pack 3): resolved in favor of Pack 9
QA notes Flags + §3.4: Pack 9 §2 pins `actions/checkout@11bd7190…` (= v4.2.2) and `actions/upload-artifact@ea165f8d…` (= v4.6.2, 19 Mar 2025), both verified real. GC-B independently cites the same checkout SHA as verified. Copy Pack 9's template, not the Pack 3 §4 starter (`@v4`). Caveats that survive: v4.6.2 predates the Dec 2025 punycode fix (v7 exists) — correct-per-book, not newest, re-resolve before adopting. Repo-wide pinning of all 16–17 `uses:` lines is owned by GC-B (gated on Glenn's D1), not by the QA lens.

### C3 — Pack 8 p95<150 ms vs Perf audit's unquantified baseline: template number, do not adopt
QA notes §8.1/§8.3 and Flags say it themselves: 150 ms is a template number, not a measured baseline; "record your own baseline on target hardware and gate against regressions from that measured baseline." Perf audit PP-M7: no measured baseline and no threshold anywhere; PP-G ratchets from measurement with "no threshold imposed day one" and explicitly no 15%/20%/25% thresholds. No contradiction between book and audit — but any plan quoting 150 ms (or the 20-VU/30 s shape) as a Pathfinder gate is wrong; the number is a starter, not a load model for a single-user hub.

### C4 — Pack 9 §2 `if: always()` vs 4-pack `if: failure()`: not a contradiction; different artifact classes
QA notes §9.2 + Flags resolve it: `always()` for report uploads (JUnit XML + coverage preserved even on green runs, so a green head stays verifiable after the fact); `failure()` for failure-only traces/screenshots. The 4-pack's `if: failure()` (Pack 3 §4, Template C) is the narrower, failure-only form, not wrong. Note: QP-D (failure artifacts) correctly uses `if: failure()` for its upload steps — consistent with the failure-only half.

### C5 — SQL FIXED SCAN assertion vs QA book Pack 9 template: the book's template says nothing about SCAN; no agreement, no conflict
Grep over the full QA notes (1,611 lines): zero hits for `SCAN` or `EXPLAIN`. The Pack 9 §2 template is a coverage/artifact gate (`--cov-branch`, JUnit upload); it asserts nothing about query plans. The operative form remains SQ-C's FIXED assertion (SQL audit, SQ-C): assert no `SCAN <table>` without a `USING … INDEX` clause, or assert `SEARCH` present — never the blunt `"SCAN" not in plan` (a covering-index scan prints `SCAN … USING COVERING INDEX` and must pass). PP-F's spoke-side EXPLAIN gates carry the same wording fix. No correction to SQ-C needed; the QA book neither supports nor contradicts it.

### C6 — QA notes §4 Pathfinder currency claims are stale
"Hub suite was not run on the latest head (execution-risk hold)" and "CI history red" are both false at `804b345` — the hub suite ran as the `hub-test` job in the green main run; main CI fully green, all 7 jobs (spec §12). The notes' *shape* claims survive; the currency claims do not.

### C7 — QA notes Pack 2 understates the hub suite
Notes (:345, :1568) list `hub/tests/` as (`test_api.py`, `test_agent.py`, `conftest.py`). Actual at `804b345`: 59 files, 597 `def test_` (175 async) — QA audit suite-counts table; morning audit line 160 same 597; TQ5 worktree re-count confirms 597 / 59 / 175 exactly.

### C8 — QA notes Pack 7 overstates the golden-set gap (qualified by KG audit C13; confirmed by TQ5 spot-check)
"No committed golden JSONL" is literally true — zero `*.jsonl` files under `hub/` (verified) — but a golden set exists in code: `GOLDEN_EVALUATION_QUERIES`, 24 `GoldenCase` entries (`hub/app/rag/semantic_spine/benchmark.py:61`, counted 24), including 3 `abstention` (negative-type) cases = 12.5%, below the book's 15–20% band. `recall_at_5` exists (`benchmark.py:209`, `:396`/`:405`); `FakeBenchEmbedder` is test-only (`hub/tests/test_semantic_benchmark.py:16,34`). The real gap is the Recall@5 assertion on real data + CI gate — owned by KG-M13 / KG-G, not a missing golden set.

### C9 — QA notes Pack 6 §6.3 WAL soak target is laptop-only, not CI-runnable as written
"The hub's `pathfinder_rag.db` (58 MB, 44,620 FTS5 rows)… in a `tmp_path` copy, never the laptop-only live file." The 58 MB DB is gitignored/laptop-only (KG audit verified-clean); no CI soak can run against it, so the soak as written is a laptop step. The 44,620-row figure could not be verified from this VM (no DB in the worktree) — do not quote it as measured.

### C10 — Other notes/audit contradictions found by TQ5
- **Tagger/Python suite counts — flagged, not resolved** (QA notes Pack 1 flag, Flags). 86/86 (4-pack) vs 64/64 (audit-2) vs 116 `def test_` by grep. Do not cite any as truth. Pathfinder-side note: spec §13's "670 passed" figures are PR-branch suite runs (including PR-added tests), not the 597 at main `804b345` — different baselines, not a contradiction.
- **Kotlin audit K3-8 counts stale** (QA audit C7, already filed): "97 unit + 37 instrumented" does not match source at `804b345` (265 unit `@Test` / 32 files; 54 instrumented / 13 files). TQ5 worktree re-count confirms 265 / 32 / 54 / 13.
- **QA notes' IndiOSINT leak-scan correction has no Pathfinder analogue** (QA audit C9, already filed): Pathfinder has no leak-scan gate, no `tools/leak_scan.py`, and no audit claimed one. Do not carry it over.
- **Brief-label correction (this audit's own brief):** the task brief called failure artifacts "QP-B". That is a mislabel — failure artifacts are **QP-D**; QP-B is the hub contract suite. Same class of correction as the Python audit's QP-D/QP-B label fix.

### C11 — Coordinator spot-check corrections to track reports
- `device-test.ps1` is **184 lines** (`wc -l` and `grep -c ""` agree), not the 190 TQ4 reported. Finding TQ4-M2 is unaffected.
- `build_match_query` is defined at `hub/app/rag/_fts.py:47` (`_MAX_TOKENS = 8` at `:44`), not the `:55-107` range TQ3 cited. The function body spans ~:47–107; cite `:47` for the definition.
- `hub/app/rag/semantic_spine/ollama.py`: endpoint is `:56` (`http://127.0.0.1:11450`), model is `:57` (`embeddinggemma-2:270m`) — TQ1's correction to the task brief's `:57` stands.

---

## Cited, not counted (dedupe map — do not re-plan)

- **KG-M13 / KG-G** — RAG QA gates: golden Recall@5 on the real rules DB with the real embedder (laptop-run gate, not CI), idempotency-x2, chunk↔vector parity, SHA-256 manifest, deterministic build order. KG-A–KG-F, KG-H own Retriever reconciliation, embedding cache, vec0 hardening, fusion cleanup, graph expansion, task prefixes, hygiene. (TQ1-F1/F2/F4/F5 are the CI-side halves of the same gap; KG-M13 is the real-data half.)
- **QP-A** — Turbine + `runTest` harness for ViewModel state transitions. Prereq: K10-F (`MainDispatcherRule` + dispatcher seams).
- **QP-B** — Hub contract suite: 201/422/500 + auth boundary + `/ready` (Q-M4; needs Glenn D4 keyless intent). TQ2-M3/M4 extend Q-M4's route list and correct its auth sentence — the plan stays QP-B; the new routes fold into it.
- **QP-C** — Hermeticity: kill permanent `AsyncMock`, add `pytest-randomly` (Q-M3, Q-m2, Q-m10).
- **QP-D** — Honest failure artifacts: JUnit XML + `if: failure()` uploads (Q3-F1).
- **QP-E** — Coverage measurement, ratchet only, no `--cov-fail-under=80` day one (Q3-F2; needs Glenn D2). TQ3-m4 supplies the measurable denominators + the `--cov-branch` metric recommendation.
- **QP-F** — `MigrationTestHelper` + exported schemas + Rules-DB migration test (Q2-5). Amended by K10-G (catalog entry + `room-testing`, per-migration tests).
- **QP-G** — Compose screen tests + golden API fixtures + MockWebServer contract (Q2-6, Q2-8, Q2-3). Extended by K10-H (per-method MockWebServer wire tests).
- **QP-H** — Boundary-matrix completion (Q-m1, Q-m3, Q-m4, Q-m9).
- **QP-I** — Release-variant gate: `lintVitalRelease` + `assembleRelease` + ADB smoke script (Q3-F5, Q3-F6; needs Glenn D5). Release lane also: KP-H, GR-E. TQ4-M2 is the ADB-smoke half of QP-I — the script gap, not the gate.
- **QP-J** — Nightly instrumented-test execution on emulator (Q3-F4; needs Glenn D3). PP-G shares this nightly slot for perf trends — no second scheduled job.
- **QP-K** — VM factory-construction smoke tests, the PR #71 regression-test lesson (Q2-9).
- **QP-L** — Test-hygiene batch (Q-m5, Q-m6, Q-m7, Q-m8, Q2-4). TQ3-m1 (tick assertion) folds into QP-L's scope; Q-m7 (vec0 timing assertion) already there.
- **K10-G** — `MigrationTestHelper` importability (amends QP-F step 1). **K10-J** — Perf hygiene + release measurement (Main-thread JSON parses off Main, `@Immutable`, measured m3 decision; Baseline Profiles device-gated).
- **PP-G** — Deterministic perf gates in CI (PP-M6, PP-M7, PP-m19; ratchet from measured baseline, no threshold day one). PP-A–PP-F, PP-H own their slices. TQ4's no-load-infra confirmation cites PP-M2; **PP-M2** (no measurement/benchmark infrastructure) is already filed — not re-counted.
- **GF-B** — Paparazzi goldens (pin 1.3.5) + visual CI job + profiling runbook (GF-M4, GF-M5). GF-A owns JankStats wiring (PP-M2 measurement half). TQ4's zero-Paparazzi confirmation cites GF-M4 — not re-counted.
- **GC-A** — Workflow hardening batch (permissions, concurrency, `paths:`, retention-days, `persist-credentials`, timeouts). **GC-B** — SHA pinning + Dependabot (17 `uses:` lines; gated on D1). **GC-C** — release.yml + version truth. **GC-D** — chain-eval widening carrier (D-F12).
- **SQ-C** — Plan-gate tests with the FIXED assertion (SQ-M3; gates SQ-M4/SQ-M5). SQ-A/B/D/E/F/G own factory, single-writer, v2 migration, WAL shutdown hook, migration spec (M4), pagination/hygiene — SQ-A gated on the PR-C go-ahead.
- **PA-m14 → PA-J** — Observability + CI batch (structlog/Alembic/tenacity, X-Request-ID correlation, `/health` vs `/ready` naming; decisions D3 pip→uv, D6 Alembic, D7 structlog, D8 endpoint names). PA-A–PA-I own WS auth, SSE, SSRF, upload caps, idempotency, durable WAL job queue, asyncio hygiene, security hygiene, gateway lifecycle.
- **Morning / Phase 1 ownership (unchanged):** M1+N7 → PR-C #58 (BLOCKED); D-M1/D-m6 → PR-B #57 → #71 (fix at `5509b5a`); H2 → PR-D #59; H3 → PR-E #61; H4 → PR-F #62; H1 → PR-G #63; S-M1–M3 → PR-H #64; M6-API → PR-I #65; M3 → PR-J #67; D-M3/D-M5 → PR-K #68; R1/R2 → PR-L #69; PR-M batch → PR-M #70; K2 → KP-H; K4-M1/M3 → KP-A; D-F12 → DP-D + spec §7 (NOT PR #69); `docker-build` hub-lint gating, notify `needs:`, unpinned pip → DP-D + PR-M spec §8; W1+W2 → DONE, PR-A #56 merged `804b345`.
- **Explicitly unowned** (QA audit, not QA-lens gaps to file here): morning Compose m3 (map pan/zoom recompose per frame), morning m14, S1 AGENTS.md doc fix, coverage-baseline measurement (QP-E measures it), M4/M2-API (spec §10, design/gradual).

---

## Verified-clean areas under the QA lens

- **CI Truth Rule, literal** (TQ5 grep, worktree `.github/workflows/ci.yml` + `chain-eval.yaml`): zero `continue-on-error`, zero `|| true` (grep exit 1). Every `||` present is fail-closed (`ci.yml:38,40,65,67` `|| (echo "::error::…" && exit 1)`). Sole `if: failure()` is the notify job (`ci.yml:179`, uploads nothing). Sole `upload-artifact` is the debug APK (`ci.yml:73-76`, success-only by default). 16 `uses:` lines in `ci.yml`. Zero `--cov`/`junitxml` hits — the gap is *absence* of evidence/coverage gates (Q3-F1/Q3-F2, owned by QP-D/QP-E), not masked failures.
- **Hub suite counts and hermetic shape** (TQ5 counts, worktree): 597 `def test_` / 59 files / 175 async — exactly the QA audit's counts. QA audit verified-clean: TestClient + 29 `dependency_overrides` sites, `tmp_path` SQLite in 42/59 files, autouse `_hermetic_settings` + `_no_live_ollama` in `conftest.py`, zero dependence on the 58 MB rules DB, no live Ollama, zero `isTesting`/`TESTING` hacks in `hub/app/`, zero tautological tests in the AST sweep, `filterwarnings = ["error"]`.
- **Spoke counts** (TQ5 counts, worktree): 265 `@Test` / 32 unit files; 54 `@Test` / 13 instrumented files — exactly the QA audit's counts. QA audit verified-clean: zero MockK/Mockito, 133 `Fake` mentions, zero `Thread.sleep` in any test source, single `waitUntil` (diorama, 30 s), JDK `HttpServer` on port 0, no live hub, ~50 stable `GodTags` across 13 screens, real `AppDatabaseMigrationChainTest` + `RoomMigrationSafetyTest` coverage, zero TODO/FIXME markers repo-wide at `804b345`.
- **Golden/benchmark machinery present** (TQ1 + TQ5 grep): `recall_at_5` computed (`benchmark.py:209`, `:396`/`:405`); `GOLDEN_EVALUATION_QUERIES` 24 cases (`:61`); `benchmark_semantic_real.py` laptop-run gate exists. The metric + golden set are present; the CI gate + real-data assertion are what's missing (KG-G).
- **Citation grounding — the Pack 7 "cited IDs ⊆ retrieved IDs" row holds at runtime:** `hub/app/agents/rules_lawyer.py:483-487` builds `Citation`s from retrieval rows (`context`), "never from the model's prose"; `:521` `valid_tags = {c.tag() for c in citations}`; `:530` `InlineCitationScrubber(valid_tags)` strips any inline tag not in the retrieved set (`sanitize_inline_citations`, `:243-281`); stripped tags are logged as `bad_inline_citation`. Tests assert stripping + miss-logging (`hub/tests/test_citation_guard.py:201`, `:209`). It is enforced in-stream rather than as a golden-set assertion — substance present, golden form absent.
- **One genuine barrier-forced race test exists** (`test_party_sync.py:506–540`, threading.Barrier + ThreadPoolExecutor, idempotency guard) — see TQ4-M1 correction.
- **Gateway semaphore serialization is tested** (`test_llm_gateway.py:103–117`), including cancel paths (`test_cancel_after_dispatch_does_not_deadlock_gateway:209`, `test_cancel_while_waiting_releases_slot:255`) — though not barrier-forced (see TQ-C).
- **Isolation rule (§2.4) holds in the hub suite** (TQ2): no module-level `TestClient`; no shared SQLite path — every `sqlite3.connect` in tests uses `tmp_path`/`rules_db_dir`; the only `data/` mentions are comments/docstrings. Hardcoded `8000` appears only as an *advertised* mDNS port value under a `MockZeroconf`; `11450` only in a config-default assertion. No live Ollama: conftest autouse `_no_live_ollama` makes the spine's `urlopen` raise.
- **Tautology sweep (Pack 1 §1.4 / decoder row 2)** (TQ2): zero `assert_called` / `call_count` / `mock_calls` hits suite-wide. All 84 `monkeypatch.setattr` sites scanned by target; the closest candidates are legitimate seam/wiring tests. **No new tautological test found** beyond already-filed Q-m6.
- **Flake hygiene — live network, wall clock, fixed ports** (TQ3): no live-socket calls in hub tests; no `datetime.now` in tests (fixed-clock injection done right in `test_backup_campaign.py:69-72`); no fixed ports bound in either suite (port-0 discipline in both the TLS smoke test's probe and the spoke `HttpServer` test); no `delay(` in spoke tests. `SyncOutboxTest.kt:354,384,401,431,457` uses `System.currentTimeMillis() + 60_000` only as a relative "due" cutoff — no midnight/DST sensitivity.
- **SHA pins cross-confirmed:** QA notes' checkout `11bd7190…` (v4.2.2) and upload-artifact `ea165f8d…` (v4.6.2) match GC-B's verified SHAs verbatim.
- **`device-test.ps1` is a careful, well-documented runner for what it does** (wake/unlock preconditions, stay-on restore, XML result parsing) — the gap is scope (debug suite only), not quality.
- **Chain-eval fixtures still behave** (QA audit verified-clean): good fixture passes, broken fixture fails naming `ORPHAN REQUIREMENT: R5` / `ORPHAN TASK: T2`; no change in `artifact-chain/evals/` at `804b345`.

---

## PR plans TQ-A…TQ-H (drafts only — build decision is Glenn's)

**Suggested order: TQ-F + TQ-G first** (code-only, no decisions), then TQ-C, TQ-H, TQ-E, then TQ-A / TQ-B / TQ-D after their decisions. Workflow-file parts are draft-from-here (token cannot touch `.github/workflows/*` — Glenn applies via browser, full YAML in the plan).

### TQ-A — Golden Recall@5 CI gate (TQ1-F1, TQ1-F2, TQ1-F4, TQ1-F5, TQ1-F3 minor; KG-M13 cited)
- Commit a golden JSONL (`hub/tests/golden/queries.jsonl`, 50–200 real queries + expected rule IDs + 15–20% negatives: in-domain unanswerable + empty-vault cases) derived from the in-code `GOLDEN_EVALUATION_QUERIES` (24 cases) as the seed; keep the in-code list as the loader's fallback, not the source of truth.
- Add a test that runs the golden evaluation function (`benchmark.py:250+`, the `GOLDEN_EVALUATION_QUERIES` consumer) and asserts `recall_at_5 >= <threshold>` — threshold per D1 (book ≥ 0.85 vs ratchet-from-measured on the synthetic corpus first).
- Strengthen the existing synthetic test: replace `recall_at_5 > 0.0` (`test_semantic_benchmark.py:43`) with the threshold assertion; replace the tautological `model_digest` assertion (`:36`, passes against the fake) with a real-embedder-gated variant (skipped in CI, run on the laptop against `127.0.0.1:11450` — KG-G owns the real-data half).
- Add a dedicated CI step running the benchmark tests (workflow part draft-from-here).
- Acceptance: golden JSONL committed; `recall_at_5` threshold test green in CI on synthetic data; real-embedder variant green on the laptop (KG-G); a deliberate recall regression (e.g. dropping the hybrid leg) fails the gate.

### TQ-B — Contract suite: homebrew + untested routes + 422 map (TQ2-M1, TQ2-M2, TQ2-M3, TQ2-M4, TQ2-m1, TQ2-m2)
- TestClient contract tests for all 7 homebrew routes (`homebrew.py:20–77`): 200 + schema on happy path, 401 keyless (routes are auth-gated — no decision needed), 404/422 on bad IDs/payloads. Spoke side: `HomebrewRepository` tests driving the 7 `HubApi` methods against a fake (K4-M1 path defect cited, not fixed here).
- Contract tests for `POST /encounter/generate`, `POST /combat/end-turn` (standalone), `WS /voice/asr-stream` (real `websocket_connect`, not the hand-rolled `_FakeWebSocket`), `WS /ask/stream` alias + `GET /play/campaign/{campaign_id}` redirect.
- 422 assertions across the ~30 POST routes with none today (start with `/ask`, all six `/generate/*`, `/generate/loot`, `/combat/*`, `/encounter/generate`, `/map/generate`, `/rules/fetch`, `/rules/missed`); 201 assertions on POST success paths; 500 assertions on at least one forced-error path per router.
- Auth pins: 401 tests for the gated routes (`/generate/npc`, `/generate/world`, `/rules/fetch`, all 7 homebrew routes). The 14 keyless routes (TQ2-M3 list) get pinned-behavior tests **only after D2** — do not bake keyless-200 into tests before Glenn rules on intent.
- Fold in TQ2-m2: consolidate the `TestClient` harnesses (`test_loot_generator.py:167`, `test_monster_builder.py:141`, `test_party_sync.py:35-44,670,673,701`, `test_api.py:17-67`) onto conftest's `client`/`authenticated_client` (or fold this half into TQ-G if built first).
- Acceptance: every route in the ~83-route table has at least one HTTP-level test or an explicit "intentionally untested" note; 422 count rises from 2 to ≥ 30; no keyless-200 pin without a D2 decision recorded in the test.

### TQ-C — Race-test batch: turn-lock barrier test + gateway barrier test + WAL soak probe (TQ4-M1)
- Barrier-forced test for the per-campaign turn lock (`solo_loop.py:112–122`): two concurrent `take_turn` calls on the same campaign via `asyncio.Barrier(2)` + `TaskGroup`; assert serialization (second turn starts only after first releases) and that `reserve_turn_num()` still assigns distinct turn numbers under contention.
- Barrier-forced version of the gateway semaphore test (`test_llm_gateway.py:103`): `asyncio.Barrier` + two contenders, exactly one accepted — the Pack 6 §6.1 shape, replacing the `gather` + `sleep(0.01)` simultaneity.
- WAL soak probe: multi-threaded writers against a `tmp_path` campaign DB asserting no `SQLITE_BUSY` deadlocks and no unclosed read cursors (Pack 6 §6.3 shape). **Note:** the soak asserts against the SQ-M2 surface — if it fails, the fix is SQ-B (single-writer discipline, gated on SQL D1), not this plan. The probe is written to fail honestly, not to pass by construction.
- Acceptance: turn-lock test green; gateway barrier test green; soak probe runs in CI and reports its result (pass or honestly-failing with the SQ-B link recorded).

### TQ-D — ADB release smoke gate (TQ4-M2; QP-I's ADB half)
- New script `spoke_kt/scripts/device-smoke-release.ps1` implementing the Pack 3 §3.2 shape against the **release** APK: `adb logcat -c`, `install -r app-release.apk`, `am start -W -n <real package>/.MainActivity`, `sleep 3` (or `waitUntil` on logcat output — the honest version) + fail if `AndroidRuntime:E` contains `FATAL EXCEPTION`. Reuse `device-test.ps1`'s wake/unlock preconditions and stay-on restore; do not duplicate them.
- Wire a CI step (draft-from-here) that runs the script on release tags only (QP-I cadence: before every release tag / store push). Document the `$SERIAL` substitution (Glenn's Moto G / BLU) and the real package/activity — never the `com.app` placeholder.
- Acceptance: script runs green against a release APK on Glenn's device (his side); a deliberately crashing release build fails the script; `device-test.ps1` untouched (debug suite runner, still valid for its job).

### TQ-E — PBT + mutation adoption (TQ3 §6)
- Hub: Hypothesis property tests for `build_match_query` (`hub/app/rag/_fts.py:47`, `_MAX_TOKENS = 8` at `:44`) — invariant: for any input string, output is `""` or a syntactically valid FTS5 MATCH expression (every disjunct a double-quoted literal, no bare operator/keyword in leading/trailing position) that executes without `OperationalError` against a real FTS5 table; output token count ≤ 8; re-parsing recovers exactly the emitted token set. Seed the strategy from the 9 hand-picked hostile strings in `test_db_batching.py:213-224`. Cover the divergent second sanitizer `_build_match_query` (`hub/app/rag/search.py:91-94`) with the same validity property and pin that the two agree on validity (its unquoted fallback can itself emit invalid MATCH syntax).
- Spoke: Kotest `checkAll` property test for `FtsSanitizer` (`RuleRepository.kt:21-47`, `MAX_TOKENS = 12`) with the same invariant shape (sanitized output never escapes / never parses as syntax), seeded from `FtsSanitizerTest.kt`'s hand-picked inputs.
- Mutation pilot: mutmut on the hub's critical guards (FTS5 sanitizer, auth guards) and PITest on the spoke's guard logic — report the surviving-mutant list; do not gate CI on the score in v1.
- Gated on D5 (adoption decision). Acceptance: property tests green in CI with pinned seeds (`derandomize=True` / `PropTestConfig(seed = 42L)`); surviving-mutant list published; zero property tests flaky (seeded).

### TQ-F — Flake hardening batch (TQ3-m1, TQ3-m2, TQ3-m3) — code-only, no decisions
- `test_encounter_gm_tools.py:178,210,231`: replace the real `time.sleep(0.3)` in `SlowEmbedder.embed()` with a virtual-time or event-driven tick (or relax the `ticks >= 5` assertion to a shape that does not depend on loop liveness under load).
- `test_llm_gateway.py:83,91`: remove the 0.02 s sleep that guarantees `bg2` is enqueued before `interactive` — replace with an explicit enqueue-ordering seam (e.g. assert on the queue state after a deterministic step, or await a "bg2 enqueued" event).
- `test_tls_smoke.py:24-27,44`: fix the free-port TOCTOU — pass the bound socket (or a port-0 uvicorn bind that reports its assigned port) instead of closing the probe socket and handing over a bare port number.
- Acceptance: all three tests green in CI; no `time.sleep` remains in hub tests except the `test_semantic_spine.py:208,220` mocked sleeps (patched, not real) and the `HangingLLM` hang sentinels (driven by `wait_for`/timeout, not waiting).

### TQ-G — Harness dedup + coverage baseline (TQ2-m2, TQ3-m4) — code-only, no decisions
- Consolidate the `TestClient` harnesses onto conftest (`test_loot_generator.py:167`, `test_monster_builder.py:141`, `test_party_sync.py:35-44,670,673,701`, `test_api.py:17-67` + `:69-86` shadow fixtures) — one `client` / `authenticated_client`, no per-file `create_app()` + `dependency_overrides` mutation.
- Record the coverage baseline: run `pytest --cov=hub/app --cov-branch` (hub) and JaCoCo (spoke) once, commit the numbers as the QP-E ratchet floor (measure first, no floor imposed in v1 — QP-E). Use `--cov-branch` as the metric (TQ3-m4), not line %.
- Acceptance: zero per-file `TestClient(...)` constructions outside conftest; baseline numbers recorded in the QP-E tracking note; suite still green with no behavior change.

### TQ-H — Snapshot + debug hygiene batch (TQ4-m1, TQ4-m2, TQ4-m3) — code-only, no decisions
- Adopt syrupy for hub golden fixtures (`test_bridge_golden_fixtures.py`-style goldens become diff-checked snapshots instead of hand-asserted files); never blindly run `--update-snapshots` — golden diffs reviewed like code in PRs.
- Run the hub suite once with `PYTHONASYNCIODEBUG=1` and record the warnings (unawaited coroutines, slow event-loop callbacks); file any found as follow-ups, do not fix inside this plan.
- Add a tracemalloc 10x soak test (Pack 8 §8.2 shape: warmup → snapshot → 10x workload → assert bounded heap growth) for the hub's batch path (spine rebuild or bulk import against a `tmp_path` DB, never the laptop-only live file).
- Acceptance: syrupy goldens green in CI; PYTHONASYNCIODEBUG run recorded; soak test green with a flat-heap assertion.

---

## Decisions needed from Glenn

- **D1 (NEW, TQ-A):** Golden Recall@5 gate — threshold: book ≥ 0.85, or ratchet-from-measured on the synthetic corpus first? Golden JSONL committed file vs in-code list? Real-embedder laptop gate (KG-G) vs CI synthetic gate — both, or one? (Tied to KG D5/D6.)
- **D2 (NEW, TQ-B):** Keyless mutating-POST intent — the true set is 14 routes (`/ask`, `/generate/character`, `/generate/monster`, `/generate/boss/statblock`, `/generate/{kind}`, `/generate/loot`, `/combat/resolve-strike`, `/combat/end-turn`, `/combat/scene`, `/encounter/generate`, `/map/generate`, `/rules/missed`, `/voice/transcribe`, `/voice/speak`). Accept keyless for these, or gate them? (Tied to QP-B D4 and S1.)
- **D3 (NEW, TQ-D):** ADB release smoke as release gate — build the Pack 3 §3.2 release-APK smoke (logcat + `am start -W` + FATAL check) vs keep `device-test.ps1` debug-only. (Tied to QP-I D5.)
- **D4 (NEW, TQ-G):** Coverage metric — `--cov-branch` on domain rules (75–85% ratcheted) vs line %. (QP-E D2 carried; this adds the branch-metric recommendation + measurable denominators 597/265.)
- **D5 (NEW, TQ-E):** PBT/mutation adoption — Hypothesis + mutmut (hub) / Kotest `checkAll` (spoke), or defer? (Highest-ROI target named: `build_match_query`.)
- **D6 (CARRIED):** PR-C #58 execution-risk go-ahead — still blocked (asked 4 Dec 21:07 CST, no answer; blocks the merge loop and SQ-A).
- **D7 (CARRIED):** PR #71 merge-out-of-sequence vs wait — CI on head `5509b5a` never seen.
- Plus all prior unanswered decisions (QP-A D1 Turbine/`runTest`/MockWebServer infra, QP-E D2 coverage ratchet, QP-J D3 nightly emulator, QP-B D4 keyless intent, QP-I D5 ADB smoke as release gate, SQL D1–D4, KG D5–D9, PA D3/D6–D8, GC D1–D3).

---

## Known-unknowns (need Glenn's laptop, device, or a CI run)

- **Device smoke results:** no device run on `804b345` exists. Outstanding: PR #49 handset probe (17 Nov), `PitMaterialSmokeTest` on main (r4 materials), PR #55 bottom-bar visual pass, pit glyph-orientation check, release-mode TLS smoke (spec §4 items 1–7).
- **Rotation coverage:** no rotation/config-change test pattern in any of the 10 QA packs (QA notes Flags); spoke rotation is untested by construction.
- **Golden Recall@5 on the real 58 MB DB with the real embedder:** laptop-gated (KG-G); CI suite stays hermetic. Also: real-DB shape (v1 vs v2) unknown until `sqlite3 data/pathfinder_rag.db ".tables"` on the laptop (KG-A/D6); shipped `.bin` currency vs laptop DB unknown (KG-M2/KG-H).
- **Measured p95 baselines:** none exist anywhere (PP-M7). No k6/tracemalloc/Macrobenchmark numbers; thresholds must be ratcheted from measurement (PP-G, QP-E), not adopted from the book.
- **Coverage numbers:** line/branch coverage unknown for both suites (Q3-F2; QP-E measures first, no floor in v1).
- **PR-C #58 content still blocked:** execution-risk flag on `feat/wal-connect-vacuum-exports` (head `7018a25`); merge loop stopped at C; SQ-A (shared connect factory) gated on the go-ahead; its claimed 674-test suite unverified. Needs Glenn's explicit go-ahead, not the old b5cdad8 lift.
- **CI on #71 head `5509b5a`:** never seen (see C1); merge-out-of-sequence vs wait is Glenn's call (D7).
- **16 KB alignment of shipped `.so` files:** no AARs, SDK, or `llvm-readelf` on this VM; only evidence is the `libs.versions.toml` header comment on NGA 3500400's 64-bit `libsqliteX.so` (QA audit known-unknown 6; KP-H/GR-D).
- **LFS rules asset materialization:** worktree asset is the 132-byte pointer (`oid sha256:8e8a966c…`, size 9698327); `git lfs pull` on Glenn's laptop, then `head -c 2` must read `1f 8b` (spec §3).
- **Spoke runtime `PRAGMA journal_mode` under the NGA driver:** code-verified absent (`setJournalMode` 0 hits); runtime value on a real device still SUSPECTED (spec §4 item 4).
- **Docker runtime failure modes** (D-F5/D-F6, mDNS scoping): no Docker daemon on this VM; needs a laptop `docker compose up` on a fresh clone (DP-A/DP-D).
- **Flake candidates are SUSPECTED from code shape only** (TQ3-m1/m2/m3) — the hub suite was not run (execution-risk hold), so none is confirmed as actually flaky, and no flake frequency data exists.
- **Whether `search.py:_build_match_query`'s unquoted fallback can actually produce an `OperationalError` in production** depends on inputs reaching it (only when `_safe_match_query` returns `""`); not executed, so stated as a property-test target, not a defect.
- **Whether `device-test.ps1` has ever completed green on Glenn's Moto G and what the last run's counts were** (script logs to `$env:TEMP\pfg-device-test-*.log`, nothing committed; `AGENTS.md` records a full-suite pass green twice then 29/53 failing on device sleep, which motivated the script — but no run log is in the repo to verify current state).
- **Whether `LanHubSmokeTest` passes against a real hub over LAN** (it `Assume`-skips without one, so a green suite run may have skipped it silently).

---

## Coordinator spot-checks (independent verification in the worktree)

Verified by the coordinator directly, not taken from track reports: `recall_at_5` at `benchmark.py:209/:396/:405` + `recall_gain` at `:420`; `SYNTHETIC_BENCHMARK_QUERIES` = 10 records; `GOLDEN_EVALUATION_QUERIES` = 24 cases (6 exact, 6 paraphrase, 6 edition_conflict, 3 conversational, 3 abstention = 12.5%); zero `*.jsonl` under `hub/`; zero k6/tracemalloc in `hub/`; zero pytest-randomly/hypothesis/mutmut in `hub/` (voice.py:126 "LocalAgreement-2 hypothesis stabiliser" confirmed false positive); zero `continue-on-error` / `|| true` in `ci.yml` + `chain-eval.yaml`; zero benchmark/recall/cov in `.github/`; zero `PYTHONASYNCIODEBUG` worktree-wide; zero `asyncio.Barrier` in `hub/tests/`; `test_semantic_benchmark.py:43` asserts `recall_at_5 > 0.0` against `FakeBenchEmbedder` (`:16`); PR #71 fix confirmed at `5509b5a` (orphaned `@Composable` gone, `CampaignVmFactory` at `CampaignScreen.kt:66`); turn lock at `solo_loop.py:112–122` with the `reserve_turn_num()` comment at `:106–108`; party-sync path lock-free (`campaign.py` has no `_campaign_turn_lock` reference); all 7 homebrew routes auth-gated (`homebrew.py:21,26,34,44,49,58,77`); `generate.py:142,211` require auth with 401 tests at `test_npc_builder.py:203`, `test_world_builder.py:140`; zero `require_auth` in ask/loot/combat/encounter/maps; exactly 2× 422 assertions (`test_api.py:123`, `test_party_sync.py:437`), zero 201/500; `build_match_query` def at `_fts.py:47`, zero direct tests; `device-test.ps1` 184 lines, zero `logcat`/`am start` hits.

## Hygiene

- Read-only throughout: no edits, commits, pushes, or PRs; hub suite never run. Baseline re-verified before and after (`git fetch origin --prune`, main stayed `804b345`).
- Worktree `~/workspace/pfg-qa-audit-worktree` removed; main clone untouched and clean (checked out on `docs/handbooks-git-cicd-10pack-2026-12-04` at `61f5ae8` by another agent's work — left as-is).
- MEMORY.md updated with the completed audit #16 entry.
