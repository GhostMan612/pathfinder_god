# Spec: hub-ollama-host-idle-window

Status: APPROVED at the Design gate on 2026-11-28 (D-0007), with D1–D5 taking their recorded defaults. Approval authorizes the plan stage only; do not build until a plan is drafted and reviewed.
Intent: `artifact-chain/intent/hub-ollama-host-idle-window.md` (ACCEPTED at the Plan gate, D-0006). If the intent and this spec disagree, the intent wins and this spec is revised.
Source evidence: `hub/app/config.py:49` (`ollama_host` default `http://127.0.0.1:11450`), `:53` (`ollama_timeout_s = 600.0`), `:71` (`model_chat = "qwen2.5:3b"`); `git check-ignore -v hub/.env` → `.gitignore:23:.env` (the local file with `PFGOD_OLLAMA_HOST=http://127.0.0.1:11434` is **not** tracked); `curl.exe` to `11434/api/tags` failed (`000`) while `11450/api/tags` returned 200 with `phi4-mini`, `qwen2.5:3b`, `qwen2.5-coder:1.5b`. `spoke_kt/.../HubTlsClient.kt:30-35` (`READ_SECONDS = 60`, `WS_PING_SECONDS = 15`), `:85-101` (`createOkHttpClient` used for both REST and WS via `HubApiFactory.okHttpClient`). `spoke_kt/.../GmChatViewModel.kt` (opted-in incomplete stream sets `gm_chat_failed`). `hub/app/agents/solo_loop.py` (turn narration chunks are emitted only after deterministic resolution and the LLM outcome complete). BLU B160V smoke evidence in `VERIFY.md` and `artifact-chain/plan/typed-resume-token.md`.

## What this spec defines

Endpoint/config hygiene for the local Hub plus a liveness signal for long GM turns, so a slow local model cannot masquerade as an unreachable Hub. In scope: the canonical Ollama endpoint and documentation, an additive WS `status` frame, Spoke handling of that frame, distinct failure wording after a status is seen, and a BLU B160V smoke reaching a final `end`. Out of scope: dice/HP rules, the typed processor/token protocol, Room, the REST contract, and any cloud tier.

## Current behavior

- Verified in code: `Settings.ollama_host` already defaults to `http://127.0.0.1:11450`. A gitignored `hub/.env` overrides it to `11434` on this laptop; the daemon actually listens on `11450`.
- Verified in code: `SoloLoop._take_turn_locked` emits `start`, deterministic frames, then calls the LLM for a structured outcome and narration before emitting `end`. Silence between frames can therefore exceed the client read timeout.
- Verified in code: the Spoke's OkHttp client uses a 60-second read timeout and a 15-second WebSocket ping; the same client serves REST and WS.
- Verified on device: typed pause/resume worked (modal → `Stealth DC 15` → Turn 3, d20 total 5) with zero app exceptions, but no final `end` arrived within the client window.
- Not verified: that the 60-second read timeout is the actual cause of the missing `end`; the Hub's LLM path may simply have been slower than the smoke's observation window. The spec requires this to be determined before R6 is built.

## Requirements

R1. The canonical Hub→Ollama endpoint is `http://127.0.0.1:11450`, matching the existing `config.py` default. On this laptop the gitignored `hub/.env` override is corrected to that value (or removed). No tracked config default changes.
R2. Docs describe one authoritative endpoint for the Ollama daemon and the Hub's client address, including the precedence rule that environment variables override `.env`. `AGENTS.md`, `docs/setup-hub-windows.md`, and `hub/README.md` are checked for contradictions; stale "Ollama listens on 11434" wording is reconciled with the observed daemon.
R3. A hermetic test proves `Settings.ollama_host == "http://127.0.0.1:11450"` by default and that an environment override wins over a stale `.env` value. No live Ollama is contacted.
R4. The Solo turn path emits an additive frame `{"type": "status", "stage": "narrating"}` immediately before the LLM narration/outcome phase, on both opted-in and non-opted-in turns. Old clients that ignore unknown frame types keep working; `shared/openapi.yaml` is unchanged.
R5. `GmChatViewModel` treats `status` as a liveness signal: it keeps `isBusy = true`, surfaces a distinct "GM is thinking" state, and does not raise `gm_chat_failed` merely because a frame has not arrived yet.
R6. If a socket closes after a `status` frame but before `end`, the client shows a distinct "GM stopped responding" message rather than the generic unreachable-Hub error. If it closes before any `status`, today's message remains.
R7. Only if evidence shows the 60-second read timeout — not slow generation — causes the dropped socket, create a dedicated WS OkHttp client with a longer read timeout while leaving the REST client at 60 seconds. This requirement is conditional and must be justified by a recorded measurement before implementation.
R8. Hermetic WS tests prove: status → end after a simulated slow LLM; status → socket drop produces the distinct message; drop before status produces the generic message; an old-style frame stream without `status` is unchanged.
R9. A BLU B160V smoke repeats the typed `skill_check` pause/resume and observes the final `end` with the deterministic result and zero exceptions. If the installed model remains too slow, use an already-installed small model for the smoke and record that choice; do not change the default model.
R10. Verification: hub pytest green, Spoke unit tests green, `assembleDebug` green, chain check green, and results recorded in `VERIFY.md`. All tests hermetic; no live Ollama in the suite.

