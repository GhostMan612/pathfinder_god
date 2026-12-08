# Review findings — stage check, turn 1 (hello-version)

- **PR:** GhostMan612/pathfinder_god #111, `chain/turn1-hello-version` → `council-chain-pilot`
- **PR head reviewed:** `4d73c8619b7f2197ec0f1c9f504422f6e179d224` (verified live via GitHub API at review time; draft, mergeable/clean)
- **Pilot branch:** `council-chain-pilot`, head `1994212` (verified unchanged — no rebase)
- **Stage:** spec/plan stage check, before Glenn's intent acceptance and spec approval. No product code exists in the PR yet.
- **Reviewer:** phoenix-reviewer (separate reviewer session; did NOT write the artifacts under review)
- **Model:** muse-spark-1.3
- **Written:** 2026-12-08T05:53:39Z

## Verdict

**0 P0 · 1 P1 · 1 P2.** Spec traceability passes cleanly and every
factual claim I could check against `council-chain-pilot` held — except
one: the artifacts state in four places that no CI runs on this PR.
That is wrong. GitHub Actions ran `chain-eval` on this PR's head and it
passed. The P1 below corrects the record (including an RSI baseline
metric) before merge; it is not a red gate and nothing ships wrong
because of it — the real CI result is green, which is stronger than
what was recorded.

## Checks run (all by this reviewer, from API-fetched files)

Scratch dir `~/workspace/chain-turn1-review/`, files fetched with
`gh api .../contents/<path>?ref=chain/turn1-hello-version` (PR files)
and `?ref=council-chain-pilot` (reference files).

1. **Live chain** — `bash artifact-chain/evals/check-chain.sh artifact-chain`
   → exit 0: `check-chain: OK — no orphan requirements or tasks.`
2. **Golden fixture good** — `bash artifact-chain/evals/check-chain.sh artifact-chain/evals/fixtures/good`
   → exit 0: `check-chain: OK — no orphan requirements or tasks.`
3. **Golden fixture broken** — `bash artifact-chain/evals/check-chain.sh artifact-chain/evals/fixtures/broken`
   → exit 1:
   `ORPHAN REQUIREMENT: R5 is in spec/ but cited by no plan file.`
   `ORPHAN TASK: T2 in artifact-chain/evals/fixtures/broken/plan/hello-version.md cites no requirement ID (R<n>).`
4. **MCP server `chain_check`** — `run_consistency_check` from
   `tools/chain-mcp/server.py` (fetched from `council-chain-pilot`;
   the PR does not touch that file, so it is the same code on both
   branches), run locally over the same scratch copies:
   live `passed=True, findings=[]`; good `passed=True, findings=[]`;
   broken `passed=False` with `orphan_requirement R5` and
   `orphan_task T2`. Agrees with the shell script on all three.
5. **CI on the PR head** — check-runs for `4d73c8619…`:
   `chain-eval | completed | success`; workflow runs for the head SHA:
   `Chain eval | completed | success`,
   https://github.com/GhostMan612/pathfinder_god/actions/runs/47997324852
   (this is the evidence for F1).
6. **Factual claims verified against `council-chain-pilot` @ `1994212`:**
   - `hub/app/cli.py` has only positional `query` + `--edition`, no
     version flag; `main()` calls `get_settings()`, `GodService`, and
     `CampaignStore` after `parse_args()`. ✓
   - `hub/app/__init__.py` has `__version__ = "0.1.0"`. ✓
   - `hub/pyproject.toml` has `version = "0.1.0"` and
     `[project.scripts] pathfinder-god = "app.cli:main"`. ✓
   - `hub/tests/` listing has no CLI/version test (no `test_cli*` /
     `test_version*`). ✓
   - `.github/workflows/chain-eval.yaml`: PR trigger on
     `council-chain-pilot`, paths filter `artifact-chain/evals/**` +
     the workflow itself. ✓ (filter as stated — but see F1 for why
     the "does not trigger" conclusion is wrong)
   - `.github/workflows/ci.yml`: push/PR triggers only on
     `main` / `develop`. ✓
   - Pilot branch head still `1994212de5226de1377058025ec457b5e50933d3`;
     main head `bd37d45e…`; only open PR targeting
     `council-chain-pilot` is #111. ✓
   - `AGENTS.md` rule 6: "Every .py/.kt file needs Genesis header" —
     plan T3's citation is real. ✓
   - `PILOT.md` step 1: "OpenCode builds. On Glenn's laptop…" —
     D-0006 accurate. ✓
   - `RSI.md`: "Batch 1 = the next 3 PRs, change nothing." —
     D-0007 ("PR 1 of 3") accurate. ✓
   - PR diff: 7 files, +209/−7 (verified via the PR files API). ✓

## Verdict per REVIEW.md pass

1. **Spec trace — PASS.** R1–R4 are each cited by a plan task
   (T1→R3, T2→R1/R2/R4, T3→R1/R2/R3/R4); every plan task cites a
   requirement ID in its heading; `check-chain.sh` and the MCP
   `chain_check` both pass on the live chain. No orphans.
2. **Safety — PASS.** No mutation, deletion, move, charge, or share
   path in this change. The flag prints and exits before any settings
   read or service construction (R4/A5); no campaign state is touched
   on the version path.
