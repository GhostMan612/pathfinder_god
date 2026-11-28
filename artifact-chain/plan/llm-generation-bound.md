# Plan: llm-generation-bound

Status: DRAFT — plan stage, amended after review on 2026-11-28. Spec APPROVED (D-0009); intent ACCEPTED (D-0008).
Spec: `artifact-chain/spec/llm-generation-bound.md`. Intent: `artifact-chain/intent/llm-generation-bound.md`.
No implementation is authorized by this plan alone. A council review pass
(`artifact-chain/review/REVIEW.md`) must land before build tasks start, and no
commit or push happens without Glenn's explicit approval.

Source evidence (paths checked in the repo on 2026-11-28):
`hub/app/config.py:53,71` (`ollama_timeout_s = 600.0`, `model_chat =
"qwen2.5:3b"`), `hub/app/agents/json_builder.py:35,82-97` (`MAX_ATTEMPTS = 3`,
retry on any exception), `hub/app/llm/ollama_client.py:39-70`, `hub/app/llm/gateway.py:62,86-140` (gateway semaphore with release paths),
`hub/app/agents/solo_loop.py:2064-2078` (`_structured_outcome`) and
`:2080-2106` (`_narrate_turn`, existing template fallback),
`hub/tests/test_solo_loop.py`, `hub/tests/test_solo_ws_stream.py`,
`hub/app/api/ask.py`, `shared/openapi.yaml`, `VERIFY.md` (workstation WS probe
and root-cause investigation). Not verified: that every local LLM failure mode
is an exception rather than a silent hang — hence the never-returning fake LLM
test in T2.

## Review disposition (2026-11-28)

Reviewer: `artifact-chain/review/findings/2026-11-28-llm-generation-bound.md`
(3 P1, 4 P2; both machine gates green). Disposition:

- F1 (P1, deadline mechanism) → T1 now specifies the monotonic deadline, the
  `deadline` parameter on both coroutines, and the `min(15s, remaining)` nesting.
- F2 (P1, gateway release proof) → T2 now exercises the real `LlmGateway._slot`
  path with `llm_gateway_max_inflight = 1` and no `asyncio.shield`.
- F3 (P1, per-attempt bound location) → T1 now includes `json_builder.py` and
  an optional `attempt_timeout_s` around each `llm.generate`.
- F4 (P2, T1 proof names a future file) → T1 proof is the pre-existing suite;
  the new test module is T2's proof.
- F5 (P2, ordering contradiction) → T2 and T3 are sequential.
- F6 (P2, R4 trace gap) → T2 now cites R4 for the `budget + 2s` assertion.
- F7 (P2, conditional docs) → T3 must update `docs/api.md` explicitly.

No finding was deferred; this is plan detail, not a spec reversal. D1–D5 and
R1–R10 are unchanged.

## Gate before T1

G0. Second council reviewer pass on this amended plan (independent of the
builder) writes
`artifact-chain/review/findings/2026-11-28-llm-generation-bound-r2.md`. Builder
does not start T1 until open P0/P1 findings are resolved or explicitly deferred
by Glenn. Owner: reviewer, not builder.

## Task order

### T1 — Budget setting and bounded solo-turn LLM phase
Requires: G0. Files: `hub/app/config.py`, `hub/app/agents/solo_loop.py`,
`hub/app/agents/json_builder.py`.

- Add `llm_turn_budget_s: float = 30.0` to `Settings` (`PFGOD_` prefix already
  configured). In `json_builder.py`, add an optional `attempt_timeout_s`
  parameter to `generate_validated_json` and apply it with `asyncio.wait_for`
  around each `llm.generate` inside the retry loop, leaving
  `MAX_ATTEMPTS = 3` unchanged. `_structured_outcome` passes
  `attempt_timeout_s=15.0` and `max_attempts=2`. Do not change
  `ollama_timeout_s` or the default model.
- Compute `deadline = asyncio.get_running_loop().time() +
  settings.llm_turn_budget_s` once in `_take_turn_locked` immediately before the
  `status` frame, and thread it as a new `deadline: float` argument into both
  `_structured_outcome` and `_narrate_turn`. Each bounded call uses
  `asyncio.wait_for(coro, timeout=max(0.0, deadline - loop.time()))`; an
  already-expired deadline means immediate template narration. The per-attempt
  timeout is `min(15.0, remaining)` so a second attempt can run and narration
  still has budget. On timeout or any LLM exception, set `outcome = None` and
  use the existing template narration so `source == "fallback"`.
- Emit a warning log on each bounded failure with attempt count and elapsed
  seconds; never forward exception text to the client. Ensure cancellation
  releases the gateway semaphore slot by confirming a subsequent bounded call
  can succeed.
- Done when: a never-returning LLM cannot hold a turn past the budget, and a
  healthy LLM still supplies its outcome and narration.
- Proof: the pre-existing hub suite is green; the new `test_llm_budget.py`
  proof belongs to T2. Requirements: R1, R2, R8, D1, D2, D3, D5.

### T2 — Hermetic budget tests
Requires: T1. Files: `hub/tests/test_llm_budget.py` (NEW, full four-line
Genesis header from `RULES.md:131-138`, `#` delimiters),
`hub/tests/test_solo_loop.py` (extend).