## Decisions required (Design gate)

D1. Endpoint fix location. Options: (a) correct the gitignored local `.env` and reconcile docs, no tracked default change; (b) change `config.py` default; (c) add a startup check that rewrites `.env`. Recommendation: (a) — the default is already right. Default if deferred: (a).
D2. Slow-turn signal. Options: (a) additive `status` frame before narration; (b) no frame, only docs; (c) reuse an existing frame type with a new field. Recommendation: (a). Default if deferred: (a).
D3. WS read timeout. Options: (a) keep 60s unless measured otherwise; (b) raise it immediately to match `ollama_timeout_s`; (c) disable read timeout. Recommendation: (a) with R7 as a measured, conditional follow-up. Default if deferred: (a).
D4. Failure wording after status. Options: (a) distinct "GM stopped responding"; (b) keep generic message. Recommendation: (a). Default if deferred: (a).
D5. Smoke model. Options: (a) whatever is installed, record it; (b) change the default chat model. Recommendation: (a). Default if deferred: (a).

## Acceptance criteria

A1. Intent accepted (D-0006) before this spec is approved.
A2. Spec approved by Glenn; D1–D5 confirmed or explicitly deferred with recorded defaults.
A3. `hub/.env` on this laptop no longer overrides 11450 with 11434; `curl.exe http://127.0.0.1:11450/api/tags` returns 200 with the configured model present.
A4. Hermetic test proves default endpoint and env-over-`.env` precedence; hub suite passes with 0 failures and no live Ollama.
A5. Hermetic WS tests prove R4–R8, including old-client compatibility.
A6. Spoke unit tests and `assembleDebug` pass.
A7. On BLU B160V the typed pause/resume reaches a final `end` with the deterministic result and zero exceptions in logcat.
A8. `shared/openapi.yaml` is byte-identical; `git status --short` shows only intended files; no commit or push without Glenn's explicit approval.

## Risks

- **Env precedence surprise** — `.env` is gitignored, so a fresh checkout cannot be fixed by a commit; mitigated by doc precedence rule and A3 check.
- **Status frame is cosmetic if generation still exceeds the socket window** — mitigated by measuring before R7 and by keeping the read timeout unchanged by default.
- **Unknown frame type breaks an old client** — the typed-resume-token chain already established that `GmChatViewModel` ignores unknown types; test R8 proves it.
- **Changing WS timeout masks a dead hub** — mitigated by D3 default (no change) and by requiring a recorded measurement.
- **Device flakiness from LAN/API-key config** — earlier smoke showed `GET /campaign/1/state` 401 while WS auth passed; record auth state in the smoke evidence.

## Explicitly not changed

`hub/app/db/schema.sql`, `hub/app/db/repository.py`, `hub/app/db/repos/*`, `hub/scripts/*`, `data/*`, Room versions, the bundled rules asset, the Filament pit, dice/HP resolution, the processor schemas and token lifecycle, 4-tab navigation, homebrew UI, release builds, default chat model, and `shared/openapi.yaml` REST paths.

---
Author: opencode
Model: opencode/hy4-flash-free
Timestamp: 2026-11-28T16:32:19Z
