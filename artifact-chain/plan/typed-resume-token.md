# Plan: typed-resume-token

Status: IMPLEMENTED on `main` — plan stage closed 4 Dec 2026 (status
correction; the work itself landed 28 Nov 2026 as direct-to-main commit
`645e3fe`, not through a PR). Spec is APPROVED (D-0005); intent
ACCEPTED (D-0004). Spec: `artifact-chain/spec/typed-resume-token.md`.
Intent: `artifact-chain/intent/typed-resume-token.md`. The
"no implementation is authorized by this plan alone" gate below is
superseded by the landed implementation. The task text below (G0,
T1–T8) is the record of what was built, not open work. See
`evals/metrics/baseline.md` for why the direct-to-main landing means
this work carries no RSI metrics file.

Source evidence (paths checked in the repo on 2026-11-28):
`hub/app/api/ask.py` (`StreamEvent`, `SoloTurnStreamRequest`, `/stream` handler
reads exactly one frame then closes), `hub/app/agents/solo_loop.py`
(`take_turn` → `_take_turn_locked`, `TurnEmitter`, `start` after
`reserve_turn_num`, deterministic phase, narration, `end`, `_party_has_item` at
line 1581 using `repo.get_items()`), `hub/app/llm/orchestrator.py`
(note: the spec cites `hub/app/agents/orchestrator.py`; that is a path typo —
the import in `ask.py` is `app.llm.orchestrator`), `hub/app/api/security.py`
(`websocket_authorized`), `hub/app/db/schema.sql:87-100` (`items` table),
`hub/app/db/repos/world_repo.py:373-394` (`get_items`), `hub/tests/test_solo_ws_stream.py`
(hermetic WS fixture with patched `OllamaClient`), `hub/tests/test_solo_loop.py`,
`spoke_kt/.../data/network/HubWebSocketClient.kt` (`GmStreamSource` is a
`fun interface`, `StreamEvent` has `ignoreUnknownKeys = true`, `send(text)`),
`spoke_kt/.../ui/viewmodel/GmChatViewModel.kt` (`when (event.type)` and the
REST fallback when `completed == false`), `spoke_kt/.../ui/loot/GmChatScreen.kt`
(VM construction site), `spoke_kt/app/src/test/java/com/pathfindergod/spoke/ui/viewmodel/GmChatViewModelTest.kt`
(constructs `GmStreamSource` from a lambda), `spoke_kt/app/src/main/res/values/strings.xml`,
`docs/api.md` lines 163–207 (authoritative WS section), `shared/openapi.yaml`
(REST only), `RULES.md:131-138` (Genesis header). Not verified: live-device
behavior with a real Ollama turn.

Plan-level decision P1 (new, not in D1–D5; reviewer CONFIRMED it necessary at
review 2026-11-28): the turn frame gains `supports_processors: bool = false`
and a pause is emitted **only** when the client opts in. Without it, an old
client would ignore the unknown `processor_state` type and then hang forever
waiting for an `end` that the suspended turn will not send. This is the
concrete mechanism for R10. Its Kotlin wire path is now specified in T4/T5.

Boundary note: the working tree already carries uncommitted Dice-pit fixes in
`spoke_kt/app/src/main/java/com/pathfindergod/spoke/ui/dice/DiceScreen.kt` and
`.../ui/pit/FilamentPit.kt`. This work order does not touch them and they must
never be swept into its commit.

## Review disposition (2026-11-28)

Reviewer: `artifact-chain/review/findings/2026-11-28-typed-resume-token.md`
(0 P0, 2 P1, 5 P2; both machine gates green). Disposition:

- F1 (P1, opt-in flag absent from Kotlin wire) → T4 specifies `@SerialName`
  fields, a `GmProcessorStreamSource` overload, and T5's exact opt-in condition.
- F2 (P1, "no inventory table" false) → premise corrected; T1 names
  `repo.get_items()` as primary inventory source and adds two tests.
