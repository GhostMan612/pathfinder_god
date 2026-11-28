# Plan: hub-ollama-host-idle-window

Status: DRAFT — plan stage, amended after review on 2026-11-28. Spec APPROVED (D-0007); intent ACCEPTED (D-0006).
Spec: `artifact-chain/spec/hub-ollama-host-idle-window.md`. Intent: `artifact-chain/intent/hub-ollama-host-idle-window.md`.
No implementation is authorized by this plan alone. A council review pass
(`artifact-chain/review/REVIEW.md`) must land before build tasks start, and no
commit or push happens without Glenn's explicit approval.

Source evidence (paths checked in the repo on 2026-11-28):
`hub/app/config.py:49,53,71` (default host 11450, 600s LLM timeout, chat model
`qwen2.5:3b`), `hub/.env` (gitignored via `.gitignore:23`, local stale override
11434), `AGENTS.md:35`, `docs/setup-hub-windows.md:18`, `hub/README.md`,
`spoke_kt/.../HubTlsClient.kt:30-35,85-101` (60s read, 15s WS ping, one client
for REST and WS), `HubApiFactory.kt:81-99`, `HubWebSocketClient.kt`,
`GmChatViewModel.kt` (opted-in incomplete stream → `gm_chat_failed`),
`GmChatScreen.kt`, `spoke_kt/app/src/main/res/values/strings.xml`,
`spoke_kt/app/src/test/java/.../GmChatViewModelTest.kt`,
`hub/app/agents/solo_loop.py`, `hub/app/api/ask.py`,
`hub/tests/test_solo_ws_stream.py`, `hub/tests/test_tls_settings.py`,
`docs/api.md`, `shared/openapi.yaml`, `VERIFY.md`. Not verified: whether the
60s read timeout or slow generation caused the missing final `end` on device —
T5 is measurement-gated for that reason.

## Review disposition (2026-11-28)

Reviewer: `artifact-chain/review/findings/2026-11-28-hub-ollama-host-idle-window.md`
(0 P0, 2 P1, 3 P2; both machine gates green). Disposition:

- P1-1 (T6 hub command) → T6 now runs `pytest hub/tests/ -q` from the repo root.
- P1-2 (config test isolation) → T1 now requires an isolated temp cwd, no ambient
  `PFGOD_*`, a planted stale `.env`, and an explicit override assertion.
- P2-1 (T5 circular ordering) → T5 measurement comes from the currently
  installed build; "no change with evidence" is an explicit complete exit.
- P2-2 (JDK fallback) → T6 names the verified Temurin 17 path and forbids
  substituting Studio's JBR 25.
- P2-3 (whitepaper 11434 claims) → T1 must sweep those lines or file a dated
  out-of-scope note.

No finding was deferred. This is a plan amendment, not a spec reversal; D1–D5
and R1–R10 are unchanged.

## Gate before T1

G0. Second council reviewer pass on this amended plan (independent of the
builder) writes
`artifact-chain/review/findings/2026-11-28-hub-ollama-host-idle-window-r2.md`.
Builder does not start T1 until open P0/P1 findings are resolved or explicitly
deferred by Glenn. Owner: reviewer, not builder.

## Task order

### T1 — Canonical endpoint, docs, and hermetic config test
Requires: G0. Files: `hub/.env` (local, gitignored — edit only on this laptop),
`AGENTS.md`, `docs/setup-hub-windows.md`, `hub/README.md`,
`hub/tests/test_config_ollama.py` (NEW, full four-line Genesis header from
`RULES.md:131-138` with `#` delimiters).

- Replace the stale `PFGOD_OLLAMA_HOST=http://127.0.0.1:11434` local override
  with `http://127.0.0.1:11450` (or delete the line so the correct default
  applies). Do not change `hub/app/config.py`.
- Reconcile the three docs on one endpoint: Ollama is reached at
  `127.0.0.1:11450`, the Hub is `:8000`, and environment variables win over
  `.env`. Remove or qualify stale "Ollama listens on 11434" wording; if a
  11434→11450 port proxy is documented as the intended setup, say so and give
  the verification command.
- Sweep `docs/WHITEPAPER_ARCHITECTURE_v1.md:174,455` as well: either reconcile
  those two 11434 claims or file a dated out-of-scope note in `VERIFY.md` tying
  them to the BP-06 WP-9 docs truth pass. Do not silently drop them.
