# Fifteenth Adversarial Audit — Git / CI-CD Lens

**Repo:** GhostMan612/pathfinder_god · **Baseline:** main `804b345f0b6c13c5fc0bc747cc0e1737a88d2af1`
("Merge pull request #56", PR-A ruff + ci.yml .bin fix, main CI fully green) — verified by
`git fetch origin --prune` + rev-parse before and after.
**Date:** 5 Dec 2026 · **Tracks:** 5 (GC1–GC5) · **Method:** read-only, pristine worktree
`~/workspace/pfg-gitcicd-audit-worktree` detached at `804b345`; hub suite never run; no edits,
commits, pushes, or PRs; spoke builds/tests cannot run from this VM (no Android SDK).
**Report:** `~/workspace/your_files/pathfinder-god-git-cicd-audit-2026-12-04.md`

## Verdict: NOT RECONCILED — no green light

**Counts (deduplicated): 0 blockers, 1 NEW major, 7 NEW minors.**

| Track | Scope | New findings |
|---|---|---|
| GC1 | Pack 5 SHA pinning + Template 2 hostile audit re-run | 0 major, 1 minor |
| GC2 | Pack 6 release.yml + Pack 2/3 workflow shape | 1 major, 2 minor |
| GC3 | Pack 8 rulesets/CODEOWNERS/PR hygiene + Pack 4 loop vocabulary | 0 major, 2 minor |
| GC4 | Pack 7 portability + Pack 9 .gitattributes/hooks/secret purge | 0 major, 2 minor |
| GC5 | Dedupe + corrections | 0 findings (map only) |

The headline items the book promises are already clean in this repo — script injection,
`pull_request_target`, `continue-on-error` masks, `::set-output`, the mawk trap, caches,
the `needs: spoke-test` gate — and what remains is the missing-pieces list, not a
vulnerability list. The one major is decision-grade, not a code defect: the first
SemVer tag cannot be cut until Glenn decides which version number it is.

---

## The 1 major

### GC2-M1 — First-tag version-number collision blocks any tag (MAJOR, NEW, VERIFIED)

`RELEASE_NOTES.md:3-6` states the newest entry is **v0.6.4 (2026-09-14)**, Flutter era;
every live version literal is **0.1.0** — `hub/pyproject.toml:3`, `hub/app/__init__.py:7`,
`hub/app/config.py:33`, `spoke_kt/app/build.gradle.kts:20-21` (`versionCode = 1` /
`versionName = "0.1.0"`), `shared/openapi.yaml` v0.1.0. No SemVer tag can be cut
without deciding: restart at `v0.1.0` (reads as a downgrade from the documented
`v0.6.4`) or continue at `v0.7.0` / `v1.0.0`. The Pack 6 tag pattern alone cannot
resolve this — it is a release-blocking decision, Glenn's call.

Dedupe note: the fragmentation itself is WP-M11, owned by WP-F (Windows audit).
GC2-M1 is the unfiled consequence — the tag-cut decision the fragmentation forces.
It is not a re-filing of WP-M11; it is the reason no `release.yml` can ship first.

---

## The 7 minors

### GC1-m1 — `persist-credentials: false` missing on all 6 checkout steps (MINOR, NEW, VERIFIED)

`ci.yml:23, :50, :82, :104, :129`; `chain-eval.yaml:26`. No checkout step sets it,
so the default `true` applies and `GITHUB_TOKEN` stays in local git config for the
job duration while post-checkout steps run (`./gradlew` with third-party plugins in
the spoke jobs, `pip install` in the hub jobs). Not MAJOR: no job pushes via git,
PR-from-fork tokens are read-scoped, and exploitation requires a compromised
action/script in a push-context run. It is a one-line-per-checkout hardening fix
with zero maintenance cost, and it was **not** in the Geo audit's DP-D list (pip
pins, `paths:`, `concurrency`/`timeout-minutes`, SHA pinning, provenance/SBOM) or
the G2 findings, so it is genuinely new. Fix belongs with the SHA-pinning/DP-D
work, Glenn's browser (token cannot touch `.github/workflows/*`).

### GC2-m1 — No release-packaging entry point exists (MINOR, NEW, VERIFIED)

`scripts/` contains only `gen_spec_sheet.py`; Pack 6 §6.1's `./scripts/build_release.sh`
has no counterpart, and no script or workflow assembles the three release artifacts
together. A release here would need three artifacts from three separate paths that
today never meet: (a) hub Docker image — `ci.yml:149-156` already pushes to ghcr.io
on main pushes (`latest` + branch-SHA tags, no SemVer); (b) spoke APK/AAB — CI builds
only `assembleDebug` (`ci.yml:71`); release block unconfigured
(`spoke_kt/app/build.gradle.kts:25-29`, only `isMinifyEnabled = false`), no
`bundleRelease`, no signing, ABI splits 4 + universal APK (`:31-37`); (c) Command
Center exe — `tools/command_center/command_center.spec` (PyInstaller) exists, but
`dist/` is gitignored (`.gitignore:70`), no CI builds it, and code-signing is an open
question (`docs/WHITEPAPER_ARCHITECTURE_v1.md:756`). A `release.yml` needs a new
packaging script first, not just a trigger.

### GC2-m2 — The chain-eval widening has no carrier PR (MINOR, NEW, VERIFIED)

