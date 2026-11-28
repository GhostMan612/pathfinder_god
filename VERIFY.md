# Verification record â€” sovereign-council overlay 0.1.0

Verified: 2026-11-04, by the build run. Environment: Python 3.12.3,
bash, no PowerShell available, no Claude Code / OpenCode / Codex
client run. The scaffold source (`~/workspace/artifact-chain-scaffold/`)
was copied, never modified; the Tagger chain was not touched.

## 1. Overlay contents

69 files including this record (68 shipped files + `VERIFY.md`),
contents at the zip root, no enclosing folder. Layout: chain files
under `artifact-chain/`, harness files at the overlay root, tools
under `tools/`, skeletons under `skeletons/`, adapted CI workflow
under `.github/workflows/`. The `.github/workflows/chain-eval.yaml`
differs from the scaffold original only in `CHAIN_ROOT: artifact-chain`
and the `artifact-chain/` path prefixes (verified by diff).

Server identity: `tools/chain-mcp/server.py` is byte-identical to the
Package 1 reference implementation:

```text
sha256 a17657577e1cc216776ed4b0a352157dd02e8110bf0582133fc2e56d8f309fc8
```

Verified for the overlay copy, the Package 1 copy, and the copy
extracted from the zip. `SPEC.md` is copied alongside it. The overlay
also carries the server's smoke test (`tools/chain-mcp/tests/`).

Static checks: `bash -n install.sh` passes; `.mcp.json`,
`.opencode.json`, and `.claude/settings.json` all parse as JSON; every
skill under `.claude/skills/` and `.opencode/skills/` carries `name`
and `description` frontmatter.

## 2. Install into a fresh directory

```sh
./install.sh /tmp/overlay-verify   # exit 0
```

All 13 items installed: `artifact-chain`, `.mcp.json`,
`.opencode.json`, `codex.toml.snippet`, `.claude`, `.opencode`,
`RULES.md`, `AGENTS.md`, `CLAUDE.md`, `SESSION_HANDOFF.md`,
`skeletons`, `tools`, `.github`. `install.sh`, `install.ps1`,
`README.md`, `VERSION`, and `VERIFY.md` were not copied, as designed.

## 3. Chain consistency check on the overlaid chain

```sh
bash artifact-chain/evals/check-chain.sh artifact-chain/evals/fixtures/good
# check-chain: OK â€” no orphan requirements or tasks.  exit 0

bash artifact-chain/evals/check-chain.sh artifact-chain/evals/fixtures/broken
# ORPHAN REQUIREMENT: R5 ...  ORPHAN TASK: T2 ...  exit 1
```

Honest note: the worked example chain
(`artifact-chain/examples/hello-version/`) keeps its files flat
(`intent.md`/`spec.md`/`plan.md`), not in `spec/` + `plan/`
subdirectories, so the script reports "no spec/plan files yet â€”
nothing to check" and exits 0 on it. That is the script's own
semantics, not a failure â€” but it is a vacuous pass. The real check
ran on a chain constructed from those same example files laid out as
`spec/hello-version.md` + `plan/hello-version.md` +
`intent/hello-version.md`, which passes with exit 0, and on the
fixtures above. The server's `chain_check` agrees on all three cases.

## 4. Server smoke test against the overlaid chain

```sh
cd /tmp/overlay-verify
python3 tools/chain-mcp/tests/smoke_test.py \
  --server tools/chain-mcp/server.py --scaffold artifact-chain
# 28 checks, 0 failed.
```

Plus a live stdio probe from the installed repo root with no flags:
`initialize` â†’ `chain_status` resolved the root to
`/tmp/overlay-verify/artifact-chain` (default resolution), listed the
installed artifacts, and `chain_check` returned `passed: true`. The
server's `chain_check` against the constructed example chain
(`--root /tmp/verify-chain`) also returned `passed: true`.

## 5. Refusal without --force

A second `./install.sh /tmp/overlay-verify` (no `--force`) listed all
13 items as `EXISTS`, printed the refusal message, copied nothing,
and exited 1. A checksum of `.mcp.json` taken before the run matched
after it: the target was unchanged. Re-running with `--force` exited
0 and overwrote.

## 6. Not verified

- `install.ps1` was not executed: no PowerShell (`pwsh`) exists in
  this environment. Its logic mirrors `install.sh` (two-phase conflict
  check, same item list), but it is unproven until run on Windows.
