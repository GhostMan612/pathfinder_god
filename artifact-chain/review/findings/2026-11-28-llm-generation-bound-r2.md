# Re-check findings — plan `llm-generation-bound` (r2) — 2026-11-28

Artifact under review: the amended `artifact-chain/plan/llm-generation-bound.md`
(2026-11-28T18:23:10Z). Prior pass:
`artifact-chain/review/findings/2026-11-28-llm-generation-bound.md` (3 P1, 4 P2).
Governing artifacts unchanged: intent (D-0008), spec (D-0009), `REVIEW.md`,
D-0008/D-0009. Independent reviewer pass; no artifact, spec, intent,
`REVIEW.md`, or code was edited. Only this findings file was written.

## Machine gates (re-run, not assumed)

- `bash artifact-chain/evals/check-chain.sh artifact-chain` →
  `check-chain: OK — no orphan requirements or tasks.` (green)
- `tools["sovereign-chain"].chain_check()` → `{"ok":true,"passed":true,
  "findings":[],"notes":[ "test/device-check traceability is a review-gate
  item; it is not machine-checked." ]}` (green)

No red gate; no P0.

---

## Closure verdicts (F1–F7)

**F1 (P1, deadline mechanism) — CLOSED.** Plan lines 62-70 now specify, in
order: `deadline = asyncio.get_running_loop().time() +
settings.llm_turn_budget_s` computed once in `_take_turn_locked` immediately
before the `status` frame (`:62-64`); threaded as a new `deadline: float`
argument into both `_structured_outcome` and `_narrate_turn` (`:64-65`);
`asyncio.wait_for(coro, timeout=max(0.0, deadline - loop.time()))` at each
bounded call (`:65-66`); "an already-expired deadline means immediate template
narration" (`:66-67`); and "the per-attempt timeout is `min(15.0, remaining)`
so a second attempt can run and narration still has budget" (`:67-69`). All
five elements requested by F1 are present verbatim.
Non-blocking note (not a finding): line 60 also says `_structured_outcome`
"passes `attempt_timeout_s=15.0`"; read with the outer deadline this yields the
effective `min(15, remaining)` stated at line 68, but a builder should pass the
computed `min(15.0, deadline - loop.time())` rather than a literal constant so
the "a second attempt can run" clause is actually realized.

**F2 (P1, gateway release proof) — CLOSED.** Plan T2 lines 92-97 now require
the real `LlmGateway._slot` path (`gateway.py:84-140`, default
`llm_gateway_max_inflight = 1` — confirmed at `hub/app/config.py:58`), inject a
hanging `_post_generate`/client factory (the gateway supports `client_factory`
at `gateway.py:52-57`), cancel through the bounded call with no
`asyncio.shield`, and assert either `_semaphore._value` is restored or a second
genuine gateway call completes. The line "A `FakeLLM` that bypasses the gateway
is not sufficient evidence" (`:96-97`) directly answers F2's evidence complaint
(`test_solo_loop.py:94-122`, `test_solo_ws_stream.py:108-110`).

**F3 (P1, per-attempt bound location) — CLOSED.** T1's Files now include
`hub/app/agents/json_builder.py` (plan `:52-53`). Lines 56-61 add an optional
`attempt_timeout_s` parameter to `generate_validated_json` applied with
`asyncio.wait_for` around each `llm.generate` inside the retry loop
(`json_builder.py:79-97` is the targeted loop), leave `MAX_ATTEMPTS = 3`
unchanged (`:35`), and pass `attempt_timeout_s=15.0`, `max_attempts=2` from
`_structured_outcome`. This matches F3's close condition.

**F4 (P2, T1 proof names a future file) — CLOSED.** Plan line 77-78: T1's proof
is now "the pre-existing hub suite is green; the new `test_llm_budget.py`
proof belongs to T2." The T2-created file is no longer named as T1's proof.

**F5 (P2, ordering contradiction) — CLOSED.** T3 still "Requires: T2" (`:103`)
and the parallelizable section now reads "T3 follows T2 ... T2 and T3 are
sequential" (`:157-158`). The contradiction is gone.

**F6 (P2, R4 trace gap) — CLOSED as requested.** T2's Requirements line now
reads "R3, R4, R5, R6, R7, A3–A6" (`:101`), crediting R4 for the `budget + 2s`
assertion at `:85-87`. (See N1 below for a residual summary-table mismatch.)

**F7 (P2, conditional docs) — CLOSED.** T3's Files list `docs/api.md`
unconditionally (`:104`), and lines 106-109 require an explicit note that a
stalled/failing local LLM falls back to deterministic narration and the turn
still ends within the configured budget, with no new frame type. The optional
`status`-wording alignment is retained as optional, which matches F7.

---

## New finding

### N1 (P2) — Global R-to-task trace summary was not updated for R4

The F6 fix added R4 to T2's Requirements (`:101`) but left the summary line at
`:141` as "R4→T3" only. The task list and the trace summary now disagree about
which task carries the R4 check: T2 cites R4, the summary credits only T3.
Both machine gates pass (the checker reads per-task Requirements, not this
summary line), so this is a documentation inconsistency, not an orphan.

Closes: change the summary line to "R4→T2,T3" (or otherwise note T2's R4
credit) so the trace table matches T2's Requirements list. Otherwise D1–D5 and
R1–R10 remain unchanged as the disposition claims (`:38-39`).

---

## Other contradiction checks — clear

- Review disposition (`:21-39`) accurately lists all seven findings and their
  dispositions; "No finding was deferred" (`:38`) is consistent with the seven
  closures above.
- G0 path (`:43-47`) correctly names
  `artifact-chain/review/findings/2026-11-28-llm-generation-bound-r2.md` and
  keeps the reviewer-as-owner / builder-blocked rule.
- D1–D5 and R1–R10 are unchanged; no spec/intent reversal was attempted, and
  none is warranted (all fixes are plan detail).
- Commit gate (`:152-153`) intact: explicit paths only, no `git add .`, nothing
  pushed to `main` without Glenn, `VERIFY.md` and `hub/.env` stay local. T4
  still records results only after actual runs and still uses
  `PFGOD_OLLAMA_HOST=http://127.0.0.1:1` for hermeticity (`:124-131`), which
  remains consistent with D-0006/R8 and `VERIFY.md:140,143`.
- T1 still "Requires: G0" (`:52`), so this r2 pass is the gate it expects.

## Build-gate statement

No open P0 or P1 remains; F1–F7 are CLOSED. Under G0 (`:43-47`) the builder is
cleared to begin T1 once this findings file is in place. The single new P2 (N1)
is housekeeping and does not block T1; it should be fixed or explicitly filed,
but it requires no Glenn deferral. Nothing in this pass authorizes a commit,
push, or merge — that still requires Glenn's explicit approval.

---

Author: opencode (independent council reviewer pass, r2)
Model: opencode/hy4-flash-free
Timestamp: 2026-11-28T18:25:38Z
