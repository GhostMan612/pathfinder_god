# Spec: hello-version — add a --version flag to the hub CLI

Status: DRAFT — awaiting approval (Design gate)
Intent: `intent/hello-version.md` (this chain). If intent and spec disagree, intent wins and the spec is revised.
Source evidence: `hub/app/cli.py` (argparse, `query` + `--edition` only, no version flag), `hub/app/__init__.py` (`__version__ = "0.1.0"`), `hub/pyproject.toml` (`version = "0.1.0"`, `[project.scripts] pathfinder-god = "app.cli:main"`), `hub/tests/` (no CLI/version test) — all read from branch `council-chain-pilot` at `1994212`, 8 Dec 2026 ~05:45 UTC. Fixture reference: `artifact-chain/evals/fixtures/good/spec/hello-version.md` (same R1–R4 shape, adapted to this repo).

Author: muse (Phoenix) / muse-spark-1.3 / 2026-12-08T05:46:44Z

## What this spec defines

A `--version` / `-v` flag on the `pathfinder-god` hub CLI that prints the hub version and exits. The change touches one product file (`hub/app/cli.py`) and adds one test file (`hub/tests/test_cli_version.py`). Nothing else.

## Current behavior

- `pathfinder-god "build me a level 3 rogue"` asks the GM; `pathfinder-god --edition 2e` opens the interactive loop; with no query it prints "Pathfinder God ready…" and loops on input.
- `pathfinder-god --version` today: argparse errors (`unrecognized arguments: --version`), exit code 2.
- `main()` parses args first, then calls `get_settings()` and constructs `GodService` + `CampaignStore`. Any version handling must exit before those constructions — the service needs Ollama/config and must never be required for a version print.
- The version string exists twice: `hub/pyproject.toml` `version = "0.1.0"` and `hub/app/__init__.py` `__version__ = "0.1.0"` (both verified `0.1.0` today).

## Requirements

- **R1** — `pathfinder-god --version` prints the version string to stdout and exits with code 0.
- **R2** — `pathfinder-god -v` behaves identically to `--version`.
- **R3** — The printed string is `app.__version__` (the single source of truth for this change). No duplicated literal anywhere in the new code or tests.
- **R4** — The flag works before any other argument parsing; it never requires a query, an edition filter, settings, or service construction.

## Decisions required (Design gate)

- **D1** — Version source: `app.__version__` (recommended and used here) vs. `importlib.metadata.version("pathfinder-god-hub")` vs. reading `pyproject.toml` at runtime. Decided: `app.__version__` — it already exists, is importable in the test environment without an installed distribution, and the test can assert output equals the constant (not a hardcoded copy). `importlib.metadata` would need the distribution installed in every test environment; reading `pyproject.toml` at runtime is fragile (installed layout has no `pyproject.toml`). The `pyproject.toml` / `__version__` drift risk is real but out of scope: both read `0.1.0` today, and unifying them is a separate intent.
- **D2** — Output format: plain version string only (recommended and used here), vs. `pathfinder-god 0.1.0`. Decided: plain string, matching the fixture.

## Acceptance criteria

- **A1** — `--version` prints the exact `app.__version__` value, exit 0.
- **A2** — `-v` prints the same output, exit 0.
- **A3** — A test asserts the printed output equals `app.__version__` (not a hardcoded copy).
- **A4** — `--version` with extra arguments still prints the version and exits 0.
- **A5** — `--version` exits before `get_settings()` / `GodService` construction (no Ollama, no config file, no campaign state touched).

## Risks

- Low. The only drift risk is a duplicated version literal; R3 forbids it. The `pyproject.toml` / `__version__` pair can still drift — noted, out of scope (see D1).
- Test-environment risk: a test that invokes the CLI entry point must not construct the service; the test asserts on the parsed/printed output only (see plan T3).

## Explicitly not changed

- All other flags and subcommands (`query`, `--edition`, interactive loop, `/save`, `/new`). `hub/pyproject.toml` (no version bump, no script change). `hub/app/__init__.py` (no `__version__` change). `tools/chain-mcp/server.py` (byte-identical to the council reference). Help text beyond listing the new flag. Chain scaffold, templates, thresholds, evals, workflows.
