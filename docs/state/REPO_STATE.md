# Pathfinder God — repo state snapshot (7 Dec 2026)

Re-based on live GitHub state, 7 Dec 2026 ~18:52 CST (8 Dec 2026 ~00:52 UTC).
Supersedes the 6 Dec snapshot at `docs/REPO_STATE.md` on main (head `804b345`),
which predates the #100/#101/#102/#103 merges. Main SHA verified via `gh api`
(no fetch). This file is the re-based replacement candidate, placed at
`docs/state/REPO_STATE.md`; promoting it to `docs/REPO_STATE.md` is the merge
coordinator's call.

- **Repo:** `GhostMan612/pathfinder_god`
- **Main:** `eeaa7fafa23094c038622b98a5b62f80aa3cd5e6`
  ("docs(handbooks): add Adaptive Soundscapes Masterbook (#103)",
  2026-12-08T00:50:08Z)
- **Default branch:** `main`
- **Open PRs:** 25 — all DRAFT, none merged
- **Open issues:** 1 (#33)

## Merged since the 6 Dec snapshot

- **Phase 2 reconciliation, 10 squash merges** (main `788944c` → `9579cfa`):
  #93 (seeded encounter HP, repl. #59), #90 (MB-A DNS-rebinding gate),
  #91 (OD-A JSON export/import all 15 tables), #92 (OD-D export/backup
  404/503), #94 (bounded LLM waits, repl. #61), #95 (hero combat stats,
  repl. #63), #96 (spoke CancellationException/event bus/GM modal,
  repl. #64), #97 (allow-listed response models, repl. #65),
  #98 (sqlite-vec fail-visible degraded state, repl. #67),
  #99 (RAG v2 builder wired into rebuild path, repl. #68).
- **#60** — Kotlin Android 10-pack handbook (first handbook PDF on main).
- **#89** — masterbook closeout decisions + the 6 Dec `REPO_STATE.md`.
- **#100** — RSI repair: metrics template, honest baseline, chain-eval
  widening claimed in title but NOT delivered (zero `.github/` files);
  D-F12 remains open. Merged `d19763d`.
- **#101** — Spoiler-Safe Literary RAG Masterbook. Merged `a7e6c13`.
- **#102** — Expressive Neural TTS Masterbook. Merged `eca7e48`.
- **#103** — Adaptive Soundscapes Masterbook. Merged `eeaa7fa`.
- **#108** — docs(agents): merge missing portfolio rules from the
  skills-pack AGENTS.md into the repo's `AGENTS.md` (no overwrite).