- No live Claude Code, OpenCode, or Codex client was run against the
  server. The `.mcp.json` and `.opencode.json` shapes were verified
  against vendor docs on 2026-11-04 (see `tools/chain-mcp/SPEC.md`);
  the Codex TOML spelling in `codex.toml.snippet` was not verified
  against a live Codex install â€” the `codex mcp add` command is the
  documented path and is what the snippet recommends.
- The `.claude/settings.json` hook was not run inside Claude Code; the
  scaffold's hooks README itself marks the shape as an example to
  adapt and check against the installed Claude Code version.
- The `.opencode/agents/council-reviewer.md` and
  `.opencode/commands/chain-check.md` starters were not run inside
  OpenCode; they are thin markdown starters, marked as such in
  `.opencode/README.md`.

## typed-resume-token — build verification (2026-11-28T16:23:05Z)

Executed from `C:\pathfinder_god` on branch `main`. No commit, no push.

- Hub baseline: `C:\venv-hub\venv\Scripts\python.exe -m pytest tests/ -q` from `hub/` — 653 passed before T1, 659 passed after T1–T3 (635 baseline + 18 token tests + 6 WS tests). No live Ollama contacted by tests.
- Native unit tests: `$env:JAVA_HOME='C:\android\Android Studio\jbr\jdks\eclipse_adoptium-17-amd64-windows.2'; .\gradlew.bat :app:testDebugUnitTest --no-daemon` — BUILD SUCCESSFUL (257 tests: 251 baseline + 6 new). The lane JDK path in AGENTS.md was reaped; the Studio-installed Temurin 17 was used.
- Native compile: `.\gradlew.bat :app:assembleDebug --no-daemon` — BUILD SUCCESSFUL; split APKs emitted under `spoke_kt/app/build/outputs/apk/debug/`.
- Chain gate: `bash artifact-chain/evals/check-chain.sh artifact-chain` — OK, no orphan requirements or tasks. `git diff --exit-code -- shared/openapi.yaml` — unchanged.
- Review: r3 findings file reports no findings and an explicit build-gate clearance (r1/r2 findings all closed).
- Device (BLU B160V `7040016025040287`): installed `app-arm64-v8a-debug.apk`; verified God ? GM Oracle ? TAKE TURN on action "I attempt a stealth check" raises the `skill_check` modal with three 48dp options and a labelled SUBMIT CHOICE button; submitting "Stealth DC 15" resumed the turn (Turn 3, d20 total 5). Zero app exceptions or SQLiteException in `adb logcat`. The final `end` frame was not observed on-device within the client idle window: the Hub's LLM narration path stalled in this environment (`.env` points Ollama at 11434 while the daemon listens on 11450; overriding host/model did not complete a turn before the client window closed). This is a device-gate gap, not a claimed pass. Hermetic WS tests do prove `resume_error` ? `end` and the deterministic final state.
- Files changed are limited to the typed-resume-token implementation; the two pre-existing uncommitted Dice-pit fixes were not touched.


### T1 docs note (2026-11-28T16:52:00Z)

`docs/WHITEPAPER_ARCHITECTURE_v1.md:174,455` still mention an Ollama 11434 listener. That file is a historical v1/Flutter-era document; reconciling it belongs to the BP-06 WP-9 documentation truth pass. Recorded here as an explicit out-of-scope note rather than silently dropped. No live Ollama contacted by the config tests.


### T1 command correction (2026-11-28T16:53:00Z)

`python -m pytest hub/tests/...` from the repo root fails during conftest import (`ModuleNotFoundError: No module named 'app'` — `hub/tests/conftest.py:13` imports `app` before its own `sys.path.insert` at line 15). The hub gate is therefore run with working directory `C:\pathfinder_god\hub` and `python -m pytest tests/ -q` / `tests/test_<name>.py`. Config tests: 3 passed. `curl.exe http://127.0.0.1:11450/api/tags` ? HTTP 200.


### T5 measurement and decision (2026-11-28T17:01:19Z)

Source: BLU B160V `7040016025040287` smoke runs recorded above, Hub stdout and `adb logcat`. Observations: the WebSocket was accepted, the typed `skill_check` modal and structured submit worked, and the `dice` / Turn frames arrived after resume. With the stale `.env` the Hub log showed repeated `Ollama generate failed: All connection attempts failed` followed by fallback; with the host/model overridden the Hub log showed no connection failure and the turn remained in the LLM phase beyond the observation window. `adb logcat` showed no app exception and no socket-close event attributable to a 60-second boundary. No measurement isolated the client read timeout as the cause; generation latency is the supported explanation. Decision (D3 default): keep the 60-second read timeout and the current shared OkHttp client; no timeout change. If a later device run isolates a close at ~60s while the Hub is still generating, R7 reopens with that measurement.


