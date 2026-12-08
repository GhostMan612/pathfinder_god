# Pathfinder God — Docker / DevOps 10-pack adversarial audit (audit #18)

**Date:** 5 December 2026. **Baseline:** main `804b345f0b6c13c5fc0bc747cc0e1737a88d2af1`
("Merge pull request #56", PR-A ruff + ci.yml .bin fix, main CI fully green).
**Lens:** Docker & Local DevOps 10-pack master handbook
(`~/workspace/research_notes/docker-devops-master-handbook-notes.md`, 469 → 1,215 lines).
**Method:** read-only, 5 parallel tracks (DK1–DK5) against a pristine worktree detached at
`804b345`. The hub suite was NOT run (execution-risk hold stands). No docker commands were
run (no daemon on this VM; the Docker surface is laptop/server-side). No CI check-runs were
consulted, so no CI-green claim is made anywhere in this report.
**Worktree:** `~/workspace/pfg-docker-audit-worktree`, removed after the audit.
Main clone untouched and clean.

## Verdict: NOT RECONCILED — no green light

**0 blockers, 2 NEW majors, 7 NEW minors** (deduplicated against all seventeen earlier
audits). Everything else the book touches was already filed — the Docker audit #3
(DP-A–DP-F) owns the compose/Dockerfile surface, and this lens adds a thin layer on top:
the CI scan/smoke gap, the rules-DB backup runbook gap, and a handful of small new
items. The two headline corrections: **D-F9 survives** (the deploy job's existence does
not kill it — verified live by DK2 and confirmed on the paper trail by DK5), and the
notes misstate the hub→Ollama path as working (D-F1 proves it dead).

## Counts

| | NEW | Cited, not re-filed |
|---|---|---|
| MAJOR | 2 | 8 (DK1, all DP-A/DP-C) + D-F9/D-F13 (DP-D) + SQ-E (shutdown hook) |
| MINOR | 7 | ~20 (DP-B/C/D/E, GC-A/GC-B, PA-J, SQ-G, PR-C) |
| Observations / known-unknowns | 2 + 14 | — |

## Headlines — the 2 new majors

### DK-M1 — No hadolint, no trivy, no smoke test; the pushed GHCR image is never booted (MAJOR, VERIFIED, NEW as a plan item)

`ci.yml:120-156` (docker-build) contains zero hits for `hadolint` / `trivy` /
`docker run` / `curl`, and no `load: true` — so the image cannot even be booted
in-run for a test without adding `load:`. The only `docker compose up -d` in the
file is the deploy script's `:174`, which boots a server-side source build, not
the GHCR image. The gap itself was already recorded in the handbook notes (§9,
C1: "no hadolint step; no trivy step; no smoke test"), but **no DP/GC plan names
trivy/hadolint/smoke explicitly** — DP-D is the nearest umbrella (CI repair) and
does not list them. The book's smoke-test paragraph (§9.3,
`docker compose up -d --wait` + hit `/healthz`) is prose-only; the template YAML
never boots anything either. The book's `/healthz` is wrong for this repo — the
real endpoint is `/health` (notes C7, verified: zero `healthz` hits repo-wide,
DK3-m2). The pushed image (`ghcr.io/ghostman612/pathfinder_god-hub`) therefore
reaches the registry with zero verification that it boots, serves `/health`, or
is free of HIGH/CRITICAL CVEs — and the deploy job then ignores it anyway
(D-F9, below). Plan: DK-A.

### DK-M2 — No backup runbook for `pathfinder_rag.db` (MAJOR, VERIFIED, NEW)

