# Pathfinder God — repo state snapshot (8 Dec 2026, refresh)

Re-based on live GitHub state, 8 Dec 2026 ~09:07 CST (15:07 UTC).
Supersedes the 7 Dec snapshot placed as draft PR #109 (head `0140bc8b`,
based on main `eeaa7fa`): #109 was green on its head but behind main and
stale on open-PR count and handbook count, so it is superseded by this
refresh, not merged. This file is the re-based replacement candidate,
placed at `docs/state/REPO_STATE.md`; promoting it to `docs/REPO_STATE.md`
is the merge coordinator's call. The `docs/REPO_STATE.md` on main is still
the 6 Dec snapshot at `804b345` (blob `a557df84`, 5,247 B) — stale.

- **Repo:** `GhostMan612/pathfinder_god`
- **Main:** `ba6b93e1ae1e684f0a9bf4d775d647f8419b9261`
  ("docs(cognitive-root): add soul/intent/memory/brain repo-root files (#116)",
  2026-12-08T15:06:38Z)
- **Default branch:** `main`
- **Open PRs:** 6 — all DRAFT, none merged (#58, #62, #70, #109, #110, #111)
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
- **Phase 3 handbooks, 17 squash merges, 8 Dec ~05:11 CST**
  (main `bd37d45e` → `2801d0f0`): #72 Performance Profiling, #73 MCP
  Servers, #74 Windows Packaging, #75 Gradle/NDK/16 KB, #76 Offline KG /
  sqlite-vec / ETL, #77 Android Graphics, #78 Python API, #79 SQL/SQLite,
  #80 Git/CI-CD, #81 Testing/QA v1.2 (+ v1.0 4-pack PDF placed alongside),
  #82 Android Security, #83 Docker/DevOps 10-pack, #84 Local AI,
  #85 HTML/CSS/JS, #86 Offline Document Publishing, #87 MCP Tool Bridges,
  #88 TS MCP v1.1 (D12 fix applied as PR-body errata, not a PDF edit).
  #66 (Docker 4-pack) closed unmerged as SUPERSEDED by #83 (10-pack is a
  verified strict superset).
- **Fleet turn 2 handbooks, 4 squash merges, 8 Dec ~09:00 CST**
  (main `2801d0f0` → `1d91c7ca`): #112 Offline Backup, #113 Android
  Background Work, #114 Python Stdlib CLI, #115 PowerShell 5.1. Each
  rebased first via the GitHub API data route (README = base README +
  appended section; PDF blob reused).
- **#116** — 4-file Cognitive Root Protocol foundation (Vision PR #47
  pattern): `soul.md` 89 + `intent.md` 110 + `memory.md` 135 +
  `brain.md` 143 = 477 lines at the repo root; `AGENTS.md` gains the +2
  read-order line. Rebased onto main `1d91c7ca` first (main's AGENTS.md
  was byte-identical to the PR base). Merged `ba6b93e1`.
