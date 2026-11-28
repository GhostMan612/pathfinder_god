# Intent: llm-generation-bound

Status: ACCEPTED at the Plan gate on 2026-11-28 (D-0008). Acceptance authorizes the spec stage only, not implementation.
Origin: Glenn, 2026-11-28, after the "investigate first" decision on the hub-ollama-host-idle-window device gap: file a new intent that bounds LLM generation so a solo turn always reaches a terminal frame.
Source evidence: workstation WebSocket probe (`websockets` client against `ws://127.0.0.1:8000/stream`) emitted `start`, `processor_state`, `dice`, `status` at 0.07s and then no frame for 150s; Hub stdout logged `Ollama generate failed:` and `JSON builder attempt 1/3 LLM failed: Ollama request failed:` with empty error text; direct Ollama probes on `127.0.0.1:11450` returned ~4s for plain `/api/generate` but a JSON-mode request closed the connection, after which `/api/ps` showed zero resident models. Code: `hub/app/agents/json_builder.py:35` (`MAX_ATTEMPTS = 3`) and `:82-97` (retries on any exception); `hub/app/llm/ollama_client.py:39-70` (gateway call, `httpx.HTTPError` wrapped with an empty message); `hub/app/config.py:53` (`ollama_timeout_s = 600.0`); `hub/app/agents/solo_loop.py:2064-2078` (`_structured_outcome`) and `:2102-2106` (`_narrate_turn`). `VERIFY.md` records the full investigation and the still-open R9 device gate.

## Title

Put a hard, observable bound on the Hub's LLM phase of a solo turn so a stalled or failing local model falls back to the existing deterministic narration and the turn always emits `end` — instead of holding the client in "The GM is thinking…" indefinitely.

## Problems

1. A single solo turn can spend minutes in LLM work: three JSON-builder attempts against a 600-second gateway timeout, followed by a second narration call, with no overall turn budget.
2. Local Ollama failures surface with empty error text and are retried; the turn never reaches `end`, so the Spoke keeps its busy/thinking state and the campaign turn is only persisted after the LLM returns.
3. The `status` frame added in the previous work order correctly tells the client the Hub is alive, but it becomes an indefinite "thinking" signal when generation stalls.
4. The BLU B160V device gate for typed resume cannot be satisfied in this environment because of the stall, even though the pause/resume protocol itself works on hardware.

## Proposed outcomes

- Every solo turn has a documented maximum LLM budget; exceeding it falls back to the existing template narration and deterministic outcome, and `end` is emitted with the final state.
- The fallback is already implemented for LLM-down cases; this change only makes the wait bounded and observable.
- A hermetic test with a deliberately slow/failing fake LLM proves `status → end` within the bound and zero dice/HP divergence.
- The BLU B160V smoke reaches a final `end` after a structured choice, with zero exceptions.

## Affected users

- Solo player on Android whose local model is slow, cold, or briefly failing.
- Hub maintainer who needs a turn to fail legibly instead of hanging.
- Not affected: REST-only clients, non-LLM rules search, Dice/Hero/Rules tabs.

## Constraints

- Local-only, offline-first; no cloud tier, no new dependency, no API keys.
- Dice, HP, conditions, seed derivation and the typed processor/token protocol are unchanged; the LLM remains a proposal/narration source only.
- The `status` frame stays additive; `shared/openapi.yaml` remains byte-identical.
- Room versions, the rules asset, the Filament pit, navigation, and homebrew UI are out of scope.
- No commit or push without Glenn's explicit authorization; no merge to `main` without his say-so.
- Device behavior must be proven on BLU B160V with `adb` evidence pasted into `VERIFY.md`.

## Open questions

1. What is the turn LLM budget? Recommended: 15s per generation attempt, at most 2 attempts, 30s total for the turn's LLM phase. Deferred default: those values.
2. Where is the bound enforced? Recommended: in the solo turn's LLM calls with `asyncio.wait_for`, so the REST turn path and WS turn path behave identically; do not change the global gateway timeout. Deferred default: that location.
3. Should the budget be configurable? Recommended: one `PFGOD_LLM_TURN_BUDGET_S` setting with the recorded default, so a faster machine can raise it. Deferred default: yes.
4. What does the client see on a timeout? Recommended: no new frame type — the existing `status` plus the subsequent `end` with fallback narration is sufficient. Deferred default: no new frame.
5. Should the failed attempt be logged with the empty-error case called out? Recommended: yes, a warning with attempt count and elapsed time. Deferred default: yes.

## Non-goals

- No change to the 60s WebSocket read timeout (R7/D3 of the previous work order closed with no change).
- No change to `ollama_timeout_s`, default chat model, or retry count outside the solo-turn path.
- No new database table, Room migration, or rules asset.
- No change to dice/HP resolution, processor schemas, token lifecycle, 3D pit, navigation, or homebrew UI.
- No release build, APK commit, or push to `main`.

## Reversals

After the first spec commit, any edit to this intent is a reversal: append a dated entry to `decisions/DECISIONS.md` (author, model, timestamp, reason, what it supersedes) and never rewrite the decided lines.

## Acceptance (intent gate)

Glenn accepts or rejects this intent. Acceptance triggers the spec stage only; it does not authorize implementation. The gate is satisfied when the timeout values, enforcement location, and configurability are confirmed or explicitly deferred with recorded defaults.

---
Author: opencode
Model: opencode/hy4-flash-free
Timestamp: 2026-11-28T17:47:31Z