- F2a (P2, competing timers) → one authoritative `RESUME_WAIT_SECONDS = 290`
  in T3, token TTL 300s, exact timeout frame order in T2/T3.
- F3 (P2, fallback race before `processor_state`) → T5 keys the guard on the
  opt-in sent with the turn, not on `pendingProcessor`.
- F4 (P2, `resume_error` cleanup) → T5 clears pending + busy and closes socket.
- F5 (P2, header wording) → all new files require the full four-line Genesis
  header from `RULES.md`.
- F6 (P2, stale "observer sink" docs) → T7 must revise that paragraph and the
  "Send one JSON frame" wording.
- r2 N1 (P1, timeout `resume_error` vs socket close) → `ResumeError.code`
  splits `timeout` from `invalid_resume`; T3/T5 specify both frame sequences
  and the client's differing handling.
- r2 N2 (P2, missing sink close API / competing flags) → `GmResumeSink.close(...)`
  added; `resumeEnabled` removed, `GmProcessorStreamSource` is authoritative.

No finding was deferred. This is a plan amendment, not a spec reversal; D1–D5
and the approved requirements are unchanged.

## Gate before T1

G0. Third council reviewer pass on this amended plan (independent of the
builder) writes `artifact-chain/review/findings/2026-11-28-typed-resume-token-r3.md`.
Builder does not start T1 until open P0/P1 findings are resolved or explicitly
deferred by Glenn. Owner: reviewer, not builder. Covers A1/A2 at the plan level.

## Task order

### T1 — Hub protocol models and single-use token store
Requires: G0. Files: `hub/app/agents/processors.py` (NEW),
`hub/tests/test_resume_token.py` (NEW). Both carry the full four-line Genesis
header from `RULES.md:131-138` (`#` delimiters) before any other content.

- Define `ResumeKind` restricted to `skill_check | spell_slot | inventory_pick`;
  typed payload models per kind (`skill`, `dc`; `slot_rank`, `slot_index`;
  `item_id`), `ProcessorState`, `ResumeRequest`, `ResumeError`, all with
  `schema_version: int = 1`. `ResumeError.code` is
  `Literal["timeout", "invalid_resume"]`: `timeout` is always followed by
  `end`, `invalid_resume` never is. The client branches on this field.
- Define `declare_processor(campaign_id, action, repo) -> ProcessorState | None`.
  Declarations come from hub state only: `repo.get_items(campaign_id)` is the
  primary source for `inventory_pick` options (`schema.sql:87-100`,
  `world_repo.py:373-394`, already used by `solo_loop.py:1581`), with
  `stats_json["equipment"]` as secondary. `repo.get_party()` plus the documented
  deterministic constants in `solo_loop.py` supply `skill_check` and
  `spell_slot` options; no spell-slot table exists. The LLM never supplies or
  invents a schema. Unknown kinds are rejected before any frame is emitted.
- Define an in-memory `TokenStore`: `secrets.token_urlsafe`, `time.monotonic()`
  TTL of 300s, single-use consume, binding to `campaign_id + turn_num +
  resume_kind`, and a timeout sweep. No DB table, no Room migration.
- Done when: unit tests cover all three payload schemas, unknown-kind
  rejection, replay rejection, TTL expiry, campaign mismatch, kind mismatch,
  and that a rejected token leaves repo state untouched. Two further tests
  prove an `inventory_pick` declaration includes an item inserted into the
  `items` table, and that a sheet with no equipment falls back to documented
  constants rather than invented ones.
- Proof: `C:\venv-hub\venv\Scripts\python.exe -m pytest hub/tests/test_resume_token.py -q`
  green. Requirements: R2, R3, R7 (validation half), D1/D2/D4.

### T2 — SoloLoop pause hook with choice-aware deterministic resolution
Requires: T1. Files: `hub/app/agents/solo_loop.py`, `hub/tests/test_solo_loop.py`.

