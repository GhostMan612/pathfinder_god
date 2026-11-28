# Review findings — plan `llm-generation-bound` — 2026-11-28

Artifact under review: `artifact-chain/plan/llm-generation-bound.md` (DRAFT,
2026-11-28T17:49:42Z). Reviewed against the ACCEPTED intent (D-0008), the
APPROVED spec (D-0009), `artifact-chain/review/REVIEW.md`, and D-0008/D-0009
in `artifact-chain/decisions/DECISIONS.md`. This is an independent reviewer
pass; the plan was drafted by a different pass. The artifact under review,
the intent, the spec, `REVIEW.md` and all code were left untouched.

## Machine gates (run, not assumed)

- `bash artifact-chain/evals/check-chain.sh artifact-chain` →
  `check-chain: OK — no orphan requirements or tasks.` (green)
- `tools["sovereign-chain"].chain_check()` → `{"ok":true,"passed":true,
  "findings":[],"notes":[ "test/device-check traceability is a review-gate
  item; it is not machine-checked." ]}` (green)
- `git diff --exit-code -- shared/openapi.yaml` → exit 0 (byte-identical).

No red gate was observed, so no P0 is raised. Findings below are P1/P2.

---

## F1 (P1) — Turn-level deadline: the plan states the intent but not the mechanism (blocking)

Pass: spec trace / boundary. Requirements R2, R4; decisions D2.

Evidence: the plan says "Use one turn-level deadline ... shared by
`_structured_outcome` and `_narrate_turn`, enforced with `asyncio.wait_for`"
(plan lines 37-41) but never says how the deadline is created or passed. In the
code these are two separate coroutines with no timeout/deadline parameter:
`hub/app/agents/solo_loop.py:2027-2078` (`_structured_outcome`) and
`:2080-2119` (`_narrate_turn`). They are called at different points —
`solo_loop.py:801` and `:905` — with a full transaction, encounter detection,
dice/HP/conditions frame emission and initiative advance in between
(`solo_loop.py:804-902`). The `status` frame is emitted at `:800`, immediately
before the first call.

Consequence: `wait_for` needs a concrete `timeout` at each call site. The plan
does not say whether a monotonic `deadline = loop.time() + llm_turn_budget_s`
is computed once in `_take_turn_locked` and threaded into both methods as a new
argument (with each `wait_for` using `max(0, deadline - loop.time())`), nor what
happens when the deadline is already expired at the narration call. It also
does not define how the 15s per-attempt bound nests inside the 30s turn
ceiling (R1 says 15s/attempt × up to 2 attempts = 30s, which equals the whole
turn budget and leaves narration zero time unless the per-attempt timeout is
`min(15s, remaining)`). As written, R2/R4 are not implementable without the
builder inventing the central design decision.

Closes: amend T1 to state the mechanism explicitly — compute the deadline once
at the `status` frame in `_take_turn_locked`, add a `deadline` parameter to both
`_structured_outcome` and `_narrate_turn`, apply
`asyncio.wait_for(coro, timeout=max(0.0, deadline - loop.time()))` at each
bounded call, and define the per-attempt timeout as the smaller of 15s and the
remaining turn budget (including the expired-deadline → immediate-template
case). No intent/spec reversal is needed; this is plan detail, within the D2
default already approved.

## F2 (P1) — T2's "gateway slot released" test cannot prove what it claims

Pass: boundary / failure behavior. Spec risk line 54; plan lines 43-45, 63-64.

Evidence: the gateway slot semantics are in `hub/app/llm/gateway.py:84-140`
(`_dispatch_loop` acquire at `:86`; `_slot` `finally: self._semaphore.release()`
at `:139-140` plus the `CancelledError` release at `:116-134`), and
`gateway.generate` enters `async with self._slot(priority)` at `:258` with no
shield — so cancelling a directly-awaited `gateway.generate` should release
the permit. BUT the plan's fake LLMs never reach the gateway:
`hub/tests/test_solo_loop.py:94-122` defines `FakeLLM.generate` and injects it
as `SoloLoop(repo, llm=...)` (`:120-122`), and the WS fixture monkeypatches
`OllamaClient.generate` directly at
`hub/tests/test_solo_ws_stream.py:108-110`. Neither path calls
`LlmGateway.generate` or `_slot`. Therefore an assertion that "a bounded call
after a timeout succeeds" (plan T2 line 63-64) would pass even if the gateway
semaphore were permanently leaked; it proves only that the fake is reusable.

