# Intent: typed-resume-token

Status: ACCEPTED at the Plan gate on 2026-11-28 (D-0004). Acceptance authorizes the spec stage only, not implementation.
Origin: Glenn, 2026-11-28, after the Everweave / Space Grunts comparison: "Typed processorState Resume-Token Protocol ... Adopt the same state contract on your FastAPI /ask + /stream WebSocket loop so local phi4-mini / Ollama GM turns can pause cleanly for a Kotlin skill-check modal, spell-slot selector, or inventory pick." Follow-up choice: "Typed resume-token WO (Recommended)" — draft intent/spec, no code until approved.
Source evidence: `hub/app/api/ask.py` (`StreamEvent` types `start | chunk | encounter_stage | end | error`, WS `/stream`); `hub/app/agents/solo_loop.py` (`emit` dict frames `start`/`dice`/`hp`/`narration`/`end`); `spoke_kt/.../ui/viewmodel/GmChatViewModel.kt` (switch on `event.type` for `dice`, `hp`, `narration`/`chunk`); `spoke_kt/.../ui/loot/GmChatScreen.kt`; `shared/openapi.yaml` is REST-only, WS frames documented in `docs/api.md`; house rule that dice/HP resolve deterministically in hub and the LLM only narrates/proposes.

## Title

Let a Hub GM turn pause on a typed, structured request (skill check, spell slot, inventory pick), open a Compose modal in the Spoke, and resume deterministically from a single-use token — no free-text choice parsing.

## Problems

1. The `/stream` contract has no pause state. Today the WS emits `start`, `dice`, `hp`, narration chunks and `end`; there is no frame that asks the client for structured input, so the GM cannot pause a turn for a player decision.
2. The Spoke GM chat renders dice/HP/narration but has no skill-check, spell-slot or inventory modal. Choices that need player input have nowhere to live except free text.
3. Free-text choices would force the local model to parse UI replies back into game state, violating the deterministic-resolution invariant (dice/HP must be computed in seeded hub code, not inferred by the LLM).
4. The current frame union cannot express "turn suspended awaiting resume"; adding an unknown frame type is safe for old clients only if they ignore it, which is not yet a stated contract.

## Proposed outcomes

- A GM turn can pause, present a typed choice card on the phone, and resume from the submitted structured JSON with the same deterministic final state as an uninterrupted turn with the same seed.
- Choice payloads are validated against declared kinds and campaign/turn bindings; replayed or stale tokens fail closed.
- Existing REST turns and existing Spoke builds keep working unchanged; new frame types are additive.
- Device QA on the BLU B160V proves the modal → submit → resume round trip offline over LAN with zero exceptions.

## Affected users

- Solo player on Android (BLU B160V / Moto G 2025) using the God tab's GM chat over LAN to the laptop Hub.
- Hub maintainer adding GM tools; test suite and docs owner.
- Not affected: players using only Dice/Hero/Rules tabs, or REST-only clients.

## Constraints

- Hub and Spoke must remain offline-first local-only; no cloud service, no new Gradle/pip dependencies.
- Deterministic resolution order stays authoritative: the LLM never recomputes dice or HP.
- `shared/openapi.yaml` remains the REST contract; WS frames are documented in `docs/api.md` and must stay backward-compatible (unknown frame types ignored by old clients).
- Room versions, the bundled rules DB, `hub/app/db/schema.sql`, `hub/app/db/repository.py`, `hub/app/db/homebrew_repo.py`, and the 3D pit are out of scope.
- No commit or push without Glenn's explicit authorization; per COUNCIL, no merge authority is delegated to the builder.
- Real-device behavior cannot be proven from the workstation alone; device evidence must be captured with `adb` and pasted into the handoff.

## Open questions

1. Which processors ship first? Recommended: `skill_check` (attribute + DC picker), `spell_slot` (rank/slot selector), `inventory_pick` (item choice). Deferred default: exactly these three; no arbitrary client-defined schemas.
2. Token lifecycle: single-use, bound to `campaign_id` + `turn_num` + `resume_kind`, TTL 5 minutes, replay returns a typed error frame. Deferred default: those values.
3. Frame naming: additive `processor_state`, `resume`, `resume_error` types on the existing `StreamEvent` union versus a separate WS path. Recommended: additive union.
4. How does the GM *request* a pause? Recommended: hub converts a declared structured action into the frame before narration; the LLM never invents a schema. Deferred default: hub-owned declaration only.
5. Should REST `/ask` gain a parallel resume endpoint? Recommended: no — WS only for v1.
6. Auth: resume must re-run the same WS auth and campaign binding check as the original turn. Non-negotiable.
7. Hermetic tests: a fake embedder/LLM and an in-process WS client must prove parity without live Ollama. Non-negotiable.

## Non-goals

- No change to dice math, crit rules, HP/condition resolution, or the 3D Filament pit.
- No new database tables or Room migrations; tokens are in-memory for one turn.
- No free-text choice parsing and no LLM-generated UI schemas.
- No changeto the 4-tab navigation, Home dashboard, or homebrew overlay UI.
- No release build, APK commit, or push to `main`.

## Reversals

After the first spec commit, any edit to this intent is a reversal. Append a dated entry to `decisions/DECISIONS.md` (author, model, timestamp, reason, what it supersedes); never rewrite this file's decided lines.

## Acceptance (intent gate)

Glenn accepts or rejects this intent. Acceptance triggers the spec stage only; it does not authorize implementation. Acceptance criteria for the gate: the three first processors and the token defaults above are confirmed or explicitly deferred with recorded reasons, and the "no free-text parsing" invariant is preserved.

---
Author: opencode
Model: opencode/hy4-flash-free
Timestamp: 2026-11-28T14:50:53Z