- Add optional additive parameters to `take_turn` / `_take_turn_locked`:
  `pause: Callable[[ProcessorState], Awaitable[dict]] | None = None` and
  `choice: dict | None = None`. All existing call sites keep working with
  defaults.
- Invoke `pause` after `start` has been emitted and `turn_num` reserved, but
  **before** the deterministic phase, so the returned typed choice is an input
  to resolution rather than a retcon of it. Pass the validated `choice` into
  `_resolve_deterministic` and into the turn decision/narration inputs. Do not
  change seed derivation; `turn_seed` stays a function of campaign, turn and
  explicit seed.
- The per-campaign `_campaign_turn_lock` is held across the pause. It is bounded
  by the single authoritative `RESUME_WAIT_SECONDS = 290` enforced by T3's
  `asyncio.wait_for` — the pause callback must not start its own timer. On
  timeout the hub resolves deterministically without a choice and emits
  `resume_error` followed by `end` carrying that final state. No free-text
  fallback.
- Done when: a pause/resumed turn and a direct `take_turn(..., choice=same)`
  with the same seed produce byte-identical `TurnResult.to_dict()` and campaign
  state; the no-pause path is unchanged from today.
- Proof: new parity test in `hub/tests/test_solo_loop.py`; full
  `pytest hub/tests/` green. Requirements: R4, R8, R9 (loop half), D4.

### T3 — `/stream` pause/resume receive loop
Requires: T2. Files: `hub/app/api/ask.py`, `hub/tests/test_solo_ws_stream.py`.

- Extend `StreamEvent` with `schema_version`, `resume_token`, `resume_kind`,
  `payload` as optional fields so existing frames serialize identically.
- Extend `SoloTurnStreamRequest` with `supports_processors: bool = False` (P1).
- Replace the single `receive_json()` turn branch with a loop: first frame is
  the turn request; the `pause` callback emits `processor_state`, awaits a
  `resume` frame under `asyncio.wait_for(..., timeout=RESUME_WAIT_SECONDS)` where
  `RESUME_WAIT_SECONDS = 290` is the single authoritative timer and is shorter
  than the 300s token TTL so the wait always fires first. Re-run
  `websocket_authorized()` on resume (R9), consume the token, and either return
  the typed choice or emit `resume_error`. On timeout emit `resume_error` with
  `code="timeout"` then `end` with the deterministic no-choice state; on replay,
  TTL, campaign/kind mismatch, unknown kind, bad payload or auth failure emit
  `resume_error` with `code="invalid_resume"` only and leave state unchanged.
  Keep the socket open across the pause; keep `end` as the only terminal
  success frame. The two codes are the client's authority for whether `end`
  will follow.
- Unknown `resume_kind` and payload schema violations return `resume_error`.
  Keep the existing orchestrator/ask branch byte-compatible.
- Done when: hermetic WS tests prove pause → resume → `end`, replay rejection,
  TTL/campaign/kind mismatch, unauthorized resume, timeout emitting
  `resume_error` then `end`, resume accepted only when the turn frame carried
  `supports_processors: true`, that the timeout sequence is
  `resume_error(code="timeout")` → `end` while validation rejection is
  `resume_error(code="invalid_resume")` with no `end`, and that an old turn
  frame without the flag emits no `processor_state` and is unchanged.
- Proof: `pytest hub/tests/test_solo_ws_stream.py -q` plus full hub suite green.
  Requirements: R1, R3, R7 (frame half), R9, R10 (hub half), P1.

### T4 — Spoke wire models and resume sender
Requires: T1 (schema frozen); parallel-safe with T2/T3. Files:
`spoke_kt/app/src/main/java/com/pathfindergod/spoke/data/network/HubWebSocketClient.kt`;
new tests in `spoke_kt/app/src/test/java/com/pathfindergod/spoke/data/network/`
(NEW file). Both carry the full four-line Genesis header from `RULES.md` (the
existing Kotlin header is preserved verbatim).

