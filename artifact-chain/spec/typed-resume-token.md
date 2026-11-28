# Spec: typed-resume-token

Status: APPROVED at the Design gate on 2026-11-28 (D-0005), with D1–D5 taking their recorded defaults. Approval authorizes the plan stage only; do not build until a plan is approved and reviewed.
Intent: `artifact-chain/intent/typed-resume-token.md` (ACCEPTED at the Plan gate, D-0004). If the intent and this spec disagree, the intent wins and this spec is revised.
Source evidence: `hub/app/api/ask.py` (`StreamEvent`, WS `/stream`); `hub/app/agents/solo_loop.py` (`emit` frames); `hub/app/agents/orchestrator.py` (streaming GM path); `spoke_kt/.../ui/viewmodel/GmChatViewModel.kt` (event.type switch); `spoke_kt/.../ui/loot/GmChatScreen.kt`; `docs/api.md` (WS frame table); `shared/openapi.yaml` (REST only).

## What this spec defines

An additive typed pause/resume protocol over the existing `/stream` WebSocket and the Spoke GM-chat UI. In scope: three processor kinds (`skill_check`, `spell_slot`, `inventory_pick`), single-use resume tokens, validation and replay protection, deterministic parity with an uninterrupted turn, and device smoke on the BLU B160V. Out of scope: dice/HP rules, databases, navigation, homebrew UI, the 3D pit, REST `/ask` changes, and client-defined UI schemas.

## Current behavior

- Verified in code: `StreamEvent` in `hub/app/api/ask.py` declares `type: str` with documented values `start | chunk | encounter_stage | end | error`; the handler sends `start`, then per-chunk `chunk` frames, then `end` with final state; auth is checked before streaming.
- Verified in code: `SoloLoop.take_turn(..., emit=...)` emits `start`, `dice`, `hp`, conditions, sentence narration chunks and `end`; resolution is deterministic and seeded, and the LLM only narrates/proposes.
- Verified in code: `GmChatViewModel` switches on `event.type` for `dice`, `hp`, `narration`/`chunk` and terminal frames; `GmChatScreen` renders narration, dice, HP deltas and campaign state inside the God tab (Loot | GM toggle).
- Verified in docs: `shared/openapi.yaml` covers REST only; WS frames are documented in `docs/api.md`.
- Not verified: behavior of a live Ollama GM turn while a client modal is open — no live-model test will be used as a gate.

## Requirements

R1. The WS frame union gains three additive types: `processor_state` (hub → client), `resume` (client → hub), `resume_error` (hub → client). Each carries `schema_version: int = 1`; old clients ignore unknown types without closing or crashing.
R2. `processor_state` carries `resume_token: str`, `resume_kind` restricted to `skill_check | spell_slot | inventory_pick`, and a typed `payload` object per kind. Unknown kinds are rejected at the hub before a frame is sent.
R3. A resume token is single-use, bound to `campaign_id`, `turn_num` and `resume_kind`, with a 5-minute TTL. Replay, TTL expiry, campaign mismatch or kind mismatch returns `resume_error` and does not mutate campaign state.
R4. When a processor is raised, the hub has already resolved all deterministic values for the turn up to the pause point; it emits `processor_state` and does **not** emit `end` until a valid resume arrives.
R5. `GmChatViewModel` exposes a `pendingProcessor` UI state derived from `processor_state`; unknown kinds are ignored. `GmChatScreen` renders one Material3 modal per declared kind with 48dp touch targets and content descriptions.
R6. Submitting a modal sends a `resume` frame containing `resume_token` plus a typed payload (e.g. chosen attribute/DC, slot rank, item id). No free-text choice strings are accepted by the hub.
R7. The hub validates the submitted payload against the kind's schema. Invalid payload → `resume_error`, turn state unchanged. Valid payload → the suspended turn resumes and emits the remaining frames plus `end` with the final state.
R8. Parity test: for a fixed seed and a fixed choice, a paused/resumed turn produces the same final campaign state as the same turn resolved without a pause. This test fails without the fix and passes with it.
R9. Resume re-runs WS authentication and campaign binding checks from the original connection; no token grants authority to a different campaign or Hub.
R10. A new Spoke build talking to an old Hub receives no `processor_state` frames and behaves exactly as today.
R11. `docs/api.md` documents the three frame types, their payload schemas, the token lifecycle and the error contract. `shared/openapi.yaml` is unchanged.
R12. Verification: hub pytest suite green (0 regressions), Spoke unit tests green, `assembleDebug` green, and a BLU B160V smoke test proving modal → submit → deterministic resume with zero `SQLiteException`/crashes in logcat. All tests hermetic (no live Ollama).

## Decisions required (Design gate)

D1. First processor set. Options: (a) the three recommended kinds; (b) `skill_check` only; (c) client-defined schemas. Recommendation: (a). Default if deferred: (a).
D2. Token lifecycle. Options: (a) single-use, campaign+turn+kind bound, 5-minute TTL; (b) reusable within a turn; (c) no TTL. Recommendation: (a). Default if deferred: (a).
D3. Wire shape. Options: (a) additive types on the existing `StreamEvent` union; (b) a separate WS path. Recommendation: (a). Default if deferred: (a).
D4. Who declares a pause. Options: (a) hub code from a declared tool/action, LLM never invents a schema; (b) LLM emits arbitrary processor JSON. Recommendation: (a). Default if deferred: (a).
D5. REST `/ask` parallel. Options: (a) WS only; (b) also add `/ask/resume`. Recommendation: (a). Default if deferred: (a).

## Acceptance criteria

A1. Intent accepted by Glenn before any plan stage starts.
A2. Spec approved by Glenn; decisions D1–D5 confirmed or explicitly deferred with recorded defaults.
A3. Unit tests prove frame serialization/deserialization for all three kinds, unknown-kind rejection, token replay/TTL/campaign-mismatch rejection, and parity (R8).
A4. Hub pytest suite passes with 0 failures; no live Ollama is contacted by tests.
A5. Spoke unit tests pass and `assembleDebug` is green.
A6. On BLU B160V: open GM chat, trigger a `skill_check` pause, submit a structured choice, observe deterministic resume and final state; zero exceptions in logcat.
A7. `docs/api.md` matches the implemented frames; `shared/openapi.yaml` is byte-identical to before the change.
A8. `git status --short` shows only intended hub/Spoke files; no commit without Glenn's explicit approval.

## Risks

- **Stale token after reconnect**: mitigated by single-use + TTL + campaign/turn binding (R3).
- **Client ignores a new frame type**: old clients are required to ignore unknown types; add a unit test (R1).
- **Turn stuck waiting forever**: add a hub-side timeout that closes the suspended turn with `resume_error` and falls back to the deterministic resolver; no LLM free-text fallback.
- **Schema drift between Hub and Spoke**: frame schemas declared once in hub code, mirrored in Kotlin with a documented version, and covered by parity tests.
- **Auth bypass on resume**: resume re-checks auth and binding (R9).
- **Hermeticity breach**: tests patch the LLM/embedder; no live model required (R12).

## Explicitly not changed

`hub/app/db/schema.sql`, `hub/app/db/repository.py`, `hub/app/db/repos/*`, `hub/app/db/homebrew_repo.py`, `hub/scripts/*`, `data/*`, room database versions, the bundled rules asset, `spoke_kt/app/src/main/assets/rules/*`, the Filament pit, dice/HP resolution, 4-tab navigation, homebrew UI, release builds, and `shared/openapi.yaml` REST paths.

---
Author: opencode
Model: opencode/hy4-flash-free
Timestamp: 2026-11-28T14:50:53Z
