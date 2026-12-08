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

## D-0004 — 2026-12-08 — muse

- **Artifact / gate:** artifact-chain/intent/hello-version.md, artifact-chain/spec/hello-version.md, artifact-chain/plan/hello-version.md
- **Question:** What is turn 1's trivial change for the council-chain dry run?
- **Previous decision:** None — first live turn; pilot installed 19 Nov 2026, no change had ever run the loop (0 of 2 turns).
- **New decision:** hello-version: add a --version / -v flag to the pathfinder-god hub CLI (hub/app/cli.py), printing app.__version__ and exiting 0; one new test file hub/tests/test_cli_version.py. Intent, spec, and plan drafted together for this trivial change (they mirror the scaffold's own golden fixtures); the gates are NOT collapsed — Glenn still accepts the intent and approves the spec before any build, and a separate reviewer pass checks spec-vs-intent and plan traceability before approval.
- **Reason:** COUNCIL.md pilot plan step 2 calls for a trivial change; the scaffold's hello-version example is the canonical one and this repo has a real CLI for it (hub/app/cli.py, argparse, no version flag today). Drafting all three artifacts at once is a drafting-order choice for a fixture-derived change, not a gate bypass: no build starts until Glenn's two gate acts are recorded.
- **Supersedes:** none
- **Signature:** muse / muse-spark-1.3 / 2026-12-08T05:48:22Z

## D-0005 — 2026-12-08 — muse

- **Artifact / gate:** artifact-chain/CHAIN.md (status board)
- **Question:** Is the pilot branch rebased onto main (bd37d45e) for turn 1?
- **Previous decision:** None — pilot branch off main at 33a969a, head 1994212 since 19 Nov 2026.
- **New decision:** No. council-chain-pilot stays at 1994212 for turn 1. No rebase, no force-push.
- **Reason:** A rebase would require a force-push, which COUNCIL.md forbids agents. The turn-1 change (one hub CLI file + one test file + chain artifacts) does not depend on any of main's new content (handbook PDFs, splash, merge run). Rebasing would drag three weeks of main into the pilot and risk conflicts in files the pilot does not own. Main parity is a go/no-go-time decision for Glenn, not a turn-1 prerequisite.
- **Supersedes:** none
- **Signature:** muse / muse-spark-1.3 / 2026-12-08T05:48:22Z

## D-0006 — 2026-12-08 — muse

- **Artifact / gate:** artifact-chain/PILOT.md, COUNCIL.md (roles)
- **Question:** Who makes the builder pass for turn 1?
- **Previous decision:** None — no live turn had run before.
- **New decision:** OpenCode on Glenn's laptop. The VM does not make the builder turn and does not fake it. The coordinator (Muse, VM) drafts the chain and runs the gates; the laptop builds via the human-handoff trigger (Glenn hands the branch/PR to OpenCode); Phoenix (Muse, VM) reviews the pushed diff in a separate session.
- **Reason:** PILOT.md step 1 assigns the build to OpenCode on Glenn's laptop. Nothing in PILOT.md permits the VM to take the builder turn, and the same go-ahead's Vision-Engine record states the same split (turn 1 is the laptop's build; VM coordinator route stays stopped). A VM-built 'builder pass' would be a re-read by the coordinator, not the two-agent handoff the pilot exists to prove.
- **Supersedes:** none
- **Signature:** muse / muse-spark-1.3 / 2026-12-08T05:48:22Z

## D-0007 — 2026-12-08 — muse

- **Artifact / gate:** artifact-chain/evals/metrics/baseline.md, artifact-chain/RSI.md
- **Question:** Does the turn-1 dry-run PR count as RSI baseline data?
- **Previous decision:** Baseline batch 1: 0 of 3 (started 18 Nov 2026).
- **New decision:** Yes. This PR is RSI baseline batch 1, PR 1 of 3. Metrics file per PR, change nothing in the chain.
- **Reason:** RSI.md defines baseline as 'the next 3 PRs' and PILOT.md's bar (two full turns) comes before any chain change — the first two full turns ARE baseline PRs 1 and 2. The dry run counts because RSI.md says it does ('the next 3 PRs'), not because PILOT.md names it. The metrics file is started with this PR and filled by the reviewer/from CI, never by the agent that proposed a chain change (this PR proposes none).
- **Supersedes:** none
- **Signature:** muse / muse-spark-1.3 / 2026-12-08T05:48:22Z