- Add `@SerialName("schema_version") val schemaVersion: Int = 1`,
  `@SerialName("resume_token") val resumeToken: String? = null`,
  `@SerialName("resume_kind") val resumeKind: String? = null`,
  `val payload: Map<String, JsonElement> = emptyMap()` and
  `val code: String? = null` to `StreamEvent` with defaults. `code` carries the
  `resume_error` cause. `ignoreUnknownKeys = true` already tolerates old Hubs
  and future fields. Every snake_case hub key needs an explicit `@SerialName` — a plain
  camelCase property will not deserialize.
- Add `@SerialName("supports_processors") val supportsProcessors: Boolean = false`
  to `StreamTurnRequest`. Add a `@Serializable StreamResumeRequest` and a
  `GmResumeSink` interface with `sendResume(...)` and
  `close(code: Int = 1000, reason: String = "resume rejected")`. Implement
  both on `HubWebSocketClient` using its existing `send(text)` and
  `close(code, reason)` on the same socket. There is no `resumeEnabled`
  property — `GmProcessorStreamSource` is the single opt-in authority.
- Add `GmProcessorStreamSource : GmStreamSource` and a `streamTurn(...,
  supportsProcessors: Boolean)` overload on `HubWebSocketClient`. **Do not add
  a method to `GmStreamSource`** — it is a `fun interface` used as a lambda in
  existing tests. The ViewModel opts in only when both its resume sink is
  non-null and `streamClient is GmProcessorStreamSource`; a ViewModel with a
  null sink never sends the flag, so the hub can never pause it.
- Done when: serialization tests assert the literal snake_case wire keys
  (`supports_processors`, `schema_version`, `resume_token`, `resume_kind`) and
  all three payload kinds round-trip; an unknown `resume_kind` is ignored
  without a crash; a hermetic test proves the resume frame is accepted only
  when the turn frame carried `supports_processors: true`.
- Proof: new network tests above, plus existing GmChatViewModel tests compile
  unchanged. Requirements: R1, R5 (wire half), R6 (wire half), R10, P1.

### T5 — ViewModel pending processor state and structured submit
Requires: T4. Files:
`spoke_kt/app/src/main/java/com/pathfindergod/spoke/ui/viewmodel/GmChatViewModel.kt`,
`spoke_kt/app/src/main/java/com/pathfindergod/spoke/ui/loot/GmChatScreen.kt`
(construction site only — pass the same `HubWebSocketClient` instance as both
`streamClient` and `resumeSink`),
`spoke_kt/app/src/test/java/com/pathfindergod/spoke/ui/viewmodel/GmChatViewModelTest.kt`.

- Add `GmProcessorUi` and `pendingProcessor` to `GmChatUiState`; handle
  `processor_state` by setting it and keeping `isBusy = true`; ignore unknown
  kinds. Add `submitProcessor(choice)` that builds the typed payload, sends the
  `resume` frame through an injectable `GmResumeSink? = null` (default keeps
  every existing constructor call valid), and clears pending state on `end`.
- Opt in only when the resume sink is non-null **and**
  `streamClient is GmProcessorStreamSource`, using the T4 overload for that
  turn. Record `processorsEnabled` for the turn so the fallback guard does not
  depend on `processor_state` having arrived: a socket drop after `start` but
  before `processor_state` must also skip `api.takeSoloTurn` and surface an
  error, because that call would reserve a new turn and break R8 parity.
- On `resume_error`, branch on `event.code`:
  - `"timeout"` — do **not** close the socket and do **not** set a terminal
    error; clear `pendingProcessor`, keep `isBusy = true`, and let the following
    `end` apply the deterministic fallback state and clear `isBusy`.
  - `"invalid_resume"` (or absent/unknown code) — clear `pendingProcessor` and
    `isBusy`, show `UiText.Message`, and call `GmResumeSink.close(...)` so the
    reader is usable; refresh campaign state after closing. No `end` follows
    this branch, so the `end` cleanup path cannot cover it.
