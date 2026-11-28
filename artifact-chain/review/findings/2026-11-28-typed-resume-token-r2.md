# Re-review findings (r2) — plan: typed-resume-token

Date: 2026-11-28
Artifact under review: amended `artifact-chain/plan/typed-resume-token.md`
(2026-11-28T15:06:12Z)
Prior findings: `artifact-chain/review/findings/2026-11-28-typed-resume-token.md`
(0 P0, 2 P1, 5 P2).
Pass: independent council reviewer, second pass; not the builder. No plan,
spec, intent or REVIEW.md edits; no commit or push.

## Machine gates (re-run on the amended plan)

- `bash artifact-chain/evals/check-chain.sh artifact-chain` →
  `check-chain: OK — no orphan requirements or tasks.` `EXIT=0`.
- sovereign-chain MCP `chain_check` → `{"ok":true,"passed":true,"findings":[],"notes":[],"note":"test/device-check traceability is a review-gate item; it is not machine-checked."}`

Both green. G0 is retained and updated to the r2 path (`plan:65-70`), not
removed. R-trace unchanged and complete (`plan:266-268`). Boundary note still
present (`plan:38-41,280-281`); `git status --short` still shows the two Dice-pit
files modified only (`DiceScreen.kt`, `FilamentPit.kt`), untouched by this pass.

## Closure disposition

**F1 (P1, opt-in flag absent from Kotlin wire) — CLOSED.**
Evidence: T4 `plan:161-164` adds `@SerialName("schema_version")`,
`@SerialName("resume_token")`, `@SerialName("resume_kind")` to `StreamEvent`
(`payload` is already lowercase) and `plan:168` adds
`@SerialName("supports_processors") val supportsProcessors: Boolean = false` to
`StreamTurnRequest`; `plan:166-167` states the rule explicitly. Opt-in mechanism
is concrete: `plan:173-178` defines `GmProcessorStreamSource : GmStreamSource`
plus a `streamTurn(..., supportsProcessors: Boolean)` overload on
`HubWebSocketClient`, explicitly forbids adding a method to the `fun interface`
`GmStreamSource`, and gives the exact ViewModel condition (non-null resume sink
**and** `streamClient is GmProcessorStreamSource`). T5 `plan:189-192` names the
construction site (`rememberGmChatViewModel` at
`spoke_kt/.../ui/loot/GmChatScreen.kt:79-90`; currently `HubWebSocketClient()` is
passed only as `streamClient` at line 85, so the amendment correctly requires
one shared instance for both arguments). T4 `plan:184-185` keeps the lambda-based
`GmChatViewModelTest` compiling; adding a plain marker interface that extends a
`fun interface` and an overload on the implementing class is legal Kotlin and
does not change `GmStreamSource`'s single abstract method. Hermetic wire test
required at `plan:179-183`.

**F2 (P1, "no inventory table" false) — CLOSED.**
Evidence: T1 `plan:83-90` names `repo.get_items(campaign_id)` as primary for
`inventory_pick`, `stats_json["equipment"]` secondary, and `repo.get_party()` +
documented constants only for `skill_check`/`spell_slot` (no slot table); risk
section `plan:301-305` repeats the corrected premise. Both tests are specified
at `plan:96-99` (item inserted into `items` appears in a declaration; no
equipment falls back to documented constants).

**F2a (P2, competing timers) — CLOSED.**
Evidence: T2 `plan:116-121` and T3 `plan:134-143` designate one authoritative
`RESUME_WAIT_SECONDS = 290` in T3's `asyncio.wait_for`, forbid a second timer in
the pause callback, state it is shorter than the 300s token TTL so the wait
fires first, and give the exact timeout order: `resume_error` then `end` with the
deterministic no-choice state (validation failures: `resume_error` only, state
unchanged). Risk `plan:298-300` and docs task `plan:238` agree.