- **Closed unmerged as superseded:** #59, #61, #63, #64, #65, #67, #68, #69
  (replaced by #93–#99 and #100 respectively).

## Open PRs (25, all draft)

### Code PRs (3)

| # | Branch | Title |
|---|--------|-------|
| 58 | `feat/wal-connect-vacuum-exports` | feat(db): shared WAL connect helper + VACUUM INTO exports (M1+N7) |
| 62 | `fix/session-provenance` | fix(session): validate process_session provenance before persisting (H4) |
| 70 | `chore/cleanup-batch` | chore(cleanup): dead code sweep, docs drift, CI minors (PR-M) |

### Handbook draft PRs (22)

| # | Branch | Title |
|---|--------|-------|
| 66 | `docs/handbooks-docker-devops-2026-12-04` | docs(handbooks): add Docker & DevOps master handbook |
| 72 | `docs/handbooks-performance-profiling-2026-12-04` | docs(handbooks): add Performance Profiling 10-Pack Masterbook |
| 73 | `docs/handbooks-mcp-servers-2026-12-04` | docs(handbooks): add MCP Servers & Agent Orchestration 10-Pack Masterbook |
| 74 | `docs/handbooks-windows-packaging-2026-12-04` | docs(handbooks): add Windows Desktop Packaging 10-Pack Masterbook |
| 75 | `docs/handbooks-gradle-ndk-16kb-2026-12-04` | docs(handbooks): add Android Gradle KTS / NDK / 16 KB 10-Pack Masterbook |
| 76 | `docs/handbooks-offline-kg-sqlite-vec-etl-2026-12-04` | docs(handbooks): add Offline KG / sqlite-vec / ETL 10-Pack Masterbook |
| 77 | `docs/handbooks-android-graphics-10pack-2026-12-04` | docs(handbooks): add Android Graphics 10-Pack Masterbook |
| 78 | `docs/handbooks-python-api-10pack-2026-12-04` | docs(handbooks): add Python API 10-Pack Masterbook |
| 79 | `docs/handbooks-sql-sqlite-10pack-2026-12-04` | docs(handbooks): add SQL / SQLite 10-Pack Masterbook |
| 80 | `docs/handbooks-git-cicd-10pack-2026-12-04` | docs(handbooks): add Git / CI-CD 10-Pack Masterbook |
| 81 | `docs/handbooks-testing-qa-10pack-2026-12-04` | docs(handbooks): add Testing / QA 10-Pack Masterbook (v1.2 Patched) |
| 82 | `docs/handbooks-android-sec-10pack-2026-12-04` | docs(handbooks): add Android Security Hardening 10-Pack Masterbook |
| 83 | `docs/handbooks-docker-devops-10pack-2026-12-04` | docs(handbooks): add Docker / DevOps 10-Pack Masterbook |
| 84 | `docs/handbooks-local-ai-10pack-2026-12-04` | docs(handbooks): add Local AI 10-Pack Masterbook |
| 85 | `docs/handbooks-html-css-js-10pack-2026-12-04` | docs(handbooks): add HTML/CSS/JS 10-Pack Masterbook |
| 86 | `docs/handbooks-offline-document-publishing-10pack-2026-12-04` | docs(handbooks): add Offline Document Publishing 10-Pack Masterbook |
| 87 | `docs/handbooks-mcp-tool-bridges-multiagent-10pack-2026-12-04` | docs(handbooks): add MCP Tool Bridges & Multiagent 10-Pack Masterbook |
| 88 | `docs/handbooks-typescript-mcp-servers-10pack-2026-12-05` | docs(handbooks): add TypeScript MCP Servers / Zod Schemas 10-Pack Masterbook (v1.1 Patched) |
| 104 | `docs/handbooks-metered-ai-proxy-2026-12-07` | add Metered AI Proxy Masterbook |
| 105 | `docs/handbooks-jetpack-compose-2026-12-07` | add Jetpack Compose Masterbook |
| 106 | `docs/handbooks-creative-hardware-mcps-2026-12-07` | add Creative & Hardware MCPs Masterbook |
| 107 | `docs/handbooks-godot4-2026-12-07` | add Godot 4 Masterbook v1.1 (4-Pack) |

## Open issues (1)

| # | Title |
|---|-------|
| 33 | audit(P1): complete secure Spoke credentials and party-sheet synchronization contract |

## Key open decisions

- **Masterbook closeout (6 Dec 2026):** see
  `docs/decisions/masterbook-closeout-2026-12-06.md`. Repo-relevant:
  TS MCP D12 is primary (hub is Python FastAPI — the TS MCP book is a
  port target); QA D15 one-file-per-run QA JSON at
  `docs/qa/runs/<date>_<sha>.json`.
- **"Masterbook buildout CLOSED, 60 sets" (6 Dec) is stale.** Drive
  "coding cheat sheets" kept growing: 49 set-folders on 6 Dec 21:59 CST,
  53 on 7 Dec ~09:04 CST. The 7 Dec sets relevant here: #101–#103 have
  merged; #104–#107 are still open (including #105 Jetpack Compose).
- **Handbook README add/add collisions:** #66, #72–#88, #104–#107 all
  touch `docs/handbooks/README.md`. Merge one at a time with a
  hand-resolved cumulative index. A merge coordinator is actively
  landing #104–#107; main may move again after this snapshot.
- **GGUF store (canonical, Glenn 6 Dec ~22:13 CST):**
  `/storage/emulated/0/Documents/.Sovereign_GGUFs`. No local-GGUF
  surface in this repo (hub runs Ollama server-side; spoke is a client).
- **RSI / council chain:** PR #100 merged but did NOT widen chain-eval
  (D-F12 still open — the browser upload in reconciliation spec §7 is
  still outstanding). RSI baseline 0 of 3, never started. Pilot branch
  `council-chain-pilot` at `1994212`; no new chain findings file.
- **#58 (PR-C WAL) and #62 (PR-F provenance) BLOCKED:** fetching/diffing
  those branches tripped runtime execution-risk flags, including under
  Glenn's explicit go-ahead. Route decision pending: laptop build vs
  GitHub API data route. Nothing from either branch was applied.
- **#70 (PR-M cleanup batch) queued, not attempted.** Its `ci.yml`
  hunks still apply after rebase, but workflow edits are token-blocked
  (need Glenn's browser or a workflow-scoped token).
- **REA pass 1 DONE 7 Dec** (`docs/state/rea-pass-1-2026-12-07.md` in
  this handoff): top 10 similar apps, top 3 deep. Building from REA
  findings is gated on Glenn's go. REA pass-2 decomp work lives in
  clean rooms outside this repo and is NOT part of this handoff.
- **No soul/intent/memory/brain overlay files exist for this repo.**
  Closest: `artifact-chain/intent/` (4 files, already on main).
  None were authored in this handoff.

## Notes

- Glenn is the sole merge authority. Nothing here merges anything.
- Standing merge rule: merge only after CI is verified green on the PR
  head AND the PR is MERGEABLE/CLEAN; mark drafts ready first;
  squash-merge; prune the branch only after confirming the merge.
- Hub suite on main `9579cfa`: 725 passed, 0 failed (6 Dec 2026).
  Known pre-existing flake: `test_benchmark_recall_quality_and_latency`
  (p95 latency vs 60 ms) — do not chase.
- Device verification remains Glenn-side (Moto G 5G 2025, BLU B160V).
