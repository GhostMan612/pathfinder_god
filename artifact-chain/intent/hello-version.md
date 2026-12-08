# Intent: hello-version — add a --version flag to the hub CLI

Status: DRAFT — awaiting acceptance (Plan gate)
Origin: Glenn, 7 Dec 2026 ~23:42 CST, relayed from the Metro chat: "get the chains running." Turn 1 of the council-chain pilot dry run (PILOT.md, COUNCIL.md pilot plan step 2: drafter proposes an intent for a trivial change).
Source evidence: `hub/app/cli.py` and `hub/app/__init__.py` read from branch `council-chain-pilot` at `1994212` (verified 8 Dec 2026 ~05:45 UTC); `hub/pyproject.toml` version `0.1.0`; `hub/tests/` contains no CLI/version test (verified by tree listing); pilot branch head `1994212`, main head `bd37d45e`, zero open PRs targeting `council-chain-pilot` (verified live via GitHub API 8 Dec 2026 ~05:45 UTC).

Author: muse (Phoenix) / muse-spark-1.3 / 2026-12-08T05:46:44Z

## Title

Add a `--version` / `-v` flag to the `pathfinder-god` hub CLI that prints the hub version and exits — the scaffold's hello-version example, applied to this repo's real CLI.

## Problems

1. **No live turn has ever run through the loop.** The pilot scaffold, `sovereign-chain` MCP server, and laptop watcher are installed on `council-chain-pilot` (head `1994212`, 19 Nov 2026), but no change has ever gone intent → spec → plan → build → review → present. The pilot's bar (two full turns, no unsigned contributions, no gate bypassed, presentation before any merge request) is 0 of 2. An installed loop that has never run is unproven.
2. **The hub CLI has no version flag.** `hub/app/cli.py` (`pathfinder-god` console script, `hub/pyproject.toml` `[project.scripts]`) accepts only a positional `query` and `--edition`. There is no way to ask the installed CLI what version it is without reading source.
3. **The version string lives in two places already.** `hub/pyproject.toml` says `version = "0.1.0"` and `hub/app/__init__.py` says `__version__ = "0.1.0"`. Both read `0.1.0` today (verified), but nothing checks they agree and nothing exposes either at runtime.

## Proposed outcomes

1. One trivial change goes end-to-end through the council loop: intent → spec → plan → build (OpenCode on Glenn's laptop) → review (Phoenix/Muse from here) → present → Glenn merges. The decision log is the evidence.
2. `pathfinder-god --version` and `pathfinder-god -v` print the hub version and exit 0, without constructing the service or reading settings.
3. `chain_check` is green on the turn's spec/plan, the golden fixtures still behave (good passes, broken fails naming both faults), and a metrics file starts RSI baseline batch 1 (1 of 3).

## Affected users

- Glenn, on his laptop, running the hub CLI directly (`pathfinder-god`) for local testing without the phone or HTTP server.
- The pilot itself: this is the first live turn, so the loop — not just the code — is under test.

## Constraints

- **Builder is OpenCode on Glenn's laptop.** PILOT.md step 1 assigns the build to OpenCode; the VM does not make the builder turn. The VM's coordinator pass drafts the chain and runs the gates; the laptop builds via the human-handoff trigger.
- **Pilot branch only.** The turn's PR targets `council-chain-pilot`, never `main`. Main stays untouched until Glenn's go/no-go.
- **No chain-machinery change.** RSI baseline batch 1: change nothing in the chain; metrics files only. This turn changes product code (one CLI file + one test file), not skills, templates, thresholds, or evals.
- **No rebase of the pilot branch.** The pilot branch is behind main (`1994212` vs `bd37d45e`); it stays put for this turn (see D-0005). A rebase would need a force-push, which COUNCIL.md forbids agents, and would drag three weeks of main into the pilot.
- **Glenn is the only merge authority.** No auto-commit, auto-push, or auto-merge, ever, in the pilot. Draft PR until he merges.
- **Every contribution signed** (author, model, UTC timestamp), in the artifact and in the decision log.
- **Verification limits (stated plainly):** the VM cannot run the laptop build, the laptop watcher, or device checks. `chain_check` and the fixture runs are verified from here; the build, `pytest`, and `ruff` runs are verified on the laptop and reported back through the PR.

## Open questions

1. **Version source: `app.__version__` or `importlib.metadata`?** `app/__init__.py` already defines `__version__ = "0.1.0"`, importable in the test environment without an install. Recommended default: `app.__version__` (see spec D1). Deferred only if the builder finds it unworkable — a duplicated literal is forbidden either way.
2. **Does the chain-eval workflow run on this PR?** Yes — `.github/workflows/chain-eval.yaml` is scoped to PRs targeting `council-chain-pilot`, and this PR adds files under `artifact-chain/evals/metrics/`, which matches its `artifact-chain/evals/**` paths filter. Verified live: run 47997324852, `chain-eval` job, conclusion success on head `4d73c861` (8 Dec 2026). `chain_check` by hand is also run and recorded. The remaining gap is narrower than first written: a future PR touching *only* `spec/` + `plan/` + `intent/` (no `evals/**` files) would miss chain-eval. That gap is logged as a proposed chain change for the learning pass, not fixed in this turn (baseline rule). (Corrected 8 Dec 2026 per stage-check finding F1 — the first draft of this question wrongly claimed no CI runs.)

## Non-goals

- No change to `tools/chain-mcp/server.py` (byte-identical to the council reference — must stay so).
- No change to the chain scaffold, templates, review thresholds, evals, or `chain-eval.yaml` (RSI baseline: change nothing).
- No rebase, merge, or push to `main`. No webhook trigger (needs Glenn's approval; later pilot step).
- No reconciling `pyproject.toml`'s version with `app.__version__` — both read `0.1.0` today; unifying them is a separate intent.
- No spoke, Docker, or device work. No other CLI flags.

## Reversals

Do not edit this file's decided content in place after the first spec commit. Append reversal entries to `decisions/DECISIONS.md` instead.

## Acceptance (intent gate)

Glenn accepts this intent (or records why it is deferred). Acceptance triggers the spec stage; it does not authorize implementation. Spec approval is the separate Design gate that authorizes the build, task by task.
