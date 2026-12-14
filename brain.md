<!-- Genesis: new file, 8 Dec 2026 — Pathfinder God repo-root cognitive file, 4-file protocol (Vision PR #47 pattern). -->
# brain.md — Pathfinder God

**What this file is.** Pathfinder God's repo-root cognitive file under the
4-file Cognitive Root Protocol. A map, not an encyclopedia: directory /
module topology, entry points, commands, and typed links to external
knowledge. Pointers only — never inline full docs. Every on-main path
below was verified against main's tree (`eec3b12d`, 8 Dec 2026, 810
files); open-PR paths are marked as such and are NOT on main yet.
Distinct from the Codex Brain skill and from the Drive/SQLite Codex
store; if this file disagrees with `RULES.md`, `RULES.md` wins.

## Read order

`soul.md` → `intent.md` → `memory.md` → `brain.md`, before touching
code. (`AGENTS.md` carries the same instruction.)

## What these files do — and do not do (honest note)

These four files make the repo self-aware: they state who it is, what
it is for, what is verified true, and where everything lives. That is
all they do. **The loop comes from running, not from the files.** No
agent loop, council turn, or reconciliation run exists because these
files exist — the loop exists when an agent (or Glenn) reads them,
acts, and writes the outcome back into `docs/state/` or a PR. This
foundation points at real state — it does not duplicate it, and it does
not claim a loop that does not exist yet.

## Topology (on main)

```
.                               # repo root
├── hub/                        # Python FastAPI service (:8000)
│   ├── app/main.py             # entry: python -m app.main
│   ├── app/config.py           # Ollama 127.0.0.1:11450, phi4-mini
│   ├── app/agents/             # gm, dice_utils, encounter_*, combat_tracker,
│   │                           # continuity, loot, map_maker, monster_builder,
│   │                           # npc_compiler, rules_lawyer, solo_loop, world_builder
│   ├── app/api/                # ask, campaign, combat, encounter, generate, health,
│   │                           # loot, maps, rules, stage, voice, ...
│   ├── tests/                  # 62 .py files (pytest hub/tests/)
│   └── scripts/                # build_rag_v2.py, rebuild_rags.py, importers/
├── spoke_kt/                   # native Kotlin app, 9 tabs
│   ├── app/src/main/java/com/pathfindergod/spoke/MainActivity.kt
│   ├── app/src/main/java/com/pathfindergod/spoke/ui/dice/  # DiceEngine, DiceCanvas
│   ├── app/src/main/assets/rules/pathfinder_rag_rules.bin  # Git LFS, gzipped FTS5 asset
│   └── app/src/test/           # 49 unit-test files; androidTest/ incl. a11y
├── shared/openapi.yaml         # API contract v0.1.0, 26 paths (source of truth)
├── docs/                       # MASTER_PROMPT.md (mission brief), architecture, api, database,
│   │                           # setup guides, troubleshooting, decisions/, handbooks/ (20 PDFs)
│   ├── docs/REPO_STATE.md      # STALE on main (804b345 / 31 PRs, 6 Dec) — do not trust
│   └── docs/decisions/masterbook-closeout-2026-12-06.md  # TS MCP D12, Geo D14, Godot D11, Federal D11
├── artifact-chain/             # CHAIN.md, PILOT.md, RSI.md, README.md, decisions/,
│   │                           # evals/ (check-chain.sh), hooks/, intent/, plan/, review/, spec/, templates/
├── tools/                      # chain-mcp/ (server.py), chain-watcher.ps1, command_center/,
│   │                           # (PySide6 exe), local_grunt.py, db_guard.py, ollama/
├── scripts/gen_spec_sheet.py
├── data/                       # .gitkeep only — DBs gitignored, laptop only
├── assets/                     # logo, audio
├── .opencode/                  # agents/, commands/, skill/ (bp06-*), plugins/
├── .github/workflows/          # ci.yml (Python-focused), chain-eval.yaml
└── AGENTS.md / RULES.md / COUNCIL.md / VERIFY.md / CLAUDE.md
                                # AGENTS.md: how to work here; RULES.md: canonical law
                                # (wins every conflict); COUNCIL.md: roles and gates
```

## Modules

- `hub/app/agents/` — the GM brain: `gm.py`, `dice_utils.py`, `encounter_builder.py` +
  `encounter_stage.py` + `encounter_state.py`, `combat_tracker.py`, `continuity.py`, `loot_generator.py`,
  `map_maker.py`, `monster_builder.py`, `npc_compiler.py`, `rules_lawyer.py`, `solo_loop.py`,
  `world_builder.py`, `character_builder.py`, `json_builder.py`, `processors.py`.
- `hub/app/api/` — HTTP surface. Entry: `app/main.py` (FastAPI, `:8000`).
  Routes: `health`, `ask`, `campaign`, `combat`, `encounter`, `generate`,
  `loot`, `maps`, `rules`, `stage`, `voice`, `face`, `monitoring`, `security`, `deps`.
- `spoke_kt/app/` — the table. `MainActivity.kt` entry; Compose UI under `ui/`
  (incl. `ui/dice/` + Filament 3D dice pit `ui/pit/FilamentPit.kt`); Room vaults +
  NGA FTS5 read path under `data/local/`; Retrofit + WS client against `shared/openapi.yaml`.