Recon spec §7 assigned the corrected `chain-eval.yaml` (add `main` to both triggers;
add `artifact-chain/spec/**` and `plan/**` to both `paths:` filters) to PR #69's
branch for browser upload. GC2 re-verified via `gh api …/pulls/69/files` against the
live head (`fix/rsi-repair @ c8656cb`): exactly 6 files, all under `artifact-chain/`,
**zero `.github/` files**. The widening currently has no carrier PR, and main's file
still covers only `council-chain-pilot` + `evals/**`. Merges to `main` touching
`artifact-chain/spec/**` or `plan/**` run no chain check at all. The underlying gap
(w-m4) is recon-owned; only the orphaning of its designated vehicle is new.
(Geo D-F12 stays open — do not close it when #69 merges.)

### GC3-MINOR-1 — Pre-PR bleed check is undocumented loop practice (MINOR, NEW, VERIFIED)

`git diff --name-only origin/main...HEAD` before opening/updating a PR is specified
in the notes (Pack 4 §4.1) and was used informally in Phase 2 (spec §12, PR-B:
"diff verified byte-identical"), but appears in none of `AGENTS.md`, `RULES.md`,
`docs/PR_WORKFLOW.md`, or the reconciliation spec (zero hits for `bleed` or
`diff --name-only`). Adjacent but not equivalent: `RULES.md` §1.3 "pass
integration/conflict checks against newly merged PRs" and `docs/PR_WORKFLOW.md` §3
"Correct head/base branch and no unintended files". One-line docs addition.
(The IndiOSINT Sensors/KG bleed case is the cautionary tale — cited from the notes
only, not re-audited.)

### GC3-MINOR-2 — Merge procedure not documented end-to-end in repo docs (MINOR, NEW, VERIFIED)

The full chain is mark ready → verify green head → verify MERGEABLE/CLEAN → merge →
confirm → prune. Repo-doc coverage, verified by grep across `AGENTS.md`, `RULES.md`,
`docs/PR_WORKFLOW.md`, `.github/`:

| Step | In-repo doc? |
|---|---|
| Mark ready | Yes — `RULES.md` §1.3; `docs/PR_WORKFLOW.md` §2.1 |
| Verify green head | Yes — `docs/PR_WORKFLOW.md` §3; `RULES.md` §1.3 |
| Verify MERGEABLE/CLEAN | **No** — zero hits for `MERGEABLE\|mergeable`. Lives only in the out-of-repo reconciliation spec §11 |
| Merge (owner only) | Yes, but **no merge method named** (merge commit vs squash) in any repo doc |
| Confirm merge commit on main | **Not as an explicit step** — only implied by `RULES.md:30` |
| Prune | Partial — `RULES.md:30`, `docs/PR_WORKFLOW.md:23`; no `git fetch --prune` / local-prune command in repo docs (only in spec §11) |

The procedure exists in fragments; the notes themselves concede the gap (§1.4):
"Treat 'mark ready, verify green head, verify MERGEABLE/CLEAN, merge, *then* delete
branch' as the real procedure; the handbook covers only the middle of it."

### GC4-m1 — `.gitattributes` gaps (MINOR, NEW, VERIFIED)

Full content, 7 lines (`.gitattributes:1-7`): LFS lines for
`spoke_kt/app/src/main/assets/rules/*.db` and `*.bin`, `* text=auto eol=lf`,
`*.py` / `*.dart` / `*.kt` `text eol=lf`, `*.bat text eol=crlf`. Gaps, verified
by `git ls-files --eol` + `git check-attr`:
- Missing `*.ps1 text eol=crlf` although **5 `.ps1` files are tracked**
  (`Start_PathfinderGod.ps1`, `spoke_kt/scripts/device-test.ps1`,
  `tools/chain-watcher.ps1`, `tools/ollama/Create_Local_Grunt.ps1`,
  `tools/ollama/Ensure_Local_Grunt.ps1`) — currently `i/lf w/lf` (works in
  PowerShell, contradicts the book's prescription).
- Missing `*.png` / `*.pdf` / `*.gguf` / `*.filamat binary` lines; `*.bin` is
  covered only via the path-scoped LFS line (`:2`). Tracked `.filamat` files
  exist (`spoke_kt/app/src/main/assets/pit/felt-1.76.0-r4.filamat`,
  `shadow-1.76.0-r4.filamat`, …) — currently `i/-text w/-text` (git
  auto-detects them binary, so the missing lines are latent, not live
  corruption). Zero `*.pdf`, zero `*.gguf`, zero `*.db` tracked — only one
  `*.bin` (`spoke_kt/app/src/main/assets/rules/pathfinder_rag_rules.bin`, LFS
  line confirmed applying).
- The `*.db` LFS line (`:1`) is **dead** — the `.db` was deleted (commit
  `ebbc33c`, "verify .bin rules asset instead of deleted .db").
Live risk nil today — hygiene, committable from this VM (not under
`.github/workflows/`).

### GC4-m2 — `set -euo pipefail` absent from all 5 multi-line `run:` blocks (MINOR, NEW, VERIFIED)

`ci.yml:37-40` (spoke-test LFS verify), `ci.yml:64-67` (spoke-build LFS verify),
`ci.yml:90-93` (hub-test pip install), `ci.yml:112-115` (hub-lint pip install),
`chain-eval.yaml:32-40` (broken-fixture step) — **0 of 5** have it. Also absent:
the deploy `appleboy/ssh-action` `script:` block (`ci.yml:150-155`,
`cd /opt/pathfinder-god; docker compose pull; …` on the remote host) and
`artifact-chain/evals/check-chain.sh:8` (`set -u` only). Nuance, verified: GitHub's
default Linux `run:` shell already supplies `-e` and `pipefail`, so the live bite
here is `-u` (unset variables) plus explicitness — not `-e`/`pipefail`. The one
pipe in CI (`ci.yml:39, :66`, `head -c 2 … | od … | tr …`) is guarded by an
explicit `test "$magic" = "1f8b" || (echo "::error::…" && exit 1)`. No `| tee`
anywhere in `.github/`.

### GC4-m2 scope note

GC4-m2's `set -euo pipefail` half is the same prescription GC5 lists as a small
addition to GP-B/DP-D (Pack 7). It is counted once, here.

---

## What GC1/GC2/GC4 verified (confirm-only, already tracked)

### GC1 — all 17 `uses:` tag-pinned, zero SHAs (VERIFIED)

`ci.yml` (16): `actions/checkout@v4` ×5 (`:23, :50, :82, :104, :129`);
`actions/setup-java@v4` ×2 (`:27, :54`); `actions/setup-python@v5` ×2 (`:84, :106`);
`actions/upload-artifact@v4` (`:73`); `docker/setup-buildx-action@v3` (`:131`);
`docker/login-action@v3` (`:133`); `docker/metadata-action@v5` (`:140`);
`docker/build-push-action@v5` (`:149`); `appleboy/ssh-action@v1` (`:166`);
`sarisia/actions-status-discord@v1` (`:186`). `chain-eval.yaml` (1):
`actions/checkout@v4` (`:26`). Loosest pin is `appleboy/ssh-action@v1`.
Correction to the task's expectation: **no `setup-gradle` exists anywhere** —
Gradle caching is via `cache: 'gradle'` on the two `setup-java@v4` uses
(`ci.yml:31, :58`). Tag-pin exposure already tracked (DP-D / GP-D, Glenn's D1).

### GC1 — Template 2 hostile audit re-run (VERIFIED)

- `pull_request_target`: **zero hits** in `.github/` — pwn-request hole does not exist.
- Script injection: **zero `${{ }}` inside any `run:` block** (full read of both
  files + grep). All `${{ }}` uses are safe positions: `env:` binding `IMAGE_NAME:
  ${{ github.repository }}` (`ci.yml:16`, owner-controlled); `with:` bindings for
  `env.REGISTRY`, `github.actor`, `secrets.*`, `steps.meta-hub.outputs.*`
  (`ci.yml:135–137, :142, :153–154, :168–170, :188`) — action inputs, never
  shell-evaluated. `if:` conditionals use only GitHub-controlled contexts
  (`github.event_name` / `github.ref`, `ci.yml:124, :162`). The `appleboy/ssh-action`
  `script:` block (`ci.yml:171–175`) is static commands, no interpolation. Confirms
  the Geo audit's CLEAN verdict.
- `continue-on-error`: **zero hits** in either file. The handbook §10.3 "two hits,
  both benign" refers to IndiOSINT `android.yml:82, 91`, not Pathfinder. One `set +e`
  in `chain-eval.yaml:33` is deliberate test-harness logic (captures
  `check-chain.sh` exit code, re-enables `set -e`, asserts `rc == 1` and greps for
  both planted faults) — **benign, not a mask**. No `|| true` anywhere.
- `dependabot.yml`: **VERIFIED ABSENT** — no Dependabot or Renovate config under
  `.github/` or anywhere; `.github/` contains only `PULL_REQUEST_TEMPLATE.md` and
  `workflows/`.
- Top-level `permissions:` / `concurrency:` / `paths:` / `retention-days` in
  `ci.yml`: **all absent** (verified). Present: job-level `permissions:` only —
  `docker-build` (`ci.yml:125–127`): `contents: read`, `packages: write`. No
  `timeout-minutes` anywhere. `paths:` is present only in `chain-eval.yaml`
  (`:12–14` and `:17–19`, scoped to `artifact-chain/evals/**` + the workflow file
  itself). All already tracked (DP-D, GP-B, G2-m1/G2-m2).

### GC1 — the three printed SHAs are REAL (VERIFIED LIVE, re-verified by this track via `gh api`)

- `actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683` → real commit,
  2024-10-23, `"Prepare 4.2.2 Release (#1953)"`; tag `refs/tags/v4.2.2` resolves
  to the identical SHA. Claimed v4.2.2 **confirmed**.
- `actions/attest-build-provenance@c074443f1aee8d4aeeae555aebba3282517141b2` →
  real commit, 2025-03-05, `"pin actions/attest reference by commit sha (#493)"`.
- `astral-sh/setup-uv@d4b2f3b6ecc6e67c4457f6d3e41ec42d3d0fcb86` → real commit,
  2025-04-16, `"Make sure uv installed by setup-uv is first in PATH (#373)"`.
Three-for-three real SHAs — rare for these books; these pins can be copied, not
just admired.

### GC2 — `ci.yml` job graph (VERIFIED in full)

Triggers (`:7-12`): `push: branches: [main, develop]`, `pull_request: branches:
[main, develop]`, `workflow_dispatch`. No `tags:`, no `paths:`, no `schedule`, no
top-level `permissions:` or `concurrency:`.

| Job | runs-on | needs | Notes |
|---|---|---|---|
| `spoke-test` (:20) "Spoke - Unit Tests" | ubuntu-latest | — | `setup-java@v4` `cache: 'gradle'` (:27-31); `./gradlew testDebugUnitTest` (:43) |
| `spoke-build` (:47) "Spoke - Build Android (debug)" | ubuntu-latest | `needs: spoke-test` (:53) — gating VERIFIED | `cache: 'gradle'` (:54-58); `./gradlew assembleDebug assembleDebugAndroidTest` (:71) |
| `hub-test` (:79) | ubuntu-latest | — | `setup-python@v5` `cache: 'pip'` (:84-88); unpinned `pip install pytest pytest-asyncio httpx` (:93-94) |
| `hub-lint` (:102) — the only lint job | ubuntu-latest | — | `cache: 'pip'` (:106-110); `ruff check app/ tests/` (:118); unpinned `pip install ruff` (:115). **No spoke lint job exists** — no `lint*` Gradle task anywhere |
| `docker-build` (:121) | ubuntu-latest | `needs: [hub-test]` (:124) only — **not** `hub-lint` | Job-level `permissions:` (:125-127); `if:` push-to-main or dispatch-on-main (:124); `cache-from/to: type=gha` (:155-156); pushes `latest` + SHA tags (:140-147) |
| `deploy` (:158) "manual only" | ubuntu-latest | `needs: docker-build` (:160) | `if: workflow_dispatch && ref == refs/heads/main` (:162); `environment: production` (:163); `appleboy/ssh-action@v1` (:166) |
| `notify` (:177) "Notify on Failure" | ubuntu-latest | **none** — `if: failure()` (:179) with no `needs:` | `sarisia/actions-status-discord@v1` (:186) |

**Matrix: none. `fail-fast`: none** (no `strategy:` block). **No `retention-days`
anywhere.** Artifact uploads: exactly one — `:73-77`,
`actions/upload-artifact@v4`, `name: pathfinder-god-debug-apk`, no
`retention-days` → GitHub 90-day default. Current `ci.yml` matches recon spec
§6's corrected file (LFS gzip-magic check at `:36-41` and `:63-68`; 7 jobs
intact). Recon §8's PR-M hunks are **NOT applied** — unpinned pip installs,
`docker-build needs: [hub-test]` (not `[hub-test, hub-lint]`), `notify` still
has no `needs:` — but those are w-m1/w-m2/w-m6, already owned by the recon spec;
cited, not re-filed.

### GC2 — `chain-eval.yaml` shape (VERIFIED)

Triggers (`:5-20`): `pull_request: branches: [council-chain-pilot]` with `paths:
['artifact-chain/evals/**', '.github/workflows/chain-eval.yaml']`; `push:`
identical; `workflow_dispatch` (`:20`). **Runs on PRs only to
`council-chain-pilot`, never to `main`.** Single job `chain-eval` (`:23`),
`runs-on: ubuntu-latest`, three steps: good fixture must pass (`:28-29`), broken
fixture must exit 1 naming `ORPHAN REQUIREMENT: R5` and `ORPHAN TASK: T2`
(`:31-43`), live-chain `check-chain.sh artifact-chain` (`:45-46`). Added by
merged PR #52 (commit `9481539`).

### GC2 — tag push triggers nothing (VERIFIED)

The `on:` block (`ci.yml:7-12`) has no `tags:` trigger in either workflow.
Additionally, even if triggered, `docker-build`'s `if:` (`:124`) requires
`github.ref == 'refs/heads/main'` and `deploy`'s (`:162`) requires
dispatch-on-main, so a tag push could not produce a versioned image or a deploy.
A `release.yml` is therefore required, not optional — there is no latent tag path.

### GC2 — tag-trigger form comparison (VERIFIED against repo evidence)

| Form | Source | Fit |
|---|---|---|
| `['v*.*.*']` | Pack 3 | Accepts non-numeric junk (`vX.Y.Z`); weaker than needed |
| `['v*']` loose | Pack 10 decoder | Matches any `v-` tag including `v-next`; too loose |
| `['v[0-9]+.[0-9]+.[0-9]+*']` tightest | Pack 6 §6.1 | **Recommended** — admits prerelease suffixes (`v0.1.0-alpha`, matching LexiForge's `v0.2.0-alpha` practice) while rejecting stray `v2`/`v-next` |

### GC2 — no release.yml / no tags / no signing (VERIFIED, cited not re-filed)

`.github/workflows/` contains exactly two files. `git ls-remote --tags origin`
returns **empty** — zero tags of any kind. No `SHA256SUMS` file or generation
step; no `signingConfig` — the only keystore hits are `.gitignore:27`
(`*.keystore`), the `RULES.md:24` never-commit rule, and
`SpokeCredentialVault.kt` (AndroidKeyStore runtime storage, not release signing).
Secrets in `ci.yml` are deploy-only (`SERVER_HOST`, `SERVER_USER`,
`SERVER_SSH_KEY`, `DISCORD_WEBHOOK`, `GITHUB_TOKEN`). Owned by G2-M5/GP-C
(Geo), WP-F (Windows), GR-M3 (Gradle), QP-I (QA).

### GC3 — branch protection re-confirmed 404 (VERIFIED, not a new finding)

`gh api repos/GhostMan612/pathfinder_god/branches/main/protection` → HTTP 404,
`{"message":"Branch not protected", …}` — re-checked 5 Dec 2026. (Plain
unauthenticated `curl` to the same endpoint returned 401; the `gh`-authenticated
call is the evidence.) This re-confirms the earlier verification. **Label
correction:** the Pathfinder QA audit file on disk contains no `M12` or `branch
protection` string — "QA-M12" is the **LexiForge** QA ID, not a Pathfinder one.
The Pathfinder substance is `RULES.md:34` (ruleset as a to-configure admin
action), geo audit §5/§8, and QA audit line 235. Cite those, not QA-M12.

### GC3 — CODEOWNERS / rulesets absent (VERIFIED)

`find . -iname 'CODEOWNERS'` → zero hits. `.github/` contains only
`PULL_REQUEST_TEMPLATE.md` and `workflows/`. `grep -ri 'ruleset' .github/` → zero
hits. Rulesets are documented only as an unexecuted to-do: `RULES.md:34` —
"Make the gate real on GitHub. Configure a branch ruleset for `main`: require a
PR and passing `Hub - Tests`, `Hub - Lint`, `Spoke - Unit Tests`, and `Spoke -
Build Android (debug)` checks; require conversation resolution and an up-to-date
branch; block force pushes and deletion…" — and `docs/PR_WORKFLOW.md:25–28`
(§4): "Editing repository Markdown does not enforce GitHub branch protection.
Verify ruleset enforcement in Settings before calling the workflow 'golden'."

### GC4 — mawk/strtonum trap does not exist in this repo's CI path (VERIFIED)

Gradle audit C4 cited, not re-filed. `grep -rn -E
'\b(awk|gawk|mawk|nawk|sed|strtonum)\b' .github/` → **zero word-boundary hits**
(naive substring grep false-positives on `PULL_REQUEST_TEMPLATE.md:22`
"addressed" and `ci.yml:40,67` "materialize" — not `sed` usages). Adjacent, in
the CI path: `artifact-chain/evals/check-chain.sh:47-51` (invoked by
`chain-eval.yaml`) **does** use `awk`, but portably — comment at `:47-49`:
"Word boundaries are written portably (no `\b`) so the script works under gawk
and mawk alike", no `strtonum`, no `\b`. **VERIFIED mawk-safe.**

### GC4 — `::set-output` zero hits, and no step outputs at all (VERIFIED)

`grep -rn 'set-output' .github/` → zero hits. This closes the notes' open queue
item (§7.2: "the grep covered `github.event`, not `set-output` — queue it").
Bonus, same sweep: `grep -rn -E 'GITHUB_OUTPUT|GITHUB_STEP_SUMMARY|GITHUB_ENV'
.github/` → zero hits — no step outputs or run summaries anywhere in either
workflow.

### GC4 — secret-leak gate absent (VERIFIED, cited)

`grep -rni -E 'gitleaks|leak_scan|leak-scan|secret.?scan|push.?protection|
trufflehog|detect-secrets' .github/ tools/ .pre-commit-config.yaml` → zero hits.
`git ls-files | grep -iE 'gitleaks|pre-commit|leak'` → zero tracked files. No
`.pre-commit-config.yaml`; no `tools/leak_scan.py`. (IndiOSINT's
`tools/leak_scan.py` + CI gate remains the portable template; this repo has
none.) Exposure surface, for scale: the deploy job consumes
`secrets.SERVER_HOST`, `secrets.SERVER_USER`, `secrets.SERVER_SSH_KEY`
(`ci.yml:144-148`) and `secrets.DISCORD_WEBHOOK` (`ci.yml:158-166`). No leak has
been recorded in this repo.

### GC4 — Python pin matches, no finding (VERIFIED)

`ci.yml:86,108` `python-version: '3.14'` = `hub/Dockerfile:7,23` `FROM
python:3.14-slim` (both stages) = local venv 3.14.6 (`AGENTS.md`). The
handbook's `3.12` pin is the stale one, as the notes already record.

### GC4 — minutes-cap ranking for THIS repo (VERIFIED)

`concurrency` in `ci.yml`: **absent** (own read). `paths:` in `ci.yml`: **absent**
(`chain-eval.yaml:12-14,17-19` does have `paths:` — the in-repo precedent).
`retention-days`: **absent** (`ci.yml:74-78` debug-APK upload → 90-day default;
one debug APK per main push). Docs-only sizing: **1 of the last 20** plain-log
entries is docs-only (`c660ab1`, single file
`artifact-chain/decisions/DECISIONS.md`) = **5%**; **8 of the last 50**
first-parent commits are docs-only merges (`7cc5735`, `df54ea4`, `540b24b`,
`6f2c56b`, `b7d1d6f`, `8bba90e`, `9419a22`, `5393ea8` — all `docs/*` PR merges)
= **16%**. Caveat: mixed commits (`b5cdad8`: 26 files/16 docs; `645e3fe`:
22/9; `167dff0`: 37/30) would NOT be skipped by a docs-only `paths:` exclusion.
**Ranking: (1) `concurrency: cancel-in-progress` > (2) `paths:` filters > (3)
`retention-days`.** (1) wins because the dominant pattern is rapid successive
merges (PRs #52–#56 in the last 20 log entries), each triggering a full 7-job
run including two Gradle jobs plus a `docker-build` on main — every superseded
run is pure waste, and queue waits already run 20+ min when backed up. (2)
saves ~1 in 20 recent main pushes outright (up to ~1 in 6 over the longer
docs-branch cadence). (3) saves storage, not minutes. Glenn's 4 Dec call (main
CI informational only, never a gate) is consistent with `ci.yml` — nothing in
the file gates on main green, so cancelling superseded main runs during a wave
is acceptable, not a malfunction.

---

## Verified clean under the Git/CI-CD lens

- **Script injection: clean.** Zero `${{ github.event.* }}` in any `run:` block
  (geo C-C3, QA line 142; re-confirmed by worktree grep at `804b345`). Only
  `github.event_name` in `if:` conditions (`ci.yml:124,162`) — not a shell
  vector. Closes the notes' queued Template 3 grep for this repo.
- **No `pull_request_target` anywhere** (zero hits) — pwn-request hole does not exist.
- **No raw `${{ }}` in `run:` blocks; `env:`-binding pattern is the prescribed one.**
- **Caches live:** `cache: 'gradle'` on both `setup-java` uses (`ci.yml:31,58`);
  `cache: 'pip'` on both `setup-python` uses (`ci.yml:87,109`); Docker
  `cache-from/to: type=gha` (`ci.yml:155–156`).
- **`needs:` gates live:** `spoke-build needs: spoke-test` (`ci.yml:48`);
  `docker-build needs: [hub-test]` (`ci.yml:123`); `deploy needs: docker-build`
  (`ci.yml:161`). (The *missing* gates — docker-build not gated on hub-lint,
  notify with no `needs:` — are DP-D / spec §8, not clean.)
- **`.gitattributes` present:** LFS lines for `*.db`/`*.bin` + `* text=auto eol=lf`,
  `*.py`/`*.kt`/`*.dart` LF, `*.bat` CRLF (caveats: no `*.ps1 eol=crlf` line —
  GC4-m1; `*.db` line dead — GC4-m1).
- **`workflow_dispatch` present in both workflows** (`ci.yml:12`,
  `chain-eval.yaml:20`).
- **Zero `continue-on-error`, zero `|| true`, zero `::set-output`** in Pathfinder
  workflows (worktree grep confirms all three).
- **No secrets or build folders tracked:** `git ls-files` finds nothing except
  the safe `hub/.env.example` and five intentional `.filamat` assets (geo §5).
  `.gitignore` covers `.env`, `*.key`, `*.keystore`, `*.jks`,
  `google-services.json`, `build/`/`dist/`, `*.db`/`*.sqlite*`, `*.apk`/`*.aab`,
  `data/tls/`.
- **No matrix / no multi-OS multiplier; minutes cap not binding for Pathfinder
  alone:** all 7 jobs single-OS `ubuntu-latest`; Docker-audit API measurement
  ≈3.1 job-minutes/run (geo C-C4). No floating `windows-latest` — there are no
  Windows jobs at all, so the notes' Template 2 "floating windows-latest" flag
  is N/A for this repo.
- **OIDC correctly absent** (no `id-token: write` anywhere; inert — no cloud
  deploy in this stack).
- **Merge rules documented in-repo:** `RULES.md` §1.3 + `docs/PR_WORKFLOW.md`
  §2–3 document draft-while-incomplete, verify-before-ready, owner-only merge,
  and "delete merged branches only after verifying the merge and with owner
  authorization". Merge practice is merge commits, deliberate and consistent
  (spec §11). Gap, not clean: the literal tokens `MERGEABLE`/`CLEAN` never
  appear in either doc (GC3-MINOR-2).

---

## Corrections to earlier audits and to the notes

### Book corrections (all verified real — what changes is stated per item)

1. **Pack 8 §2 names the token-scope limit; the 4-pack was silent.** "Standard
   fine-grained PATs without the workflows scope cannot push edits to
   `.github/workflows/*.yml`." What changes: nothing in procedure — the
   constraint was already verified 30 Nov 2026 (tree-creation 404s) and every
   workflow plan is already draft-from-here / Glenn-applies (spec §6–§8, GP-B/GP-C,
   DP-D). The book can now be cited as the source instead of only the local
   verification.
2. **Pack 8 §1's draft-PR lifecycle violates Rule 11 — and the 4-pack's thinner
   merge story hid the gap.** The book prints `gh pr ready && gh pr merge
   --squash --delete-branch` (notes §8.1, lines 890–891), chaining the branch
   delete after the merge — the exact pattern that killed LexiForge PR #23's head
   branch on 4 Dec. The 4-pack never gave the merge command at all and never
   mentioned draft PRs (notes §1.4). Correct form, always: `gh pr ready` →
   verify the merge commit on main (`gh pr view --json state,mergedAt,mergeCommit`)
   → *then* delete the branch as a separate step. GitHub-side auto-delete (fires
   only after a *successful* merge) is mechanically safe and distinct from the CLI
   chain, but the CLI chain stays forbidden. **Second Pathfinder-specific error
   in the same line: `--squash` contradicts this repo** — Pathfinder merges use
   merge commits, not squash (spec §11, `merge_method: "merge"`; PR #56 merged as
   merge commit `804b345`; geo audit C-C1). The book's squash rule holds for
   LexiForge/Tagger/vault loops only. **Correction to the task premise:** the
   4 Dec PR #23 lesson is **not** in `~/workspace/pathfinder-god/AGENTS.md` —
   grep of both the worktree copy and the main-clone copy finds no "never chain"
   / "PR #23" / "delete branch" text. Per `MEMORY.md` the lesson was recorded in
   the LexiForge repo's `AGENTS.md`; on disk here the phrase "Never chain a
   branch delete" appears only in the IndiOSINT and Vision Engine reconciliation
   specs. This repo's own equivalent is `RULES.md:30` — "Never delete an unmerged
   branch; delete merged branches only after verifying the merge and with owner
   authorization." Also `docs/PR_WORKFLOW.md:23`.
3. **Pack 7 §3's mawk fix prescribes the cure for the Gradle book's broken
   `strtonum()` script.** The Gradle book's Pack 6 16 KB CI script uses
   `strtonum()`, a gawk extension; `ubuntu-latest` ships mawk, which lacks it —
   the gate fails (or passes vacuously) on the very runners the book prescribes
   (Gradle audit C4). Pack 7's prescription: write hex/math/ELF checks in
   python3 + `set -euo pipefail` on every bash step. What changes: GR-D's gate
   script must be the fixed python3 form; any KP-H/QP-I implementation copying
   the Gradle Pack 6 script verbatim inherits the bug. Second scope fix from the
   same correction: the book's script checks only `lib/arm64-v8a/*.so`; the spoke
   ships all four ABIs + universal APK, so the gate must `readelf` every `.so`
   in the unzipped APK (scoped to 64-bit ABIs per GR-m16).
4. **Pack 10's 20-row decoder is a true superset; the Graphics book's decoder
   regressed.** Notes §10.2 (verified row-by-row against the 4-pack notes): all
   13 original rows preserved verbatim + 7 new Packs 4–9 rows. Graphics audit C1:
   the Graphics 10-pack's 15-row decoder drops 7 of its 4-pack's 13 rows with no
   replacement. What changes: for Git/CI-CD citations the new 20-row decoder is
   safe to use; for Graphics, keep both decoders. No Pathfinder finding changes
   — the Graphics audit verified no earlier Pathfinder audit cited the graphics
   4-pack decoder rows. One caveat inside the good decoder: its tag row uses the
   loose `['v*']` form; use the tighter Pack 6 form (item 5).
5. **Pack 6 tag-pattern disagreement — use the tighter form.** Blueprint uses
   `['v[0-9]+.[0-9]+.[0-9]+*']`, the cheat strip below it uses `['v[0-9]+.*']`
   (would also match a stray `v2` tag). Full picture from reading: there are
   actually **four** forms in the book — Pack 3 §3.2 `['v*.*.*']`, Pack 6
   blueprint (tightest), Pack 6 strip, decoder `['v*']` (loosest). The blueprint
   form governs.
6. **Pack 2 starter tag-pins vs Pack 3 §3 / Pack 5 SHA demand — internal
   contradiction, survives into the 10-pack.** The §2.2 starter pins
   `actions/checkout@v4` / `actions/setup-python@v5` by tag while Pack 3 §3 and
   Pack 5 demand full 40-char SHAs. Packs 1–3 are reproduced verbatim, so the
   contradiction is intact. What changes: follow Pack 3/5 (SHA + Dependabot),
   not Pack 2's starter; the starter is the convenient form, not the hardened
   form. Decision still Glenn's (notes D1 / geo D5). The book's own inconsistency
   runs the other way too: Pack 7's composite-action example SHA-pins while Pack
   2 tag-pins (notes §7.1) — Pack 7 follows Pack 5, Pack 2 does not.
7. **Other book-internal contradictions found by reading:**
   - Cache savings, two numbers: §2.4 claims 50–80%, Golden Rule 5 claims 60%
     — same claim twice (notes flag it). Treat as "roughly half or better", not
     a benchmark.
   - Template 2's token placeholder vs §3.2: Pack 10 §10.3 Template 2 writes
     `GH_TOKEN: <redacted>`; §3.2 correctly uses `${{ secrets.GITHUB_TOKEN }}`
     (notes §3.2 flags it). Use the §3.2 form; never paste a real token.
   - Pack 7's uv example assumes a `uv.lock` that doesn't exist: `uv sync
     --frozen` in the composite-action template; neither hub nor vault has
     `uv.lock` (Python audit D10, pip → uv migration still open; Python audit
     PA-m16/C4). Adopt the *shape* (composite action + `shell: bash` +
     `set -euo pipefail` + SHA-pinned setup step); the uv half waits on D10.
   - Pack 8 promises merge queues, delivers nothing: "Merge Queues" is in the
     pack title; there is no body text (notes §8.2). Do not adopt on the title
     alone — a queue would serialise wave merges and kill parallel-loop
     throughput.
   - Golden Rules, corrected for Glenn (notes §10.4): Rule 1 "green PR checks"
     must mean green on the **PR head**, not main (Glenn's 4 Dec call: main CI
     informational only); Rule 7's OIDC half is inert (no cloud anywhere); Rule
     5's 60% vs §2.4's 50–80% (above). Rules 9–12 (token scope, draft-ready,
     never-chain-delete, 2,000-min cap) are still absent from the book entirely
     — Pack 10 Template 1 must have them added before pasting, or the agent it
     instructs will write a workflow assuming the handbook's thinner merge story.
   - `fail-fast: false` vs the minutes cap: Pack 2 §2.2 prescribes it; the book
     never mentions the 2,000 min/month cap anywhere (notes §2.2). A failing leg
     keeps burning minutes on the other legs — use only where the full
     diagnostic matrix is worth the spend.
   - **Notes D3 vs the repo's own ruleset spec (book-vs-repo contradiction):**
     notes D3 (§8.1) says scope any ruleset to *skip* "require branches to be
     up to date" (wave friction). But `RULES.md:34` — the repo-canonical ruleset
     spec — explicitly *requires* an up-to-date branch, plus the four named
     checks (`Hub - Tests`, `Hub - Lint`, `Spoke - Unit Tests`, `Spoke - Build
     Android (debug)`), conversation resolution, and force-push/deletion blocks.
     The book's advice is generic; `RULES.md` is repo-canonical. Glenn decides;
     do not present D3's skip as settled for Pathfinder.

### Corrections to the notes' claims about THIS repo

1. **"Squash-merge is his loop's merge mode (all wave merges were
   squash-merges)" is false for pathfinder_god.** Notes §1.4 and §8.2 both
   assert it, but spec §11 line 407 states merge commits are this repo's
   established pattern ("all past merges used merge commits, not squash"), and
   §12 confirms PR-A #56 merged as merge commit `804b345`. The Pack 8 lifecycle
   one-liner is therefore wrong for this repo twice over (squash + chained
   delete). Note the notes already contradict themselves on this point: §8.2
   admits LexiForge PRs #1–#7 were true merge commits, not squash merges.
2. **Count correction (Geo audit §G2-m1 line):** "All 16 third-party action
   uses" is true for `ci.yml` alone but the repo total is **17** — 16 in
   `ci.yml` + 1 in `chain-eval.yaml:26`. All 17 tag-pinned, zero SHA.
3. **Precision note (handbook "Verified workflow state" Pathfinder row):** the
   row's `permissions: —` / `paths: —` collapses two files. Accurately:
   `ci.yml` has no top-level `permissions:` but does have a job-level block
   (`docker-build`, `:125–127`), and `paths:` is absent in `ci.yml` but present
   in `chain-eval.yaml` (`:12, :17`). The row's substance (top-level gaps) is
   correct; the collapse hides the two exceptions. The row is otherwise accurate
   ("`ci.yml`, `chain-eval.yaml` … `cache: 'gradle'`; `needs: spoke-test`") but
   incomplete: it omits `cache: 'pip'` in both hub jobs (`ci.yml:88,110`), the
   single `upload-artifact` with no `retention-days` (90-day default), and that
   `chain-eval.yaml` triggers only on `council-chain-pilot`. No falsehood; add
   the three details.
4. **§9.1 `*.pdf` rationale does not apply here.** The notes say the `*.pdf
   binary` line matters "for every repo carrying handbook PDFs under
   `docs/handbooks/`". This repo has **no `docs/handbooks/` directory and zero
   tracked `*.pdf` files** (also zero `*.gguf`). The missing `*.pdf`/`*.gguf`
   lines are latent, not a live corruption vector here. (The `*.ps1` gap and
   the dead `*.db` line are the live `.gitattributes` items.)
5. **Recon spec §7 header comment** ("Runs on main and council-chain-pilot")
   describes the *proposed* corrected file, not current main — current main's
   comment correctly says "Scoped to the pilot branch only"
   (`chain-eval.yaml:8`). Do not quote §7's comment as current state.
6. **Geo audit C-C1–C-C6 stand, restated:** (C-C1) notes §1.4's squash-merge
   claim is **wrong for Pathfinder** — merge commits per spec §11; (C-C2) the
   notes' pre-merge `ci.yml` grep is **stale on W1 only** (fixed by #56), true
   on the rest; (C-C3) the queued script-injection grep is **resolved: clean**;
   (C-C4) the 2,000-min-cap urgency is **overstated for Pathfinder alone**
   (~3.1 min/run); (C-C5) the notes' cross-repo workflow claims
   (LexiForge/Tagger/vault/TCS) are **unverifiable from the Pathfinder audits**
   — do not present them as cross-repo state; (C-C6) queue-wait 20+ min is
   **suspected only**.
7. **§10.3 Template 2 results conflate cross-repo hits as one list.** For
   Pathfinder specifically: `@v4` tags flagged (17 uses) — true;
   `pull_request_target` clean — true; unquoted `${{ }}` clean — true; missing
   concurrency flagged — true; missing `.gitattributes` flagged "7 of 9 repos"
   — correctly excludes Pathfinder. But the "floating `windows-latest`" flag,
   the two `continue-on-error` hits (IndiOSINT `android.yml:82,91`), and the
   `|| true` hits (Atlas/TacPlanShooter) are **other repos'** — Pathfinder has
   no Windows jobs, zero `continue-on-error`, zero `|| true`. The summary is
   cross-repo, not Pathfinder-specific.
8. **"No `release.yml` in any repo" / "no `dependabot.yml` / `CODEOWNERS` in any
   repo"** — verified for Pathfinder (none in the worktree); the cross-repo half
   is unverifiable from the Pathfinder audit set (geo C-C5).

### Cited, not counted (already owned by earlier plans)

| Item | Owning plan | Git/CI-CD book adds? |
|---|---|---|
| GP-B — CI hardening remainder (top-level `permissions:`, `retention-days: 7`, `$GITHUB_STEP_SUMMARY` counts, composite action, `.gitignore` `node_modules/`/`out/`) | GP-B (geo §6) | Small additions: `persist-credentials: false` (GC1-m1, one line, no maintenance cost); zizmor + actionlint as a lint job (Pack 5 §5.2 — runnable read-only from here today); `set -euo pipefail` on bash steps (GC4-m2 — applies to the duplicated LFS-verify steps GP-B extracts). Everything else restates GP-B. |
| GP-C — Release practice (G2-M5) | GP-C (geo §6), needs Glenn's D4 | Yes, Pack 6 blueprint details: pinned runners, `actions/attest-build-provenance` + `attestations: write`, `--draft` first, `--verify-tag`, never-re-tag rule, debug-symbols/`mapping.txt` archive row. GP-C itself has only tag trigger + SHA256SUMS + smoke check. Caveat: the blueprint's `windows-2022` runner is TCS-shaped; Pathfinder's release would run on `ubuntu-latest`. |
| DP-D — CI repair (docker-build needs hub-lint, notify `needs:`, chain-eval widening, deploy fix, stale `.gitignore` negation, pip pins, `paths:`, `concurrency:` + `timeout-minutes`, SHA pins, `provenance:`/`sbom:`) | DP-D (+ spec §8 hunks for the `ci.yml` half) | Small additions: `persist-credentials: false` and zizmor/actionlint (same as GP-B row); nothing new on any DP-D item itself. `permissions: contents: read` top-level belongs to GP-B's sliver, not DP-D. |
| GR-C6 — book workflow violates repo rules | DP-D / GP-B (the gaps it names) | Nothing new — and the Git book is itself a second negative example: its Pack 2 starter is tag-pinned with no `paths:` and no `concurrency:`, the same three violations. The Gradle book's one genuine addition stands: the `r0adkll/upload-google-play@v1` trust warning (third-party action receiving signed AAB + Play service-account credentials — trust review + SHA pin before use). |
| GR-E — Release lane (K2, GR-M1, GR-M3, GR-m1, GR-m2; gated on D3) | GR-E (Gradle §"Plans"), gated on Gradle D3 (amend `AGENTS.md:43`) | Yes, same Pack 6 additions as GP-C (provenance, `--draft`, `--verify-tag`, never-re-tag, `mapping.txt` archive) plus the Android half already detailed in the Gradle audit's "already covered" table (`bundleRelease` vs `assembleRelease`, keystore decode into `$RUNNER_TEMP` + `if: always()` cleanup, `apksigner verify --verbose`). Signing route still open (Windows D1 / Gradle D6). |
| QP-I — Release-variant gate: `lintVitalRelease` + ADB smoke | QP-I (QA §"Plans") | Partial: release.yml wiring + provenance + `mapping.txt` upload (Pack 6). Nothing on the lint leg — the Git book never names `lintVitalRelease` (Gradle C5: Gradle book's `lintProDebug` §9.2 vs `lintProRelease` §9.3 contradiction resolves to QP-I's `lintVitalRelease`). QP-I's ADB smoke script shape is not in the book; QP-I's script stands. |
| QP-B — Hub contract suite (QA Q-M4) | QP-B (QA §"Plans"), needs Glenn's D4 | Nothing. QP-B is a hub test suite; the Git book has no test-content angle. (Label correction, Python audit §3: keyless mutating POSTs are Q-M4 → QP-B, *not* QP-D; QP-D is JUnit failure artifacts.) |
| WP-F — release.yml + version truth + GH Releases publish | WP-F (Windows §"Plans") | Small delta: WP-F already specifies `windows-2022`, SHA pins, `permissions:` + `concurrency:` + `timeout-minutes`, SHA256SUMS + download-back verify. Book adds only provenance/attestation, `--draft` first, and the never-re-tag rule. |
| PA-m16 — Pack 9 CI angles, Python-specific | PA-J (Python §"Plans"); decision D3 (pip → uv) | Nothing new beyond what PA-m16 already recorded. Git book corroborates: the three printed SHAs are verified real, and adds only `persist-credentials: false` + zizmor/actionlint. The `uv` half still waits on D3. |
| K10-J — Perf hygiene + release measurement | K10-J (Kotlin-10pack §7) | Nothing on measurement. The book adds no JankStats/FrameMetrics/Macrobenchmark/Perfetto. Only the prerequisite: Pack 9's `assembleRelease` step is what makes any release measurement possible. Baseline Profiles / release-perf verification remain device-gated follow-ups inside K10-J, needing KP-H/QP-I first. |
| G2-M5 — No release/tag practice at all | GP-C (geo §6), needs Glenn's D4 | Same Pack 6 additions as the GP-C row. Verified still true at `804b345`: `git tag -l` empty; no `on: push: tags:` in either workflow. |
| D-F12 — chain-eval covers neither `main` nor `spec/`/`plan/` | DP-D + spec §7 (browser upload onto `fix/rsi-repair`, PR #69) | Nothing new. The fix is already specced. Correction stands (geo §3/§7, spec §12): PR #69 does NOT widen chain-eval despite its title — zero `.github/` files. Do not close D-F12 when #69 merges. |
| W1 + W2 (stale `.db` check in `ci.yml`, ruff F401) | **Done — PR #56, merged as `804b345`** | Nothing — both closed. W1: both spoke jobs now run the `.bin` gzip-magic check (`ci.yml:37–40`, `:64–67`); W2: ruff clean. Main CI on `804b345` verified fully green (all 7 jobs, spec §12). |
| M4 — Hub has no versioned migration path | **No PR** (spec §10; morning audit line 64) | Nothing. The Git book has no migration content. (Python audit §3: Alembic is the same unmade decision.) |
| K2 — CI never builds a minified release | KP-H + QP-I | Pack 6 additions only (`mapping.txt` archive row, provenance, `--draft`, never-re-tag). Exact release block / `@Keep` table / CI shape already supplied by the Gradle audit. Still gated on Gradle D3 (house-rule amendment) and the signing decision. |

---

## PR plans (GC-A–GC-H, drafts only)

**Suggested order: GC-E + GC-G first** (code/docs-only, committable from this VM,
no decisions), **then GC-A** (draft-from-here, no decision), **then GC-F**, **then
GC-D**, **then GC-B / GC-C / GC-H after D1/D2/D3.**

### GC-A — Workflow hardening batch (GP-B/DP-D remainder + GC1-m1)

Draft-from-here — Glenn applies via browser (token cannot touch
`.github/workflows/*`). Full YAML in the plan; the plan must contain the complete
corrected `ci.yml` hunks, not a description. Contents: top-level `permissions:
{ contents: read }`; `concurrency: group: ${{ github.workflow }}-${{ github.ref
}}`, `cancel-in-progress: true` (PRs; main runs cancelling during a wave is
acceptable per Glenn's 4 Dec call — main CI is informational only);
`paths:` filters skipping docs-only pushes (`docs/**`, `*.md` — keep the
`chain-eval.yaml` precedent in mind: `paths:` on the workflow file itself);
`retention-days: 7` on the debug-APK upload; `persist-credentials: false` on all
6 checkout steps (GC1-m1); `timeout-minutes` per job. **Acceptance:** `gh pr
checks` green on the PR head; `zizmor` + `actionlint` clean (run read-only from
here first); no job behaviour change other than the hardening.

### GC-B — SHA pinning + Dependabot (Pack 5)

**Gated on D1.** Draft-from-here — Glenn applies via browser. Pin all 17 `uses:`
lines to 40-char SHAs with trailing version comments (the three verified SHAs
are `actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683 # v4.2.2`,
`actions/attest-build-provenance@c074443f1aee8d4aeeae555aebba3282517141b2 #
v2.2.3`, `astral-sh/setup-uv@d4b2f3b6ecc6e67c4457f6d3e41ec42d3d0fcb86`; the
remaining 14 pins must be resolved live at build time, not guessed). Add
`.github/dependabot.yml` (weekly, `github-actions` ecosystem) — note the
`dependabot.yml` token test is still unrun (it lives under `.github/` but not
`.github/workflows/`; whether this VM's token can touch it was never tested —
verify before assuming the file can be pushed from here). Add a zizmor +
actionlint lint job. **Acceptance:** every `uses:` SHA-pinned; Dependabot opens
its first bump PR; CI green on the head.

### GC-C — release.yml + version truth + packaging script (Pack 6, GC2-M1, GC2-m1)

**Gated on D2.** Draft-from-here — Glenn applies via browser. (1) Version truth
first: resolve GC2-M1 (restart at `v0.1.0` vs continue `v0.7.0`/`v1.0.0`) and
reconcile `RELEASE_NOTES.md` + the six `0.1.0` literals (WP-M11). (2) New
`scripts/build_release.sh` assembling the three artifacts (hub image, spoke
APK/AAB via `bundleRelease` once GR-E lands, Command Center exe) — GC2-m1.
(3) `release.yml` per the Pack 6 blueprint: tightest tag form
`['v[0-9]+.[0-9]+.[0-9]+*']`, `ubuntu-latest` (not the blueprint's
`windows-2022` — TCS-shaped), `permissions: { contents: write, id-token: write,
attestations: write }`, SHA-pinned actions, `set -euo pipefail`, SHA256SUMS.txt,
`actions/attest-build-provenance`, `gh release create --generate-notes
--verify-tag --draft` first. Diff against the vault draft at
`~/workspace/your_files/godot4-asset-vault-release-workflow.yml` before applying
either. Signing route stays open (Windows D1 / Gradle D6) — the blueprint signs
nothing itself. **Acceptance:** a `v*` tag cut in a dry run produces a draft
release with all three artifacts + SHA256SUMS + provenance; no tag push triggers
`ci.yml` (verified — it doesn't today).

### GC-D — Chain-eval widening carrier (GC2-m2, D-F12)

Draft-from-here (browser upload) or draft PR. Apply spec §7's corrected
`chain-eval.yaml` (add `main` to both triggers; add `artifact-chain/spec/**` +
`plan/**` to both `paths:` filters) onto a carrier — PR #69's branch has zero
`.github/` files, so it needs a new vehicle (a fresh branch off main, or the
browser web-editor upload onto `fix/rsi-repair` as spec §7 originally
prescribed). Fold in the recon spec §8 `ci.yml` hunks while there (notify
`needs:`, docker-build needs hub-lint, pip pins — recon-owned, cited).
**Acceptance:** a merge to `main` touching `artifact-chain/spec/**` triggers the
chain check; D-F12 closes only when the widened file is live on main.

### GC-E — `.gitattributes` completion (GC4-m1)

**Normal draft PR plan — committable from this VM** (not under
`.github/workflows/`). Add `*.ps1 text eol=crlf`; add `*.png binary`, `*.pdf
binary`, `*.gguf binary`, `*.filamat binary`; drop the dead `*.db` LFS line
(`:1`, no `.db` tracked) or scope it to the rules path if a `.db` ever returns.
**Acceptance:** `git ls-files --eol` shows the 5 `.ps1` files as `i/lf w/crlf`
after a renormalize, `*.filamat` as `binary`; no file content changes in the
diff (attributes only).

### GC-F — Shell hygiene batch (GC4-m2 + GP-B sliver)

Draft-from-here for the workflow part; the `check-chain.sh` part is a normal
draft PR. Add `set -euo pipefail` to all 5 multi-line `run:` blocks
(`ci.yml:37,64,90,112`; `chain-eval.yaml:32`), to the deploy `ssh-action`
`script:` block (`ci.yml:150-155`), and complete `check-chain.sh:8` (`set -u`
only today → `set -euo pipefail`, keeping the deliberate `set +e`/`set -e`
toggle in the broken-fixture step). Add a `$GITHUB_STEP_SUMMARY` counts step
(GP-B sliver — "## N/N Passed" on the run page). **Acceptance:** CI green on
the head; the broken-fixture step still asserts `rc == 1` and greps both
planted faults; no step's exit-code semantics change.

### GC-G — Loop-rules docs (GC3-MINOR-1, GC3-MINOR-2, Rules 9–12)

**Normal draft PR plan — docs-only, committable from this VM.** In `RULES.md`
§1.3 + `docs/PR_WORKFLOW.md` §2–3, document: (1) the pre-PR bleed check
(`git diff --name-only origin/main...HEAD`) before opening/updating a PR;
(2) the merge procedure end-to-end — mark ready, verify green head, verify
MERGEABLE/CLEAN, merge (merge commit, this repo's pattern — **not** squash),
confirm the merge commit on main, then prune as a separate step (never chained
— Rule 11, with the PR #23 lesson cited via `RULES.md:30`); (3)
worktree-isolated loop operation (borderline observation from GC3 — real
practice, undocumented); (4) append Glenn's Rules 9–12 to the Golden Rules
when quoting them (token scope — already in the book; draft-ready,
never-chain-delete, 2,000-min cap — still absent from the book). **Acceptance:**
every step of the chain is findable by grep in exactly one of the two docs;
the Pack 8 one-liner appears nowhere in the repo.

### GC-H — Ruleset + CODEOWNERS (Pack 8)

**Gated on D3.** Browser/Settings action for the ruleset (not a PR): scope to
block force-push + block deletion on `main` + require PR-head status checks
(the four named checks from `RULES.md:34`). **Conflict to resolve first:**
`RULES.md:34` prescribes "require branches to be up to date"; notes D3 says
skip it (wave friction) — Glenn decides which governs; do not present D3's
skip as settled. Do NOT require main green (merge-loop rule). CODEOWNERS file
(solo-author + agents as the only other committers; auto-reviewer + the
"hostile audit" step) is a normal draft PR, committable from here.
**Acceptance:** ruleset visible in Settings; a test PR shows the required
checks; CODEOWNERS assigns the hostile-audit reviewer.

---

## Decisions needed from Glenn

- **D1 (carried, GC-B):** SHA pinning + Dependabot — pin all 17 third-party
  actions to 40-char SHAs (Atlas already done; 8 repos tag-pinned) and add
  `dependabot.yml` (weekly, github-actions ecosystem) — or stay on major-version
  tags. Cost of SHAs: every bump is a workflow-file edit through Glenn's
  browser/token, since this VM cannot touch `.github/workflows/*` and no
  Dependabot exists anywhere to automate it.
- **D2 (new, GC-C):** release.yml adoption + **version-number decision
  (GC2-M1)** — restart at `v0.1.0` or continue `v0.7.0`/`v1.0.0` — and which
  repo first (TCS — Windows pin + signing + v2.3.0 shape; LexiForge —
  mapping.txt archive + lexicon asset; vault — draft already written, diff
  Pack 6 against it before applying). Signing route still open (Windows D1 /
  Gradle D6: Azure Trusted Signing vs SignPath vs staying unsigned).
- **D3 (new, GC-H):** Rulesets on main — scope to block force-push + block
  deletion + require PR-head status checks; explicitly resolve the
  `RULES.md:34` vs notes-D3 conflict on "require branches to be up to date"
  (repo-canonical prescribes it; the book says skip it for wave friction).
  LexiForge first — main is unprotected (404, re-checked 5 Dec).
- **D4 (carried):** M7 patch + LexiForge twin — apply the Tagger M7 patch
  (remove `pull_request: branches: [main]` from both workflows so non-main-base
  PRs get CI) and make the same one-line fix in LexiForge `ci.yml`, which has
  the identical restriction. Both are Glenn-applies (token scope).
- **D5 (carried):** `.gitattributes` adoption order — TCS first (Windows/WSL,
  `.ps1`), then the other six repos missing one. Committable from this VM (not
  a workflow file). Pathfinder's completion is GC-E.
- **D6 (carried):** Composite actions vs reusable workflows — composite first
  (one repo's repeated setup, Pack 7 §1) or reusable `workflow_call`
  (cross-repo, needs an owning repo)? The uv half of Pack 7's example waits on
  Python D10 (pip → uv).
- **D7 (carried):** Mapping.txt archive in release — LexiForge K2, CI builds
  the minified release and archives `mapping.txt` privately as a Pack 6 release
  layer.
- **D8 (carried):** PR-C #58 go-ahead — still blocked on the execution-risk flag.
- **D9 (carried):** PR #71 merge-out-of-sequence vs wait — CI on head `5509b5a`
  never seen.
- Plus all prior unanswered decisions (morning S1, Kotlin D1–D4, Docker G1–G5,
  Geo D1–D5, QA D1–D5, 10-pack D1–D10, Perf D1–D5, MCP D1–D8, Windows D1–D7,
  Gradle D1–D9, KG D4–D10, Graphics GF-F/GF-B, Python D1–D8, SQL D7).

---

## Known-unknowns (need Glenn's laptop, browser, or a CI run)

- Branch protection / ruleset state for Pathfinder `main`: branch protection
  re-confirmed 404 via `gh api` 5 Dec 2026 (GC3, primary evidence); rulesets
  are server-side and unverifiable from the repo — needs a Settings check.
- "Require branches to be up to date" friction during wave merges: notes D3
  says skip it; `RULES.md:34` prescribes it. Glenn decides which governs; if a
  ruleset is adopted, the wave-rebase cost is the open question.
- SHA-pin maintenance cost without Dependabot: no `dependabot.yml` in any repo;
  Atlas is the only SHA-pinned repo and its pins will rot without bumps; every
  bump is a workflow-file edit through Glenn's browser/token (notes D1 / geo
  D5). Decision unmade.
- release.yml first-repo choice (notes D2); for Pathfinder, GP-C D4
  (automation vs documented manual tags) is the decision. The vault draft and
  Pack 6 should be diffed before either is applied.
- Signing route (Windows D1 / Gradle D6): still open. Pack 6 signs nothing
  itself — it assumes the build script signs; no signing config exists anywhere.
- **PR-C #58 content still blocked — do not attempt to process it.**
  Execution-risk flag on branch `feat/wal-connect-vacuum-exports`, head
  `7018a25` (spec §12; carried in every later audit). Merge loop stopped at C;
  PRs #59–#70 were not attempted after the stop. Needs Glenn's explicit
  go-ahead.
- Spec §7 chain-eval browser upload still pending (corrected `chain-eval.yaml`
  in the PR body; upload via browser web UI onto `fix/rsi-repair`, PR #69) —
  and spec §8 `ci.yml` hunks (notify `needs:`, docker-build needs hub-lint, pip
  pins) still unapplied on PR #70's branch `chore/cleanup-batch`. Both are
  browser actions, token-blocked from this VM.
- PR #71 head `5509b5a` CI unchecked: the orphaned-`@Composable` root cause was
  fixed by a one-line removal and verified on the remote, but the CI outcome on
  the new head was never checked. Merge-loop question, not an audit question.
- Pathfinder queue-wait "20+ min" (geo C-C6): SUSPECTED only — no Pathfinder
  queue-wait measurement exists in any audit. Needs a CI-run timing observation.
- `dependabot.yml` token test: it lives under `.github/` but not
  `.github/workflows/`; whether this VM's token can touch it was never tested
  (the 30 Nov 404 was scoped to workflow entries). Unknown until tried.
- SQL/SQLite audit (#14) was running in parallel on a separate worktree; its
  Pack 9 CI angles overlap this lens — read its report before building GC-A /
  GC-B so the two audits' workflow plans do not diverge.

---

## Hygiene

Read-only throughout: no edits, commits, pushes, or PRs. Baseline re-verified
before and after (`git fetch origin --prune`, main stayed `804b345`). Worktree
`~/workspace/pfg-gitcicd-audit-worktree` removed; main clone untouched and clean.
PR #80's branch and the SQL/SQLite audit worktree never touched. Hub suite never
run. PR-C #58's branch never fetched, diffed, or checked out.
