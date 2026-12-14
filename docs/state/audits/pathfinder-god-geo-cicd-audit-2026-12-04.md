# Pathfinder God — Adversarial Deep-Audit #4: Geo/MapLibre + Git/CI-CD Lenses

**Date:** 4 December 2026 · **Baseline:** main `804b345f0b6c13c5fc0bc747cc0e1737a88d2af1` ("Merge pull request #56", PR-A ruff + ci.yml .bin fix, CI green — verified by the coordinator with `git fetch origin --prune` + rev-parse before the audit started)
**Lenses:** Geo/MapLibre master handbook (notes `~/workspace/research_notes/geo-maplibre-master-handbook-notes.md`, 750 lines, undated, version-agnostic; source `geo_maplibre_master_handbook_3_qzxe.pdf`) and Git/CI-CD master handbook (notes `~/workspace/research_notes/git-cicd-master-handbook-notes.md`, 595 lines, undated; source `git_cicd_master_handbook_2_xwvx.pdf`)
**Method:** 3 parallel read-only tracks (G1 geo, G2 CI/CD, G3 dedupe + corrections) reading from a pristine worktree `~/workspace/pfg-geo-cicd-audit-worktree` (detached HEAD `804b345`, removed after the audit). The main clone was never touched — the merge-phase coordinator was actively rebasing PRs there during this audit. No edits, commits, pushes, or PRs. Hub (Python/FastAPI) was NOT re-audited; spoke packs only, as in the Kotlin audit. The Docker-lens audit is a separate track.
**Dedupe base:** morning audit (21 MAJORs/~60 MINORs, PR-A–PR-M), Kotlin audit (12 MAJORs/39 MINORs, KP-A–KP-I), Docker audit (13 MAJORs/25 MINORs, DP-A–DP-F), reconciliation spec (PR #56 merged; PRs #57–#70 in the merge loop).

## Verdict: NOT RECONCILED — no green light

**Surfaced by these two lenses: 8 MAJOR, 10 MINOR.**
**Deduplicated NEW (not in any earlier plan, not fixed, not already open): 4 MAJOR, 7 MINOR.**
The rest of what these lenses surfaced was already planned (DP-D / PR-M / PR-L / PR-K) or fixed by PR #56.

The headline is a split result. The CI/CD lens mostly *confirms* the Docker audit and closes its last open grep (script injection is clean), but it also finds one genuinely new major — the repo has **zero release/tag practice of any kind** — and one live mislabel: **PR #69's title promises a chain-eval widening it does not contain**. The geo lens has a sharper outcome: **there is no MapLibre integration, no geographic coordinate, and no tile in this repo at all**, so most of the handbook has no surface here — and the notes' Pathfinder-facing geo claims turn out to be Atlas/IndiOSINT material misfiled as Pathfinder application. The geo findings that *do* land are all producer-side, about the map generator's output having exactly one consumer and dead data on the wire.

---

## 1. New MAJOR findings (4)

### G1-M1 — No geographic map layer exists; the region-graph → GeoJSON contract has no consumer — VERIFIED
The generator emits a rich structured scene but there is no GeoJSON/KML export and no GeoJSON runtime state anywhere in the repo.
- Producer: `hub/app/agents/map_maker.py` — LLM → `MapLayout` (rooms/secrets, 0-indexed top-left grid, max 50×50) → `derive_scene()` → `MapScene` (`grid w/h/tile_m`, `heightmap`, `zones` with `biome`, `props`, `lights` with `radius_m`, `fog`, `walkable`, `doors`, `corridors`, `spawn`/`exit`, `tokens` with `encounter_id`/`combatant_id`/`item_id`) + dual Pillow PNGs (GM + player, base64) via `POST /map/generate` (`hub/app/api/maps.py`).
- Consumer: exactly one — the Filament diorama. Spoke `MapViewerScreen.kt` renders the PNG (pinch/pan, `MIN_ZOOM 0.5f` / `MAX_ZOOM 6f`, decoded at `VIEWER_PX = 2048` in `MapImageDecoder.kt:16`); "cubed" mode decodes `sceneJson` via `MapSceneCodec` (`MapScene.kt`) and builds the diorama (`MapDiorama.kt:102`, `MapDioramaGeometry.kt`).
- The only export is a PNG share (`ExportService.kt:56`, `shareMapImage` → `$safe.png`). Zones are not even drawn in the 2D PNG (`_base_image`/`_overlay_gm_layer` render rooms + secrets only; `map_maker.py` zones appear in the scene dict at `:714` and nowhere in the render path). In the diorama, zones degrade to floor-material selection (`MapDioramaGeometry.kt:124`, `biomeAt()` at `:203–204`).
- `encounter_stage.py` attaches the same scene object to an encounter and pushes it over WS as an `encounter_stage` frame — no second fetch, no second map path.
- Consequence: if a MapLibre GM map is ever wanted, the producer exists but the interchange form (GeoJSON) and the renderer both have to be built from zero. This is a design decision for Glenn (adopt MapLibre vs keep Filament), not a bug fix — see GP-A and decision D1.

### G1-M2 — No live-token path; tokens are baked snapshots and any scene change rebuilds all geometry — VERIFIED in code; runtime cost SUSPECTED
- `MapDiorama.kt:102`: `val geometry = remember(scene) { MapGeometryBuilder.build(scene) }` — a new scene rebuilds every mesh.
- No token-mutation path in the spoke (grep: zero writes to `token.x`/`token.y`; `CombatViewModel.kt` moves combatants in a list, never map positions) and no move-token endpoint in `HubApi.kt` (only `@POST("map/generate")` at `:345` and `@POST("encounter/generate")` at `:357`).
- Moving a token therefore requires a full `/map/generate` round-trip (LLM + two PNG renders) or a whole-scene re-push — the Filament equivalent of the layer-rebuild-per-tick pattern handbook rule (3) forbids. Rebuild jank on scene change needs a device run to confirm.
- Needs Glenn's call on the shape (live move-token endpoint + in-place geometry update vs full regenerate) before a PR plan can be written — see decision D2.

### G1-M3 — `walkable` + `connected` are computed and shipped but consumed by nothing — VERIFIED
- `map_maker.py` `derive_scene()` computes `walkable` and `connected` (BFS reachability check); they are declared in `hub/app/api/maps.py:119,125` (`SceneResponse`) and `MapScene.kt:92,98` (`MapSceneDto`) — and referenced nowhere else in hub or spoke.
- The diorama builds levels from `heightmap` only (`MapDioramaGeometry.kt:82–90`); corridor cells patch `levels`, never `walkable`. No movement, range, or pathing code reads them.
- Geo-lens addition to the morning audit's h-m11 (breadcrumb graph has no traversal consumer; movement ignores connectivity) — same shape, map-scene edition. Fix is GP-A (consume or delete).

### G2-M5 — No release/tag practice at all: zero tags, no release workflow — VERIFIED
- `git tag -l` (all tags, not just `v*`) returns **empty**. No `on: push: tags:` trigger in either workflow; no `release.yml`; no `SHA256SUMS.txt` step anywhere. Handbook §3.1/§3.2 (tag → build → hash → publish) is entirely unadopted.
- Contrast: sibling projects ship tagged releases manually (LexiForge `v0.2.0-alpha` + SHA, TCS `v2.3.0`); Pathfinder has no release artifact of any kind.
- Needs Glenn's decision (manual tag vs `release.yml` automation) — see GP-C and decision D4. Not a drive-by.

---

## 2. New MINOR findings (7)

### G1-m1 — 2D PNG ↔ 3D diorama orientation parity is unasserted — SUSPECTED
PNG origin is top-left, y-down (`map_maker.py: _base_image`, `room.y * CELL_SIZE`). Diorama maps grid-y to +z: `MapDioramaGeometry.kt:128–129` `val z0 = (y - height / 2f) * tile` and tokens at `:175–176` `cz = (token.y - height / 2f + 0.5f) * tile`. Whether "top of PNG" matches the diorama's default camera view is asserted in no code and no test. Needs a device look (compare a known asymmetric map in flat vs cubed mode). The repo already carries one orientation scar in this family: morning audit s-m4 (`DieAtlasTile.uvY` pre-f9d2a2c flipped V) — cited, not re-reported.

### G1-m2 — In-world scale contract is undocumented and inconsistent with PF2e — VERIFIED code facts; impact SUSPECTED
`MapGrid.tile_m = 1.0` (pinned by `hub/tests/test_map_scene.py:44`, `assert scene.grid.tile_m == 1.0`) = 1 m/square, vs PF2e's 5-ft (1.524 m) squares; `MapLight.radius_m = 3.0` ≈ 10 ft vs a PF2e torch's 20-ft bright radius (`map_maker.py`, `MapLight` dataclass; `MapScene.kt:42`). Spoke clamps `tileM` to 0.5–2.0 (`MapDioramaGeometry.kt:74–78`) with no comment on what 1.0 means. No distance function exists anywhere in map/encounter code (hub grep for `sqrt|haversine|hypot` in `map_maker.py`/`encounter_stage.py`/`maps.py`/`stage.py`: zero hits), so nothing is *wrong* yet — but the first range/movement feature will have to pick a scale, and the two candidate scales already disagree. May be a deliberate metric-grid choice — needs Glenn's call (decision D3), not a fix.

### G1-m3 — Pinch-zoom upscales a downsampled bitmap — SUSPECTED
`MapViewerScreen.kt:84–...` caps zoom at 6× while `MapImageDecoder` downsamples to `VIEWER_PX = 2048` (`MapImageDecoder.kt:16,27` via `mapSampleSize`, `MapSampling.kt:9–18`); a 50×50 map renders at 2500 px, so 6× zoom is ~3× upscale of the decoded bitmap — expect visible pixelation at max zoom. Needs a device look. Adjacent to morning-audit m3 (pan/zoom recomposes per gesture frame, `MapViewerScreen.kt:318–324`) — cited, not re-reported.

### G2-m1 (sliver) — No top-level `permissions:` block — VERIFIED
`ci.yml` (188 lines) has no top-level `permissions:` anywhere (only the docker-build job-level block at `:125`, `contents: read, packages: write`). The rest of G2-M1 (no `concurrency`, no `paths:` filter) is already in DP-D; this one line is the unplanned remainder. Handbook §2.2 starter wants `permissions: { contents: read }` as the safe default. Folded into GP-B.

### G2-m2 — Single `upload-artifact` has no `retention-days` — VERIFIED
`ci.yml:73–76`: `uses: actions/upload-artifact@v4`, `name: pathfinder-god-debug-apk`, `path: spoke_kt/app/build/outputs/apk/debug/*.apk` — no `retention-days`, so artifacts sit at the 90-day GitHub default. Handbook §2.4 wants 7–14 days. One line; folded into GP-B.
**Dedupe note:** track G2's report claimed this was "in DP-D already"; the coordinator re-checked the Docker audit report — DP-D's text (line 187) lists pip pins, `paths:`, `concurrency:` + `timeout-minutes`, SHA pinning, `provenance:`/`sbom:`, and does **not** mention retention-days. G3 was right: this is unplanned. The correction is recorded here, not silently in either track.

### G2-m4 (part) — `.gitignore` gaps: no top-level `node_modules/`, no `out/` — VERIFIED
`.gitignore:40` ignores only `.opencode/node_modules/`; no bare `node_modules/` entry. No `out/` entry anywhere (handbook §1.4 lists `out/` as must-ignore). `build/` is covered (plus `spoke_kt/build/`, `spoke/build/`). Mitigating: no such directories exist in this repo, and `git ls-files` finds no tracked secrets or build output (only `hub/.env.example`, a safe template, and five intentional `.filamat` pit-material assets). The stale `.db` negation in the same file is already covered by DP-D (see §3). Folded into GP-B.

### G2-m5 — No reusable workflows / composite actions; CI legs copy-pasted — VERIFIED
No `.github/actions/` directory; no `on: workflow_call` anywhere. The LFS-verify step is duplicated verbatim in `spoke-test` and `spoke-build` (`ci.yml:37–40` vs `:64–67`), and the checkout + setup-java block is duplicated the same way. Handbook §3.4 (composite action for the repeated setup) is the small first step. Low value alone; folded into GP-B.

---

## 3. Already-planned findings (surfaced again by these lenses — cite, do not re-plan)

These were all re-verified at `804b345`. They stay with their existing plans.

| Finding | Evidence at 804b345 | Plan |
|---|---|---|
| No `concurrency:` / `timeout-minutes` in `ci.yml` | Zero hits across both workflow files; rebased heads re-run stale CI | DP-D (D-m21) |
| No `paths:` filter in `ci.yml` | Triggers bare at `ci.yml:8–12` (`push: [main, develop]`, `pull_request`, `workflow_dispatch`); every docs-only push runs all 7 jobs | DP-D (D-m20) |
| `docker-build` not gated on `hub-lint` | `ci.yml:123`: `needs: [hub-test]` only; `:latest` pushed on every main push (`ci.yml:143–147`, `push: true` at `:152`) — Docker audit API-proved it (run 46338396849: Hub-Lint failed, Docker still pushed `:latest`) | DP-D (D-F10) + PR-M #70 spec §8 |
| `notify` job can never fire | `ci.yml:177–179`: `if: failure()` with no `needs:` — `failure()` has no prior jobs to evaluate; Docker audit API-proved it (run 46338396849 concluded `failure`, Notify `skipped`) | DP-D (D-F11) + PR-M #70 spec §8 |
| `chain-eval.yaml` covers neither `main` nor `spec/`/`plan/` | `chain-eval.yaml:11,16`: triggers only on branch `council-chain-pilot`; `paths:` (lines 12–14, 17–19) only `artifact-chain/evals/**` + the workflow file — while the live check at `:42–43` runs `check-chain.sh artifact-chain`, i.e. over `spec/` and `plan/` too | DP-D (D-F12) + PR-L #69 spec §7 (see the correction below — **#69 does not do this**) |
| Stale `.gitignore` negation for deleted `.db` | `.gitignore` line ~20 `!spoke_kt/app/src/main/assets/rules/pathfinder_rag.db` — the `.db` was deleted in the RAG v2 commit; the live asset is the `.bin` | DP-D (D-m17) + PR-K #68 (spec §10; verify on branch) |
| Unpinned pip installs in `hub-test`/`hub-lint` | `ci.yml:90–93` and `:112–115`: `pip install --upgrade pip; pip install -r requirements.txt; pip install pytest pytest-asyncio httpx` / `pip install ruff` — test deps unpinned, pip upgraded past the pinned file | DP-D (D-m18) + PR-M #70 spec §8 |
| All 16 third-party action uses pinned by tag, zero by full SHA | `ci.yml`: `actions/checkout@v4` ×5 (23, 50, 82, 104, 129), `actions/setup-java@v4` ×2 (27, 54), `actions/setup-python@v5` ×2 (84, 106), `actions/upload-artifact@v4` (73), `docker/setup-buildx-action@v3` (131), `docker/login-action@v3` (133), `docker/metadata-action@v5` (140), `docker/build-push-action@v5` (149), `appleboy/ssh-action@v1` (166), `sarisia/actions-status-discord@v1` (186); `chain-eval.yaml:26`: `actions/checkout@v4` | DP-D (D-m22); decision still Glenn's (handbook's own Pack 2 starter violates its Pack 3 SHA rule with the same tag pins) |
| `deploy` job cannot deploy the GHCR image | `ci.yml:158–175`: `appleboy/ssh-action@v1` with `secrets.SERVER_HOST/USER/SSH_KEY`, script does `docker compose pull` + `up -d` against a compose file whose hub service has no `image:` key (only `image: ollama/ollama:latest`, `docker-compose.yml:42`); `ghcr.io` appears nowhere else except `ci.yml:15,142` | DP-D (D-F9/D-F13) + decision G5 |
| W1 stale `.db` check + W2 ruff F401 | **Fixed by PR #56, merged as `804b345`** — both spoke jobs now run the `.bin` gzip-magic check (`ebbc33c` changed only the two LFS-verify steps, `ci.yml:37–40` and `:64–67`, plus a trailing newline) | Done |

