# Re-check findings — PR #111, turn 1 (F1/F2 closure only)

- **PR head reviewed:** `f30e5ac4421067c30828428957b98478487ede48` (verified live via GitHub API at review time; draft, mergeable/clean, base `council-chain-pilot`)
- **Fix commit under review:** `f30e5ac` (drafter's fix for stage-check findings F1/F2)
- **Pilot branch:** `council-chain-pilot`, head `1994212` (unchanged — no rebase)
- **Stage:** narrow re-check of the F1/F2 fix only, before Glenn's intent acceptance and spec approval. No product code exists in the PR yet.
- **Reviewer:** phoenix-reviewer (separate reviewer session; did NOT write the fix under review)
- **Scope:** the five fixed files at the new head — `artifact-chain/intent/hello-version.md`, `artifact-chain/plan/hello-version.md`, `artifact-chain/evals/metrics/2026-12-07-pr111.md`, `artifact-chain/evals/metrics/baseline.md`, `artifact-chain/CHAIN.md` — plus independent verification of the cited CI run and a live `check-chain.sh` run. Not a fresh full review.

## Independent verification (reviewer ran these, not the drafter)

- **Run 47997324852** (`gh api repos/GhostMan612/pathfinder_god/actions/runs/47997324852`): status `completed`, conclusion `success`, head_sha `4d73c8619b7f2197ec0f1c9f504422f6e179d224`, head_branch `chain/turn1-hello-version`, event `pull_request`, workflow `Chain eval`. The drafter's corrected claim checks out exactly.
- **Newer run on the current head:** run 47998107674, head `f30e5ac`, status `completed`, conclusion `success` (created 2026-12-08T05:56:04Z). See new finding F3 — the files cite the older run, which is accurate but now superseded.
- **Live `check-chain.sh`** on the full chain fetched from the API at head `f30e5ac` (tarball route, scratch dir `~/workspace/chain-turn1-review2/chain/`): exit 0, "check-chain: OK — no orphan requirements or tasks." Golden fixtures re-verified with this turn: `good` exit 0; `broken` exit 1 naming ORPHAN REQUIREMENT R5 and ORPHAN TASK T2.
- **No remaining "no CI" claims:** grep over all five files at the new head finds no uncorrected "no CI runs" statement; every corrected passage names run 47997324852 with its head `4d73c861` and the `ci.yml` main/develop-only scope.

## Verdicts

### F1 — P1: "No CI runs on this PR" is false — CLOSED

All four places corrected, and the corrected claim verified live by the reviewer:

1. **Intent** (`intent/hello-version.md`, open question 2): now answers Yes, cites the `chain-eval.yaml` scope + `artifact-chain/evals/**` paths filter, run 47997324852 success on head `4d73c861`, and narrows the remaining gap to a future spec/plan/intent-only PR. Notes the correction per F1.
2. **Plan** (`plan/hello-version.md`, CI line): same corrected statement, same run/head.
3. **Metrics file** (`evals/metrics/2026-12-07-pr111.md`, CI first-pass): now `pass` — run 47997324852, job `chain-eval`, conclusion success, on head `4d73c861`, verified live 8 Dec 2026 ~06:00 UTC; correctly adds that `ci.yml` does not run on this PR (main/develop only), so chain-eval is the only CI leg.
4. **Baseline table** (`evals/metrics/baseline.md`, PR #111 row): now `pass (chain-eval run 47997324852)`.

Reviewer independently confirmed run 47997324852 is completed/success on head `4d73c861` on this branch. One-line reason: every false "no CI" statement is replaced by a verified-true run citation.

### F2 — P2: CHAIN.md status board names a stale head SHA — CLOSED

The status board no longer pins a head SHA at all: "`chain/turn1-hello-version` → `council-chain-pilot`; head moves with each push — see the PR page, not a pinned SHA here". It also records "Chain-eval green on the PR (run 47997324852)" and the stage-check outcome (0 P0, 1 P1, 1 P2; P1 fix in this branch). One-line reason: no stale SHA remains, and the board now points at the PR page instead of pinning one.

## New findings

### F3 — P2: CI citations point at the older run, not the current head's green run

The four corrected passages (and the CHAIN.md status board) cite run 47997324852 on head `4d73c861`. That citation is accurate — the reviewer verified the run — but it is now superseded: the fix push itself triggered run 47998107674 on head `f30e5ac`, also completed/success. Nothing stated is false, so this is not a re-open of F1; it is doc drift (P2 per REVIEW.md: naming drift / fix-or-file). **Fix-or-file:** update the run citation to 47998107674 (head `f30e5ac`) in a follow-up push, or file it as a dated note in the PR. No merge blocker.

## Totals for this re-check

- F1: CLOSED. F2: CLOSED. New findings: 0 P0 · 0 P1 · 1 P2 (F3, fix-or-file).
- No open P0. No red verification gate. `check-chain.sh` exit 0 on the live chain at the reviewed head.

## Next steps (unchanged from the stage check)

1. F3 is fix-or-file; the drafter may update the run citation or note it in the PR.
2. Glenn's intent acceptance, then spec approval — the two gate acts this re-check precedes. Approval authorizes the laptop build, task by task, in the same branch.
3. After the build lands, the diff-review pass re-checks spec trace, safety, boundary, failure behavior, and docs per `review/REVIEW.md`.