- Fake LLM that never returns: assert the turn emits `end` with fallback
  narration within `budget + 2s` and that `dice_rolls` / `hp_changes` /
  `seed` match a no-LLM baseline for the same seed.
- Fake LLM that raises an empty-message error on every call: assert the same
  bounded fallback and a warning containing attempt count and elapsed time.
- Fake LLM that answers within budget: assert its structured outcome and
  narration are used (no forced fallback).
- Prove gateway slot release against the real `LlmGateway._slot` path
  (`gateway.py:84-140`, default `llm_gateway_max_inflight = 1`): inject a
  hanging `_post_generate`/client factory, cancel through the bounded call with
  no `asyncio.shield`, and assert either `_semaphore._value` is restored or a
  second genuine gateway call completes. A `FakeLLM` that bypasses the gateway
  is not sufficient evidence.
- Done when: all four cases and the gateway-release case pass with no live
  Ollama.
- Proof: `pytest tests/test_llm_budget.py -q`; full hub suite green.
  Requirements: R3, R4, R5, R6, R7, A3–A6.

### T3 — REST/WS parity and frame contract
Requires: T2. Files: `hub/tests/test_solo_ws_stream.py`, `docs/api.md`.

- Update `docs/api.md` solo-turn section explicitly: a stalled or failing local
  LLM falls back to deterministic narration and the turn still ends within the
  configured budget; no new frame type. Optionally align the `status` wording
  with its emission point immediately before `_structured_outcome`.
- Verify REST `/campaign/{id}/turn` and WS `/stream` take the same bounded path
  and produce identical final state for the same seed when the LLM stalls.
- Verify `status → end` ordering is unchanged and no `resume_error` or new
  frame type is emitted for an LLM timeout.
- Done when: hermetic WS tests prove parity and frame order; a diff confirms
  `shared/openapi.yaml` is byte-identical.
- Proof: `pytest tests/test_solo_ws_stream.py -q`;
  `git diff --exit-code -- shared/openapi.yaml`. Requirements: R2, R4, R7,
  A5, A7.

### T4 — Verification gate and BLU B160V smoke
Requires: T1–T3. Files: no code; record results in `VERIFY.md` only after each
command actually runs.

- Hub: with working directory `C:\pathfinder_god\hub` and
  `PFGOD_OLLAMA_HOST=http://127.0.0.1:1` for hermeticity,
  `C:\venv-hub\venv\Scripts\python.exe -m pytest tests/ -q` (0 failures).
- Native: `$env:JAVA_HOME` set to a Temurin 17 (the AGENTS.md lane path, or the
  verified `C:\android\Android Studio\jbr\jdks\eclipse_adoptium-17-amd64-windows.2`
  if reaped); `.\gradlew.bat :app:testDebugUnitTest :app:assembleDebug --no-daemon`.
- Chain: `bash artifact-chain/evals/check-chain.sh artifact-chain` green;
  `shared/openapi.yaml` unchanged.
- Device (BLU B160V `7040016025040287`): with the local Ollama endpoint correct
  and model state recorded (`/api/tags`, `/api/ps`), repeat the typed
  `skill_check` pause/resume and observe final `end` with deterministic
  narration and zero exceptions in `adb logcat`. If the daemon remains unstable,
  record that evidence instead of claiming a pass.
- Done when: every command, result, host/device and timestamp is in `VERIFY.md`;
  no commit before Glenn says so.
- Proof: A7, A8. Requirements: R9, R10.

R-to-task trace: R1→T1; R2→T1,T3; R3→T1,T2; R4→T2,T3; R5→T1,T2; R6→T2; R7→T2,T3; R8→T1; R9→T4; R10→T1,T2,T3,T4. No requirement is orphaned.

## Verification gate

- Host/CI: hub commands run from `hub/`, native from `spoke_kt/`, with the venv
  Python and Temurin 17. **No run has happened yet** — these are plan statements,
  not results.
- Chain-consistency check: `bash artifact-chain/evals/check-chain.sh artifact-chain`;
  verify the R-trace has no gaps and no orphan tasks.
- Runtime/device/integration: T4 device smoke on BLU B160V; results pasted into
  `VERIFY.md`, never inferred from code.
- Commit gate: explicit paths only, no `git add .`; nothing pushed to `main`
  without Glenn. `VERIFY.md` and the gitignored `hub/.env` stay local.

## Parallelizable work

- T3 follows T2 (the parity test uses the new budget tests); T2 and T3 are
  sequential.
- T4 starts only after T1–T3 pass; no task may be committed before review clears.

## Risks carried into the build

- **Budget too short on a cold model** — mitigated by D1/D3 defaults and A6;
  tune only with recorded evidence.
- **Cancellation leaves the gateway semaphore held** — owned by T1/T2; test a
  bounded call after a timeout.
- **Fallback narration differs from an LLM answer** — acceptable by design;
  dice/HP parity (A5) is the invariant.
- **Empty-error failures hide the root cause** — warning logs with elapsed
  time (R5) keep server-side evidence.
- **Local Ollama instability** — record `/api/tags` and `/api/ps` in T4; do not
  claim a device pass from hermetic tests alone.
- **Reviewer/builder conflict** — G0 must be a different pass; owner is the
  reviewer.

---
Author: opencode
Model: opencode/hy4-flash-free
Timestamp: 2026-11-28T18:23:10Z
