# Decision log

Append-only. New entries go at the end, in `D-####` order. Never edit,
reorder, or delete an existing entry — correct one by appending a new
entry that references it. Format and rules: `decisions/README.md`.
Template: `decisions/decision-template.md`.

## D-0001 — 2026-11-10 — Glenn

- **Artifact / gate:** COUNCIL.md (repo root), pilot install
- **Question:** Pilot the Sovereign Council chain in pathfinder_god?
- **Previous decision:** None — first decision.
- **New decision:** Yes. Install the council chain on branch `council-chain-pilot` off `main` at `33a969a`: `artifact-chain/` scaffold, `tools/chain-mcp/server.py` (byte-identical to the council reference), OpenCode MCP wiring in `.opencode/opencode.jsonc`, and `tools/chain-watcher.ps1` on the laptop. Local build only — nothing pushed, nothing merged.
- **Reason:** Pathfinder God is the active repo with the local-grunt OpenCode plugin already in place; the council design says the repo is the shared state between agents, and this pilot tests whether Muse and OpenCode can hand work back and forth through the chain instead of Glenn pasting reports between chats.
- **Supersedes:** none.
- **Signature:** Glenn / unknown / 2026-11-10T23:17:00Z

## D-0002 — 2026-11-18 — Phoenix (for Glenn's approval)

- **Artifact / gate:** artifact-chain/RSI.md (RSI spec), artifact-chain/evals/metrics/baseline.md
- **Question:** Do the rework-round definition and the baseline exclusion list say what RSI means?
- **Previous decision:** RSI.md: "A rework round is one findings file followed by a fix push that still leaves findings open." Baseline excludes only PRs #40 and #41 as merged before RSI started.
- **New decision:** A rework round is one findings file followed by its fix push — one review→fix cycle — whether or not that push closes everything (0 rounds = merges after first review with zero findings; 1 round = one findings file + one fix push). Baseline excludes PRs #40, #41, #49, #50, #51 — all PRs merged 17–18 Nov 2026 before RSI started.
- **Reason:** The definition as written scores a PR that needed exactly one fix round as 0, the same as a PR that needed none — the loop's only outcome metric would undercount. The exclusion list named only two of the five pre-RSI merges; an incomplete record invites retrofitted numbers later.
- **Supersedes:** none (corrects wording, not a prior decision)

## D-0003 — 2026-11-18 — Glenn

- **Artifact / gate:** artifact-chain/RSI.md (RSI spec), artifact-chain/evals/metrics/baseline.md
- **Question:** Run Recursive Self-Improvement on the council chain pilot?
- **Previous decision:** None — first RSI decision.
- **New decision:** Yes. RSI = Recursive Self-Improvement, approved for Pathfinder God on council-chain-pilot. Single metric rework rounds per PR (secondary: first-review P0/P1 counts, CI first-pass, gate dwell). Budget: max 1 chain change per batch of 3 PRs, one variable per turn, revert on 2 consecutive worsening batches. Baseline = next 3 PRs, change nothing, metrics files only; PRs merged before RSI started are not baseline data. Every chain change goes through a diff on the pilot branch with Glenn's approval; no auto-commit, auto-push, or auto-merge.
- **Reason:** The council loop already produces code; RSI feeds each run's outcome back into the machinery (skills, templates, thresholds, evals) so the chain gets better at producing mergeable work first time.
- **Supersedes:** none

## D-0004 — 2026-11-28 — Glenn

- **Artifact / gate:** artifact-chain/intent/typed-resume-token.md, Plan gate
- **Question:** Accept the typed-resume-token intent and advance it to the spec stage?
- **Previous decision:** None — first decision for this change. The intent was DRAFT and the spec stage was not authorized.
- **New decision:** Yes. Intent accepted as drafted: a Hub GM turn may pause on a typed, structured request, open a Compose modal in the Spoke, and resume deterministically from a single-use token; no free-text choice parsing; three first processors (`skill_check`, `spell_slot`, `inventory_pick`) and the token defaults (single-use, bound to campaign_id + turn_num + resume_kind, 5-minute TTL) stand as written. Acceptance authorizes the spec stage only — not implementation.
- **Reason:** The `/stream` contract has no pause state and the Spoke GM chat has no modal for structured choices; free-text replies would make the LLM infer game state that must stay deterministically hub-resolved. The three-processor scope and token defaults were presented with recommendations and recorded defaults, so no unresolved blocker remains at the Plan gate.
- **Supersedes:** none
- **Signature:** Glenn / opencode/hy4-flash-free / 2026-11-28T14:53:07Z

## D-0005 — 2026-11-28 — Glenn

- **Artifact / gate:** artifact-chain/spec/typed-resume-token.md, Design gate
- **Question:** Approve the typed-resume-token spec and advance it to the plan stage with the recorded defaults?
- **Previous decision:** None — first decision for this spec. It was DRAFT and explicitly marked not-buildable.
- **New decision:** Yes. Spec approved with all five design decisions taking their recommended/recorded defaults: D1 = the three kinds (`skill_check`, `spell_slot`, `inventory_pick`); D2 = single-use token bound to campaign_id + turn_num + resume_kind with a 5-minute TTL; D3 = additive types on the existing `StreamEvent` union; D4 = hub-declared pauses only, the LLM never invents a schema; D5 = WebSocket only, no REST `/ask` parallel endpoint for v1. The parity requirement (R8) and the hermetic-test requirement (R12) are non-negotiable gates. Approval authorizes the plan stage only; plan artifacts and a council review are still required before implementation, and no commit or push happens without Glenn's explicit say-so.
- **Reason:** Each default was recorded in the spec before approval, so deferring no longer leaves an unanswerable question; the additive union and WS-only scope keep old clients and the REST contract untouched, and the hub-declared-only rule preserves the invariant that the local model never resolves dice or HP.
- **Supersedes:** none
- **Signature:** Glenn / opencode/hy4-flash-free / 2026-11-28T14:53:07Z