- **Closed unmerged as superseded:** #59, #61, #63, #64, #65, #67, #68, #69
  (replaced by #93–#99 and #100 respectively); #66 (superseded by #83).

## Handbooks on main

`docs/handbooks/` holds README.md + **30 PDFs** (8 pre-existing +
17 Phase 3 + 4 turn-2 + the Testing/QA v1.0 4-pack placed with #81).
No open handbook PRs remain. Codex Brain re-check (8 Dec, turn 1):
NEED-NEW, nothing new to place — Drive "coding cheat sheets" 64 sets +
1 zip, every set with a repo surface either on main or in an open PR
at that time; the four no-PR sets are now the merged #112–#115.

## Open PRs (6, all draft)

### Code PRs (3)

| # | Branch | Title |
|---|--------|-------|
| 58 | `feat/wal-connect-vacuum-exports` | feat(db): shared WAL connect helper + VACUUM INTO exports (M1+N7) |
| 62 | `fix/session-provenance` | fix(session): validate process_session provenance before persisting (H4) |
| 70 | `chore/cleanup-batch` | chore(cleanup): dead code sweep, docs drift, CI minors (PR-M) |

### Docs PRs (3)

| # | Branch | Title |
|---|--------|-------|
| 109 | `docs/state-handoff-2026-12-07` | docs(state): handoff snapshot 2026-12-07 — REPO_STATE re-based on eeaa7fa + audits/REA/spec archive — SUPERSEDED by this refresh; do not merge |
| 110 | `feat/splash-screen-p6` | feat(spoke): HuntingDog P6 three-layer splash screen |
| 111 | `chain/turn1-hello-version` | chain(turn1): hello-version intent/spec/plan — council dry run (draft) — base `council-chain-pilot`, NOT main; CHECK ONLY, never touch |

## Open issues (1)

| # | Title |
|---|-------|
| 33 | audit(P1): complete secure Spoke credentials and party-sheet synchronization contract |

## Key open decisions

- **Masterbook closeout (6 Dec 2026):** see
  `docs/decisions/masterbook-closeout-2026-12-06.md`. Repo-relevant:
  TS MCP D12 is primary (hub is Python FastAPI — the TS MCP book is a
  port target); QA D15 one-file-per-run QA JSON at
  `docs/qa/runs/<date>_<sha>.json`. QA D15 is still unmet: no `docs/qa/`
  path exists on main (verified 8 Dec).
- **GGUF store (canonical, Glenn 6 Dec ~22:13 CST, re-confirmed
  7 Dec ~16:52):** `/storage/emulated/0/Documents/.Sovereign_GGUFs`
  (capital D). Re-verified 8 Dec (turn 2): no GGUF path literal exists
  anywhere in this repo (GitHub code search 0 hits; local grep finds
  only a generic "GGUF blob folder" mention in `docs/MASTER_PROMPT.md`),
  so there is nothing to correct and no violation. Glenn's 08:32 paste
  wrote lowercase "documents" — the standing rule is unchanged.
- **RSI / council chain:** PR #100 merged but did NOT widen chain-eval
  (D-F12 still open — the browser upload in reconciliation spec §7 is
  still outstanding). RSI baseline 0 of 3, never started. Pilot branch
  `council-chain-pilot`; #111 is the turn-1 dry run, CHECK ONLY — two
  gates await Glenn (accept intent, approve spec); no rebase (D-0005).
- **#58 (PR-C WAL) and #62 (PR-F provenance) BLOCKED:** fetching/diffing
  those branches tripped runtime execution-risk flags, including under
  Glenn's explicit go-ahead. Route decision pending: laptop build vs
  GitHub API data route. Nothing from either branch was applied.
  Do NOT re-attempt via flagged routes.
- **#70 (PR-M cleanup batch) queued, not attempted (turn 2).** Its `ci.yml`
  hunks still apply after rebase, but workflow edits are token-blocked
  (need Glenn's browser or a workflow-scoped token). w-m3 (deploy job
  can never succeed) still needs Glenn's call — spec it, do not settle
  it in a PR body.
- **Hub-suite baseline on current main: BLOCKED.** A fresh fetch of
  `origin/main` tripped an execution-risk flag in turn 1; the fetched
  content was not processed. Glenn's 08:32 "move forward" is a general
  instruction, not a decision on this flag — a fresh decision is owed.
  Last verified baseline: 725 passed on main `9579cfa` (6 Dec).
- **#110 splash:** Spoke-Unit failure on head `c6bc96b2` (cause unknown
  from this VM — job logs are 403 unauthenticated); needs a signed-in
  browser read of the failed job log. Laptop splash device gate owed
  separately.
- **REA pass 1 DONE 7 Dec** (`docs/state/rea-pass-1-2026-12-07.md` in
  this handoff): top 10 similar apps, top 3 deep. Building from REA
  findings is gated on Glenn's go. REA pass-2 decomp work lives in
  clean rooms outside this repo and is NOT part of this handoff.
- **Audit follow-ups (§14e/§10, spec):** OD-B consistent-snapshot
  exports, OD-E export determinism + golden fixtures, MB-D
  `local_grunt_mcp.py` hardening, MB-E timeout pairing audit, DT-C
  `stage.js` `AbortSignal.timeout()` — VM-doable plans, not yet built
  (turn-2 leg 4). See the turn-2 run log for status.

## Notes

- Glenn is the sole merge authority. Nothing here merges anything.
- Standing merge rule: merge only after CI is verified green on the PR
  head AND the PR is MERGEABLE/CLEAN; mark drafts ready first;
  squash-merge; prune the branch only after confirming the merge.
- Hub suite on main `9579cfa`: 725 passed, 0 failed (6 Dec 2026).
  Known pre-existing flake: `test_benchmark_recall_quality_and_latency`
  (p95 latency vs 60 ms) — do not chase. No newer baseline: see the
  blocked-baseline note above.
- Device verification remains Glenn-side (Moto G 5G 2025, BLU B160V).
