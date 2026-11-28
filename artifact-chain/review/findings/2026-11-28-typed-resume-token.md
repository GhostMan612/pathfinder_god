# Review findings — plan: typed-resume-token

Date: 2026-11-28
Artifact under review: `artifact-chain/plan/typed-resume-token.md` (DRAFT,
2026-11-28T15:02:00Z)
Governing artifacts read in order: intent (ACCEPTED, D-0004) → spec (APPROVED,
D-0005) → plan → `artifact-chain/review/REVIEW.md` → DECISIONS.md D-0004/D-0005
→ `COUNCIL.md`.
Pass: independent council reviewer (different pass from the plan's builder).
Nothing under review was edited; no commit or push was made.

## Machine gate evidence (not a pass claimed from review)

- `bash artifact-chain/evals/check-chain.sh artifact-chain` →
  `check-chain: OK — no orphan requirements or tasks.` `EXIT=0`.
- sovereign-chain MCP `chain_check` →
  `{"ok":true,"passed":true,"findings":[],"notes":[],"note":"test/device-check traceability is a review-gate item; it is not machine-checked."}`

Both gates are green. This is necessary, not sufficient (COUNCIL.md §4;
REVIEW.md "Chain-consistency check passed").

## Confirmations requested by the builder

1. **Plan-level decision P1 (supports_processors opt-in) — CONFIRMED as
   necessary.** Evidence: `spoke_kt/.../ui/viewmodel/GmChatViewModel.kt:169-231`
   `when (event.type)` has no `else` branch, unknown types are silently ignored,
   and there is no client-side timeout; if the hub keeps the socket open after a
   pause (plan T3, line 102), `collect` never completes, `completed` stays
   `false`, and `isBusy` stays `true` forever. With an API key configured the
   existing fallback (`GmChatViewModel.kt:233-251` → `api.takeSoloTurn`) would
   additionally resolve a *fresh* turn on a socket failure while paused. An
   opt-in flag that suppresses pauses for old frames is therefore the correct
   R10 mechanism. **However, the plan does not carry the flag onto the wire on
   the Kotlin side — see F1.**
2. **Device smoke claim** (`docs/api.md:201-205`) and REST contract scope are
   consistent with the plan: `shared/openapi.yaml` contains only `/ask` (line 7),
   no `/stream` path, so T7's "do not change it" is correct.
3. **Boundary note honored.** `git status --short` on `main@ca71121` shows both
   uncommitted Dice-pit files modified
   (`spoke_kt/.../ui/dice/DiceScreen.kt`, `spoke_kt/.../ui/pit/FilamentPit.kt`).
   No plan task names either file; the commit gate (plan lines 208-209) excludes
   them. No finding.
4. **Path verification.** Every existing path named in the plan exists. The two
   NEW files (`hub/app/agents/processors.py`, `hub/tests/test_resume_token.py`)
   are correctly marked NEW. The spec's stale `hub/app/agents/orchestrator.py`
   is correctly called out as a typo (the real file is
   `hub/app/llm/orchestrator.py`; `ask.py:22` imports `app.llm.orchestrator`).
5. **Test-count statement accurate.** `C:\venv-hub\venv\Scripts\python.exe -m
   pytest tests/ --collect-only -q` from `C:\pathfinder_god\hub` →
   `635 tests collected in 34.79s` (plan line 183 says "635+"). No finding.
6. **`GmStreamSource` stays a fun interface.** `HubWebSocketClient.kt:67-75`
   declares a single method `streamTurn(url, campaignId, action, actor, seed)`;
   plan T4 explicitly forbids adding a method and T5 uses a separate
   `GmResumeSink?`. Correct.

## Findings

### F1 — P1 — `supports_processors` opt-in has no specified path to the Kotlin wire frame

The hub side is planned (T3 adds `supports_processors: bool = False` to
`SoloTurnStreamRequest`, plan line 96) and T5 says "Send `supports_processors =
true` in the initial turn request only when the injected resume sink is present"
(plan line 142-143). No task, however, adds that field to the Kotlin frame that
actually sends the turn request, and no mechanism is described for the ViewModel
to set it without widening the `GmStreamSource` fun interface.

Evidence:
- `spoke_kt/.../data/network/HubWebSocketClient.kt:40-46` — `StreamTurnRequest`
  has only `type`, `campaign_id`, `action`, `actor`, `seed`; no
  `supports_processors`. T4's bullet list (plan lines 116-127) adds fields to
  `StreamEvent`, `StreamResumeRequest` and `GmResumeSink` but never mentions
  `StreamTurnRequest`.
- `HubWebSocketClient.kt:67-75` — `GmStreamSource` is a `fun interface` with one
  method; `GmChatViewModel.kt:163-169` calls that method with five arguments, so
  the ViewModel has no channel to pass a flag.
- `GmChatViewModel.kt:82-88` — constructor takes `streamClient: GmStreamSource`;
  T5's `GmResumeSink? = null` is a *separate* injected object. If the flag is set
  inside `HubWebSocketClient` (which always implements the sink), a ViewModel
  constructed with a null sink would still opt in, the hub would pause, and the
  client could not answer — the exact hang P1 exists to prevent.
- Field-name parity is also unspecified: hub fields are snake_case
  (`schema_version`, `resume_token`, `resume_kind`); the Kotlin model uses
  `@SerialName` for every snake_case key (`HubWebSocketClient.kt:42,57-63`). A
  plain Kotlin property named `schemaVersion` would not deserialize the hub's
  frame.

Closure: amend T4 to state (a) `StreamTurnRequest` gains
`@SerialName("supports_processors") val supportsProcessors: Boolean = false`,
and the same `@SerialName` treatment for the three new `StreamEvent` fields;
(b) the exact mechanism that lets the ViewModel set the flag only when its
resume sink is present (e.g. a non-fun-interface overload/property on
`HubWebSocketClient`, or an explicit opt-in property on the injected sink) while
keeping the existing lambda-based `GmStreamSource` tests compiling unchanged.
Add a serialization test asserting the literal snake_case keys on the wire and a
hermetic test proving a resume frame is accepted only when the turn frame
carried `supports_processors: true`.

### F2 — P1 — "no dedicated inventory table" premise is false; T1 omits the authoritative `items` source

The plan's risk note says "No authoritative spell-slot or inventory table —
`repo.get_party()` plus `stats_json` is the only hub-side source" (lines 227-230)
and T1 declares that "Declarations come from hub state only: party rows via
`repo.get_party()` plus the deterministic constants in `solo_loop.py`" (lines
57-58). The spell-slot half is correct; the inventory half is not.

Evidence:
- `hub/app/db/schema.sql:87-100` defines `CREATE TABLE IF NOT EXISTS items`
  (`name`, `type`, `traits_json`, `holder_id`, `location_id`).
- `hub/app/db/repos/world_repo.py:373-394` exposes `get_items(campaign_id,
  location_id=None)`, and `hub/app/db/repository.py:16,20` mixes `WorldRepo` into
  the `CampaignRepository` facade, so `repo.get_items()` is available to T1.
- `hub/app/agents/solo_loop.py:1575-1600` (`_party_has_item`) already uses
  `self.repo.get_items(campaign_id)` as the hub's authoritative party-inventory
  check, with `stats_json["equipment"]` (`solo_loop.py:1594`) as a secondary
  source.
- `party_repo.py:86-92` only returns the `stats_json` column ("Full character
  sheet JSON", `schema.sql:143`); it contains no spell-slot structure. A grep
  for `spell_slots|spell_slot` across `hub/app/db` finds nothing (only an
  unrelated `class_spell:*` trait in `homebrew_repo.py:350`), so the spell-slot
  fallback to documented constants is justified.

As written, `inventory_pick` options would be built from sheet equipment plus
house constants and would ignore real campaign items — the player could not
pick an item the hub itself considers in the party's possession. This is more
than the "invented game data" hardening the plan anticipated.

Closure: correct both plan lines 57-58 and 227-230 to name `repo.get_items()` as
the primary inventory source (with `stats_json["equipment"]` secondary) and keep
deterministic constants only for `spell_slot`; add a T1 test showing an
`inventory_pick` declaration includes an item inserted into the `items` table,
plus a test that a sheet with no equipment falls back to documented constants
rather than invented ones.

### F2a — P2 — Timer ownership and timeout value are unspecified; `resume_error` terminal order undefined

Spec Risks (line 57) requires "a hub-side timeout that closes the suspended turn
with `resume_error` and falls back to the deterministic resolver". Plan T2
(lines 82-84) puts that timeout in `take_turn` to protect
`_campaign_turn_lock` (`solo_loop.py:111-119,672`); plan T3 (line 99) separately
awaits the resume frame under `asyncio.wait_for`. The plan never gives a numeric
value, says which of the two timers wins, or states the frame order after a
timeout (`resume_error` then `end`? does `end` carry the fallback state?).
Interaction with the 300 s token TTL (T1 line 61) is also unstated.

Closure: name one authoritative timeout (seconds), where it is enforced, how it
relates to the 300 s TTL, and the exact terminal sequence (which frames, in what
order, with what final state). Add a hermetic test that fails without the
timeout and asserts the emitted frames on timeout.

### F3 — P2 — REST-fallback guard has a race window before `pendingProcessor` is set

T5 guards the fallback with `when (pendingProcessor != null)` (plan lines
139-141). The hub raises the pause after `start` is emitted and `turn_num`
reserved (T2 lines 76-78; `solo_loop.py:690-702`), so the socket can drop after
the hub has decided to pause but before the `processor_state` frame reaches the
client. In that window `pendingProcessor == null`, and the existing catch path
`GmChatViewModel.kt:229-251` calls `api.takeSoloTurn`, reserving a new turn
number. Without an explicit seed `turn_seed` is
`crc32(f"{campaign_id}:{turn_num}")` (`solo_loop.py:656-661`), so the fresh turn
resolves differently — a parity break (R8).

Closure: key the fallback guard on the opt-in itself (a turn-frame flag set when
the request was sent with `supports_processors = true`), not only on
`pendingProcessor`, or make the hub acknowledge the opt-in before it may pause;
add a hermetic test that drops the socket between `start` and `processor_state`
and asserts no `takeSoloTurn` call.

### F4 — P2 — `resume_error` does not state pending-state/busy cleanup

T5 says "Handle `resume_error` as `UiText.Message`" and "clears pending state on
`end`" (lines 134-142). A rejected resume emits `resume_error` and leaves state
unchanged (R7), so no `end` follows; the plan does not say whether
`pendingProcessor` and `isBusy` are cleared on this path. If they are not, the
modal stays open and the chat remains busy after a replay or kind mismatch.

Closure: specify that `resume_error` clears `pendingProcessor` and `isBusy`,
shows the message, and leaves the socket usable or closes it explicitly; add a
fake-sink test for replay/mismatch error handling that asserts those flags.

### F5 — P2 — Genesis header wording conflicts with RULES.md

T1 requires "the two-line Sovereign DNA header" (plan lines 49-50) for the two
new `.py` files, and T4 notes "Carries the DNA header (already present —
preserve it)". `RULES.md:131-138` mandates the full four-line block (delimiters
plus two lines, `#` for Python). New files written to the plan's wording would
fail the rules audit.

Closure: change the plan to require the full header from `RULES.md` on all new
`.py`/`.kt` files, including the new Kotlin serialization test in T4.

### F6 — P2 — T7 must revise, not only append, the "observer sink" wording

`docs/api.md:201-203` currently says "the socket is an observer sink, so a
dropped client does not abort or partially apply the turn." That stops being
true once a turn can be held open awaiting a resume. T7 (lines 170-175) only
says to *add a subsection*; its Done criterion is "docs match implemented frames
exactly", but the stale sentence would remain.

Closure: add an explicit T7 instruction to amend the "observer sink" paragraph
to describe pause/resume, the opt-in flag, and the timeout/fallback behavior,
and to record the two-frame exchange (turn frame then `resume`) rather than
"Send one JSON frame" (`docs/api.md:165,178`) for opted-in clients.

## Merge threshold statement

No open P0; machine gates green. Two P1 findings (F1, F2) are open and block the
build gate under REVIEW.md ("P1 — fix before merge unless explicitly deferred")
until the builder amends the plan or Glenn records a dated deferral with a
reason in DECISIONS.md. Passes completed in order: spec trace → safety →
boundary → failure behavior → docs. The device gate (A6/R12) remains unproven
by design and cannot be satisfied by this review.

---
Author: opencode (independent council reviewer pass)
Model: opencode/hy4-flash-free
Timestamp: 2026-11-28T15:04:13Z