Closes: specify a test that exercises the real `LlmGateway._slot` path with
`llm_gateway_max_inflight=1` (already the default, `hub/app/config.py:58`) —
e.g. inject a hanging `_post_generate`/client factory, cancel via the bounded
call, and assert the semaphore permits are restored (`_semaphore._value`) or
that a second genuine gateway call completes. Also state that `wait_for`
wraps the awaited coroutine directly (no `shield`/extra task indirection),
otherwise cancellation never propagates into `_slot`.

## F3 (P1) — T1 file list omits `json_builder.py`, where the 15s per-attempt bound must live

Pass: spec trace / boundary. Requirement R1, D1.

Evidence: the plan's T1 "Files:" lists only `hub/app/config.py` and
`hub/app/agents/solo_loop.py` (line 31), and T1 says a "15s per-attempt bound
and `max_attempts=2` passed to `generate_validated_json` in
`_structured_outcome`" (lines 33-35). The per-attempt retry loop and the
`llm.generate` call are in `hub/app/agents/json_builder.py:79-97`; that
function has no timeout parameter (`:53-62`) and `OllamaClient.generate` has
no timeout parameter either (`hub/app/llm/ollama_client.py:39-50`) — its only
timeout is the gateway's 600s httpx timeout (`gateway.py:208-210`,
`config.py:53`). Wrapping the single `generate_validated_json(...)` call in
one `wait_for(15)` would cap the *whole* 2-attempt sequence at 15s and prevent
the second attempt from ever running, contradicting R1's "at most 2 attempts"
and the D0009-approved default. R8 forbids changing `json_builder.MAX_ATTEMPTS`
(:35), not adding a timeout parameter, so touching the file is allowed and
required.

Closes: add `hub/app/agents/json_builder.py` to T1's Files and specify an
optional per-attempt timeout argument used with `asyncio.wait_for` around
`llm.generate` inside the retry loop (leaving `MAX_ATTEMPTS = 3` unchanged),
or revise the plan to a mechanism that enforces a true 15s-per-attempt bound
within the listed files.

## F4 (P2) — T1's proof command names a test file that T2 creates

Pass: spec trace / task order.

Evidence: T1 "Proof: `pytest tests/test_llm_budget.py -q` and full hub suite
green" (plan line 48), but T1 "Requires: G0" (line 31) while
`hub/tests/test_llm_budget.py` is marked NEW and created in T2 (lines 52-54),
which "Requires: T1" (line 52). At T1's gate the named file does not exist, so
the stated proof cannot run.

Closes: make T1's proof the pre-existing hub suite alone (the new-behaviour
tests belong to T2), or move creation of the test module into T1 / note that
the `test_llm_budget.py` proof is deferred to T2.

## F5 (P2) — Parallelizable-work section contradicts T3's dependency

Pass: spec trace / task order.

Evidence: plan line 70 states T3 "Requires: T2", but lines 118-121 state
"T2 and T3 can run in parallel once T1 fixes the frame/state contract."

Closes: reconcile the ordering — either drop "Requires: T2" from T3 (and make
its parity test independent of the new test module) or state that T2 and T3
are sequential and remove them from the parallelizable list.

## F6 (P2) — R4's trace cites T3, but the `budget + 2s` assertion lives in T2

Pass: spec trace.

Evidence: the trace at plan line 104 maps R4→T3. T3's bullets (lines 73-81)
check parity, `status → end` order and the absence of a new frame; they do not
assert the `budget + 2s` deadline. The concrete `within budget + 2s` assertion
is in T2 (line 57) under A3, and T2's requirement list (line 67) does not cite
R4. The machine chain check passes because R4 has *a* mapping, so this is a
trace-quality gap rather than an orphan.

Closes: add R4 to T2's Requirements line (or add an explicit `budget + 2s`
timing assertion to T3) so the timing claim is credited to the task that
actually checks it.

## F7 (P2) — `docs/api.md` note is left conditional although the changed behaviour is observable

Pass: docs.

