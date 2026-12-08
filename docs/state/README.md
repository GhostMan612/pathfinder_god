# Pathfinder God — state handoff index (`docs/state/`)

Live-state snapshot of `GhostMan612/pathfinder_god`, placed as a single
draft PR. Verified live via the GitHub API (no fetch) on
**7 Dec 2026 ~18:52 CST (8 Dec 2026 ~00:52 UTC)**.

- **Based on main:** `eeaa7fafa23094c038622b98a5b62f80aa3cd5e6`
  ("docs(handbooks): add Adaptive Soundscapes Masterbook (#103)",
  2026-12-08T00:50:08Z)
- **Open PRs at placement:** 25, all draft (#58, #62, #66, #70, #72–#88,
  #104–#107). Open issues: 1 (#33).
- **This PR is a draft. Nothing here merges anything.** Glenn is the sole
  merge authority; the standing rule (CI green on the head AND
  MERGEABLE/CLEAN, drafts marked ready first, squash-merge, prune only
  after confirming the merge) applies if this is ever merged.

## What is placed here

`REPO_STATE.md` is the re-based replacement candidate for the stale
`docs/REPO_STATE.md` on main (6 Dec snapshot at `804b345`, predates
#100/#101/#102/#103). Promoting it to `docs/` is the merge coordinator's call.
The rest is the VM-side state archive: the 22 adversarial/deep audits
(4–6 Dec 2026, NOT RECONCILED), the reconciliation spec, REA pass 1,
Wave 5 delta tracks, the 7 Dec sweep, and the goal/encounter/PR-audit
records. Each file is placed exactly once — see the dedup decisions below.

| File | Source | Bytes | SHA-256 (first 12) |
|---|---|---|---|
| `REPO_STATE.md` | authored for this handoff | 8,088 | `962a59d281d7` |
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

## Dedup decisions (each file placed once)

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
`docs/decisions/masterbook-closeout-2026-12-06.md`, `AGENTS.md`, and the
full `artifact-chain/` tree (44 files, incl. `intent/`, `spec/`, `plan/`,
`review/findings/`, `evals/`, `hooks/`, `templates/`). The HTTPS release
blueprint was verified byte-identical (`bd66c45bd856`) to the on-main copy.

## NOT placed, and why

- **Research notes** (`~/workspace/research_notes/`, 58 files): shared
  masterbook notes across the whole fleet, not repo-owned state. The
  PFG-pertinent ones are listed in the inventory
  (`inventory-2026-12-07/three-repo-state-inventory-2026-12-07.md` §4);
  they stay in the workspace, not in this repo.
- **Handbook PDFs and placement staging** (`pfg-placements-2026-12-07/`):
  the PDFs are being landed by the merge coordinator via #104–#107; the
  staging configs/scripts/payloads are placement machinery, not state.
- **Merge evidence** (`pfg-merge-2026-12-07/`): API receipts only.
- **Upstream checkouts + decomp scratch** (`pfg-rea/`): NOT handoff state.
  The REA pass-2 decomp work stays in its clean rooms and is entirely
  out of this PR — no decompiled content anywhere in it.
- **Skills-pack files**: the 3 relevant skills were installed as custom
  skills; the AGENTS.md merge already landed as PR #108.
- **Shared GGUF store** (`shared-gguf-store/`): fleet-shared, not
  PFG-owned. Canonical path: `/storage/emulated/0/Documents/.Sovereign_GGUFs`.
- **No soul/intent/memory/brain overlay files exist for this repo.**
  None were authored. Closest on-main material: `artifact-chain/intent/`.

## Known collision — NOT fixed here (merge coordinator's sequencing work)

**Handbook PRs #101–#108 share `docs/handbooks/README.md` add/add
collisions** (same pattern as #66 and #72–#88, which also all touch that
file). #101, #102, and #103 have since merged; #104–#107 are still open drafts.
They must merge one at a time with a hand-resolved cumulative README
index. This handoff PR does not touch `docs/handbooks/README.md` and
does not attempt to resolve those collisions.

## Open items carried (see `REPO_STATE.md` for detail)

- #58 (PR-C WAL) and #62 (PR-F provenance) blocked on execution-risk
  flags — route decision pending (laptop build vs GitHub API data route).
- #70 (PR-M cleanup batch) queued; its `ci.yml` hunks need a
  workflow-scoped token or Glenn's browser.
- RSI baseline 0 of 3, never started; D-F12 chain-eval widening still open
  (#100 merged without it).
- REA pass 1 done 7 Dec; building from its findings is gated on Glenn's go.
- Device verification remains Glenn-side (Moto G 5G 2025, BLU B160V).
- 22 audits in `audits/` are NOT RECONCILED as historical verdicts; read
  each report before reusing its wording. Several findings are already
  fixed by merged PRs (#90 OD-M1/MB1-M1, #91 OD-M1, #92 OD-M5).