### T6 device smoke — final result (2026-11-28T17:36:04Z)

- Hub suite: `python -m pytest tests/ -q` from `hub/` with `PFGOD_OLLAMA_HOST=http://127.0.0.1:1` ? 663 passed in 296.78s (no live Ollama). Without the override the suite stalls because the corrected `.env` now reaches a live daemon; hermetic runs need the override.
- Native: `:app:testDebugUnitTest` BUILD SUCCESSFUL; `:app:assembleDebug` BUILD SUCCESSFUL (Temurin 17 under `C:\android\Android Studio\jbr\jdks\eclipse_adoptium-17-amd64-windows.2`).
- Chain: `check-chain.sh artifact-chain` OK; `shared/openapi.yaml` byte-identical.
- Local endpoint: `hub/.env` corrected to 11450; `curl.exe http://127.0.0.1:11450/api/tags` ? 200. Three models were found resident on this CPU box; two were unloaded, leaving `qwen2.5:3b` (direct `/api/generate` latency ~4s).
- Device (BLU B160V): the installed build raised the `skill_check` modal, accepted `Stealth DC 15`, resumed with Turn 6 / d20 total 16, displayed the new "The GM is thinking…" state, and never showed the false "Oracle unreachable" error through a 60-second observation window. Zero app exceptions or SQLiteException in logcat.
- **Gap:** no final `end` frame with narration was observed on-device within that window. The Hub log showed the WebSocket accepted and no exception; generation remained in progress. R9 is therefore NOT claimed complete. Hermetic WS tests do prove `status ? end` and the deterministic final state. Recommend a follow-up decision: wait longer on hardware with a quiet Ollama queue, or instrument the Hub turn phase to measure why generation outlasts the smoke window.


### Root-cause investigation (2026-11-28T17:45:00Z)

A keyless WebSocket probe from the workstation (`websockets` client) reproduced the stall with no Android involved: `start` 0.07s ? `processor_state` 0.07s ? `dice` 0.07s ? `status` 0.07s ? no further frame for 150s. Hub stdout showed the socket accepted and no exception. Therefore the missing `end` is a Hub-side LLM generation stall, not the client read timeout or the pause/resume protocol. The stalled call is `SoloLoop._structured_outcome` ? `generate_validated_json(..., format='json', num_predict=800)` (`solo_loop.py:2064-2072`, `json_builder.py:82-97`); `_narrate_turn` follows it. Direct Ollama probes on `127.0.0.1:11450` were inconsistent: plain `/api/generate` with `qwen2.5:3b` took ~4s, but a `format='json'` request ended with "connection closed" and `/api/ps` then showed zero resident models. The daemon is unstable under repeated cold loads/JSON-mode requests on this CPU box. No code change was made from this investigation: bounding generation would be a new requirement beyond the approved spec and needs its own intent/spec decision.


### llm-generation-bound — verification (2026-11-28T18:49:46Z)

- Hub: 669 passed in 367.94s with `PFGOD_OLLAMA_HOST=http://127.0.0.1:1` (hermetic). A first concurrent run hit a load-sensitive semantic-recall p50 assertion (36.2ms vs 30ms); that test passed in isolation (2.02s) and the serial full suite passed cleanly.
- Native: `:app:testDebugUnitTest :app:assembleDebug --no-daemon` BUILD SUCCESSFUL (no Spoke code changed in this work order). Chain check OK; `shared/openapi.yaml` byte-identical.
- Workstation WS probe against the live Hub with the bound enabled: `start` 0.26s ? `processor_state` 0.26s ? `dice` 0.28s ? `status` 0.28s ? narration ? `end` 7.92s. The turn completed with fallback narration (LLM unavailable) inside the 30s budget. This is the integration proof that the bound makes `end` reachable.
- Device (BLU B160V): modal, structured submit, Turn 9 / d20 total 12, and the new "The GM stopped responding — is the hub still awake?" state were observed with zero app exceptions. No final `end` was received. Hub log showed `Ollama generate failed: All connection attempts failed` and JSON-builder attempts 1/2 and 2/2, then raw-excerpt fallback; `curl.exe http://127.0.0.1:11450/api/tags` returned 000 after the run (daemon down). R9 is NOT claimed complete; the environment's Ollama daemon was unstable during the device window.