Evidence: plan T3 line 70 treats `docs/api.md` as "only if the timeout/fallback
behavior needs a note." R4/R5 make timeout → template narration → `end` new,
observable solo-turn behaviour, so the condition is met. `docs/api.md:191-207`
documents the frame order and says `status` "marks the start of the LLM
narration phase so a slow local model is not mistaken for a dead Hub"; it says
nothing about a bounded LLM phase or fallback narration on timeout. (The
"status before narration" wording is also pre-existing imprecision — the frame
is emitted at `solo_loop.py:800`, before `_structured_outcome` at `:801` —
but correcting that is optional here.)

Closes: make the `docs/api.md` update explicit in T3 (one sentence: a stalled
or failing local LLM falls back to deterministic narration and the turn still
ends within the configured budget; no new frame type), and optionally align
the `status` wording with the actual emission point. No new frame and no
`shared/openapi.yaml` change are required.

---

## Checks performed — clear (no finding)

- **Safety / dice–HP:** LLM calls run outside the `repo.transaction()` blocks
  (`solo_loop.py:738-743`, `:804-810`, `:891-897`); cancelling an LLM call does
  not roll back or alter deterministic dice/HP. On timeout `outcome = None`
  skips the LLM-refinement transaction at `:809`, preserving the deterministic
  resolution. Plan states no dice/HP change (lines 40, 125-130). Clear.
- **Safety / REST contract:** `git diff --exit-code -- shared/openapi.yaml`
  exit 0; both REST (`hub/app/api/campaign.py:1116`) and WS
  (`hub/app/api/ask.py:227`) call the same `solo_loop.take_turn`, so one bound
  in `_take_turn_locked` covers both (R2). No endpoint/field/key change. Clear.
- **Safety / log exposure:** plan requires "never forward exception text to
  client" (line 43-44; R5 line 25) and a warning with attempt count + elapsed
  seconds; the LLM path carries no credentials (host is loopback,
  `config.py:49`; no API keys in this lane). Clear. No secret in logs is
  introduced by the planned change.
- **Boundary / settings name and env prefix:** `Settings.model_config.env_prefix
  = "PFGOD_"` at `hub/app/config.py:25-30`, so `llm_turn_budget_s` maps to
  `PFGOD_LLM_TURN_BUDGET_S` as planned (line 33-34). Clear.
- **Boundary / attempt count:** `generate_validated_json` already accepts
  `max_attempts` (`json_builder.py:53-62`), so passing 2 does not require
  changing `MAX_ATTEMPTS` (R8). Clear (the timeout placement is F3).
- **T4 hermetic host:** `PFGOD_OLLAMA_HOST=http://127.0.0.1:1` (plan line 88)
  sets an unreachable host but does not change `ollama_timeout_s`; env vars
  override the gitignored `hub/.env` (which D-0006 corrected to 11450), and
  T4's device bullet (lines 95-99) says to use the correct endpoint and record
  `/api/tags` + `/api/ps`. This matches recorded precedent
  (`VERIFY.md:140`: hermetic suite run with the same override, 663 passed;
  `:143`: `.env` corrected to 11450). No conflict with D-0006 or R8. Clear.
- **Failure behavior:** never-returning LLM (T2 line 56-58), empty-error LLM
  (T2 line 59-60, matching `json_builder.py:89-97` and
  `ollama_client.py:68-70`), healthy LLM (T2 line 61-62), `status → end` order
  with no `resume_error`/new frame (T3 lines 75-76; existing test
  `test_solo_ws_stream.py:304-319`), and the existing template fallback
  (`solo_loop.py:2108-2119`) are each assigned a task/check. No new frame is
  proposed. Clear.
- **Frame contract:** `docs/api.md:175-214` still lists only existing frame
  types; no new frame is introduced by the plan (D4 / R4). Clear apart from
  F7.

Builder note: F1–F3 are open P1s; per G0 (plan lines 21-26) T1 must not start
until they are resolved or explicitly deferred by Glenn. No intent reversal is
recorded — the reviewed intent and spec are internally consistent; the issues
are plan detail and trace defects.

---

Author: opencode (independent council reviewer pass)
Model: opencode/hy4-flash-free
Timestamp: 2026-11-28T18:22:15Z