## D-0006 — 2026-11-28 — Glenn

- **Artifact / gate:** artifact-chain/intent/hub-ollama-host-idle-window.md, Plan gate
- **Question:** Accept the Hub Ollama host / client idle-window follow-up intent and advance it to the spec stage?
- **Previous decision:** None — first decision for this change. The intent was DRAFT and no spec existed.
- **New decision:** Yes ("go"). Intent accepted, with the correction that `hub/.env` is gitignored and `config.py:49` already defaults to `127.0.0.1:11450`; the drift is a stale local override plus a daemon listening on 11450 while docs describe a 11434 listener mapped to 11450. Acceptance authorizes the spec stage only, not implementation. Device evidence from the BLU B160V smoke (modal → typed resume → dice/Turn 3, zero exceptions, no final `end` within the client window) is the governing problem statement.
- **Reason:** The typed-resume-token protocol itself passed hermetic tests and worked on hardware up to the final frame; the remaining gap is endpoint/config hygiene plus long-turn transport behavior. The scope is transport/config only — dice, HP, the processor contract, and the REST contract stay untouched.
- **Supersedes:** none
- **Signature:** Glenn / opencode/hy4-flash-free / 2026-11-28T16:32:19Z

## D-0007 — 2026-11-28 — Glenn

- **Artifact / gate:** artifact-chain/spec/hub-ollama-host-idle-window.md, Design gate
- **Question:** Approve the Hub Ollama host / idle-window spec and advance it to the plan stage with the recorded defaults?
- **Previous decision:** None — first decision for this spec. It was DRAFT and explicitly not buildable.
- **New decision:** Yes. Spec approved with D1 = correct the gitignored local `.env` and reconcile docs, no tracked default change; D2 = additive `status` frame before narration; D3 = keep the 60s read timeout unless a recorded measurement justifies R7; D4 = distinct "GM stopped responding" wording after a status; D5 = record the smoke model rather than changing the default. Hermetic tests (R3/R8/R10) and the BLU B160V final-`end` smoke (R9) are non-negotiable. Approval authorizes the plan stage only; a plan and review are still required before implementation, and no commit or push happens without Glenn's explicit say-so.
- **Reason:** The config default is already correct, so fixing the local override and docs is the smallest change; the status frame is additive and old clients ignore it; raising timeouts without evidence would mask a dead Hub.
- **Supersedes:** none
- **Signature:** Glenn / opencode/hy4-flash-free / 2026-11-28T16:37:58Z

## D-0008 — 2026-11-28 — Glenn

- **Artifact / gate:** artifact-chain/intent/llm-generation-bound.md, Plan gate
- **Question:** Accept the LLM generation-bound intent and advance it to the spec stage?
- **Previous decision:** None — first decision for this change. The intent was DRAFT and no spec existed.
- **New decision:** Yes. Intent accepted: a solo turn gets a bounded LLM phase that falls back to the existing deterministic outcome and template narration so `end` is always emitted; Workstation WS probe isolated the stall to the Hub's LLM call, not the client transport. The recorded defaults (15s per attempt, 2 attempts, 30s total; enforcement in the solo-turn LLM calls; a `PFGOD_LLM_TURN_BUDGET_S` setting; no new frame; warning logs with elapsed time) stand as written. Acceptance authorizes the spec stage only, not implementation.
- **Reason:** The previous work order proved the status frame and pause/resume protocol on hardware, but an unbounded three-attempt JSON build against a 600s gateway timeout left the final `end` unobserved. Bounding generation is the smallest change that makes the already-existing fallback reachable; it does not touch dice, HP, the REST contract, or the WS timeout decision already closed by D-0007.
- **Supersedes:** none
- **Signature:** Glenn / opencode/hy4-flash-free / 2026-11-28T17:48:31Z

## D-0009 — 2026-11-28 — Glenn

- **Artifact / gate:** artifact-chain/spec/llm-generation-bound.md, Design gate
- **Question:** Approve the LLM generation-bound spec and advance it to the plan stage with the recorded defaults?
- **Previous decision:** None — first decision for this spec. It was DRAFT and explicitly not buildable.
- **New decision:** Yes. Spec approved with D1 = 15s per attempt / 2 attempts / 30s total; D2 = enforcement in the solo-turn LLM calls with `asyncio.wait_for`, shared by REST and WS; D3 = one `PFGOD_LLM_TURN_BUDGET_S` setting; D4 = no new frame, `status` then `end` with fallback narration; D5 = warning logs with attempt count and elapsed time. A5 (dice/HP parity), A6 (healthy LLM still answers) and A8 (BLU B160V final `end`) are non-negotiable. Approval authorizes the plan stage only; a plan and review are required before implementation, and no commit or push happens without Glenn's say-so.
- **Reason:** The defaults match the workstation probe evidence, and scoping the bound to the solo-turn path avoids changing the global gateway, the WS timeout decision in D-0007, or the default model. The existing template fallback makes a bounded failure a non-event for game state.
- **Supersedes:** none
- **Signature:** Glenn / opencode/hy4-flash-free / 2026-11-28T17:49:42Z