- `tools/command_center/` — PySide6 standalone exe
  (`dist/PathfinderGodCommandCenter.exe`, ~48MB), launched via `Start_CommandCenter.bat`. No venv required.
- `tools/chain-mcp/` — chain MCP server (`server.py`, `SPEC.md`, smoke test).
  `tools/chain-watcher.ps1` — laptop watcher.
- `tools/local_grunt.py` / `local_grunt_mcp.py` — stdlib-only CLI/MCP pair
  delegating 1–8 explicit files to `pf-grunt:3b` on `127.0.0.1:11450`
  (read/propose/apply); start via `tools/ollama/Ensure_Local_Grunt.ps1`.

## Entry points

- `hub/app/main.py` — hub entry (`cd hub && python -m app.main`,
  `:8000`, uses `C:\venv-hub`).
- `hub/app/agents/dice_utils.py` — seeded deterministic dice (the
  invariant lives here; `hub/tests/test_dice_utils.py` proves it).
- `hub/scripts/build_rag_v2.py` — builds the FTS5 v2 rules DB
  (`data/pathfinder_rag_v2.db`, gitignored); `rebuild_rags.py` re-gzips the device asset (`--spoke`).
- `spoke_kt/.../MainActivity.kt` — spoke entry. Emulator → hub at
  `http://10.0.2.2:8000`; real device → laptop LAN IP.
- `artifact-chain/evals/check-chain.sh` — chain-consistency check (the repo's
  own drift gate for the artifact chain; CI runs it via `.github/workflows/chain-eval.yaml`).

## Commands (exact; laptop is the acceptance authority)

- Hub suite (runs on this VM): `pytest hub/tests/` — recorded
  107/107 green in `AGENTS.md` (re-verify before citing in a gate).
- Hub run (laptop): `cd hub && python -m app.main` (`:8000`).
  Ollama check: `curl.exe http://127.0.0.1:11450/api/tags`.
- Native gate (laptop, from `spoke_kt/`, PowerShell):
  `$env:JAVA_HOME='C:\Users\612co\AppData\Local\Temp\opencode\jdk17\jdk-17.0.20.1+1'`
  then `.\gradlew.bat assembleDebug --no-daemon` — required before commit; human runs Install/Run in Android Studio.
- Chain check: `artifact-chain/evals/check-chain.sh`. Local grunt: `tools/ollama/Ensure_Local_Grunt.ps1` (see `docs/LOCAL_GRUNT.md`).
- Rules DB rebuild: `hub/scripts/rebuild_rags.py` (`--spoke` re-gzips the device asset; bump `DatabaseAssetManager.BUNDLE_VERSION`).

## Knowledge links (typed)

- **Handbooks on main** (`docs/handbooks/`, 20 PDFs + `README.md`): Adaptive Soundscapes;
  Android Gradle KTS/NDK/16KB; Android Graphics; Android Security Hardening; Creative &
  Hardware MCPs; Expressive Neural TTS; Git & GitHub Actions; Godot 4 (4-pack); Jetpack
  Compose; Kotlin Android (10-pack); MCP Servers & Agent Orchestration; Metered AI Proxy;
  Offline KG/SQLite-vec ETL; Performance Profiling; Python & API; Spoiler-Safe Literary RAG;
  SQL/SQLite; Testing & QA (v1.2 + 4-pack master); Windows Desktop Packaging. 10 more in open draft PRs.
- **Closeout decisions** (`docs/decisions/`): `masterbook-closeout-2026-12-06.md`
  (TS MCP D12, Geo D14, Godot D11, Federal D11).
- **Mission brief** (`docs/MASTER_PROMPT.md`): verified repo state,
  house rules, toolchain routing, task list. Read it first (`AGENTS.md`).
- **Council** (`COUNCIL.md`, `artifact-chain/CHAIN.md`): roles, gates, status
  board. `artifact-chain/evals/` holds the consistency check + fixtures (good/broken).
- **Drive — "coding cheat sheets" folder** (Google Drive, link only — do not move; the Codex Brain skill inventories it by path). PDFs are human reading; the canonical agent memory is Markdown.

## Pending — in open PRs, NOT on main (do not cite as on-main paths)

- `docs/state/` — VM state handoff snapshot (README index, re-based `REPO_STATE.md`,
  22 audits, reconciliation spec, REA pass 1, Wave 5 delta tracks, 7 Dec sweep).
  PR #109 (draft, head `0140bc8b`, based on `eeaa7fa`). Manifest-equivalent note:
  Vision's PR #47 updated a manifest JSON; Pathfinder has none, so this PR touches
  none — the state index (`docs/state/README.md`, PR #109) is the closest equivalent,
  not on main yet.
- `docs/qa/` — does not exist anywhere yet. QA D15's first run
  creates `docs/qa/runs/<date>_<sha>.json`.
- `docs/handbooks/` additions — 10 books in PRs #83–#88, #112–#115 (all drafts;
  sequential merges collide on `docs/handbooks/README.md`).
- `docs/REPO_STATE.md` replacement — the re-based candidate is `docs/state/REPO_STATE.md`
  in PR #109; promoting it to `docs/` is the merge coordinator's call.
- Council turn 1 — PR #111 (draft, MERGEABLE/CLEAN, head `bb17c57e`, branch
  `chain/turn1-hello-version`): hello-version intent/spec/plan as a PR targeting the pilot branch, not `main`.
