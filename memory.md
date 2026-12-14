<!-- Genesis: new file, 8 Dec 2026 — Pathfinder God repo-root cognitive file, 4-file protocol (Vision PR #47 pattern). -->
# memory.md — Pathfinder God

**What this file is.** Pathfinder God's repo-root cognitive file under the
4-file Cognitive Root Protocol. A compact snapshot of verified state:
main SHA, test counts, open audit items, hardware quirks, post-mortems.
Updated post-merge or on a milestone — not on every PR. Distinct from
the Codex Brain skill and from the Drive/SQLite Codex store; if this
file disagrees with `RULES.md`, `RULES.md` wins.

**Snapshot date:** 8 Dec 2026. Main verified live ~03:02 CST.

**For changing state, read `docs/state/README.md`** (PR #109 — draft,
not on main yet). Open-PR states, CI results, and decisions go stale
within hours; they live there, not here. This file carries only the
slow-moving facts.

## Verified main

- Main: `eec3b12d` — "docs(handbooks): add Android Security Hardening
  10-Pack Masterbook (#82)", 8 Dec 2026. 810 files in the main tree.
  (Last known head was `c4ec0f5`; Phase 3 merged #72–#82 since.)
- 16 open PRs, all drafts: 10 handbook drafts (#83–#88, #112–#115),
  3 blocked/never-attempted code PRs (#58, #62, #70), splash (#110),
  state handoff (#109), council turn 1 (#111). Zero code PRs verified
  green+clean at snapshot time.
- `docs/REPO_STATE.md` on main is STALE: it records main `804b345`
  and 31 open PRs (6 Dec snapshot). Do not trust it as current.
- Handbooks: 20 PDFs on main (`docs/handbooks/`); 10 more in open
  drafts. `docs/qa/` and `docs/state/` do not exist on main yet (first
  QA run creates `docs/qa/`; PR #109 holds `docs/state/`).

## Test counts (per AGENTS.md on main; re-verify before citing in a gate)

- Hub: `pytest hub/tests/` recorded **107/107 green** (hermetic harness); 62 `.py` files under `hub/tests/` on main.
- Spoke: 49 test files under `spoke_kt/app/src/test/` on main
  (unit); instrumented tests under `src/androidTest/` (a11y, Room
  migration safety, LAN hub smoke).
- CI (`.github/workflows/ci.yml`) is Python-focused; it never runs
  Gradle. A green CI run on a Kotlin PR proves the Python half only —
  the laptop `assembleDebug` gate is the acceptance authority.
- Native lane ends at `assembleDebug` (green debug compile required
  before commit). No release builds, no committed APKs.

## Open audit items (Dec-4 program; all verdicts NOT RECONCILED)

- **22 audit reports** in `docs/state/audits/` (PR #109): adversarial,
  Android (graphics/security), Docker/DevOps (x2), geo + git CI-CD,
  Gradle/NDK/16KB, HTML/CSS/JS, Kotlin (10-pack + Android), local AI,
  MCP servers/bridges, offline docs publishing, offline KG/SQLite-vec
  ETL, performance profiling, Python API, QA, SQL/SQLite, Testing/QA,
  Windows packaging.
- Detail lives in PR #109, not on main. The reconciliation spec
  (`docs/state/reconciliation-spec-2026-12-04.md`) is the build order;
  the 7 Dec sweep and Wave 5 delta tracks are in the same snapshot.
- Blocked, not forgotten: #58 PR-C (WAL) and #62 PR-F (provenance)
  tripped execution-risk flags — laptop route only, do not
  re-attempt from this VM. #70 PR-M (cleanup) never attempted; same caution.
- Sound areas — do not re-litigate without new evidence: seeded
  deterministic dice/HP; local-only Ollama → FTS5; contract-as-law
  (`shared/openapi.yaml`, 26 paths); no LLM/rules logic on-device
  beyond the bundled FTS5 read path.

## Hardware quirks

- **Glenn's laptop is the hub host.** Hub on `:8000` (FastAPI),
  Ollama at `127.0.0.1:11450`, model `phi4-mini`. Do not let a local
  `.env` override the Ollama port with `11434`; `PFGOD_OLLAMA_HOST`
  is the explicit override. Python `C:\venv-hub` (3.14.6).
- **Android SDK / lane JDK (laptop):** `C:\android\sdk` (Gradle 9.3.1
  cached); Temurin 17 lane JDK, pinned via `kotlin.jvmToolchain(17)`.
  Studio's bundled JBR is OpenJDK 25 — working, but not the lane JDK.
  `.\gradlew.bat` always `--no-daemon` (daemons get reaped).
- **This VM has no Java/Android SDK and no device.** Gradle and
  device gates cannot run here. Flutter 3.47.7 exists on the VM, but
  Pathfinder is not a Flutter app — the gates that matter run on
  Glenn's laptop.
- **Rules DB is laptop-only and gitignored:**
  `data/pathfinder_rag_v2.db` (FTS5 v2, `entities` + `rules_fts`,
  built by `hub/scripts/build_rag_v2.py`). Device asset:
  `spoke_kt/app/src/main/assets/rules/pathfinder_rag_rules.bin`
  (Git LFS, gzipped; gunzipped at runtime by `DatabaseAssetManager`).
  Re-bundling requires bumping `DatabaseAssetManager.BUNDLE_VERSION`.
  Android SQLite has no FTS5 — query via the NGA bridge; the fork is
  `mil.nga:sqlite-android`, not `io.requery:sqlite-android`.
- `/tmp` on this VM is wiped mid-task and nearly full — keep working
  files under `~/workspace/`, never `/tmp`.

## Post-mortems (durable lessons, earned the hard way)

1. **Never chain a branch delete after a merge.** 4 Dec 2026: a failed
   draft-PR merge was followed by the chained delete, which removed
   the head branch and auto-closed the PR. Prune only after confirming
   the merge, as a separate step.
2. **Never merge on a fabricated padded SHA.** Twice, merges were
   attempted with invented `--match-head-commit` SHAs; GitHub rejected
   both. Copy SHAs verbatim from tool output only.
3. **Sequential handbook PRs collide on `docs/handbooks/README.md`.**
   Only the first merges cleanly; the rest need rebase + cumulative
   README handling. That is the known pattern — it applies to #82–#88
   and #112–#115 right now.
4. **An execution-risk flag is a hard stop.** When one trips, stop
   that action cleanly — no retry, no route-around, no doing the
   same work through another tool — and report the resume point.
   #58 and #62 are blocked on exactly this; the laptop route is
   the only way forward.
5. **Draft PRs cannot merge via the API.** Mark ready first
   (`gh pr ready N`), then squash-merge.
6. **`AGENTS.md` cites paths that are not on main.** Its Session
   Workflow names `blueprints/SESSION_HANDOFF.md`, `blueprints/CURRENT_STATE.md`,
   `blueprints/CHECKPOINTS.md`, `CHANGELOG.md`, and `CHECKLIST.md` — none exist
   on main (verified 8 Dec 2026). The live session-start pointers that DO exist
   are `docs/MASTER_PROMPT.md`, `artifact-chain/CHAIN.md`, and `COUNCIL.md`.

## Decisions still Glenn's (do not settle in a PR body)

- **Council pilot go/no-go** after two full turns (PR #111 is turn 1).
  **D-0005** — whether the pilot branch rebases before turn 2.
- **GGUF scan-in-place vs shared folder** — the shared store
  (`Documents/.Sovereign_GGUFs`) is canonical, but a scan-in-place picker
  that uses files where they are is still an open alternative. No further
  GGUF builds should diverge on either path until he chooses. (Pathfinder's
  LLM is hub-side; this touches the spoke only if it ever loads models on-device.)
- **License** — MIT text is on file; any change is Glenn's call alone.
- Full decision list with options: `docs/state/` (PR #109) and
  `docs/decisions/masterbook-closeout-2026-12-06.md` (on main).

## Standing rules (pointers, not copies)

- Shared GGUF store: `Documents/.Sovereign_GGUFs` via SAF, never storage root (LLM is hub-side Ollama).
- Merge rule: green CI on the head + MERGEABLE/CLEAN, drafts ready
  first, squash-merge, prune after confirming, red stays open.
- QA D15: one JSON per run at `docs/qa/runs/<date>_<sha>.json`.
- Deterministic dice/HP in seeded code; LLM proposes, never decides. Contract
  is law; local-only; Genesis header on new code files. Full code only, no TODO stubs.
