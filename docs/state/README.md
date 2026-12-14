# Pathfinder God — state handoff index (`docs/state/`)

Live-state snapshot of `GhostMan612/pathfinder_god`, placed as a single
draft PR. Verified live via the GitHub API (no fetch) on
**8 Dec 2026 ~09:07 CST (15:07 UTC)**.

- **Based on main:** `ba6b93e1ae1e684f0a9bf4d775d647f8419b9261`
  ("docs(cognitive-root): add soul/intent/memory/brain repo-root files (#116)",
  2026-12-08T15:06:38Z)
- **Open PRs at placement:** 6, all draft (#58, #62, #70, #109, #110, #111).
  Open issues: 1 (#33).
- **This PR is a draft. Nothing here merges anything.** Glenn is the sole
  merge authority; the standing rule (CI green on the head AND
  MERGEABLE/CLEAN, drafts marked ready first, squash-merge, prune only
  after confirming the merge) applies if this is ever merged.
- **This refresh SUPERSEDES draft PR #109** (7 Dec snapshot, head
  `0140bc8b`, based on main `eeaa7fa`). #109 was green on its head but
  behind main and stale on open-PR count (25 → 6) and handbook count
  (8 → 30 PDFs). Same 33-file scope; only `REPO_STATE.md` and this
  `README.md` changed. Once this refresh merges, #109 is closed as
  superseded with a comment pointing here. Do NOT merge #109.

## What is placed here

`REPO_STATE.md` is the re-based replacement candidate for the stale
`docs/REPO_STATE.md` on main (6 Dec snapshot at `804b345`, predates
#100–#116). Promoting it to `docs/` is the merge coordinator's call.
The rest is the VM-side state archive: the 22 adversarial/deep audits
(4–6 Dec 2026, NOT RECONCILED), the reconciliation spec, REA pass 1,
Wave 5 delta tracks, the 7 Dec sweep, and the goal/encounter/PR-audit
records. Each file is placed exactly once — see the dedup decisions below.
All files except `REPO_STATE.md` and this `README.md` are byte-identical
to the #109 placement (hashes verified against the 7 Dec manifest).

| File | Source | Bytes | SHA-256 (first 12) |
|---|---|---|---|
| `REPO_STATE.md` | authored for this refresh (8 Dec) | 8,781 | `93b21a94f556` |
| `audits/pathfinder-god-adversarial-audit-2026-12-04.md` | your_files/pathfinder-god-adversarial-audit-2026-12-04.md | 37,711 | `25ceb10fcde4` |
| `audits/pathfinder-god-android-graphics-audit-2026-12-04.md` | your_files/pathfinder-god-android-graphics-audit-2026-12-04.md | 57,745 | `b2aa784ca23d` |
| `audits/pathfinder-god-android-sec-audit-2026-12-04.md` | your_files/pathfinder-god-android-sec-audit-2026-12-04.md | 46,983 | `76295813c30a` |
| `audits/pathfinder-god-docker-devops-10pack-audit-2026-12-04.md` | your_files/pathfinder-god-docker-devops-10pack-audit-2026-12-04.md | 47,793 | `66a1de21d4a0` |
| `audits/pathfinder-god-docker-devops-audit-2026-12-04.md` | goals/pathfinder-god-ai-game-master/files/pathfinder-god-docker-devops-audit-2026-12-04.md | 48,980 | `c432d19bb93e` |
| `audits/pathfinder-god-geo-cicd-audit-2026-12-04.md` | your_files/pathfinder-god-geo-cicd-audit-2026-12-04.md | 35,755 | `e2d2f9ab5155` |
| `audits/pathfinder-god-git-cicd-audit-2026-12-04.md` | your_files/pathfinder-god-git-cicd-audit-2026-12-04.md | 55,491 | `a536001bd6ca` |
| `audits/pathfinder-god-gradle-ndk-16kb-audit-2026-12-04.md` | your_files/pathfinder-god-gradle-ndk-16kb-audit-2026-12-04.md | 50,479 | `2c1611003e2e` |
| `audits/pathfinder-god-html-css-js-audit-2026-12-04.md` | your_files/pathfinder-god-html-css-js-audit-2026-12-04.md | 46,373 | `95132aa28249` |
| `audits/pathfinder-god-kotlin-10pack-audit-2026-12-04.md` | your_files/pathfinder-god-kotlin-10pack-audit-2026-12-04.md | 71,615 | `99dd3f819aad` |
| `audits/pathfinder-god-kotlin-android-audit-2026-12-04.md` | goals/pathfinder-god-ai-game-master/files/pathfinder-god-kotlin-android-audit-2026-12-04.md | 64,169 | `c560ddd3fe85` |
| `audits/pathfinder-god-local-ai-audit-2026-12-04.md` | your_files/pathfinder-god-local-ai-audit-2026-12-04.md | 56,770 | `15b9be7352b7` |
| `audits/pathfinder-god-mcp-servers-audit-2026-12-04.md` | your_files/pathfinder-god-mcp-servers-audit-2026-12-04.md | 63,737 | `e9b58f502894` |
| `audits/pathfinder-god-mcp-tool-bridges-audit-2026-12-04.md` | your_files/pathfinder-god-mcp-tool-bridges-audit-2026-12-04.md | 69,998 | `5933bafceb5e` |
| `audits/pathfinder-god-offline-document-publishing-audit-2026-12-04.md` | your_files/pathfinder-god-offline-document-publishing-audit-2026-12-04.md | 51,337 | `cb1d26d67712` |
| `audits/pathfinder-god-offline-kg-sqlite-vec-etl-audit-2026-12-04.md` | your_files/pathfinder-god-offline-kg-sqlite-vec-etl-audit-2026-12-04.md | 52,280 | `40fff7cd99a7` |
| `audits/pathfinder-god-performance-profiling-audit-2026-12-04.md` | your_files/pathfinder-god-performance-profiling-audit-2026-12-04.md | 43,841 | `33e03579d42c` |
| `audits/pathfinder-god-python-api-audit-2026-12-04.md` | your_files/pathfinder-god-python-api-audit-2026-12-04.md | 67,101 | `79ba8623c880` |
| `audits/pathfinder-god-qa-audit-2026-12-04.md` | your_files/pathfinder-god-qa-audit-2026-12-04.md | 57,049 | `5b2a8ead1e15` |
| `audits/pathfinder-god-sql-sqlite-audit-2026-12-04.md` | your_files/pathfinder-god-sql-sqlite-audit-2026-12-04.md | 44,934 | `70e3b68a7090` |
| `audits/pathfinder-god-testing-qa-audit-2026-12-04.md` | your_files/pathfinder-god-testing-qa-audit-2026-12-04.md | 57,512 | `4113b493815b` |
| `audits/pathfinder-god-windows-packaging-audit-2026-12-04.md` | your_files/pathfinder-god-windows-packaging-audit-2026-12-04.md | 50,686 | `2ecefc50b800` |
| `reconciliation-spec-2026-12-04.md` | goals/pathfinder-god-ai-game-master/files/pathfinder-god-reconciliation-spec-2026-12-04.md | 68,724 | `39c0b50bff04` |
| `rea-pass-1-2026-12-07.md` | your_files/pathfinder-god-rea-pass-1-2026-12-07.md | 71,514 | `a0f659949de5` |
| `wave5-delta-tracks-2026-12-06.md` | your_files/pathfinder-god-wave5-delta-tracks-2026-12-06.md | 26,859 | `22224ada019a` |
| `sweep-2026-12-07.md` | sweeps/2026-12-07/pathfinder_god.md | 32,964 | `dc469e2f8f6d` |
| `goal-pathfinder-god-ai-game-master.md` | goals/pathfinder-god-ai-game-master/GOAL.md | 547 | `045b5b82b09e` |
| `checklist-goal.md` | goals/pathfinder-god-ai-game-master/files/pathfinder-god-checklist.md | 6,390 | `226e91c188be` |
| `encounter-plan.md` | pathfinder-god-encounter-plan.md | 6,448 | `8afe03c4594c` |
| `pr-audit-2026-11-14.md` | pathfinder-god-pr-audit-2026-11-14.md | 16,166 | `4c39c0ea5548` |
| `pr-audit-2026-11-17.md` | pathfinder-god-pr-audit-2026-11-17.md | 23,237 | `2ab360049c27` |

## Dedup decisions (each file placed once — carried from #109)

- **MASTER_PROMPT ×2, byte-identical** (`7e7f34f6bd44`): NOT re-placed.
  `docs/MASTER_PROMPT.md` is already on main; the workspace-root copy
  (`pathfinder-god-master-prompt.md`) is the duplicate and was dropped.
- **3 audit/spec files duplicated in goal files, byte-identical:**
  `pathfinder-god-docker-devops-audit-2026-12-04.md` (`c432d19bb93e`),
  `pathfinder-god-kotlin-android-audit-2026-12-04.md` (`c560ddd3fe85`),
  `pathfinder-god-reconciliation-spec-2026-12-04.md` (`39c0b50bff04`).
  Placed once each, from the canonical goal-files copies — the
  `your_files/` paths for all three are symlinks to the goal-files real
  files, so the real files were copied.
- **`docs/pathfinder-god-checklist.md` (26,235 B, on main) is NOT the same
  file as the goal-files checklist (6,390 B)** — different content, so the
  goal checklist is placed here as `checklist-goal.md`.

## Already on main — referenced, not copied

`docs/MASTER_PROMPT.md`, `docs/FOR_MUSE.md`,
`docs/HTTPS_RELEASE_BLUEPRINT.md`, `docs/pathfinder-god-checklist.md`,
`docs/decisions/masterbook-closeout-2026-12-06.md`, `AGENTS.md`,
`soul.md`, `intent.md`, `memory.md`, `brain.md` (4-file foundation, #116),
`docs/handbooks/` (README + 30 PDFs), and the full `artifact-chain/`
tree (44 files, incl. `intent/`, `spec/`, `plan/`, `review/findings/`,
`evals/`, `hooks/`, `templates/`). The HTTPS release blueprint was
verified byte-identical (`bd66c45bd856`) to the on-main copy.

## NOT placed, and why

- **Research notes** (`~/workspace/research_notes/`, 58 files): shared
  masterbook notes across the whole fleet, not repo-owned state. The
  PFG-pertinent ones are listed in the inventory
  (`inventory-2026-12-07/three-repo-state-inventory-2026-12-07.md` §4);
  they stay in the workspace, not in this repo.
- **Handbook PDFs and placement staging** (`pfg-placements-2026-12-07/`):
  the PDFs are all landed now (#72–#88, #112–#115 merged); the staging
  configs/scripts/payloads are placement machinery, not state.
- **Merge evidence** (`pfg-merge-2026-12-07/`, `pfg-merge-2026-12-08/`,
  `pfg-fleet-2026-12-08/`): API receipts and run logs only.
- **Upstream checkouts + decomp scratch** (`pfg-rea/`): NOT handoff state.
  The REA pass-2 decomp work stays in its clean rooms and is entirely
  out of this PR — no decompiled content anywhere in it.
- **Skills-pack files**: the 3 relevant skills were installed as custom
  skills; the AGENTS.md merge already landed as PR #108.
- **Shared GGUF store** (`shared-gguf-store/`): fleet-shared, not
  PFG-owned. Canonical path: `/storage/emulated/0/Documents/.Sovereign_GGUFs`.

## Open items carried (see `REPO_STATE.md` for detail)

- #58 (PR-C WAL) and #62 (PR-F provenance) blocked on execution-risk
  flags — route decision pending (laptop build vs GitHub API data route).
- #70 (PR-M cleanup batch) queued; its `ci.yml` hunks need a
  workflow-scoped token or Glenn's browser.
- #110 splash: Spoke-Unit failure on head `c6bc96b2`, cause unknown from
  this VM; needs a signed-in browser read of the failed job log.
- #111 council chain turn 1: CHECK ONLY, never touch; two gates await Glenn.
- RSI baseline 0 of 3, never started; D-F12 chain-eval widening still open
  (#100 merged without it).
- Hub-suite baseline on current main BLOCKED by a turn-1 execution-risk
  flag on the fetch — fresh decision owed; last verified baseline
  725 passed on main `9579cfa` (6 Dec).
- REA pass 1 done 7 Dec; building from its findings is gated on Glenn's go.
- Device verification remains Glenn-side (Moto G 5G 2025, BLU B160V).
- 22 audits in `audits/` are NOT RECONCILED as historical verdicts; read
  each report before reusing its wording. Several findings are already
  fixed by merged PRs (#90 OD-M1/MB1-M1, #91 OD-M1, #92 OD-M5).
- QA D15 still unmet: no `docs/qa/` path exists on main (verified 8 Dec).