- Add a hermetic test isolated from machine state: `monkeypatch.chdir(tmp_path)`
  into a directory with no `.env`, remove `PFGOD_OLLAMA_HOST` from `os.environ`,
  and assert the 11450 default. Then plant a temp `.env` with a stale
  `PFGOD_OLLAMA_HOST=http://127.0.0.1:11434` and assert that an environment
  override (sentinel or 11450) wins. Clear the `get_settings` lru_cache if the
  cached singleton is touched. Never contact a live Ollama.
- Done when: `curl.exe http://127.0.0.1:11450/api/tags` returns 200 with the
  configured model present, docs no longer contradict each other, and the new
  test passes without a daemon.
- Proof: `pytest hub/tests/test_config_ollama.py -q` and the curl result pasted
  into `VERIFY.md`. Requirements: R1, R2, R3, D1.

### T2 — Hub status frame before the narration phase
Requires: G0. Files: `hub/app/agents/solo_loop.py`,
`hub/tests/test_solo_ws_stream.py`.

- Emit `{"type": "status", "stage": "narrating"}` via the existing `emit` sink
  immediately before the LLM structured-outcome/narration phase in
  `_take_turn_locked`, for both opted-in and non-opted-in turns. The frame is
  additive; `shared/openapi.yaml` is untouched.
- Do not emit `status` for the plain `/ask` orchestrator path (its `chunk`
  frames already provide liveness).
- Done when: hermetic WS tests show `start → … → status → … → end` for a solo
  turn and unchanged frame order for ask streams.
- Proof: `pytest hub/tests/test_solo_ws_stream.py -q` green; full hub suite
  green. Requirements: R4, R8 (server half), D2.

### T3 — Spoke liveness state and distinct failure wording
Requires: T2. Files:
`spoke_kt/app/src/main/java/com/pathfindergod/spoke/ui/viewmodel/GmChatViewModel.kt`,
`spoke_kt/app/src/main/java/com/pathfindergod/spoke/ui/loot/GmChatScreen.kt`
(status display only if a visible chip is warranted),
`spoke_kt/app/src/main/res/values/strings.xml`,
`spoke_kt/app/src/test/java/com/pathfindergod/spoke/ui/viewmodel/GmChatViewModelTest.kt`.

- Handle `event.type == "status"`: set a `sawStatus` flag for the turn, keep
  `isBusy = true`, and show a "GM is thinking" state rather than the generic
  failure. Do not clear the pending processor on `status`.
- On stream completion without `end`: if `sawStatus`, show the distinct
  "GM stopped responding" message; otherwise keep today's `gm_chat_failed`.
  Never call the REST fallback for an opted-in turn (existing guard stays).
- Add strings for both states; no hardcoded literals.
- Done when: fake-stream tests prove status → end, status → drop with the
  distinct message, drop before status with the generic message, and an
  old-style stream with no status frames behaves exactly as before.
- Proof: `gradlew :app:testDebugUnitTest --no-daemon` green. Requirements:
  R5, R6, R8 (client half), D4.

### T4 — WebSocket contract documentation
Requires: T2; parallel-safe with T3. Files: `docs/api.md`.

- Add the `status` frame to the solo-turn frame table in the WS section,
  noting it is additive, ignored by old clients, and emitted before the LLM
  narration phase on both opted-in and non-opted-in turns.
- Done when: docs match emitted frames; `git diff --exit-code -- shared/openapi.yaml`
  is clean.
- Proof: review pass; requirements R4, R8.

### T5 — Conditional WS read-timeout change (measurement gate)
Requires: a recorded measurement taken from the currently installed build; no
new APK is required for the measurement and it does not wait on T3. Files (only
if the gate opens):
`spoke_kt/.../HubTlsClient.kt`, `HubApiFactory.kt`, `HubWebSocketClient.kt`,
and their unit tests.

- Measure first: capture `adb logcat` timestamps for the last frame and socket
  close, plus Hub log timestamps for the LLM phase, during a BLU B160V turn.
  Record the measurement in `VERIFY.md`.
