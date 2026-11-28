# Spec: llm-generation-bound

Status: APPROVED at the Design gate on 2026-11-28 (D-0009), with D1–D5 taking their recorded defaults. Approval authorizes the plan stage only; do not build until a plan is drafted and reviewed.
Intent: `artifact-chain/intent/llm-generation-bound.md` (ACCEPTED at the Plan gate, D-0008). If the intent and this spec disagree, the intent wins and this spec is revised.
Source evidence: `hub/app/agents/json_builder.py:35` (`MAX_ATTEMPTS = 3`), `:82-97` (any exception retried); `hub/app/llm/ollama_client.py:39-70` (gateway call; `httpx.HTTPError` wrapped with an empty message); `hub/app/config.py:53` (`ollama_timeout_s = 600.0`), `:71` (`model_chat = "qwen2.5:3b"`); `hub/app/agents/solo_loop.py:2064-2078` (`_structured_outcome`) and `:2102-2106` (`_narrate_turn`, which already has a template fallback); workstation WS probe in `VERIFY.md` (`start` → `processor_state` → `dice` → `status` at 0.07s, then 150s of silence).

## What this spec defines

A hard, observable budget for the LLM portion of a solo turn, shared by the REST and WebSocket turn paths. In scope: a new setting, bounded structured-outcome and narration calls, fallback to the already-existing deterministic outcome and template narration, warning logs, and hermetic/device proof that `end` always arrives. Out of scope: dice/HP rules, the typed processor/token protocol, the WS read timeout, the global gateway timeout, the default model, and any client UI change.

## Current behavior

- Verified in code: `_structured_outcome` calls `generate_validated_json` with up to three attempts; the gateway timeout is 600s; `OllamaClient.generate` wraps `httpx.HTTPError` into `OllamaError` with an empty message when the error string is empty.
- Verified in code: `_narrate_turn` already catches LLM exceptions and returns template narration; a turn with a failed LLM still resolves deterministically and emits `end`.
- Verified in code: `SoloLoop._take_turn_locked` emits `status` immediately before the LLM phase and emits `end` only after narration and persistence.
- Verified by probe: a workstation WebSocket turn stalled after `status` for 150s with no `end`, while Hub stdout showed `Ollama generate failed:` and a JSON-builder retry. This is a Hub-side LLM stall, not client transport.
- Not verified: that the stall is deterministic — direct Ollama probes were inconsistent (plain generation ~4s, JSON-mode connection closed, then no resident models).

## Requirements

R1. `Settings` gains `llm_turn_budget_s: float = 30.0`, settable with `PFGOD_LLM_TURN_BUDGET_S`, and a per-attempt bound of 15s with at most 2 structured-outcome attempts. Defaults are recorded here, not tuned at runtime.
R2. The structured-outcome call in `_structured_outcome` is bounded so the whole LLM phase of a turn — structured outcome plus narration — cannot exceed `llm_turn_budget_s` from its start. Both REST `/campaign/{id}/turn` and WS `/stream` use the same bounded path.
R3. On timeout or LLM exception, the turn falls back to `outcome = None` and the existing template narration; dice, HP, conditions, seed and persistence remain deterministic and unchanged. The result reports `source == "fallback"`.
R4. `end` is emitted with the final `TurnResult` within the budget plus a small scheduling margin (≤ budget + 2s in hermetic tests). No new frame type is introduced; `status` stays additive.
R5. Each bounded failure emits a warning log with attempt count and elapsed seconds. Client-visible messages continue to come from fixed `error` frames; internal exception text is never forwarded.
R6. Hermetic tests with a fake LLM that never returns, and one that fails with an empty error, prove R3–R5 and that `dice_rolls`/`hp_changes` equal the no-LLM baseline for the same seed.
R7. An existing-LLM-success test proves that an LLM answering within the budget still supplies its structured outcome and narration — the bound must not force fallback on normal turns.
R8. The global `ollama_timeout_s`, `json_builder.MAX_ATTEMPTS`, default model, and WS read timeout are unchanged; bounding is scoped to the solo-turn LLM phase.
R9. BLU B160V smoke: after a typed `skill_check` resume, the final `end` with deterministic narration is observed and zero exceptions appear in logcat.
R10. Verification: hub pytest green (0 failures, no live Ollama), Spoke unit tests and `assembleDebug` green, chain check green, `shared/openapi.yaml` byte-identical, and results recorded in `VERIFY.md`.

## Decisions required (Design gate)

D1. Budget values. Options: (a) 15s per attempt / 2 attempts / 30s total; (b) shorter; (c) longer. Recommendation: (a). Default if deferred: (a).
D2. Enforcement location. Options: (a) solo-turn LLM calls with `asyncio.wait_for`, shared by REST and WS; (b) global gateway timeout; (c) WS-only timer. Recommendation: (a). Default if deferred: (a).
D3. Configurability. Options: (a) one `PFGOD_LLM_TURN_BUDGET_S` setting; (b) hardcode; (c) several knobs. Recommendation: (a). Default if deferred: (a).
D4. Client-visible behavior. Options: (a) no new frame — `status` then `end` with fallback narration; (b) new `fallback` frame. Recommendation: (a). Default if deferred: (a).
D5. Logging. Options: (a) warning with attempt count and elapsed time; (b) silent fallback; (c) client-visible error detail. Recommendation: (a). Default if deferred: (a).

## Acceptance criteria

A1. Intent accepted (D-0008) before this spec is approved.
A2. Spec approved by Glenn; D1–D5 confirmed or explicitly deferred with recorded defaults.
A3. A never-returning fake LLM causes fallback and `end` within `budget + 2s` in a hermetic test.
A4. A failing fake LLM with an empty error produces the same bounded fallback and a warning log with elapsed time; no client-visible exception text.
A5. Dice/HP/seed parity with the no-LLM baseline is proven for the same seed on both REST and WS paths.
A6. An LLM that answers within budget still supplies its outcome and narration.
A7. Hub suite and Spoke gates green; `shared/openapi.yaml` byte-identical.
A8. BLU B160V typed pause/resume reaches a final `end` with zero exceptions; command, result and timestamp recorded in `VERIFY.md`.

## Risks

- **Budget too short for a healthy model on a cold start** — mitigated by D1/D3 defaults being configurable and A6; tune only with recorded evidence.
- **Cancelling a generation leaves the gateway semaphore held** — the bound must release any gateway slot it acquired; test with a slow fake LLM and assert a subsequent bounded call succeeds.
- **Fallback narration changes turn text versus an LLM answer** — acceptable by design; dice/HP parity (A5) is the invariant.
- **Empty-error failures hide root cause** — mitigated by elapsed-time warning logs (R5) and by preserving the underlying exception in server logs.
- **Device gate depends on local Ollama stability** — record model state (`/api/tags`, `/api/ps`) in A8 evidence; do not claim a pass from hermetic tests alone.

## Explicitly not changed

`hub/app/db/schema.sql`, `hub/app/db/repository.py`, `hub/app/db/repos/*`, `hub/scripts/*`, `data/*`, Room versions, the bundled rules asset, the Filament pit, dice/HP resolution, the processor schemas and token lifecycle, 4-tab navigation, homebrew UI, `shared/openapi.yaml`, the 60s WS read timeout, `ollama_timeout_s`, `json_builder.MAX_ATTEMPTS`, and the default chat model.

---
Author: opencode
Model: opencode/hy4-flash-free
Timestamp: 2026-11-28T17:48:31Z