- Done when: fake-sink tests prove modal → typed resume → `end`, timeout error
  followed by `end` with no socket close, validation error with a recorded
  `close(...)` call and no `end`, and zero `takeSoloTurn` calls when the socket
  drops after `start` but before `processor_state` on an opted-in turn.
- Proof: `gradlew :app:testDebugUnitTest --no-daemon` green. Requirements: R5,
  R6, R7 (client half), R10, A3.

### T6 — Compose modals, strings and accessibility
Requires: T5. Files:
`spoke_kt/app/src/main/java/com/pathfindergod/spoke/ui/loot/GmChatScreen.kt`,
`spoke_kt/app/src/main/res/values/strings.xml`,
`spoke_kt/app/src/main/java/com/pathfindergod/spoke/ui/designsystem/GodTags.kt`
(add test tags only if absent — verify before editing).

- Render one Material3 dialog per declared kind: skill + DC picker, spell-slot
  rank/index selector, inventory item pick. Reuse `God*` components; 48dp
  targets; `contentDescription`/`onClickLabel` on every control; testTags for
  dialog and submit; `GodLiveRegion` for the paused/ready state.
- Add all user-facing strings to `strings.xml` (no hardcoded literals).
- Done when: Compose unit tests (or, if device-only, a documented manual
  checklist) cover each dialog's submit path and a11y labels.
- Proof: `:app:testDebugUnitTest` green; A6 device checklist drafted here.
  Requirements: R5, R6, R12 (UI half).

### T7 — WebSocket contract documentation
Requires: T3 and T4 (final wire shape). Files: `docs/api.md`.
`shared/openapi.yaml` is NOT changed.

- Add a subsection under "Solo turn frames" documenting `schema_version`,
  `supports_processors`, `processor_state`, `resume`, `resume_error`, the three
  payload schemas, token lifecycle, 290s wait / 300s TTL, and the
  timeout/error contract.
- Revise, not merely append: replace "Send one JSON frame"
  (`docs/api.md:165,178`) with the two-frame exchange for opted-in clients, and
  rewrite the "observer sink" paragraph (`docs/api.md:201-203`) to describe
  pause/resume, the opt-in flag, the timeout and the deterministic fallback.
- Done when: docs match implemented frames exactly, including the revised
  paragraphs; a diff shows `shared/openapi.yaml` byte-identical.
- Proof: review pass A7; `git diff --exit-code -- shared/openapi.yaml`.
  Requirements: R11, A7.

### T8 — Verification gate and device smoke
Requires: T1–T7. Files: no code; record results in `VERIFY.md` /
`blueprints/SESSION_HANDOFF.md` only after each command actually runs.

- Host: `C:\venv-hub\venv\Scripts\python.exe -m pytest hub/tests/ -q`
  (635 tests collected 2026-11-28, 0 failures, no live Ollama).
- Native: set `$env:JAVA_HOME` to the lane JDK 17, then
  `.\gradlew.bat :app:testDebugUnitTest :app:assembleDebug --no-daemon`.
- Chain: every R1–R12 maps to a task and a check; no orphan task; council
  reviewer pass has no open P0/P1.
- Device (BLU B160V `7040016025040287`, not Moto G): open God → GM chat, send a
  turn that raises `skill_check`, submit a structured choice, confirm resume,
  deterministic final state, and zero exceptions/SQLiteException in `adb logcat`.
- Done when: all four bullets are recorded with command, result, host/device and
  timestamp; no commit before Glenn says so.
- Proof: A3–A8. Requirements: R12 (whole), A4, A5, A6, A8.

R-to-task trace: R1→T3,T4; R2→T1; R3→T1,T3; R4→T2; R5→T4,T5,T6;
R6→T4,T5,T6; R7→T1,T3,T5; R8→T2; R9→T2,T3; R10→T3,T4,T5; R11→T7;
R12→T6,T8. No requirement is orphaned.

## Verification gate