**Zero `.github/` files in any open PR:** G2 checked every open PR (#57–#71) via `gh pr view … --json files` — none touches either workflow file. All workflow fixes remain draft-from-here / Glenn-applies-it via browser (token-scope block, verified 30 Nov 2026).

### Correction — PR #69 does NOT widen chain-eval, despite its title — VERIFIED
Open PR #69 is titled "fix(rsi): repair metrics template, honest baseline, widen chain-eval (R1/R2)" but touches **zero** `.github/` files — only `artifact-chain/CHAIN.md`, `PILOT.md`, `RSI.md`, `evals/metrics/*`, `plan/typed-resume-token.md` (verified via `gh pr view 69 --json files`). The workflow trigger is untouched, so D-F12 is **not** fixed by #69. The reconciliation spec §7 frames the corrected `chain-eval.yaml` as "in the PR body; browser upload onto `fix/rsi-repair` still pending" — that upload is still the only route for this fix, and it belongs in GP-B/DP-D, not in #69's merge. Do not close D-F12 when #69 merges.

---

## 4. Corrections to today's earlier audits and to the handbook notes

### Geo handbook / geo notes correct the earlier audits — none. The flow is the other way.
The earlier audits + code correct the geo notes' Pathfinder claims. Four corrections, all VERIFIED by spot-check at `804b345`:

**G-C1 — The geo notes' "4326 store / 3857 render" contract does not apply to Pathfinder at all.**
Geo notes (Per-project application + "Pathfinder God — the map generator"): "pick 4326 for stored world data, 3857-equivalent flat grid only for rendering"; "Region graph → GeoJSON … stored geometry is 4326". Code fact: zero hits for `4326`, `3857`, `EPSG`, `lon`, `lat`, `GeoJSON` in `hub/app/` and `spoke_kt/app/src/main`; `map_maker.py` produces integer grid geometry (rooms `x, y, w, h` in squares 1–50, `MapGrid`/`MapScene` dataclasses + base64 PNG at `:119–178`); `world_builder.py` produces named entities only (`WorldSettlement`, `WorldFaction`, `WorldLocation`, `WorldQuest` — no coordinates, no geometry, no region graph). **Corrected:** Pathfinder world geometry is a non-georeferenced fantasy grid; assigning 4326 to grid squares would be a fabricated georeference. The 4326/3857 contract is Atlas/IndiOSINT ground, not Pathfinder's.

**G-C2 — The geo notes' Haversine prescription for Pathfinder is wrong.**
Geo notes §1.5: "Pathfinder: same rule for any in-world distance the GM reports in meters" (Haversine / `distanceBetween`, never flat math). Code fact: PF2e distances are grid squares (5 ft/square); `map_maker.py` does `_room_center`, `_reachable_from`, corridor paths in integer grid cells; no distance-in-meters computation exists anywhere. **Corrected:** Haversine (great-circle on a sphere) is inapplicable to a flat fantasy grid; Euclidean/Manhattan distance on grid cells is the correct math. The §1.5 Pathfinder line should be struck.

**G-C3 — The geo notes' "[lon, lat] swap at any Android boundary" / "GM map output belongs in GeoJSON or KML" describe code that does not exist.**
Geo notes §1.2, §1.3, Per-project table: swap `[lon, lat]` → `(lat, lon)` "wherever GM-generated `[lon, lat]` meets an Android `(lat, lon)` API"; "GM map output belongs in GeoJSON (runtime) or KML (export/share), never GPX". Code fact: zero MapLibre/GeoJSON/KML references in the spoke; the actual wire shape is `MapScene` JSON + base64 PNG (`map_maker.py:141–178`, `hub/app/api/maps.py:148`). **Corrected:** there is no `[lon, lat]` boundary and no GeoJSON/KML output in Pathfinder; adopting either would be new formats, and KML export of a non-georeferenced grid has nothing to anchor coordinates to. These notes lines are Atlas-derived recommendations misfiled as Pathfinder application.

**G-C4 — The geo notes' Template 3 "GM map screen spec" ignores the map screen that already exists.**
Geo notes (Per-project table, §4.3): "Template 3 is the GM map screen spec; GM map screen: regions `fill`, routes `line`, markers `symbol`, terrain `hillshade` + `raster-dem`". Code fact: the spoke already renders maps via `MapViewerScreen.kt` + `MapDiorama.kt` (Filament 3D diorama + PNG); zero MapLibre references in `spoke_kt/` build files (`libs.versions.toml`, `*.kts`). The handbook itself never names the MapLibre Android Gradle artifact (geo notes §3.5 gap, correctly flagged there). **Corrected:** adopting MapLibre for the GM map would be a new dependency plus a rewrite of the existing Filament map screen, not a styling pass — and there is no "region graph" to turn into `fill` features (see G-C1). Template 3 is new-scope speculation for Pathfinder, not a spec over existing architecture.

### CI/CD handbook / CI-CD notes — corrections both ways

**C-C1 — The notes' squash-merge claim is wrong for Pathfinder specifically.**
CI/CD notes §1.4: "Squash-merge is his loop's merge mode (all wave merges were squash-merges)". Correcting evidence: reconciliation spec §11 — "this repo's established pattern — all past merges used merge commits, not squash" (`merge_method: "merge"`); PR #56 merged as merge commit `804b345`, not a squash. **Corrected:** Pathfinder merges use merge commits. The handbook's "squash-merge PRs into main" rule and the notes' blanket claim hold for the LexiForge/Tagger/vault loops only and must be scoped that way; do not quote them for Pathfinder.

**C-C2 — The notes' pre-merge `ci.yml` grep is now stale on W1, still true on the rest (verified at `804b345`).**
CI/CD notes §2.1/§2.2 (grep 4 Dec pre-merge): stale `.db` check, no `concurrency`, no top-level `permissions:`, no `paths:` filter, no `retention-days`. Correcting evidence: PR #56 merged (`ebbc33c`) — both spoke jobs now run the `.bin` gzip-magic check (`test -f …pathfinder_rag_rules.bin`, magic `1f8b`); G2/G3 greps at `804b345` confirm the rest unchanged: no `concurrency`, no top-level `permissions:` (only the docker-build job-level block at `:125`), no `paths:` on `ci.yml`, no `retention-days` anywhere, `workflow_dispatch` present (`:12`), `needs: spoke-test` gating present, `cache: 'gradle'` present on both spoke jobs. **Corrected:** W1 is fixed on main; the live `ci.yml` gaps are exactly concurrency / top-level permissions / `paths:` / `retention-days` — unchanged since the notes' grep.

**C-C3 — The notes' queued script-injection grep is now resolved: Pathfinder's workflows are clean.**
CI/CD notes §3.3: "his workflows were not grepped for raw `${{ github.event.* }}` interpolation inside `run:` blocks for this note. Queue a grep…" Correcting evidence (G2 + G3 spot-checks at `804b345`): zero `${{ github.event.* }}` in any `run:` block in `ci.yml` or `chain-eval.yaml`. The only `github.event.*` uses are `github.event_name` in `if:` conditions (`ci.yml:124,162`), which are not shell-injection vectors. All other `${{ }}` are `env:`/`with:` values (`github.repository`, `github.actor`, `secrets.*`) — none attacker-controlled PR metadata. **Corrected:** no script-injection exposure in Pathfinder's workflows as of `804b345`; the queued Template 3 audit item is closed for this repo (it does not cover the other repos).

**C-C4 — The notes' "2,000 min/month cap binds everything" urgency is overstated for Pathfinder alone.**
CI/CD notes §2.2 + cross-cutting notes: the cap governs matrix size; `paths:`/concurrency are framed as cap survival. Correcting evidence: Docker audit (API-measured, run 46338396849) — Pathfinder CI costs ≈3.1 job-minutes/run; even 100 runs/month ≈ 310 min, well under the 2,000 cap (reset Dec 1, 2026). "Queued runs 20+ min" is LexiForge-backlog evidence, with no Pathfinder queue-wait measurement in any audit. **Corrected:** for Pathfinder alone the cap is not binding; `paths:` and `concurrency` here are hygiene/minutes-savings, not cap survival. The cap argument only bites across the multi-repo total.

**C-C5 — Notes' self-flagged gap stands, uncorrected: LexiForge/Tagger/vault workflows were never re-verified.**
CI/CD notes (§2.4, cross-cutting notes): "LexiForge, Tagger, vault workflow files were not re-verified locally for this note (no local clones with `.github/workflows/`…)". No correcting evidence in any of the three Pathfinder audits — they are Pathfinder-scoped. The TCS claim (`windows-build.yml` already has `retention-days: 14`) is likewise unverifiable from the Pathfinder audits. **Corrected statement:** nothing in the Pathfinder audit set verifies any other repo's workflows; the final report must not present the notes' Pathfinder-only grep as cross-repo state.

**C-C6 (SUSPECTED, not verified) — Notes' "queued runs already wait 20+ min" applied to Pathfinder.**
No Pathfinder queue-wait measurement exists in any audit; Docker audit confirms only that overlapping docker-builds queue without `concurrency` (D-m21). Needs a CI-run timing observation to confirm or drop for this repo.

---

## 5. Verified clean under these two lenses

### CI/CD lens (verified at `804b345`)
- **Script injection: CLEAN.** See C-C3 — closes the queued grep.
- **Caches live:** `cache: 'gradle'` on both `setup-java` uses (`ci.yml:31, 58`); `cache: 'pip'` on both `setup-python` uses (`ci.yml:87, 109`); Docker `cache-from/to: type=gha` (`ci.yml:155–156`). Handbook §2.4 satisfied.
- **`workflow_dispatch` present in both workflows** (`ci.yml:12`, `chain-eval.yaml:20`).
- **Job gating where it exists is correct:** `spoke-build needs: spoke-test` (`ci.yml:48`), `docker-build needs: [hub-test]` (`ci.yml:123`), `deploy needs: docker-build` (`ci.yml:161`). No matrix, no `fail-fast` — all 7 jobs are single-OS `ubuntu-latest`, so no multi-OS minute multiplier.
- **OIDC: correctly absent.** No `id-token: write` anywhere; inert per the notes (no cloud deploy in this stack). Not a gap.
- **No secrets or build folders tracked.** `git ls-files` grep for `.env` / `.key` / keystore / `build/` / `.apk` / `.db` finds nothing tracked except the safe `hub/.env.example` template and five intentional `.filamat` assets (PR #70 deletes the three dead r3 ones, 1.2 MB).
- **Merge rules documented in-repo — VERIFIED, with one wording gap:** `RULES.md` §1.3 (lines 27–34, canonical) + `docs/PR_WORKFLOW.md` §2–3 document draft-while-incomplete, "verify the complete work package before marking it ready" (RULES.md:32), owner-only merge, PR current with `main` + successful required CI + no blocking findings + conflict checks, and "delete merged branches only after verifying the merge and with owner authorization" (RULES.md:30; PR_WORKFLOW.md:23). The substance of draft-ready + green-head + never-chain-delete is all there. Gap: the literal tokens `MERGEABLE`/`CLEAN` never appear in either doc, and the ruleset is described as a to-configure admin action ("NOT accomplished by this text change") — whether it is actually enforced in Settings is **not verifiable from the repo** (SUSPECTED unconfigured, needs a Settings check, not a code read). `docs/MASTER_PROMPT.md:8,35,47` corroborates owner-only merge and "do not undraft or merge — Glenn's call."
- **2,000 min/month cap: no risk.** No matrix; 7 single-OS jobs per run; Docker-audit measurement ≈3.1 job-minutes/run. The real waste is structural, not volume: (a) no `paths:` filter means every docs-only push burns a full run; (b) no `concurrency: cancel-in-progress` means rebased heads re-run stale CI; (c) the docker push (~0.6 min/run) publishes an image nothing consumes (D-F9). Fixing the spoke jobs (W1, now merged in #56) will *increase* minutes — Gradle builds will actually run — still nowhere near the cap at any plausible cadence.
- **`.gitignore` coverage of the handbook's Rule #1** (spot-checked at `804b345`): `.env` / `.env.*` (with `!.env.example`), `*.key`, `*.keystore`, `*.jks`, `google-services.json`, `build/`/`dist/`, `*.db`/`*.sqlite*`, `*.apk`/`*.aab`, `data/tls/` all ignored. Only gap is the stale w-m5 negation line, already covered by PR-K/DP-D. No `node_modules/` or `out/` lines, but no such directories exist in this repo.
- **Merge practice — merge commits, not squash** (spec §11; PR #56 merged as `804b345`). Deliberate and consistent; it contradicts the handbook's squash rule rather than violating a repo rule (see C-C1).

### Geo lens
- **No geo code exists, so there is no geo surface to be clean or dirty — the honest statement is N/A, not clean.** Verified by grep at `804b345`:
  - **Axis order:** no `LatLng`, `Location`, `LngLat`, `lon`/`lat` anywhere in the spoke; no KML/GeoJSON parsing; no `[lon, lat]` ↔ `(lat, lon)` boundary exists to get wrong. The only axis handoff is grid `(x, y)` → Filament `(x, z)` (see G1-m1).
  - **Distance math:** the one `sqrt` in map code, `MapDioramaGeometry.kt:190` (`radiusM = sqrt(halfX*halfX + halfZ*halfZ) + tile`), is Euclidean on a flat grid in meters — legitimate, not degree math. No Haversine/`distanceBetween` needed because no geographic coordinates exist.
  - **Tile lookups / TMS Y-flip / MBTiles:** no tile system at all; the only "tile" is grid `tile_m`. The `.bin` asset (`spoke_kt/app/src/main/assets/rules/pathfinder_rag_rules.bin`, `DatabaseAssetManager.kt:14`) is the FTS5 rules-DB extract, not tiles. No Y-flip bug is possible.
  - **style.json / remote glyphs/sprites:** no `style.json` anywhere; no `http(s)` glyph/sprite URLs; nothing to go blank in Airplane Mode.
  - **Rounding:** coordinates are grid ints; token `z` is `round(..., 2)` (`map_maker.py` token construction). No KML/GeoJSON export path exists for rule (8) to apply to.
  - **Lifecycle analogue:** the diorama's Filament surface *does* use the handbook's embedding pattern — `AndroidView` + `DisposableEffect` (`MapDiorama.kt:136, 209`) — clean under this lens (it is Filament, not MapView, so rule (4) itself is N/A).
  - **Clustering / queryRenderedFeatures / overzoom:** N/A — no MapLibre, no markers to cluster, no tap-hit-testing on rendered features (map taps don't exist; the PNG has no hit path).
- Two adjacent verified-cleans from the earlier audits, for the record: (1) the spoke has **no sensors/GPS** (morning audit verified-clean), so the handbook's live-GPS rules (`setGeoJson()` per GPS tick) have no application and no violation; (2) the rules-asset format check (PR-A's `.bin` gzip-magic step) is the shipped analogue of the handbook's "verify the archive before it ships" rule.
- The geo lens contributes **no new Pathfinder PR plan for the MapLibre half** — every Pathfinder-facing geo claim in the notes turned out to be Atlas/IndiOSINT material or new-scope speculation (MapLibre adoption). If the final report wants a geo item for Pathfinder at all, it is a decision item for Glenn (adopt MapLibre for the GM map vs keep Filament), not an audit finding.

---

## 6. Ranked implementation-PR plans (drafts only — nothing built)

**Workflow-scope rule (applies to GP-B and GP-C):** this VM's GitHub token cannot touch `.github/workflows/*` (verified 30 Nov 2026, tree creation 404s on workflow entries). These plans are **draft-from-here / Glenn-applies-it via browser**, with the full YAML in the plan. Do not present them as pushable from here.

### GP-A — Map scene GeoJSON export + consume `walkable`/`connected` (G1-M1, G1-M3)
Producer-side only; adds no MapLibre dependency and does not touch the Filament screen.
- Add a GeoJSON export of `MapScene` (hub: rooms/zones as `fill` features with `biome`/`name`/`rect` properties, tokens as `Point` features, walkable grid as a property block) — e.g. `GET /map/{id}/geojson` or a `map_maker.py` `to_geojson()` used by the existing export path; keep coordinates in grid units and document that they are **not** EPSG:4326 (see G-C1 — do not fabricate a georeference).
- Consume `walkable`/`connected` somewhere real (diorama floor pass or a movement/range check) or delete them from the wire (`SceneResponse`, `MapSceneDto`) — dead data on the wire is the finding, either fix is acceptable; record which one in the PR body.
- Acceptance: export round-trips a generated scene (zones, tokens, walkable present, properties intact); `walkable`/`connected` are read by code or gone from the API; hub suite green; no new MapLibre dependency.

### GP-B — CI workflow hardening, unplanned remainder (G2-m1 sliver, G2-m2, G2-m4 part, G2-m5)
Draft-from-here / Glenn-applies-it. **Do not duplicate DP-D / PR-M scope** (concurrency, `paths:`, `timeout-minutes`, notify `needs:`, docker-build gating, chain-eval widening, pip pins, stale `.gitignore` negation, SHA pinning are already planned — GP-B is only the remainder):
- `ci.yml`: add top-level `permissions: { contents: read }`; add `retention-days: 7` to the `upload-artifact` step; add `$GITHUB_STEP_SUMMARY` test-count lines to hub-test/hub-lint (e.g. `echo "## pytest N/N passed" >> $GITHUB_STEP_SUMMARY`); extract the duplicated LFS-verify step and checkout + setup-java block into a composite action under `.github/actions/` (or document why not — the duplication is the finding, the composite is the small first step).
- `.gitignore`: add bare `node_modules/` and `out/` entries (handbook §1.4).
- Acceptance: full corrected YAML in the PR body for browser application; a PR-branch run shows the new blocks in effect; `retention-days` visible on the artifact; no behavior change to the 7 jobs.

### GP-C — Release practice (G2-M5) — needs Glenn's decision first (D4)
Draft-from-here / Glenn-applies-it.
- Either (a) `release.yml`: `on: push: tags: ["v*.*.*"]`, `permissions: { contents: write }`, build the release artifact, generate `SHA256SUMS.txt` (manifest must not hash itself — generate before the redirect target exists, per the handbook §3.2 note), run the pre-publish smoke check *before* `gh release create "${GITHUB_REF_NAME}" dist/* --generate-notes` with `GH_TOKEN: "${{ secrets.GITHUB_TOKEN }}"` (never a pasted token, never the literal placeholder `KEYSTORE` — signing secrets by their real per-repo names); or (b) a documented manual tag process in `docs/` if Glenn prefers hand releases.
- Acceptance: a tag triggers (or the doc describes) a published release with `SHA256SUMS.txt` alongside the artifact; a bad build cannot publish (smoke check gates the create step).

### GP-D — No separate plan: SHA pinning + chain-eval + docker gating stay with DP-D / PR-M
G2-m1 (tag pins, exact line numbers now verified), G2-M3/M4/M6/M7 and the G2-M1 concurrency/`paths:` parts are DP-D or PR-M scope. The only open item there is Glenn's decision D5 (SHA pinning + Dependabot maintenance vs tag convenience) — do not silently pick one inside a PR.

---

## 7. Decisions needed from Glenn

- **D1 — MapLibre for the GM map, or keep Filament?** (G1-M1, G-C4) Adopting MapLibre is a new dependency plus a rewrite of the existing Filament map screen, not a styling pass — and there is no region graph to turn into `fill` features. GP-A is written to be useful either way (GeoJSON export is producer-side), but a MapLibre renderer is new scope, not an audit fix.
- **D2 — Live-token path shape?** (G1-M2) Move-token endpoint + in-place geometry update, or keep full `/map/generate` round-trips? No PR plan until this is decided.
- **D3 — In-world scale: 1 m/square (current, pinned by test) or PF2e 5 ft (1.524 m)?** (G1-m2) The first range/movement feature has to pick; the two scales already disagree in code.
- **D4 — Release practice: `release.yml` automation or documented manual tags?** (G2-M5, GP-C) Either is fine; neither exists today.
- **D5 — SHA pinning of third-party actions vs major-version tags?** (G2-m1, DP-D) Handbook-compliant SHAs need Glenn's browser/token for every Dependabot bump; tags accept the tag-move risk. Do not silently pick one inside a PR.
- **D6 (flag, not a decision) — PR #69's title overpromises.** D-F12 (chain-eval main + spec/plan coverage) is not fixed by #69; the fix is the browser upload in spec §7 / GP-B / DP-D. Do not close D-F12 when #69 merges.

---

## 8. Track pointers and loose ends

- **G1 (geo):** no MapLibre anywhere (zero hits repo-wide for `maplibre`, `mapbox`, `MapView`, `GeoJSONSource`, `setGeoJson`, `mbtiles://`, `style.json`); no map dependency in `libs.versions.toml` (Compose, Room 2.7, Retrofit, Filament 1.76, NGA sqlite-android only). Findings G1-M1/M2/M3 + G1-m1/m2/m3; verified-clean/N-A list in §5.
- **G2 (CI/CD):** `ci.yml` re-verified post-`ebbc33c` (only the two LFS-verify steps changed); findings G2-M1–M5 + G2-m1–m7; script injection clean; cap exposure ~3.1 min/run, no risk.
- **G3 (dedupe):** corrections G-C1–G-C4, C-C1–C-C6; already-covered table in §3; verified-clean lists in §5.
- **Loose ends for a later pass:** C-C6 (Pathfinder queue-wait 20+ min) is SUSPECTED only — needs a CI-run timing observation, not a code read. G1-m1/m3 need a device look (orientation parity, pinch-zoom pixelation). The morning audit's Compose minor m3 (map pan/zoom recomposition, `MapViewerScreen.kt:318–324`) remains open with no plan (spec §10). The `MERGEABLE`/`CLEAN` tokens are absent from `RULES.md`/`docs/PR_WORKFLOW.md` and the ruleset's enforcement in Settings is unverifiable from the repo (SUSPECTED unconfigured).
- **What this audit did not do:** no hub re-audit; no Docker re-audit; no CI green/red claims (no check-runs read); no builds, pushes, or PRs. Worktree removed after the audit.
