# Third re-review findings (r3) — plan: typed-resume-token

Date: 2026-11-28
Artifact under review: `artifact-chain/plan/typed-resume-token.md` (third
amendment, 2026-11-28T15:08:56Z)
Prior findings: r1 `2026-11-28-typed-resume-token.md` (0 P0, 2 P1, 5 P2), r2
`2026-11-28-typed-resume-token-r2.md` (0 P0, 1 P1, 1 P2).
Pass: independent council reviewer (third pass); not the builder. No plan,
spec, intent or `REVIEW.md` edits; no commit or push.

## Result: no findings

Both r2 findings are CLOSED, the previously closed F1–F6 remain closed, no new
contradiction was introduced, and both machine gates are green. **The build gate
is clear**: G0 (`plan:70-75`) is satisfied at the plan level, there is no open
P0 or P1, and T1 may begin. This clearance does not authorize a commit or push
(`plan:6-8,301-302`); device and runtime gates (R12/A4–A6) remain unproven until
T8 actually runs them.

## Machine gates (re-run on the third amendment)

- `bash artifact-chain/evals/check-chain.sh artifact-chain` →
  `check-chain: OK — no orphan requirements or tasks.` `EXIT=0`.
- sovereign-chain MCP `chain_check` → `{"ok":true,"passed":true,"findings":[],"notes":[],"note":"test/device-check traceability is a review-gate item; it is not machine-checked."}`

G0 is retained and updated to the r3 findings path (`plan:70-75`), not removed.
The R-trace (`plan:287-289`) is unchanged and complete. `git status --short`
still shows the two Dice-pit files modified only, untouched by any task or by
this pass; the boundary note and commit gate remain (`plan:38-41,301-302`).

## Closure evidence

**N1 (P1, timeout error discarding its own `end`) — CLOSED.**
- `plan:87-89` — T1 defines `ResumeError.code` as
  `Literal["timeout", "invalid_resume"]` with the invariant "timeout is always
  followed by `end`, `invalid_resume` never is. The client branches on this
  field."
- `plan:147-153` — T3 emits `resume_error(code="timeout")` then `end` with the
  deterministic no-choice state on timeout; on replay, TTL, campaign/kind
  mismatch, unknown kind, bad payload or auth failure it emits
  `resume_error(code="invalid_resume")` only and leaves state unchanged. The
  two codes are stated to be the client's authority on whether `end` follows.
- `plan:221-228` — T5 branches on `event.code`: `"timeout"` keeps the socket
  open, clears `pendingProcessor`, keeps `isBusy = true`, sets no terminal error,
  and lets the following `end` apply the fallback state and clear busy;
  `"invalid_resume"` (plus absent/unknown code) clears pending and busy, shows
  `UiText.Message`, calls `GmResumeSink.close(...)`, and refreshes campaign
  state.
- The blanket false sentence "No `end` follows a rejected resume" is gone; the
  only remaining instance is correctly qualified to the invalid-resume branch
  (`plan:227`: "No `end` follows **this branch**").
- Hermetic tests for both sequences: hub `plan:159-161` (timeout →
  `resume_error(code="timeout")` → `end` vs validation →
  `resume_error(code="invalid_resume")`, no `end`); client `plan:229-232`
  (timeout followed by `end` with no socket close; validation error with a
  recorded `close(...)` call and no `end`).

**N2 (P2, missing sink close API / competing opt-in flags) — CLOSED.**
- `plan:183-187` — `GmResumeSink` now declares `close(code: Int = 1000, reason:
  String = "resume rejected")` alongside `sendResume(...)`; both are implemented
  on `HubWebSocketClient` via its existing `send(text)` and `close(code, reason)`
  (`HubWebSocketClient.kt:221,226`).
- `plan:186-187` — "There is no `resumeEnabled` property —
  `GmProcessorStreamSource` is the single opt-in authority." Grep confirms
  `resumeEnabled` now appears only in that negation and in the disposition
  summary (`plan:65`), never as a live flag.
- Fake-sink test asserting the close call: `plan:229-231` ("validation error with
  a recorded `close(...)` call and no `end`").
- T5's remaining extra condition (non-null sink **and** `streamClient is
  GmProcessorStreamSource`, `plan:215-216`) is a capability prerequisite, not a
  competing authority: without a sink the client cannot submit a resume, so
  opting in would recreate the hang. No contradiction with `plan:187`.

## New-contradiction checks (all clean)

- T4's `StreamEvent.code` (`plan:177-178`) is a lowercase key needing no
  `@SerialName`; it matches the `code` in the hub's `ResumeError` (T1) and the
  emitted frames (T3). T3's `StreamEvent` extension list (`plan:138-139`) omits
  `code`, but T1's dedicated `ResumeError` model carries it and the T3 hermetic
  test (`plan:159-161`) asserts it on the wire, so a missing key fails a test
  rather than silently shipping. No finding.
- Risk section's new timeout bullet (`plan:322-324`) matches T1/T3/T5 exactly.
- All new code files still require the full four-line Genesis header
  (`plan:81-82,170-171`); no new file was added by this amendment.
- `GmStreamSource` remains a `fun interface` with one method
  (`plan:188-193` explicitly forbids adding a method); the marker interface
  `GmProcessorStreamSource : GmStreamSource` plus a class overload remains legal
  Kotlin, and existing lambda tests still compile (`plan:199-200`).
- `shared/openapi.yaml` is still explicitly excluded (`plan:255,266-267`).

---
Author: opencode (independent council reviewer, r3 pass)
Model: opencode/hy4-flash-free
Timestamp: 2026-11-28T15:11:19Z