- Only if the socket closes at ~60s while the Hub is still generating (not
  merely slow), add a dedicated WS OkHttp client with a longer read timeout
  while leaving the REST client at 60s. If the cause is slow generation,
  **do not change any timeout** and record that decision instead.
- Done when: either a measurement-backed timeout change with tests, or a
  dated "no change" record with the evidence. The "no change" exit is a
  complete T5 completion, not a deferral.
- Proof: measurement note in `VERIFY.md`; unit tests if code changed.
  Requirements: R7, D3.

### T6 — Verification gate and BLU B160V smoke
Requires: T1–T5 as applicable. Files: no code; record results in `VERIFY.md`
only after each command actually runs.

- Hub, with working directory `C:\pathfinder_god\hub`:
  `C:\venv-hub\venv\Scripts\python.exe -m pytest tests/ -q` (0 failures, no live
  Ollama). The repo-root form `pytest hub/tests/...` fails because
  `hub/tests/conftest.py:13` imports `app` before its own `sys.path.insert` at
  line 15; recorded in `VERIFY.md` on 2026-11-28.
- Native: set `$env:JAVA_HOME` to the lane JDK 17 at the AGENTS.md path
  (`C:\Users\612co\AppData\Local\Temp\opencode\jdk17\jdk-17.0.20.1+1`). If that
  path was reaped, use the verified Temurin 17 at
  `C:\android\Android Studio\jbr\jdks\eclipse_adoptium-17-amd64-windows.2` —
  **not** Studio's JBR 25. Then run
  `.\gradlew.bat :app:testDebugUnitTest :app:assembleDebug --no-daemon`.
- Chain: `bash artifact-chain/evals/check-chain.sh artifact-chain` green.
- Device (BLU B160V `7040016025040287`): repeat the `skill_check` pause/resume,
  confirm a final `end` with the deterministic result and zero exceptions in
  `adb logcat`. Use an already-installed small model for the smoke if needed
  (D5) and record which model; do not change the default model.
- Done when: commands, results, host/device and timestamps are recorded; no
  commit before Glenn says so.
- Proof: A3–A8. Requirements: R9, R10, D5.

R-to-task trace: R1→T1; R2→T1; R3→T1; R4→T2,T4; R5→T3; R6→T3; R7→T5;
R8→T2,T3,T4; R9→T6; R10→T1,T2,T3,T6. No requirement is orphaned.

## Verification gate

- Host/CI: hub commands run from `C:\pathfinder_god\hub`, native commands from
  `C:\pathfinder_god\spoke_kt`, with the venv Python and lane JDK 17. **No run
  has happened yet** — these are plan statements, not results.
- Chain-consistency check: `bash artifact-chain/evals/check-chain.sh artifact-chain`;
  verify the R-trace above has no gaps and no orphan tasks.
- Runtime/device/integration: T6 device smoke on BLU B160V; results pasted into
  `VERIFY.md`, never inferred from code.
- Commit gate: explicit paths only; no `git add .`; nothing pushed to `main`
  without Glenn. The local `hub/.env` is gitignored and stays local.

## Parallelizable work

- T1 (endpoint/docs/config test) and T2 (Hub status frame) are independent and
  may run in parallel once G0 clears.
- T3 and T4 can run in parallel once T2 fixes the frame shape.
- T5's measurement is taken from the currently installed build (no new APK
  needed) and does not depend on T3; a dated "no change with evidence" record
  in `VERIFY.md` is a complete T5 exit. T6 is last.
- No task may be committed before the reviewer gate clears.

## Risks carried into the build

- **Gitignored `.env` cannot be fixed by a commit** — owned by T1; document
  precedence and require the A3 curl check.
- **Status frame is cosmetic if generation exceeds the socket window** — owned
  by T5; the timeout only changes with a recorded measurement.
- **Unknown frame type in an old client** — owned by T2/T3 and proven by R8.
- **Raising timeouts masks a dead Hub** — mitigated by D3 default and T5 gate.
- **Device auth/LAN flakiness** — earlier smoke showed a 401 on REST state while
  WS auth passed; record auth state in T6 evidence.
- **Reviewer/builder conflict** — G0 must be a different pass; owner is the
  reviewer.

---
Author: opencode
Model: opencode/hy4-flash-free
Timestamp: 2026-11-28T16:50:39Z
