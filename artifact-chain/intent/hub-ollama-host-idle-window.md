# Intent: hub-ollama-host-idle-window

Status: ACCEPTED at the Plan gate on 2026-11-28 (D-0006). Acceptance authorizes the spec stage only, not implementation.
Origin: Glenn, 2026-11-28, accepting the typed-resume-token follow-up after the BLU B160V device smoke: "yes" to filing a follow-up intent for the Hub Ollama host mismatch / client idle-window issue.
Source evidence: `hub/app/config.py:49` already defaults `ollama_host` to `http://127.0.0.1:11450`; `hub/.env` is **gitignored** (`.gitignore:23`) and its local `PFGOD_OLLAMA_HOST=http://127.0.0.1:11434` is a stale per-machine override. `curl.exe` to `127.0.0.1:11434/api/tags` returned connection failure (`000`) while `127.0.0.1:11450/api/tags` returned `200` with `phi4-mini`, `qwen2.5:3b`, `qwen2.5-coder:1.5b` present. The Hub log for the first device run showed repeated `Ollama generate failed: All connection attempts failed` and `Ollama chat failed`, then fallback to raw excerpts. On-device (BLU B160V `7040016025040287`), the typed pause/resume worked: modal raised, `Stealth DC 15` submitted, turn resumed with Turn 3 and a d20 total of 5, zero app exceptions in logcat, but no final `end` frame arrived within the client idle window. Hermetic WS tests for the same protocol pass. `VERIFY.md` and `artifact-chain/plan/typed-resume-token.md` record the exact commands and results.

## Title

Make the local Hub's model endpoint correct by default and keep a GM turn's WebSocket alive (or fail legibly) while a slow local model narrates, so an Android client sees a deterministic final state instead of "The Oracle is unreachable".

## Problems

1. A gitignored local `hub/.env` override points Ollama at `127.0.0.1:11434`, but the daemon on this laptop listens at `127.0.0.1:11450` (the value already in `config.py`). A Hub started on this machine therefore retries and falls back on every turn, adding seconds of silence.
2. During that silence the Spoke's WebSocket sees no frames long enough to close the stream. The ViewModel treats the incomplete stream as failure and shows `gm_chat_failed` even though the Hub persisted a valid deterministic turn.
3. Overriding the host and chat model for the smoke did not produce a final `end` within roughly a minute, so the device gate for typed resume remains unproven despite the protocol itself working on hardware.
4. There is no single documented, authoritative Ollama endpoint for the Hub lane — `AGENTS.md`, `hub/.env`, and the running daemon disagree.

## Proposed outcomes

- A fresh Hub started from the repo reaches the local model without retry noise; the documented endpoint matches the daemon.
- A slow narration no longer makes the Spoke show a false "unreachable" error: either frames keep flowing, or the client distinguishes a slow hub from a dead one.
- The BLU B160V smoke reaches a final `end` with the deterministic result after submitting a structured choice, with zero exceptions.
- Hermetic tests cover the slow-model path, so no live Ollama is needed to prove it.

## Affected users

- Solo player on Android using GM chat over LAN while the local model is generating.
- Hub maintainer starting the service on a fresh checkout.
- Not affected: REST-only clients, Dice/Hero/Rules/Campaign tabs, the 3D pit.

## Constraints

- Local-only, offline-first; no cloud tiers, no new dependencies.
- Dice, HP, conditions, seed derivation and the typed pause/resume contract are unchanged; this is transport/config hygiene only.
- `shared/openapi.yaml` remains byte-identical; WS frames stay additive.
- No commit or push without Glenn's explicit authorization; nothing merges to `main` without his say-so.
- Device behavior cannot be proven from the workstation; BLU B160V evidence must be captured with `adb` and pasted into `VERIFY.md`.

## Open questions

1. Which endpoint is canonical? Recommended: `127.0.0.1:11450` (the existing `config.py` default), with the local gitignored `.env` override corrected and docs stating precedence. Deferred default: that value.
2. Is the client-side cause an OkHttp idle timeout, or the hub emitting no frames while the LLM runs? Recommended: inspect the WebSocket's ping/timeout settings and add hub-side keepalive only if needed; do not guess. Deferred default: investigate both before changing either.
3. Should a slow hub show a distinct "GM is thinking" state instead of the generic failure? Recommended: yes, if it can be derived from an open socket; deferred default: keep the existing message until proven.
4. Should this change touch `hub/.env` (currently tracked) or only docs? Recommended: fix the tracked file and the docs together so they cannot drift again.

## Non-goals

- No change to dice/HP resolution, processor schemas, token lifecycle, or the Compose modal.
- No new Room version, DB migration, or rules asset change.
- No change to the 3D Filament pit, navigation, or homebrew UI.
- No release build, APK commit, or push to `main`.

## Reversals

After the first spec commit, any edit to this intent is a reversal: append a dated entry to `decisions/DECISIONS.md` (author, model, timestamp, reason, what it supersedes) and never rewrite the decided lines.

## Acceptance (intent gate)

Glenn accepts or rejects this intent. Acceptance triggers the spec stage only; it does not authorize implementation. The gate is satisfied when the canonical endpoint and the slow-model handling approach are confirmed or explicitly deferred with recorded defaults.

---
Author: opencode
Model: opencode/hy4-flash-free
Timestamp: 2026-11-28T16:25:32Z