3. **Boundary — PASS.** Names agree on both sides of every boundary
   the spec touches: `app.__version__` exists in the real
   `__init__.py`; `action="version"` is the argparse mechanism the
   plan names; file paths (`hub/app/cli.py`,
   `hub/tests/test_cli_version.py`) match the real layout; the
   Genesis-header rule cited by T3 exists in `AGENTS.md` rule 6.
4. **Failure behavior — PASS.** The plan's reversal path is adequate:
   if the builder finds `app.__version__` unworkable, that is a spec
   reversal (D1), not a silent substitution — record it in
   `decisions/DECISIONS.md` and re-run the gates.
5. **Docs — FAIL (F1).** The spec's "Explicitly not changed" list
   holds for this PR's diff (7 chain files only; no product code yet;
   `tools/chain-mcp/server.py` untouched). But the CI statements in
   the intent, plan, metrics file, and baseline table are wrong —
   see F1.

## Findings

### F1 — P1: "No CI runs on this PR" is false; chain-eval ran and passed

Four places record that no CI runs on this PR:

- `artifact-chain/intent/hello-version.md`, open question 2: "a PR
  adding `spec/` + `plan/` + hub code does not match" (the paths
  filter).
- `artifact-chain/plan/hello-version.md`, verification gate:
  "so this PR does not trigger it (verified by reading the workflow)".
- `artifact-chain/evals/metrics/2026-12-07-pr111.md`: "CI first-pass:
  n/a — no CI runs on this PR."
- `artifact-chain/evals/metrics/baseline.md`, batch table: "n/a (no CI
  runs on PRs targeting `council-chain-pilot`; see metrics file)".

**Evidence:** the PR adds two files under `artifact-chain/evals/`
(`evals/metrics/2026-12-07-pr111.md` and `evals/metrics/baseline.md`),
which match the workflow's `artifact-chain/evals/**` paths filter.
GitHub Actions did run it on the PR head: check-run `chain-eval`
completed/success, workflow run 47997324852, "Chain eval" completed/
success. That run's "Live chain — spec/plan consistency" step is an
independent CI confirmation of the check-chain result in this review.

**Why P1, not P0:** no gate is red and nothing ships wrong — the real
result is green, stronger than recorded. But the metrics file's
`CI first-pass` is an RSI secondary metric in baseline data, and a
wrong value there corrupts the baseline the whole pilot measures
against. Fix before merge unless Glenn defers with a reason.

**Fix:** in all four places, replace the "no CI" claim with the true
one: chain-eval ran on this PR (run 47997324852, success) because the
PR touches `artifact-chain/evals/metrics/**`; `ci.yml` still does not
run (main/develop only). Record `CI first-pass: pass (chain-eval)` in
the metrics file and the baseline table. The workflow-gap item logged
for the learning pass should be narrowed to its true scope: a future
PR touching *only* `spec/` / `plan/` / `intent/` (no `evals/` file)
would not trigger chain-eval — this PR is not such a PR.

### F2 — P2: CHAIN.md status board names a stale head SHA

`artifact-chain/CHAIN.md` says the turn-1 PR head is `cc4d315`, but
the PR head is `4d73c8619b7f2197ec0f1c9f504422f6e179d224` (the commit
that added the metrics files and the status-board update itself, so
the board names its own parent). The metrics file handles this
honestly ("`cc4d315` at review — head moves when the build lands");
the status board does not qualify it.

**Fix:** when the F1 fix push lands, update the head SHA in the
status board to that push's head (or qualify it as "at time of
writing"). Fix-or-file per REVIEW.md.

## Observations (not findings)

- **R4 wording is loose but harmless.** "The flag works before any
  other argument parsing" reads as if the flag bypasses `parse_args`
  entirely; with argparse `action="version"` it fires *during*
  `parse_args()`. The operative meaning is pinned by R4's second
  clause, A5, and plan T2 ("exits 0 during `parse_args()`"), so no
  builder confusion is expected. No change required; tighten the
  wording only if the spec is revised for another reason.
- **D-0004's drafting-order disclosure is honest.** Intent, spec, and
  plan were drafted together; the entry says so and states the gates
  are not collapsed (Glenn still accepts the intent and approves the
  spec before any build). This review is the check that runs before
  that approval. No finding.
- **"Byte-identical to the council reference" not independently
  verified.** No council-reference copy exists inside this repo to
  diff `tools/chain-mcp/server.py` against. The PR does not touch the
  file, so the spec's "Explicitly not changed" claim holds regardless;
  the parenthetical is inherited scaffold wording, out of scope for
  turn 1.

## Metrics note

Stage-check counts from this review: **0 P0 / 1 P1 / 1 P2**. The
metrics file's `first-review P0s` / `first-review P1s` blanks say
"reviewer fills after the build" — they stay open for the post-build
diff review and must not be filled from this stage check (this file
is the stage check, not the diff review).

## What happens next

1. Fix push on this branch: correct the four CI statements per F1
   (record CI first-pass = pass, run 47997324852), update the
   CHAIN.md head SHA per F2, re-run `check-chain.sh` (live + both
   fixtures) and record the result.
2. Glenn's intent acceptance, then spec approval — the two gate acts
   this stage check precedes. Approval authorizes the laptop build,
   task by task; it does not authorize a merge.
3. After the laptop build lands, a separate diff review (different
   pass) checks the diff against this spec and fills the metrics
   blanks.

---

Signed: phoenix-reviewer / muse-spark-1.3 / 2026-12-08T05:53:39Z.
Separate reviewer session; did not write the artifacts under review.