**F3 (P2, fallback race before `processor_state`) — CLOSED.**
Evidence: T5 `plan:200-205` records `processorsEnabled` for the turn and keys the
fallback guard on the opt-in sent with the turn so the guard does not depend on
`processor_state` arriving; explicit pre-`processor_state` drop case and
`api.takeSoloTurn` skip. Test required at `plan:209-211`; risk `plan:295-297`.

**F4 (P2, `resume_error` cleanup) — CLOSED as stated.**
Evidence: T5 `plan:206-208` clears `pendingProcessor` and `isBusy`, shows
`UiText.Message`, and closes the socket. (The mechanism and its interaction
with the timeout frame order are new findings below, N1/N2 — the textual
F4 closure itself is present.)

**F5 (P2, Genesis header wording) — CLOSED.**
Evidence: T1 `plan:75-77` and T4 `plan:157-159` require the full four-line
`RULES.md:131-138` header on both new hub files and the new Kotlin test file;
the existing Kotlin header is preserved verbatim. No other task creates a code
file.

**F6 (P2, stale "observer sink" docs) — CLOSED.**
Evidence: T7 `plan:240-243` explicitly says "Revise, not merely append", names
`docs/api.md:165,178` ("Send one JSON frame"/"Send one turn frame") and
`docs/api.md:201-203` ("observer sink"), and states the replacement content;
Done criterion `plan:244` requires the revised paragraphs to match.

## New findings introduced by the amendment

### N1 — P1 — Timeout `resume_error` contradicts T5's "no `end` follows" rule and its socket close discards the timeout `end`

T2/T3 now specify that a **timeout** emits `resume_error` **followed by `end`**
carrying the deterministic final state (`plan:119-121`, `plan:140-142`). T5
still says "No `end` follows a rejected resume" and closes the socket on
**every** `resume_error` (`plan:206-208`). Those two statements cannot both hold.
If the client closes the socket on the timeout's `resume_error`, the following
`end` is never delivered, so the deterministic final state is never applied to
the UI; the user sees an error and an apparently incomplete turn even though
the hub persisted the fallback result. This is a failure-behavior regression in
the path the spec added to prevent a stuck turn (spec Risks line 57).

Closure: split `resume_error` by cause. On timeout (and any error followed by
`end`) do **not** close the socket — let `end` arrive and apply the final state;
on validation/replay/TTL/campaign/kind/auth rejection (no `end`) clear
pending+busy, show the message and close explicitly (or explicitly refresh
campaign state after closing). Delete or qualify the false "No `end` follows a
rejected resume" sentence. Add a hermetic test asserting both frame sequences
and the client's handling of each.

### N2 — P2 — No close API on `GmResumeSink` for T5's "close the socket explicitly"

T4 (`plan:169-172`) defines `GmResumeSink` with `sendResume(...)` and
`val resumeEnabled: Boolean = false` only; no `close(...)`. `HubWebSocketClient`
does have `close(code, reason)` (`spoke_kt/.../HubWebSocketClient.kt:226`), but
the ViewModel's sink is typed `GmResumeSink?` (`plan:198`), so it cannot call it
without an unplanned cast. Separately, `resumeEnabled` is declared but never
used by the opt-in condition (`plan:200-201` uses the `is GmProcessorStreamSource`
check instead), leaving two competing flags with no stated authority.

Closure: add `close(...)` to `GmResumeSink` (implemented by `HubWebSocketClient`
via its existing method), state which of `resumeEnabled` vs
`GmProcessorStreamSource` is authoritative (or remove the unused property), and
add a fake-sink test that verifies the close call on validation errors.

## Gate statement

All seven original findings are closed and both machine gates are green, but N1
is a new open P1 failure-behavior contradiction. Under G0 (`plan:67-70`) and
REVIEW.md ("no open P0"; P1 blocks unless Glenn defers with a recorded reason),
the build gate is **not** clear until N1 is amended or explicitly deferred.

---
Author: opencode (independent council reviewer, r2 pass)
Model: opencode/hy4-flash-free
Timestamp: 2026-11-28T15:08:24Z