- Host/CI: commands listed in T1, T2, T3, T5, T6 and T8, run from `C:\pathfinder_god`
  with the venv Python / lane JDK 17 as specified.

### Recorded results (2026-11-28T16:23:05Z)

- Hub suite: `C:\venv-hub\venv\Scripts\python.exe -m pytest tests/ -q` → 659 passed
  (635 baseline + 18 token + 6 WS); no live Ollama contacted by tests.
- Native unit tests: `gradlew :app:testDebugUnitTest --no-daemon` → BUILD SUCCESSFUL,
  257 tests (251 baseline + 6 new). The lane JDK path in AGENTS.md was reaped;
  Studio's installed Temurin 17 was used.
- Native compile: `gradlew :app:assembleDebug --no-daemon` → BUILD SUCCESSFUL;
  split APKs emitted under `spoke_kt/app/build/outputs/apk/debug/`.
- Chain: `check-chain.sh artifact-chain` OK; `git diff --exit-code -- shared/openapi.yaml`
  clean; r3 findings file reports no findings and an explicit build-gate clearance.
- Device (BLU B160V `7040016025040287`): modal → typed submit → resumed turn
  (Turn 3, d20 total 5) with zero app exceptions in logcat. The final `end` frame
  was **not** observed within the client idle window because Hub LLM narration
  stalled in this environment (repo `.env` points Ollama at 11434, daemon listens
  on 11450). Recorded as a device-gate gap, not a pass; the hermetic WS tests do
  prove the timeout → `end` path and deterministic final state. Follow-up intent:
  `artifact-chain/intent/hub-ollama-host-idle-window.md`.
- Chain-consistency check: run `bash artifact-chain/evals/check-chain.sh artifact-chain`
  after T7; verify the R-trace above has no gaps and no task without a
  requirement.
- Runtime/device/integration: T8 device smoke on BLU B160V; results pasted into
  `VERIFY.md` and `blueprints/SESSION_HANDOFF.md`, not inferred from code.
- Commit gate: explicit paths only, no `git add .`; the two uncommitted Dice-pit
  files stay out of this commit; nothing pushed to `main` without Glenn.

## Parallelizable work

- T1 and T4 can run in parallel because the JSON schema is fixed at the spec
  boundary and both sides only add optional fields.
- T7 can be drafted alongside T5/T6 once T3 and T4 agree on field names.
- T8's device smoke cannot start before T6, and no task may be committed before
  the reviewer gate clears.

## Risks carried into the build

- **Old client hangs on a pause it cannot answer** — mitigated by P1 opt-in;
  owned by T3/T4/T5, tested in T3/T4.
- **REST fallback silently resolves a fresh turn after a dropped paused
  socket** — breaks parity; owned by T5, including the pre-`processor_state`
  race window.
- **Long pause holds the per-campaign turn lock / competing timers** — one
  290s authoritative wait in T3, shorter than the 300s token TTL; owned by
  T2/T3.
- **Timeout error dropping its own `end` frame** — `ResumeError.code` lets the
  client keep the socket open on `"timeout"` and close only on
  `"invalid_resume"`; owned by T1/T3/T5.
- **No authoritative spell-slot table; inventory is authoritative** —
  `repo.get_items()` is the primary inventory source with
  `stats_json["equipment"]` secondary; spell slots fall back to documented
  constants because no slot table exists. Owned by T1; flag any invented game
  data as a P2 in review.
- **Schema drift Hub ↔ Spoke** — one `schema_version` mirrored in both with
  explicit `@SerialName` keys; owned by T1/T4 and checked by T8.
- **Auth bypass on resume** — re-check in T3.
- **Hermeticity breach** — T1/T2/T3 tests use the patched `OllamaClient`
  fixture pattern already in `test_solo_ws_stream.py`; owned by T8.
- **Reviewer/builder conflict** — G0 must be a different pass; owner is the
  reviewer, not the builder.

---
Author: opencode
Model: opencode/hy4-flash-free
Timestamp: 2026-11-28T15:08:56Z
