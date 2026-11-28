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