The campaign DB has a backup mechanism (`hub/scripts/backup_campaign.py:33-55`,
online backup API, validates table presence, prunes to `--keep`); the rules DB
has none. Repo-wide grep for `VACUUM INTO` = zero hits; grep for `.backup` =
only `backup_campaign.py:55` + its test. No `backup`/`migrate`/`init` service in
`docker-compose.yml` (services are only `hub` `:10` + `ollama` `:41`); the CI
deploy job runs `docker compose pull` / `up -d` with no snapshot step
(`ci.yml:173-174`). `data/` in the worktree holds only `.gitkeep` + `SCHEMA.md`
— both DBs are gitignored (`.gitignore:4-7`, incl. `data/backups/`), so a fresh
clone has no rules DB at all. The 44,620-row, ~58 MB `pathfinder_rag.db`'s only
protection is regeneration via `hub/scripts/rebuild_rags.py` (builders + a
single `.bak` generation — `rebuild_rags.py:24-26` defines one
`pathfinder_rag.db.bak` and `:~80` unlinks any prior `.bak` before the swap, so
at most one rollback generation) and the spoke-bundled asset copy. Campaign
`.db`s are covered only when Glenn runs the Windows `.ps1` launcher
(`Start_PathfinderGod.ps1:19`, `--keep 20`), never under compose. The notes'
correct backup form (Python one-liner, §8.1) appears nowhere in the repo
(`rag_snap` / `app_snap` = zero hits). Caveat, stated plainly: the campaign
half of this was already filed (D-m24, DP-E — "backup exists, nothing invokes
it"); the **rules-DB half is new** — D-m24 mentions the `.bak` only in passing
and files no runbook for it. The handbook's Pack 8 command that would back it
up is itself broken twice over (see Corrections, C-DK3). Plan: DK-B (notes D7).

## New minors (7)

### DK-m1 — No PR-time docker-build: a broken Dockerfile gets zero CI signal before merge (MINOR, VERIFIED, NEW)

`ci.yml:124`: `if: (github.event_name == 'push' && github.ref ==
'refs/heads/main') || (github.event_name == 'workflow_dispatch' &&
github.ref == 'refs/heads/main')`. The job never runs on `pull_request`
events, so a PR that breaks `hub/Dockerfile` passes CI and fails only on the
main push — blocking deploy (`needs: docker-build`, `:161`) until fixed.
Contrast: Pack 9's template builds on every trigger with `push: false` +
`load: true`. Nearest plan: DP-D umbrella; not named anywhere. Verified by full
read of the `if:` + `on:` block (`:7-12`: push/PR on `[main, develop]` +
`workflow_dispatch`). Cost note for the fix: running docker-build on every PR
spends Actions minutes (2,000 min/month cap, Rule 12) — scope it with a
`paths:` filter (hub/**, docker-compose.yml) rather than running it
unconditionally. Plan: DK-A.

### DK-m2 — BuildKit cache-mount prerequisites all absent (MINOR, VERIFIED, NEW)

- No syntax directive: `hub/Dockerfile:1` is the Genesis comment block;
  `grep -c "syntax="` → 0. Pack 4 §4.1 requires
  `# syntax=docker/dockerfile:1.7` as line 1 or `--mount` fails on older Docker.
- `pip install --no-cache-dir` twice, `hub/Dockerfile:19-20`:
  `RUN pip install --no-cache-dir --upgrade pip \` +
  `&& pip install --no-cache-dir -r requirements.txt`. Pack 4 §4.2: remove
  `--no-cache-dir` when mounting cache — the flag defeats the mount.
- Zero cache mounts: `grep -c "mount=type=cache"` → 0 in `hub/Dockerfile`.

The notes' Pack 4 section already states all three, but no audit filed them as
findings and no DP/GC plan covers them. Severity MINOR: build speed only (pip
re-downloads on every `requirements.txt` change), no correctness impact. The
Dockerfile's layer order is already good (deps at `:18-20` before `COPY app/`
at `:41`), so the cache mount is purely incremental. Plan: DK-C.

### DK-m3 — No `sqlite3` CLI in the runtime image (MINOR, VERIFIED, NEW)

`hub/Dockerfile:28-31` installs `libsqlite3-0` + `curl` only — no `sqlite3`
package anywhere. Consequence 1 (DK1): `docker exec … sqlite3` inspection /
debugging of the bind-mounted DBs is impossible. Consequence 2 (DK3): the
handbook's Pack 8 backup command cannot run inside the container even if the
service name were right (see Corrections, C-DK3). Low value on its own: the
backup path uses the Python sqlite3 API (D-m24), not the CLI. The fix is a
one-line decision (add the CLI to the runtime image, or document Python-only
inspection) — not a defect to chase. Plan: DK-D.

### DK-m4 — No explicit `stop_grace_period` in compose (MINOR, VERIFIED, NEW sub-point)

No `stop_grace_period` / `stop_signal` anywhere in `docker-compose.yml`
(grep zero) — Docker's 10 s default applies silently. The app-level half
(no SIGTERM drain / WAL flush in `hub/app/main.py:42-58` `lifespan()` — after
`yield` the only shutdown action is `:58` `stop_advertisement()`; zero
`SIGTERM|signal\.|wal_checkpoint` hits across `hub/app/`) is **not** new: SQ-E
already plans the shutdown hook (`wal_checkpoint(TRUNCATE)` +
`PRAGMA optimize`) — cite SQ-E, do not re-file. The compose explicitness half
is new. Behaviour is SUSPECTED, not proven: whether uvicorn's default SIGTERM
handling drains in-flight requests, and whether any WAL content is lost on
`SIGKILL` after 10 s, needs a laptop run. Plan: DK-E.

### DK-m5 — `./data` bind mount is the 9P request-path hot path under the `C:\` layout (MINOR, VERIFIED shape / SUSPECTED cost, NEW angle)

The repo lives at `C:\pathfinder_god` (`AGENTS.md:6`), conflicting with the
handbook's `~/projects` (ext4) rule (Pack 2 §2.4, Pack 6 §6.3) — the decision
itself is already recorded (Docker decision G3, DP-F; Glenn's call). The new
angle from DK4: the bind mounts that would pay the 9P price are the hot path,
not just builds — `docker-compose.yml:20` (`- ./data:/data`) carries the 58 MB
/ 44,620-row FTS5 rules DB, queried on every `/rules/search`, and `:21`
(`- ./hub/.env:/app/.env:ro`). Relative mounts resolve from either location,
so nothing *breaks* under `~/projects` vs `C:\` — the cost is latency on the
request path. The "10×" figure is the handbook's claim, unmeasured on this
box. No code change; a decision input for G3. Plan: none (feeds G3).

### DK-m6 — Dozzle absent; no monitoring profile (MINOR, VERIFIED, NEW — needs placement)

Repo-wide grep for `dozzle`/`Dozzle` = zero hits; grep for `profiles:` in
`docker-compose.yml` = zero; CI grep for `dozzle|monitor|profile` = only
`branches: [main, develop]` (`ci.yml:9,11`). Only log access today is
`docker compose logs -f`. Dozzle is the cheapest observability win in the book
(~15 MB RAM, bind `127.0.0.1` only); cAdvisor + Prometheus go under
`profiles: ["monitoring"]` (Pack 5/§8.3). No existing plan covers it; nearest
home is DP-C (hardening/observability). Plan: DK-D (notes D6/D8).

### DK-m7 — No `develop.watch`, no compose override file (MINOR, VERIFIED, NEW — needs placement)

Grep for `develop:` / `watch:` in `docker-compose.yml` = zero;
`compose.override.yaml` / `docker-compose.override.yml` both absent. Hub code
is `COPY`ed into the image (`hub/Dockerfile` `COPY app/ ./app/`), so every code
change needs a rebuild. `develop.watch` (`sync ./hub/app` → `/app/app`) would
give live code reload without rebuilding; it does NOT replace the
`./data:/data` bind mount (watch syncs source, not database files) and needs
Compose v2.22+ (unverified on the laptop — known-unknown). No existing plan
covers it; nearest home DP-C/DP-F. Plan: DK-D (notes D9).

## Observations (not counted as findings)

- **Single-arch build only; no `platforms:` input (DK2-4, VERIFIED).**
  `ci.yml:149-156` (`docker/build-push-action@v5` `with:` block) has no
  `platforms:` input, so the image is amd64-only from the `ubuntu-latest`
  runner. Pack 4 §4.3 is the multi-arch section. No ARM consumer exists
  (server and laptop are x86), so this is recorded, not something to fix
  unless an ARM target appears. No prior audit mentions multi-arch for this job.
- **Tailscale Serve shape unverified on both ends (DK3-m6).** The Tailscale
  connector exists (`/opt/hatch/connectors/tailscale/CONNECTOR.md`) and states
  this VM's client is client-only, "hosts nothing", and the upstream `serve`
  command is unavailable — Serve cannot be run from this environment. Repo
  hits are aspirational only (12 hits, 3 files: `docs/WHITEPAPER_ARCHITECTURE_v1.md`,
  `docs/architecture.md:110-111`, `scripts/gen_spec_sheet.py:87-88` — e.g.
  "Tailscale later for remote play"). Whether Glenn's Moto G is on the tailnet
  is UNVERIFIED. Decision D2; gated on the AS D1 auth-posture decision (see
  DK5 (b)) — exposing the keyless-local hub to the tailnet must wait on it.
  Plan: DK-F (spec-only until then).

## Cited, not re-filed — the Docker surface as already filed

All eight DK1 majors are DP-owned and re-verified identical at `804b345`
(zero diff between audit #3 baseline `f9d2a2c` and `804b345` for
`docker-compose.yml`, `hub/Dockerfile`, `hub/.dockerignore`, `hub/.env.example`,
`hub/app/config.py`):

| Finding | Evidence | Plan |
|---|---|---|
| Both ports LAN-bound, unauthenticated | compose `:23` `"8000:8000"`, `:50` `"11434:11434"`; no API-key env anywhere | DP-F / G1 (D-F4) |
| `OLLAMA_HOST` is dead config; hub falls back to container loopback | compose `:17` `OLLAMA_HOST=http://ollama:11434`; `hub/app/config.py:49` default `http://127.0.0.1:11450`; zero reads of bare `OLLAMA_HOST` in `hub/app/`; zero `PFGOD_OLLAMA_HOST` anywhere | DP-A (D-F1) |
| `ollama/ollama:latest` unpinned | compose `:42` | DP-C (D-m12) + DP-E (D-m6); pin is notes D1 (`0.40.21`) |
| No `logging:` on either service — unbounded json-file logs | Whole compose file (65 lines): 0 hits `logging`/`max-size`/`max-file` | DP-C (D-F7) |
| No `cap_drop` / `security_opt` on either service | 0 hits in compose and Dockerfile | DP-C (D-F8) |
| Fresh `ollama_data` ships zero models; healthcheck passes anyway | No `command:`/`entrypoint:`/pull step; `:52` healthcheck `GET /` returns 200 with no models, so the `depends_on` gate (`:24-26`) is vacuous for the real dependency (a model present) | DP-A / G4 (D-F3) |
| `./hub/.env` bind-mount targets a nonexistent file | `:21` `- ./hub/.env:/app/.env:ro`; `ls hub/.env` → no such file. Directory-auto-creation failure mode SUSPECTED | DP-A (D-F5) |
| `/data` never chowned; non-root hub likely cannot write it | `:20` `- ./data:/data`; Dockerfile only chowns `/app/data` (`:45`), which nothing references. Startup-write failure SUSPECTED | DP-A (D-F6) |
| Obsolete `version: '3.8'` | compose `:6` | DP-F (D-m14) |
| Memory caps only, Swarm spelling, no CPU limit | hub `:33-38` 2G/1G; ollama `:57-62` 4G/2G; 0 hits `mem_limit`/`cpus` | DP-C (D-m11) |
| No `env_file:` usage | 0 hits; config via `environment:` + `:21` bind-mount only | DP-A (D-F5/D-F2) |
| No `pull_policy` | 0 hits; Ollama silently follows `:latest` on every pull | DP-C (D-m12) |
| No `read_only` / `tmpfs` on either service | 0 hits in both files | DP-C (D-m10) |
| Ollama runs as root (no `user:` override) | 0 hits `user:` in compose; `USER pathfinder` is Dockerfile-only | DP-C (D-m13) |
| `.dockerignore` dead-context gaps persist | `tests/`, `scripts/`, `openapi_client/`, `gm_local.py`, `README.md`, `pyproject.toml`, `ruff.toml` all under `hub/` and none excluded | DP-E (D-m4) |
| Floating base, no digest | Dockerfile `:7` and `:23` `python:3.14-slim`, no patch pin, no digest | DP-E (D-m6) |
| App tree copied as root, no `--chown` | Dockerfile `:41` `COPY app/` then `:45` chowns only `/app/data` (dead dir); `:34` `useradd -r` creates no home for `pathfinder` | DP-E (D-m7) |
| Baked `.env` | Dockerfile `:42` `COPY .env.example .env`; `.env.example` NOT excluded by `.dockerignore`; its `:14` `OLLAMA_HOST=http://ollama:11434` is dead config (same D-F1); only `:21` `PFGOD_DATA_DIR=/data` is live. No live secret in it today (only commented `# DEEPSEEK_API_KEY=`) | DP-A (D-m3) |
| `/health` liveness-only; `/ready` never probed | Neither healthcheck calls `/ready`; container reports healthy while degraded. `/ready` returns HTTP 200 even when `not_ready` (morning h-m13) | DP-B (D-m1) + PA-J |
| HEALTHCHECK https-first noise + compose/Dockerfile divergence | Dockerfile `:51-52` burns one failed https probe per cycle (TLS off by default); compose `:27-32` overrides with http-only | DP-B (D-m2) |
| `/healthz` does not exist anywhere | Zero hits repo-wide (not even docs) | PA-J / PA-m15 (D8) |
| SIGTERM drain / WAL flush absent in hub shutdown | `main.py:42-58` lifespan: only `stop_advertisement()` after `yield` | SQ-E (shutdown hook) |
| No `.wslconfig` anywhere | Zero hits worktree-wide and in `docs/` | Notes §6.1; DP plans (WSL2 setup) |
| Repo at `C:\pathfinder_god` vs `~/projects` rule | `AGENTS.md:6` | DP-F (G3) |
| GPU content inert | Zero `deploy.resources.reservations.devices` / `capabilities: [gpu]` / `nvidia` hits worktree-wide | — (conformance) |
| `.dockerignore` omits `.git`; `COPY .env.example .env` | `.dockerignore` has no `.git` entry (only a comment mentioning git at `:58`); Dockerfile `:42` | See Corrections C-DK1: the `.git` half is a no-op (below). The COPY half is D-m3/DP-A |

CI-side items cited, not re-filed (DK2 verified at `804b345`): docker-build job
in full (`ci.yml:120-156`, `needs: [hub-test]`, main-only `if:` at `:124`,
job-level `permissions: contents: read, packages: write` at `:125-127`,
`checkout@v4` `:129`, `setup-buildx-action@v3` `:131`, `login-action@v3` `:133`,
`metadata-action@v5` `:140`, `build-push-action@v5` `:149`, `context: ./hub`
`:151`, `push: true` `:152`, GHA cache `:155-156`); metadata tags
(`:143-147`: `main`, `main-<sha>`, `latest` on main — the `latest` tag violates
the book's own "never `:latest`" rule, D-m19/DP-D); dead PR tag
(`type=ref,event=pr` `:145` can never fire given the `if:`, D-m19/DP-D); no
`provenance:`/`sbom:` inputs (D-m23/DP-D); all 17 `uses:` tag-pinned, zero SHAs
(GC1/DP-D, Glenn's D1 — loosest is `appleboy/ssh-action@v1` `:166`); no
top-level `permissions:`/`concurrency:`/`paths:` (GC1/DP-D/GP-B); no
`timeout-minutes` anywhere (GC1).

Cross-plan overlaps (DK5): DP-D ↔ GC-A/GC-B (CI hardening + SHA pinning — the
Git audit warns to read both before building GC-A/GC-B so the plans do not
diverge); DP-A ↔ WP-H (`.env.example` rewrite, incl. WP-m3 Command Center
health check defaulting to 11434); DP-B ↔ PA-J/QP-B (`/ready` 503); DP-E ↔
SQ-G/PR-C (backup integrity); SSRF relevance of the `host.docker.internal:11450`
escape hatch → PA-C (PA-M6, already owns the guard). QP-I and K10-J absorb NO
Docker book item (QP-I is the spoke release-variant gate; K10-J is spoke-side
perf hygiene) — do not cite them as covering Docker items. The init-container
`service_completed_successfully` shape correctly maps to NO plan: the hub has
no Alembic; migrations run in-process via `PRAGMA user_version`
(`hub/app/db/portability.py:127`, `repository.py:37`) — do not add a migrate
service. File-based secrets (`/run/secrets`) vs the `.env` bind mount is a
follow-on inside DP-A's area (the app does not read secret files today), not a
separate plan.

## Corrections

### To the Docker notes themselves (verified in this audit)

- **C-DK1 — The notes' "add `.git` to `.dockerignore" is a no-op here; do not file it.**
  Build context is `./hub` (`docker-compose.yml:12`); `.git` lives at repo root
  only (verified: no `hub/.git`). `.git` cannot enter the context, so its
  absence from `hub/.dockerignore` is harmless. Audit #3's D-m4 correctly
  omitted it; the handbook-notes annotation (§1.3) overstates the gap. The
  `COPY .env.example .env` half of the same note stands (D-m3/DP-A). This
  changes notes decision D5: delete the COPY line; drop the `.git` half.
- **C-DK2 — Notes §2.2 misstates the hub→Ollama path as working; it contradicts D-F1.**
  The notes say "the compose Ollama service listens on its default 11434 and
  the hub talks to it at `OLLAMA_HOST=http://ollama:11434`." D-F1 (VERIFIED,
  coordinator spot-checked in audit #3): compose sets
  `OLLAMA_HOST=http://ollama:11434` (`docker-compose.yml:17`), but
  `hub/app/config.py:24-30` uses `env_prefix="PFGOD_"` with `extra="ignore"`,
  so the unprefixed variable is silently dropped; the effective in-container
  URL is the code default `http://127.0.0.1:11450` — container loopback, always
  down. The port numbers (11434 in-stack / 11450 host) are right; "the hub
  talks to it" is wrong. The §2.2 trade-off discussion (localhost binding vs
  LAN spoke) is unaffected, but any fix shape copied from §2.2 as written
  would assume a working path that D-F1 proves dead.
- **C-DK3 — Pack 8's sqlite3 backup command is broken twice over (notes C3, confirmed in full).**
  `docker compose exec -T api sqlite3 /data/app.db ".backup ..."` — (a) no
  service named `api` (services are `hub` + `ollama`); (b) the hub image
  installs only `libsqlite3-0`, NOT the `sqlite3` CLI (`hub/Dockerfile:28-31`).
  The `pg_dump` half is inert (no Postgres anywhere). The notes' Python
  one-liner (§8.1) is the correct form and appears nowhere in the repo. The
  equivalent API *is* present in script form for campaign.db only
  (`backup_campaign.py:55` `src.backup(dst)`), so the gap is rag coverage +
  compose wiring, not ignorance of the API.
- **C-DK4 — Notes §3.2 "Ollama is the chatty one" is suspected, not verified; the hub is the verified chatty service.**
  Docker audit correction C10: the repo contains zero evidence about Ollama
  log volume. The verified chatty service is the hub:
  `RequestLoggingMiddleware` logs 2 INFO lines per request
  (`hub/app/api/security.py:306-345`) plus uvicorn's default access log, all
  unrotated. The log-rotation fix shape (`10m × 3`, D-F7) is correct either
  way; the attribution is not.
- **C-DK5 — Notes §8.3's "whether `/health` pings the rules DB is unverified" is stale relative to PA-m15.**
  PA-m15 already verified `/health` does NOT touch a DB (only `p.exists()`
  stats per path; `/ready` is the DB-checking endpoint). DK4 re-confirmed:
  `/health` handler at `hub/app/api/monitoring.py:195-211` returns static
  `status="ok"` with `databases_found` as a filename-existence check, and
  `/ready` (`:213-256`) runs four checks (`check_database` `SELECT 1`,
  `check_ollama` live `gateway.tags()`, `check_rules_db` schema probe,
  `check_disk_space`). The notes' "check DB ping, not just static HTTP 200"
  gap (a DB-aware health endpoint) still has no implementation.
- **C-DK6 — Notes §6.1 conflates limits with reservations.**
  "The compose stack alone reserves 6 GB inside WSL2 (Ollama 4G limit + hub
  2G limit)" — verified numbers are **limits total 6G** (hub 2G
  `docker-compose.yml:36`, ollama 4G `:60`) but **reservations total 3G**
  (hub 1G `:38`, ollama 2G `:62`). The `memory=12GB` sizing discussion is
  unaffected in arithmetic (16−12 = 4 GB left for Windows), but the "reserves
  6 GB" phrasing is wrong.
- **C-DK7 — Pack 5's `0.5.7` pin is stale; the concrete `0.40.21` pin is new but needs re-verification at pin time.**
  Already filed: D-m6 (floating base tags) and D-m12 (no `pull_policy`).
  New from the notes: Pack 5's example pins `ollama/ollama:0.5.7` (Feb 2025,
  ~22 months stale); current stable **0.40.21** (published 2026-12-04,
  "verified live on Docker Hub, amd64 + arm64"). The live question is the
  compose `:latest` → `0.40.21`, not 0.5.7. Caveat: the 0.40.21 currency claim
  rests on the notes' 5 Dec live check alone — re-verify the tag exists at
  pin time. (Same caveat as C2 for the action SHAs, below.)

### To earlier audits

- **D-F9 SURVIVES — the deploy job does not kill it (DK2 verified live, DK5 confirmed on the paper trail).**
  The deploy job exists (`ci.yml:158-175`, manual only, `needs: docker-build`
  `:161`, `if: workflow_dispatch && ref == main` `:162`, `environment:
  production` `:163`, `appleboy/ssh-action@v1` `:166`), but it cannot deploy
  the GHCR image. The script never names the GHCR image (`ghcr` appears in
  `ci.yml` only at `:15`, `REGISTRY: ghcr.io`), and the compose file it pulls
  against cannot consume it: `docker-compose.yml:11-13` gives the hub service
  only `build: {context: ./hub, dockerfile: Dockerfile}` — **no `image:` key**
  — while the only `image:` in the file is `docker-compose.yml:42`,
  `image: ollama/ollama:latest`. So `docker compose pull` fetches only
  Ollama, and `up -d` rebuilds the hub from a server-side source checkout.
  The pushed `ghcr.io/ghostman612/pathfinder_god-hub` image is still
  write-only, exactly as D-F9 stated. Worse in one respect: because deploy
  `needs: docker-build` (`:161`), every manual deploy first rebuilds and
  pushes a fresh GHCR image and then ignores it. D-F13 ("deploy broken by
  design") survives identically. The notes' C1 framing omits the D-F13
  consequence (it describes the deploy script without noting the pull never
  fetches the GHCR image) — a framing gap, not a factual error. The deploy
  job's existence was already known to audit #3 (D-F13 cites `ci.yml:152-169`
  directly) and to the morning audit (w-m3: "deploy job can never succeed —
  all three secrets absent, `production` environment absent"). Docker audit
  C6 reframes w-m3 as structural, not only credential absence; the two are
  compatible (both failure modes are real, the structural one dominates).
  Covered by DP-D + decision G5 (wire deploy to the GHCR image or delete it)
  — no new plan needed.
- **The `.dockerignore` question was ANSWERED already in audit #3, not new in these notes.**
  Audit #3 correction C1 verified `hub/.dockerignore` exists and is effective
  (compose build context is `./hub`). The notes add only the `.git` omission —
  which C-DK1 above shows is a no-op.
- **`/healthz` vs live `/health` — three places in the Docker book (plus the Python notes' prescription, already corrected twice).**
  Live endpoint is `/health` (Docker audit C3: zero `healthz` hits across
  `hub/ docs/ AGENTS.md README.md shared/ docker-compose.yml`; compose
  healthcheck + Dockerfile `HEALTHCHECK` both use `/health`). The Docker book
  says `/healthz` in Pack 8 §8.3 (healthcheck example), Pack 9 §9.2 prose
  (smoke test — the YAML itself never boots or hits anything), and Pack 10
  Template 3 + Golden Rule 8. Already corrected before the notes: Docker
  audit C3 and Python audit PA-m15 (plan PA-J, decision D8: rename vs keep
  `/health` + `/ready`, "do not add a `/healthz` alias without a decision").
- **Pack 9's three SHAs re-verified LIVE by DK2 via `gh api` (no rate limit this time).**
  `actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683` → commit
  2024-10-23, "Prepare 4.2.2 Release (#1953)"; tag `v4.2.2` resolves to the
  identical SHA. `docker/setup-buildx-action@b5ca514318bd6ebac0fb2aedd5d36ec1b5c232a2`
  → commit 2025-02-26; tag `v3.10.0` resolves identically.
  `docker/build-push-action@263435318d21b8e681c14492fe198d362a7d2c83` → commit
  2025-05-27; tag `v6.18.0` resolves identically. All three REAL, matching
  the notes C2 and the Git audit §GC1. Staleness note (already in notes C2):
  both docker actions are ~6–9 months old as of Dec 2026; the tags API's
  newest entries are setup-buildx `v4.4.1` and build-push `v7.4.0` — re-verify
  the current release before pinning.
- **Task-premise correction: a campaign-DB backup script DOES exist.**
  The brief's "no `.backup`/`VACUUM INTO` runbook anywhere" overstated it:
  `hub/scripts/backup_campaign.py` exists and uses the online backup API.
  What does not exist is any backup runbook for `pathfinder_rag.db`, any
  compose/CI wiring for backups, or any `VACUUM INTO` (zero hits repo-wide).
  D-m24 already knew the script existed; the correction is to the brief, not
  to audit #3.
- **"Live WAL-mode DBs" premise is unverified on disk (DK3-m7).**
  No `journal_mode` pragma is set anywhere in `hub/app/` (grep zero;
  corroborates SQ-M1). The only WAL mention touching backups is
  `backup_campaign.py:15-17` ("the source file may be mid-transaction or in
  WAL mode, and a plain file copy can capture a torn page") — a hypothetical,
  plus the correct rationale. No doc/README/CI text warns against raw `cp` /
  `tar` of `./data` (grep zero). The handbook's C11 assertion ("`./data`
  bind-mounts live WAL-mode DBs") therefore rests on the on-disk file header,
  which this read-only audit could not inspect (`data/` holds no `.db` in the
  worktree). The torn-page risk from raw copy stands regardless of journal
  mode, but the WAL-specific half needs a laptop `PRAGMA journal_mode` check
  on the real `campaign.db` / `pathfinder_rag.db` (SQ audit already lists this
  as a laptop check — cite, don't re-file).
- **Correction to the task premise — a `permissions:` block DOES exist at job level.**
  `ci.yml:125-127` (docker-build only: `contents: read, packages: write`).
  What is absent is *top-level* workflow `permissions:`, plus top-level
  `concurrency:` and `paths:` (GC1 verified; DP-D/GP-B cover). No
  `timeout-minutes` anywhere (GC1).
- **Notes-only claims marked UNCONFIRMED from this paper trail (DK5):** "the
  vault's only workflow is `generate-assets.yml` (zero Docker hits)" and "zero
  Docker surface" in LexiForge/IndiOSINT/Tagger — not confirmable from the 17
  Pathfinder audit reports. Do not cite them as verified.

## Verified clean (Docker lens)

From audit #3's verified-clean section, re-confirmed where the tracks re-read
the files at `804b345`:

- **Multi-stage Dockerfile:** builder/runtime split (`hub/Dockerfile:7,23`);
  `COPY requirements.txt` + `pip install` *before* `COPY app/` (`:18-20` vs
  `:41`) — source changes don't bust the dependency layer. `pip install
  --no-cache-dir` on both invocations; `apt-get … && rm -rf
  /var/lib/apt/lists/*` and `--no-install-recommends` in both stages. Notes
  §1.2 concurs (hub uses `python:3.14-slim`, newer than the book's `3.12-slim`
  — keep the hub's pin).
- **Non-root, no privilege return:** `USER pathfinder` (`Dockerfile:48`) is
  the last user switch; nothing switches back to root. Compose sets no `user:`
  override.
- **Exec-form CMD, no shell form anywhere:** `CMD ["python", "-m", "app.main"]`
  (`Dockerfile:58`). PID 1 is `python -m app.main` → `uvicorn.run(...)`; no
  `signal` handling in `main.py` — shutdown relies on uvicorn's default
  SIGTERM handling; no `tini`/init but also no `--workers`, so no child
  processes to reap; zombie risk negligible. (Graceful-drain behaviour itself
  is UNCONFIRMED — see known-unknowns.)
- **Healthcheck runtime deps present:** `libsqlite3-0` + `curl` installed in
  the runtime stage (`Dockerfile:28-31`); the healthcheck's `curl` is
  therefore available.
- **EXPOSE / WORKDIR / port agreement:** `EXPOSE 8000` (`Dockerfile:55`)
  matches `config.py` `port=8000`, `.env.example` `PORT=8000`, compose
  `8000:8000`; `WORKDIR /app` in both stages.
- **No secrets, certs, keys, or DB baked into any layer:** `find` for
  `*.pem`/`*.key` repo-wide returns nothing; only `COPY` lines are
  site-packages, `/usr/local/bin/`, `app/`, `.env.example`; TLS certs live in
  gitignored `data/tls/` and are never copied; the 58 MB rules DB is not in
  the worktree/context and is excluded by `.dockerignore` (`*.db`, `data/`).
  Baked `.env.example` contains no secret values (only a commented
  placeholder) — Docker audit C2.
- **TLS fail-closed at startup:** `tls_enabled` with missing cert/key raises
  `FileNotFoundError` before serving.
- **Hub bind host correct in-container:** `config.py:107` `host = "0.0.0.0"`;
  `127.0.0.1` in-container would be unreachable from the host port mapping.
- **Compose health/depends_on shape:** `depends_on: ollama: { condition:
  service_healthy }` is the *only* `depends_on` in the file; no bare
  `depends_on` anywhere; nothing depends on the hub. Restart policies present
  on both services (`unless-stopped`). Ollama healthcheck probe (`GET /` with
  `curl -f`) is valid; intervals/retries/start_periods match the handbook
  notes exactly (hub 30s/10s/3/10s start, ollama 30s start_period).
- **`docker.sock`: zero hits repo-wide** — grep over the whole worktree (all
  extensions incl. `.ps1`/`.bat`/`.md`/`.yaml`, excluding `.git`) returns
  nothing. CI uses only `docker/setup-buildx-action`,
  `docker/build-push-action`, `docker/login-action` + SSH deploy running
  `docker compose pull/up` on the remote host. No vault-forge /
  `tools/chain-mcp` socket reference exists.
- **No escalation flags:** 0 hits for `privileged`, `network_mode`, `pid:`,
  `cap_add` in compose/Dockerfile. No `secrets:` block; compose
  `environment:` carries no credentials — only `OLLAMA_HOST` and
  `PFGOD_DATA_DIR`. `./hub/.env:/app/.env:ro` is read-only.
- **No reverse proxy:** no Caddy/Nginx/Traefik service in compose; only proxy
  mention is a future option in `docs/HTTPS_RELEASE_BLUEPRINT.md:109`. CORS
  pinned to localhost origins (`main.py:104-108`), does not depend on a proxy.
- **CI parity:** Python version parity CI↔Dockerfile (`3.14` both); CI builds
  `context: ./hub` = compose's `build: {context: ./hub, dockerfile:
  Dockerfile}`. docker-build `permissions:` block is least-privilege
  (`contents: read, packages: write`). Buildx + GHA layer cache in use (push
  ~34 s). pip/Gradle caching on all test/lint jobs. `hub/requirements.txt`
  fully pinned.
- **Docs agreement:** `docs/api.md:10-11` and `docs/setup-hub-windows.md:57,79`
  describe `/health` consistently with the code.
- **Volumes, as designed:** Ollama models use a named volume
  (`ollama_data:/root/.ollama`) — correct per handbook (persists across
  `down`, survives rebuilds); notes §2.3 concurs. `./data:/data` bind mount
  survives `down -v` (only the named volume is wiped by it).
  `hub/app/api/voice.py:340` temp files go to system temp, not `/data`. No
  `host.docker.internal`, no extra networks, no stray `command:`/`entrypoint:`.
- **Build context small:** 2.2 MB / 213 files (context is `./hub` only, not
  repo root) — Docker audit C4; notes §1.3 concurs on the exclusion set.
- **Ollama port discipline:** compose `:17` `OLLAMA_HOST=http://ollama:11434`
  is container-internal service DNS (11434 = Ollama's own default inside
  Docker). No compose line references `11450` or `host.docker.internal`. Host
  daemon stays `127.0.0.1:11450` per `hub/app/config.py:49` and `AGENTS.md`.
  The live defect is D-F1 (the hub never reads the compose value), not a
  port-rule violation.

## Ranked implementation-PR plans (DK-A…DK-G, drafts only)

Workflow-file fixes CANNOT be pushed from this VM (token lacks workflow scope —
verified 30 Nov 2026) — plans touching `.github/workflows/*` are marked
draft-from-here / Glenn-applies-it via browser, with the full YAML in the plan.
Compose/Dockerfile fixes CAN be pushed from here in principle, but this audit
writes plans only — no code changes. Suggested order: **DK-C + DK-E first**
(code-only, small), then DK-B, then DK-D, then DK-A after GC D1, DK-F after
AS D1, DK-G after D3.

- **DK-A — CI scan + smoke gate, PR-time docker-build (DK-M1, DK-m1; notes D4).**
  Add hadolint + trivy (`--severity HIGH,CRITICAL --ignore-unfixed --exit-code 1`)
  steps to the docker-build job; add `load: true` and a smoke step that boots
  the built image and hits **`/health`** (not `/healthz` — C7); run the job
  on `pull_request` for `hub/**` + `docker-compose.yml` via a `paths:` filter
  (Rule 12: do not run it unconditionally on every PR); SHA-pin the three
  actions per C2 (re-verify current releases first — newest are setup-buildx
  `v4.4.1`, build-push `v7.4.0`); drop the `latest` tag on main (D-m19/DP-D).
  Workflow parts draft-from-here. *Acceptance:* a PR breaking the Dockerfile
  fails CI before merge; a pushed image has a passing trivy scan and a
  passing boot+`/health` smoke on its record. *Gated on:* GC D1 (SHA pinning +
  Dependabot decision) for the pin half.
- **DK-B — Rules-DB backup runbook (DK-M2; notes D7).** Ship the notes' §8.1
  Python one-liner as `hub/scripts/backup_rag.py` (`.backup` API for
  `pathfinder_rag.db` + campaign `.db`s, snapshot validation à la
  `backup_campaign.py:62-72`, `--keep` pruning); wire it under compose (cron
  sidecar, lifespan hook, or documented manual step — pick one, it cannot
  stay unwired) or document the manual run; add a monthly restore test (spin
  up a throwaway container, restore, `PRAGMA quick_check` — SQ-G owns the
  integrity half); add the "never raw `cp`/`tar` a live WAL DB" warning to
  `data/SCHEMA.md` or the compose README. *Acceptance:* a dated snapshot of
  the rules DB exists and a restore of it passes `quick_check`. *Gated on:*
  D7 (runbook adoption) + the laptop `PRAGMA journal_mode` check (SQ-M1) for
  the WAL half.
- **DK-C — BuildKit cache mounts (DK-m2).** Add `# syntax=docker/dockerfile:1.7`
  as line 1 of `hub/Dockerfile`; remove `--no-cache-dir` from both `pip
  install` invocations (`:19-20`); add `--mount=type=cache,target=/root/.cache/pip`
  to the builder `pip install`. Dockerfile-only, no decisions.
  *Acceptance:* a rebuild after a one-line `requirements.txt` change reuses
  the pip cache (no full re-download).
- **DK-D — Runtime image + observability batch (DK-m3, DK-m6, DK-m7; notes D6/D8/D9).**
  Decide: add the `sqlite3` CLI to the runtime image, or document Python-only
  DB inspection (DK-m3). Add Dozzle (`~15 MB`, bind `127.0.0.1` only) under
  `profiles: ["monitoring"]` with cAdvisor as the heavier second step (DK-m6).
  Add `develop.watch` (`sync ./hub/app` → `/app/app`, `rebuild` on
  `requirements.txt`) + an Ollama-gated profile (hub-alone vs host daemon on
  `11450`, saves the 4 GB reservation) (DK-m7 + C13). *Acceptance:* logs
  viewable without `docker compose logs -f`; a code change syncs without a
  rebuild; `docker compose up -d` still boots the hub alone against the host
  daemon. *Gated on:* D6/D9 (profile + watch adoption); Compose v2.22+
  verification on the laptop.
- **DK-E — Compose hygiene batch (DK-m4).** Add explicit `stop_grace_period:
  10s` (or longer, once the SQ-E shutdown hook lands and drain timing is
  measured) to both services in `docker-compose.yml`. Compose-only, no
  decisions. *Acceptance:* the grace period is explicit in the file, not an
  implicit default. (The app-level drain itself is SQ-E's plan, not this one's.)
- **DK-F — Tailscale Serve spec (notes D2; observation).** Spec-only until
  AS D1 is decided: bind ports `127.0.0.1`-only +
  `tailscale serve --bg https / http://127.0.0.1:8000` as the third option
  beside LAN-bind and `adb reverse`. *Acceptance:* a written decision record
  (Serve vs LAN-bind) with the tailnet-exposure caveat (serves the
  keyless-local hub to anyone on the tailnet) stated. *Gated on:* D2 (Moto G
  on tailnet — unverified) + AS D1 (WS/REST auth posture).
- **DK-G — WSL2 `.wslconfig` + relocation (notes D3).** No repo PR. Glenn
  laptop decision: tuned caps (measure first — `docker stats` + Task
  Manager; starting point nearer `memory=10GB, processors=4`, not the book's
  `12GB/6-core`) + whether the Latitude has a `D:` drive at all (unverified)
  + `wsl --version` (WSL 2.3+ / Win11 24H2 for `sparseVhd` /
  `autoMemoryReclaim`). If relocation happens, it moves the
  **`docker-desktop-data`** distro, not Ubuntu (C4) — `wsl --unregister` is
  destructive, back up first. *Acceptance:* a `.wslconfig` exists with
  measured caps, or an explicit decision not to cap.

## Decisions needed from Glenn

- **D1 (notes D1) — Ollama pin:** `ollama/ollama:0.40.21` (verified live 5 Dec)
  vs stay on `:latest`. The 4-pack's "pin it" is now answerable with a
  concrete tag. Re-verify the tag at pin time. (Compose file only.)
- **D2 (notes D2) — Spoke reachability, third option:** Tailscale Serve
  (`tailscale serve --bg https / http://127.0.0.1:8000`) + localhost-bound
  ports, vs keep LAN-bound `8000:8000` for the phone spoke. Needs Tailscale on
  the Moto G + laptop on the same tailnet (unverified), and a call on exposing
  the keyless-local hub to the tailnet. Gates DK-F; tied to AS D1.
- **D3 (notes D3) — `.wslconfig` caps for the Latitude:** tuned numbers
  (measure first) vs the book's `12GB/6-core`. Also: does the Latitude have a
  `D:` drive at all (Pack 6 §6.2 assumes one — unverified)? Gates DK-G.
- **D4 (notes D4) — Pack 9 adoption on the existing docker-build job:** SHA-pin
  the three actions (C2), add hadolint + trivy gate, add a smoke test booting
  the image and hitting `/health`, drop the `latest` tag on main — or leave
  the job as-is. Workflow edits are token-blocked from this VM:
  draft-from-here, Glenn applies it in his browser or on the laptop. Gates DK-A.
- **D5 (notes D5, amended by C-DK1) — `COPY .env.example .env`:** delete the
  line from `hub/Dockerfile` (redundant + risky — the compose bind mount
  already overrides it). The `.git`-to-`.dockerignore` half is DROPPED per
  C-DK1 (no-op). (DP-A D-m3 already files the COPY line.)
- **D6 (notes D6) — Profiles:** adopt `profiles: ["monitoring"]`
  (Dozzle/cAdvisor) and an Ollama-gated profile (hub-alone vs host daemon on
  11450, saves 4 GB RAM)? Compose-only change. Gates DK-D.
- **D7 (notes D7) — Rules-DB backup runbook:** adopt the Pack 8 `.backup` /
  `VACUUM INTO` shape for `pathfinder_rag.db` + campaign `.db`s (replaces any
  raw copy; the 44,620-row DB is the asset at risk). Test restores monthly per
  the book, or accept untested backups. Gates DK-B.
- **D8 (notes D8) — Dozzle:** add the ~15 MB log viewer (bind `127.0.0.1`
  only) to the compose stack? Cheapest observability win in the book. (DK-D.)
- **D9 (notes D9) — `develop.watch` for hub dev:** sync `./hub/app` into the
  container for live code reload without rebuilding? Needs Compose v2.22+
  (verify `docker compose version`). (DK-D.)
- **D10 (notes D10) — Vault forge image:** spec a Pack 1 multi-stage image for
  headless `godot --headless` export runs (spec-only today — no Dockerfile
  exists in the vault)? Not a Pathfinder item.
- **CARRIED — D-F9/G5 (DP-D):** wire deploy to the GHCR image or delete it.
  The deploy job exists but cannot consume the image it is gated on.
- **CARRIED — G1 (DP-F):** localhost-only ports vs LAN spoke (now with the
  Tailscale Serve third option, D2).
- **CARRIED — G2 (DP-F):** `./data` bind-mount vs named volume.
- **CARRIED — G3 (DP-F):** `C:\pathfinder_god` vs `~/projects` ext4 (now with
  the DK-m5 9P-hot-path input).
- **CARRIED — PR-C #58 go-ahead:** fetching/diffing branch
  `feat/wal-connect-vacuum-exports` (head `7018a25`) tripped an execution-risk
  flag; the merge loop stopped there. Needs Glenn's explicit go-ahead. Gates
  SQ-A and the WAL half of the backup work.
- **CARRIED — PR #71 merge-out-of-sequence vs wait:** CI on head `5509b5a`
  never seen.

## Known-unknowns (need Glenn's laptop, device, or a CI run)

- **D-F5 — missing `./hub/.env` bind-mount failure mode:** `docker-compose.yml:21`
  mounts `./hub/.env:/app/.env:ro`; `hub/.env` does not exist in the checkout.
  Docker creates a *directory* at the missing path on fresh clones (SUSPECTED
  failure mode: fails at import vs starts with wrong config). Needs one
  `docker compose up` on a machine with Docker (Glenn's laptop). (DP-A acceptance.)
- **D-F6 — `/data` chown / startup write:** `docker-compose.yml:20` mounts
  `./data:/data`; Dockerfile only chowns `/app/data` (dead dir per correction
  C9). Whether non-root `pathfinder` can write a root-owned host `./data` at
  startup (`main.py:44-45` constructs `CampaignRepository(.../campaign.db)`)
  is SUSPECTED — needs a runtime check. (DP-A acceptance.)
- **D-F3 / G4 — Ollama model provisioning:** fresh `ollama_data` has zero
  models; nothing pulls them (entrypoint pull vs documented manual
  `ollama pull phi4-mini` / `qwen2.5:3b` / `embeddinggemma-2:270m` vs
  bake-into-image). Glenn's decision G4; verification needs a fresh
  `docker compose up` + a GM turn returning a real LLM answer. (DP-A.)
- **Ollama log volume (C10):** whether Ollama is actually chatty is SUSPECTED
  — needs `docker stats` / log-size observation on the laptop, not a code read.
- **Ollama root user (D-m13):** in-repo fact is only the missing `user:`
  override; that upstream `ollama/ollama` defaults to root is SUSPECTED
  (upstream-image property, not verifiable in-repo).
- **Start-period tightness (D-m8):** `--start-period=10s` vs startup doing DB
  creation + mDNS advertisement — SUSPECTED only; worth watching on first boot
  with a cold Ollama.
- **Ollama write locations under `read_only` (D-m10):** hub side traced (all
  writes in `/data` or `/tmp`); whether the upstream Ollama image writes
  outside `ollama_data` is not verifiable in-repo — needs a runtime check
  before applying `read_only` to Ollama.
- **mDNS container scoping (SUSPECTED, Docker verified-clean note):**
  `zeroconf` will attempt advertisement in the container; on the default
  bridge network it is container-scoped and unlikely to reach the LAN/phone
  (no `network_mode: host`), silently defeating auto-discovery
  (`hub/app/discovery.py`). Needs a runtime check.
- **SIGTERM drain behaviour:** hub runs as PID 1 exec-form so the signal
  arrives (verified-clean), but whether the app drains in-flight requests and
  flushes SQLite WAL within the 10 s `stop_grace_period` is UNCONFIRMED —
  notes §8.3 ("unverified — the graceful-shutdown half of this pack has no
  proof in the hub today"); no audit verified a shutdown path. Deciding check:
  `docker stop` timing + WAL checkpoint observation on the laptop.
- **WSL2 version + D: drive (notes C4/C5, D3):** whether the Latitude has a
  `D:` drive at all is unverified (Pack 6 §6.2 assumes a secondary SSD);
  whether `sparseVhd=true` + `autoMemoryReclaim=gradual` are supported needs
  `wsl --version` (WSL 2.3+ / Windows 11 24H2, unverified); no `.wslconfig`
  exists in any repo today. Do not run the `docker-desktop-data` relocation
  until the drive is confirmed.
- **Tailscale on the Moto G (notes D2):** whether Glenn's Moto G is on the same
  tailnet as the laptop is unverified. Gates the Tailscale Serve option; also
  gated on the AS D1 auth-posture decision.
- **Compose version for `develop.watch` (notes §5.1, D9):** needs Compose
  v2.22+ — verify with `docker compose version` on the laptop.
- **Profile-gated `depends_on` (notes §5.1):** whether Compose drops the hub's
  `depends_on: ollama` when the Ollama service is profile-gated out — notes
  flag "verify on a test run, don't assume."
- **PR-C #58 content still blocked:** recon spec §12: fetching/diffing branch
  `feat/wal-connect-vacuum-exports` (head `7018a25`) tripped an execution-risk
  flag 5 Dec ~03:10 UTC; the merge loop stopped there. Needs Glenn's explicit
  go-ahead to process that branch's content (or a decision to skip C and
  handle WAL work on the laptop / via the local model). PRs #59/#61–#65/#67–#70
  were NOT attempted after the stop (sequential order). This gates SQ-A and
  the WAL half of DP-A/DP-E-adjacent work.
- **CI on PR #71 head `5509b5a` unchecked:** orphaned-`@Composable` fix
  verified on the remote, but no CI outcome on `5509b5a` has been seen.
  Deciding check: signed-in browser read of the check-runs on head `5509b5a`
  (job logs are 403 unauthenticated from this VM).
- **Ollama pin currency at pin time:** notes C6's 0.40.21 was verified live 5
  Dec 2026; re-verify the current release before pinning (notes C2 carries
  the same caveat for the action SHAs).
- **`/health` DB-ping depth:** resolved by PA-m15 (no DB touch), but the
  notes' §8.3 "check DB ping, not just static HTTP 200" gap (a DB-aware health
  endpoint) still has no implementation; DP-B's acceptance (container reports
  unhealthy with Ollama stopped) needs the laptop run.

## Track notes

- DK1 re-verified every audit #3 finding identical at `804b345` (zero diff on
  all five Docker files between `f9d2a2c` and `804b345`).
- DK2 re-verified all three Pack 9 SHAs live via `gh api` (no rate limit this
  run): checkout v4.2.2, setup-buildx-action v3.10.0, build-push-action v6.18.0;
  newest tags are v4.4.1 / v7.4.0.
- DK3's headline correction to the brief: a campaign-DB backup script DOES
  exist (`hub/scripts/backup_campaign.py`); what is missing is the rules-DB
  runbook and all compose/CI wiring.
- DK4's F9 ("HEALTHCHECK HTTPS-first") was filed as NEW by the track but is
  already D-m2/DP-B — corrected here; DK1's mapping was right.
- DK5's paper trail confirms the notes' C1 framing gap on D-F9 (omits the
  D-F13 consequence) and flags two notes-only claims (vault workflow, zero
  Docker surface in LexiForge/IndiOSINT/Tagger) as UNCONFIRMED from the
  Pathfinder reports.
- Operator/runbook items needing no plan: `docker builder prune -af`,
  `docker stats --no-stream`, `docker system prune -af` (keeps volumes) —
  they belong in DP-F docs at most.
