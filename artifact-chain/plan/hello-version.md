# Plan: hello-version — add a --version flag to the hub CLI

Status: DRAFT — awaiting spec approval (Build gate)
Spec: `spec/hello-version.md`. Intent: `intent/hello-version.md`.
No implementation is authorized by this plan alone; approval of the spec authorizes implementation, task by task, with review per `review/REVIEW.md`.

Author: muse (Phoenix) / muse-spark-1.3 / 2026-12-08T05:46:44Z

## Task order

### T1 — Expose the version through one accessor (R3)
Files: `hub/app/cli.py` (import only; no new literal)
- Import `__version__` from `app` (`from . import __version__` or `from app import __version__`, matching the file's existing relative-import style) and use it as the single source. No new version literal anywhere.
- Done when: exactly one definition of the version string is referenced by the CLI (`app.__version__`); `pyproject.toml` still reads `0.1.0` and is untouched.
- Proof: A3.

### T2 — Wire --version / -v into argument parsing (R1, R2, R4)
Files: `hub/app/cli.py`
- Add the flag with argparse's `action="version"` (prints to stdout, exits 0 during `parse_args()`), before any settings/service construction. `--version`, `-v`, and `--version` with extra arguments all print the version and exit 0; no query, edition, settings, or `GodService` is touched on that path.
- Done when: `pathfinder-god --version`, `-v`, and `--version` with extra arguments all print the version and exit 0, with no service construction.
- Proof: A1, A2, A4, A5.

### T3 — Tests (R1, R2, R3, R4)
Files: `hub/tests/test_cli_version.py` (new; Genesis header per AGENTS.md rule 6)
- Assert printed output equals `app.__version__` (not a hardcoded copy); cover `-v` and extra-argument cases; assert the version path does not construct the service (e.g. by invoking the parser/`main` with the flag and no service doubles — the flag must exit inside argument parsing).
- Done when: the new tests pass and the hub suite stays green.
- Proof: A1–A5.

## Verification gate

- Host (laptop, builder): `cd hub && python -m pytest tests/test_cli_version.py -q` then the full hub suite `python -m pytest tests/ -q`; `ruff check app/ tests/` from `hub/`. Record command, result, and where each ran. Never claim a run that did not happen.
- Chain-consistency check: `bash artifact-chain/evals/check-chain.sh artifact-chain` — R1–R4 all cited by T1–T3, every task cites an R ID. Run by the coordinator before the PR opens and re-run by the reviewer.
- Golden fixtures (recorded with this turn): `check-chain.sh evals/fixtures/good` exits 0; `evals/fixtures/broken` exits 1 naming ORPHAN REQUIREMENT R5 and ORPHAN TASK T2.
- Runtime/device/integration: none — no runtime behavior beyond process exit, no device leg. `test_health` needs the laptop-only rules DB and is out of scope for this change.
- CI: `.github/workflows/chain-eval.yaml` runs on this PR (it targets `council-chain-pilot` and this PR adds `artifact-chain/evals/metrics/` files, matching its paths filter) — verified live: run 47997324852, `chain-eval` job success on head `4d73c861`. `chain_check` by hand is also run and recorded. The remaining gap is narrower: a future PR touching only `spec/` + `plan/` + `intent/` would miss chain-eval; logged as a proposed chain change for the learning pass, not fixed now (RSI baseline: change nothing). (Corrected per stage-check finding F1.)

## Risks carried into the build

- None beyond R3 drift, owned by T1. If the builder finds `app.__version__` unworkable in the test environment, that is a spec reversal (D1), not a silent substitution — record it in `decisions/DECISIONS.md` and re-run the gates.
