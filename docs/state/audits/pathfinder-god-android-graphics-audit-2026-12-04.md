# Pathfinder God — Android Graphics 10-pack adversarial audit (audit #12)

**Repo:** GhostMan612/pathfinder_god · **Baseline:** main `804b345f0b6c13c5fc0bc747cc0e1737a88d2af1`
("Merge pull request #56", PR-A ruff + ci.yml `.bin` fix; main CI fully green) ·
**Lens:** Android Graphics 10-pack masterbook (notes
`~/workspace/research_notes/android-gfx-master-handbook-notes.md`, 1,697 lines) ·
**Scope:** spoke only (`spoke_kt/`, 163 `.kt` files) — graphics, motion, frame
measurement. Hub NOT re-audited. Spoke app logic outside graphics (ViewModels,
Room, sync, auth) NOT re-audited except where graphics code bears on it. ·
**Method:** read-only. Five parallel tracks (GF1–GF5) read from a pristine
worktree `~/workspace/pfg-gfx-audit-worktree` (detached HEAD `804b345`, verified
clean at start and end). No edits, commits, pushes, or PRs anywhere. Hub suite
NOT run (execution-risk hold stands). Spoke builds/tests cannot run from this VM
(no Android SDK) — Kotlin audited by reading it. PR #77's branch
(`docs/handbooks-android-graphics-10pack-2026-12-04`, head `8cb2ef9`) untouched
except as a read reference; PR-C #58's branch untouched (execution-risk block).
**Date:** 4–5 December 2026. **Worktree removed after the audit; main clone
untouched and clean.**

## Verdict: NOT RECONCILED — no green light

**Counts (deduplicated): 0 blockers, 0 NEW majors, 8 NEW minors.**

There is no new major in this lens — and that is itself the honest headline:
every major-grade graphics gap this lens can see was already filed by an
earlier audit and is still open. The two GF1 "majors" are PP-M2 (no measurement
infrastructure at all) and a PP-A extension (the MapDiorama loop is unmeasured);
both are cited below, not re-counted. The repo stays NOT RECONCILED because
those majors are unclosed — PP-M2, PP-M1 (pit telemetry measures uptime, not
frame time), and K3-1 (die r4 `.filamat` missing) — and this lens adds 8 new
verified minors plus one genuinely unowned item (Paparazzi goldens, no plan
owns them). No green light unless zero majors; majors remain open.

**What the coordinator spot-verified personally in the worktree** (all at
`804b345`): zero hits repo-wide for JankStats / FrameMetrics /
`PerformanceMetricsState` / `androidx.metrics` / Paparazzi / Roborazzi /
Macrobenchmark / `sharedElement` / `SharedTransitionLayout` / Lottie /
`RuntimeShader` / `ANIMATOR_DURATION_SCALE` / `RenderEffect` / `BlurEffect`;
`GodCard.kt:68` `drawWithCache` reads the animated border `State` only inside
`onDrawBehind`; `GodLoadingBook.kt:62-88` builds 5 fresh
`Brush.horizontalGradient` + `Stroke(2f)` per frame (morning m1, already
filed); `MapViewerScreen.kt:318-323` eager-form `graphicsLayer` (morning m3,
already filed); `PitMaterial.VERSION = "1.76.0-r4"` (`PitMaterial.kt:19`) with
`prepare` returning `emptyMap()` on any compile failure (`:83-84`); the bake
script still emits r3 names (`bake-pit-materials.sh:18-20`); `assets/pit/`
holds die r3 only, felt/shadow r3+r4 (no die r4); `PitRig.destroy()`
(`FilamentPit.kt:299-320`) destroys in correct reverse order including all
materials; `uploadMips` uses only `levels.first()` with `.levels(1)`
(`FilamentPit.kt:945,949`) and `MinFilter.LINEAR` (`:989,999`);
`PitFrameGovernor.sample` (`PitFrameGovernor.kt:247-253`) still compares raw
uptime to the threshold (PP-M1, still broken); `MapDiorama.kt:278-282`
`reset()` snaps instantly; AGDK `games-activity` 3.0.5 + `games-frame-pacing`
2.1.2 declared and implemented (`app/build.gradle.kts:102-105`) with zero
`GameActivity`/`Swappy`/`FramePacing` references in main+test source and a
stale comment claiming MainActivity extends AGDK GameActivity
(`ComposeTestActivity.kt:24`, debug source set).

**Headlines:**

1. **No valid in-app frame measurement anywhere (PP-M2, cited — not new).**
   Zero JankStats / FrameMetrics / `PerformanceMetricsState` in the spoke; the
   only telemetry (`PitFrameTelemetry`) is broken per PP-M1 and debug-only by
   construction (`telemetryEnabled` from `FLAG_DEBUGGABLE`); the MapDiorama
   Choreographer loop never calls `sampleFrame` at all. The Pack 4 route
   (JankStats 1.0.0 stable, route tags, `FrameDataApi31` overrun) is the
   concrete shape for closing PP-M2 — plan GF-A, gated on perf D5 (JankStats
   vs dumpsys-only, Glenn's call).
2. **No screenshot / visual QA anywhere (GF-M4, NEW minor — unowned).**
   Zero Paparazzi / Roborazzi hits, zero goldens, no visual job in CI. QP-G
   covers instrumented Compose screen tests, not JVM Paparazzi goldens;
   K10-J owns dumpsys measurement only. This is the one genuinely unowned
   graphics item in the corpus — plan GF-B.
3. **The Filament version lock holds today but is unenforced (GF-M7, NEW
   minor).** Gradle pins Filament 1.76.0, `PitMaterial.VERSION` is
   `1.76.0-r4`, the r4 prebuilts are 1.76.0-consistent — but nothing asserts
   the prefix match, no CI step rebuilds or `matinfo`-checks `.filamat` on a
   Filament bump, and the bake script still emits r3 names. A future dep bump
   desyncs silently until a device fails to load. (The r3 files and the stale
   script themselves are morning s-m1, owned by PR-M #70 — cited, not
   re-filed.)
4. **Draw-phase discipline is genuinely good — the one `drawWithCache` is
   done right, and there is no G1-1-shape finding in this spoke.**
   `GodCard.kt:68` builds strokes/paths in the cache block and reads the
   animated border only in `onDrawBehind`; DiceCanvas uses lambda
   `graphicsLayer` + `path.rewind()`; ghost HP bar, border, shake, floater,
   and dice values are all sampled at draw time. The per-frame Canvas
   allocations that do exist (GodLoadingBook, DiceCanvas Stroke) are morning
   m1/m2, deliberately unplanned per reconciliation spec §10 — cited, not
   re-filed. The one new allocation site is `GlassCard` (GF-M1).
5. **No shared-element, Lottie, AGSL, or RenderEffect surface exists —
   verified zero, recorded as not-adopted, not defects.** No card→detail
   destination exists to morph into (no `EncounterDetail` route); the only
   loading state is the hand-drawn Canvas shimmer. LexiForge's G1-1/G1-2/G1-3
   / T2 are NOT imported — zero hits for them across all eleven Pathfinder
   audit files, and the closest Pathfinder shapes are different items under
   different IDs (morning m1/m2/m3, PP-M1, PP-m2).
6. **The 10-pack's decoder regresses the 4-pack's (GF5 correction A1).**
   The new 15-row decoder drops 7 of the 4-pack's 13 rows — including the
   matc version-mismatch row (the single most important Filament survival
   rule, live here via K3-1/s-m6) and the `drawText` row. No earlier
   Pathfinder audit cited those rows, so no finding text is corrected — but
   future citations must use Pack 1 §1.4 / Pack 3 §3.3, not the new decoder.
   Keep both decoders.

## Findings — NEW (8 minors, all VERIFIED in code)

### GF-M1 (MINOR, VERIFIED) — `GlassCard` builds a gradient Brush + Stroke on every draw
`ui/designsystem/GodWidgets.kt:154-171`: `drawBehind` constructs
`Brush.verticalGradient(...)` and `Stroke(width = Dimens.glassStroke.toPx())`
on every draw. No animated state is read, so this fires only on
invalidation / size change — cheap win, not a hot path: convert to
`drawWithCache`. Contrast: the same file's `GodProgressBar` (`:120-139`) is
clean — it allocates nothing in `drawBehind` and samples the animated ghost
fraction in the draw phase (`:126`), with a comment (`:103`) documenting why.
Not filed by any earlier audit (zero `GlassCard` hits in the morning audit).
Fix: GF-C.

### GF-M2 (MINOR, VERIFIED) — No reduce-motion handling anywhere
Zero hits for `ANIMATOR_DURATION_SCALE`, `AnimatorDurationScale`,
`reducedMotion`, or any accessibility-motion handling in main + test. The
spoke never reads the system animator scale itself. The infinite shimmer
(`GodLoadingBook`), combat tweens, and dice springs all run unconditionally.
The handbook's claim that "Compose's `Animatable` respects it automatically"
is UNVERIFIED — not confirmed from code or device, and this audit does not
rely on it. Severity is MINOR, not MAJOR: no per-frame Composition/Layout
cost is involved; it is an accessibility gap, and the framework may or may
not already scale these animations. Needs the device check (animator scale
off, observe). Fix: GF-D.

### GF-M3 (MINOR, VERIFIED) — 3D diorama reset snaps; no spring, no inertia
`ui/map/MapDiorama.kt:278-282`: `reset()` sets `yaw = 0.62f; pitch = 0.62f;
distance = defaultDistance` instantly — a hard snap from any orbit position,
triggered by the accessibility custom action (`:120-126`). `orbit()`
(`:270-277`) likewise mutates plain floats with no fling/inertia. Caveat:
this is a Filament `SurfaceView` driven by a Choreographer loop, not Compose
— a "spring" here is a manual Choreographer-side lerp, not `Animatable`, so
the fix shape differs from the Compose sites. MINOR: reset is user-triggered
and infrequent, not a hot path. Also in the same file: zoom buttons step
scale ×1.5 instantly with no animation (`MapViewerScreen.kt:144,149` —
same MINOR opportunity class). Fix: GF-D.

### GF-M4 (MINOR, VERIFIED) — No screenshot / visual QA anywhere
Zero hits for Paparazzi / Roborazzi / Macrobenchmark / `FrameTimingMetric` /
`baseline-prof.txt` across `spoke_kt/` + `.github/`; no benchmark module
(`settings.gradle.kts` includes only `:app`); CI (7 jobs, read in full) has
no screenshot/visual QA job, no benchmark job, no emulator/device job, no
release build — the only spoke verification is JVM unit tests + debug
assemble. GodCard / DiceCanvas / GodLoadingBook have no golden coverage.
**Unowned:** QP-G is instrumented Compose screen tests, K10-J owns dumpsys
measurement only — no plan owns Paparazzi goldens (GF5 flag F1). Pin from
current releases: Paparazzi stable 1.3.5 (Oct 2026); 1.4.0 adds Compose
Multiplatform; 2.0.0-alpha05 exists — check AGP/Gradle/Kotlin compatibility
before adding. Do NOT quote the book's "8–12 ms per frame" Debug penalty or
"~100 ms/screen" Paparazzi figures as measurements — both unsourced.
Fix: GF-B.

### GF-M5 (MINOR, VERIFIED) — No gfxinfo / overdraw / profiling practice in docs or scripts
Zero hits for `gfxinfo` / `meminfo` / `am start -W` / `overdraw` in
`spoke_kt/` + `.github/`; no Perfetto runbook in `docs/` or `spoke_kt/scripts/`
(the single `AGI` hit is a false positive inside "fragile"; `dumpsys`
appears twice in `device-test.ps1:106,113` as `dumpsys power` / `dumpsys
window` preconditions only). `debug.hwui.overdraw` never run; red (4x+)
zones unknown on any screen. `MapDiorama.project()` is allocation-free per
frame (verified clean), but nobody has ever measured it on device. Blocked
upstream by no release lane (house rule AGENTS.md:43; decision GR D3) —
Debug builds run 3–5× slower, so no perf claim may rest on a debug APK.
Fix: GF-B (runbook half) / GF-A (measurement half).

### GF-M6 (MINOR, VERIFIED) — AGDK frame-pacing declared but unwired; stale GameActivity comment
`libs.versions.toml:61-62,80-81` declares `agdkGamesActivity = "3.0.5"` and
`agdkGamesFramePacing = "2.1.2"`, both implemented in
`app/build.gradle.kts:102-105` — but zero `GameActivity` / `Swappy` /
`FramePacing` references in main + test source, and the pit drives its own
raw Choreographer loop (`FilamentPit.kt:189-197`) with no Swappy pacing.
`androidx.tracing` 1.2.0 is present only to work around AGDK's POM pinning
tracing 1.0.0 (`app/build.gradle.kts:91-108`, documented). Meanwhile
`ComposeTestActivity.kt:24` (debug source set) claims MainActivity "extends
the AGDK GameActivity" — it extends `ComponentActivity`
(`MainActivity.kt:22-36`, `PitFrameGovernor.bind(this)` at `:30`). Either
wire Swappy pacing into the pit/diorama loops or delete both AGDK deps (and
the tracing workaround with them); either way fix the comment. Fix: GF-F
(wire-vs-delete is Glenn's call).

### GF-M7 (MINOR, VERIFIED) — Filament version lock holds today but is unenforced
Gradle pin: `filament = "1.76.0"` (`libs.versions.toml:63`);
`filament-android` and `filamat-android` both `version.ref = "filament"`
(`:97-98`), implemented at `app/build.gradle.kts:84-85`.
`PitMaterial.VERSION = "1.76.0-r4"` (`PitMaterial.kt:19`) — the `1.76.0`
prefix matches the dep; `-r4` is an internal program-revision / cache-key
rotation ("Bump `PitMaterial.VERSION` if the material program changes so the
cache key rotates", `assets/pit/README.md`), file name derived at
`PitMaterial.kt:30`. Prebuilts are 1.76.0-consistent by construction:
felt/shadow r4 are byte-identical renames of the r3 program (md5 `b476eb7d…`
and `8300f27b…` identical per r3/r4 pair), baked with matc 1.76.0; the die
has no r4 prebuilt and compiles on-device via linked filamat-android 1.76.0
(GF4-2). **No live version-lock mismatch.** The gaps: (a) no code asserts the
Gradle version matches the `VERSION` prefix; (b) no CI step rebuilds or
verifies `.filamat` on a Filament bump (`grep filament|matc|bake
.github/workflows/ci.yml` = 0 hits — CI only runs unit tests +
`assembleDebug`); no `matinfo Version: 76` check anywhere. A future dep
bump desyncs silently until a device fails to load. The stale bake script
itself (still emits r3 names, `bake-pit-materials.sh:18-20`, while the README
hand commands emit r4) is morning s-m1, owned by PR-M #70 — not re-filed.
Adjacent, out of pit scope, not filed: `MapDioramaMaterial.VERSION =
"1.76.0-r2"` (`ui/map/MapDioramaMaterial.kt:19`) with no shipped map
`.filamat` in `assets/` (no `assets/map/` dir) — the map surface relies
entirely on runtime compile; ad-hoc versioning is morning s-m6 (unplanned
remainder). Fix: GF-E.

### GF-M8 (MINOR, VERIFIED) — One material's compile failure discards all loaded materials
`PitMaterial.kt:65-88` (`prepare`): assets/cache load felt + shadow
successfully into `resolved`, die goes to `missing`, `compile()` fails →
`return emptyMap()` (`:83-84`). The successfully loaded materials are
thrown away; `prepareAssets` then returns null on `payloads.size != 3`
(`FilamentPit.kt:602`) → `failed=true` → `pit_failed` text + "Ignite again"
retry chip (`FilamentPit.kt:517`). A partial result (2 of 3 materials) is
never usable, so a single-material failure is a whole-pit failure. Fix
direction: return the resolved map and let the caller install what loaded
(or fail per-material with the missing kind named in the retry UI). This is
a NEW nuance on the K3-1 angle — K3-1 itself (die r4 missing) stays owned by
KP-H; the graceful-degradation path is verified (no crash, no silent empty
pit — see §"Cited, not re-filed"). Fix: GF-E.

## Findings — CITED, not re-filed (dedupe)

| Item | Owning plan | Graphics-lens note (verified at `804b345`) |
|---|---|---|
| PP-M1 pit telemetry measures uptime, not frame time | **PP-A** | Still broken: `PitFrameGovernor.sample` (`:247-253`) compares raw `frameTimeNanos` to threshold, `worstNanos = frameTimeNanos` (device uptime). GF1's "MAJOR-1" is PP-M2 (below), not PP-M1. PP-A should extend `sampleFrame` to the MapDiorama loop, which never calls it (`MapDiorama.kt:262-267`). |
| PP-M2 no measurement/benchmark infrastructure at all | **PP-B** (tracing/Baseline Profile/Macrobenchmark) + **GF-A** (Pack 4 JankStats route) | GF1's "MAJOR-1" restated: zero JankStats/FrameMetrics/`PerformanceMetricsState`/`androidx.metrics` (verified zero repo-wide); no `metrics-performance` catalog entry; `androidx.tracing` 1.2.0 present only for the AGDK workaround. JankStats itself is gated on perf D5 (JankStats vs dumpsys-only). |
| K3-1 `die-1.76.0-r4.filamat` missing | **KP-H** | Graphics angle verified, not re-filed: fallback is runtime compile on `Dispatchers.Default` (`FilamentPit.kt:532`, `PitMaterial.kt:115-144` — `MaterialBuilder`, `Platform.MOBILE`, `Shading.LIT`, `Optimization.NONE`); failure lands in the retryable `failed` UI, not a crash. First-launch die-compile latency unmeasured (device check). |
| GR-M2 16 KB gate | **KP-H** (owning plan) / **GR-D** (fixed `check_16kb.sh`) | AAR-level verified `0x4000`: Filament `libfilament-jni.so` + `libfilamat-jni.so` all four ABIs; NGA `libsqliteX.so` `0x4000` 64-bit, `0x1000` 32-bit (gate must scope to 64-bit). APK/`zipalign -c -P 16` half never verified. New check: `useLegacyPackaging` / `abiFilters` / `ndkVersion` = 0 hits in spoke build files; ABI splits ship all four ABIs + universal APK (`app/build.gradle.kts:31-36`); the only `System.loadLibrary` in the spoke is `sqliteX` (`NgaSQLiteFactory.kt:27`, not pit). The **filamat-android** AAR's own `.so` alignment is not separately evidenced in-repo — needs assembled-APK proof. |
| Morning m1 GodLoadingBook per-frame Brush/Stroke | **Spec §10, no PR** (deliberately unplanned) | Still present: `GodLoadingBook.kt:62-88`, 5 fresh `Brush.horizontalGradient` + `Stroke(2f)` per frame. Do not re-file. |
| Morning m2 DiceCanvas per-frame Stroke | **Spec §10, no PR** (deliberately unplanned) | Still present: `DiceCanvas.kt:138` fresh `Stroke(width = radius * 0.08f)` per frame during a roll. Rest of DiceCanvas exemplary (`Path` remembered `:71`, `rewind()`ed `:132`, `Paint` remembered `:72-76`). |
| Morning m3 map pan/zoom recomposes per gesture frame | **No plan; K10-J measures first** | Still present: `MapViewerScreen.kt:318-324` argument-form `.graphicsLayer(scaleX = scale, …)` with `scale`/`offset` read in the composition body (`:128-129`, `:314-315`). Fix only if the budget is actually broken. GF2-1 and GF3-M2 are this item. Related: fling/inertia deliberately removed (`:298-311` comment — dual-detector setup left the `animateDecay` fling block unreachable); dead imports `animateDecay` (`:11`) and `Velocity` (`:59`) left over from the removed block. |
| Morning s-m1 dead r3 `.filamat`s (~1.2 MB) + stale bake script | **PR-M #70** | Still present: die/felt/shadow r3 (425,727 + 413,831 + 361,855 = 1,201,413 B) in `assets/pit/`; code only ever constructs r4 names; `grep "r3" …/main/java/` = 0 hits. GF4-3 is this item. |
| Morning s-m5 `DieTexture.pyramid()` builds full mip chain then discarded | **No plan (spec §10 remainder)** | Still present, with the sampler half now verified: `DieTexture.kt:29-50` builds the pyramid for baseColor/normal/felt/shadow; `uploadMips` uses only `levels.first()` with `.levels(1)` (`FilamentPit.kt:945,949`); samplers use `MinFilter.LINEAR` (`:989,999`), not `LINEAR_MIPMAP_LINEAR`, so `ANISOTROPY = 8f` (`PitGeometry.kt:49`) has no minification benefit. Costs: wasted CPU/allocations per die change + minification aliasing/shimmer when the die is small/far (visual severity SUSPECTED — device look). Fix direction: upload all levels + `LINEAR_MIPMAP_LINEAR`, or stop building the pyramid. GF4-5 is this item (GF5's table missed s-m5; corrected here). |
| Morning s-m6 ad-hoc material versioning | **Spec §10, no PR** | `PitMaterial 1.76.0-r4` vs `MapDioramaMaterial 1.76.0-r2`, no shared constant. |
| PP-m1 max-refresh governor, no thermal/idle step-down | **PP-H** | GF4-4 verified the mechanism: `FilamentPit.kt:189-197` `doFrame` reposts unconditionally while `running`; `step()` (`:223-244`) renders every vsync even when the die is settled/static (no dirty flag, no loop stop after settle — `advance()` early-returns when idle but the frame is still rendered); `PitFrameGovernor.kt:50-56` targets max refresh rate; no `DynamicResolutionOptions` (0 hits), no Swappy pacing in the pit despite the `games-frame-pacing` dep. Battery/perf cost on budget GPUs SUSPECTED in magnitude — device frame-time measurement needed. |
| QP UI-test coverage (3 screens, ~50 testTags untested) | **QP-G** | Compose screen tests + golden API fixtures + MockWebServer contract. Paparazzi goldens are NOT inside QP-G (see GF-M4). |
| K10-J release measurement; K10-A FGS `onTimeout`; QP-I release gate; GP-B workflow hardening; DP-D CI repair; N5-1/2/3 StrictMode/`onTrimMemory`/`largeHeap` (K10-E); N5-4–9 perf hygiene (K10-J); N6-1/2/7 dispatcher/Turbine (K10-F + QP-A); N6-3 room-testing (K10-G); N6-6 MockWebServer (K10-H); N1-M1–M8 networking (K10-C/K10-D); N2-M2 campaign reset (K10-B); WP-A–WP-H; GR-A–GR-H; MP-A–MP-F; KG-A–KG-H; PP-A–PP-H; PR-A–PR-M; KP-A–KP-I; DP-A–DP-F; GP-A–GP-D | **As filed** | All stand; nothing in this track changes any plan's content. |

## Corrections — what the graphics book / notes correct

### C1. Decoder regression: the 15-row decoder drops 7 of the 4-pack's 13 rows
The 10-pack's §10.2 decoder (15 rows) is NOT a superset of the 4-pack's
13-row decoder (§10.7). Seven rows were fully dropped, with no replacement
anywhere in the 10-pack:

- Old row 1 — Filament crashes loading `.filamat` (version mismatch: rebuild
  with exact-SDK `matc`). The single most important Filament survival rule
  in the set.
- Old row 3 — Filament 3D view ignores Compose rounded corners
  (`TextureView` instead of `SurfaceView`).
- Old row 4 — animate 3D glow from mic RMS
  (`MaterialInstance.setParameter("pulse", v)`).
- Old row 5 — raw Lottie `.json` bloats APK (export compressed `.lottie`).
- Old row 7 — Lottie vector colors to match Material 3
  (`LottieDynamicProperties` + `KeyPath`).
- Old row 9 — interactive multi-state Lottie (`dotlottie-android` v2 State
  Machine).
- Old row 12 — crisp labels drawn directly on Canvas
  (`rememberTextMeasurer()` + `drawText()`) — the G1-3 row.

Two more rows survive only in generalized form (old 6 Lottie-lambda → new 3
lambda-`graphicsLayer`/`offset`; old 8 Lottie `RenderMode.SOFTWARE` → new 9).
Four retained (old 2, 10, 11, 13); nine genuinely new (measurement, blur,
picking, teardown, springs, overdraw, Debug-vs-Release, 16 KB). Arithmetic
checks: 7 dropped + 2 generalized + 4 retained = 13; 4 + 2 + 9 = 15.
**Which earlier Pathfinder audits cited the 4-pack decoder rows? None.**
Grep across all eleven audit files: zero hits for the graphics 4-pack decoder,
zero for `matc`, zero for Paparazzi/Roborazzi/`metrics-performance`/
`1.0.0-beta01`. The only "decoder" citations in the corpus belong to *other*
books (QA Pack 4 decoder rows 9/10/12; Kotlin 10-pack decoder 13→15 rows,
K10 C3; perf Pack 10 decoder "20% p95 margin"). The only "4-pack" mentions
are the Kotlin 4-pack. So the regression corrects **no existing Pathfinder
finding text** — it governs future citations: anyone citing the new 15-row
decoder for the matc version-lock or the `drawText` fix is citing a table
that no longer contains those rows. Cite Pack 1 §1.4's version-lock box and
Pack 3 §3.3 for `drawText` instead. **Keep both decoders.** Why the dropped
row 1 still matters here specifically: unlike LexiForge (zero Filament), this
repo *ships* `.filamat` assets, so the version-lock rule is live here via
K3-1 and s-m6. A reader of only the new decoder would miss it.

### C2. Pack 4 pin staleness — `metrics-performance:1.0.0-beta01` vs stable `1.0.0`
The book prints
`implementation("androidx.metrics:metrics-performance:1.0.0-beta01")` (§4.2).
Stable **1.0.0** was released **8 Oct 2025**. **Governs now:** use `1.0.0`.
Corrects the book's §4.2 snippet and §10.3 Prompt 1 (notes flag "fix before
pasting"). No earlier Pathfinder audit cited the beta pin (zero hits) — the
perf audit (PP-M2) and K10 (N5-6) record JankStats as *absent with no pin*,
so this corrects the book, not an audit. Related: the §4.2
`DisposableEffect(route)` snippet is elided (`onDispose { ... }`) — the
tag-removal half (`removeState("Screen")`) is yours to write, or the tag
leaks into the next route's frames (notes §4.5).

### C3. Pack 7 `itemId` bug — fixed form is `"card-$id"`
The book's §7.2 snippet as printed uses
`rememberSharedContentState(key = "card-$itemId")` in the `ItemGrid` branch,
but the `AnimatedContent` lambda parameter is `id` — `itemId` is undefined
in that scope. **Governs now:** `"card-$id"` (notes §7.2). Corrects the
printed snippet only; no earlier audit cited it, and the spoke has **zero**
`sharedElement`/`SharedTransitionLayout` hits, so there is no live surface —
this bites only if a future card→detail hero morph is built. Do not copy the
printed form. (List keys already use that pattern, e.g.
`EncounterScreen.kt:245` key `"vault-${saved.id}"`.)

### C4. Paparazzi version gap — stable 1.3.5 (Oct 2026)
The book pins no Paparazzi/Roborazzi version (§9.4). **Governs now:**
Paparazzi stable is **1.3.5** (Oct 2026); 1.4.0 adds Compose Multiplatform
support; 2.0.0-alpha05 exists — pin from current releases and check
AGP/Gradle/Kotlin compatibility before adding. No earlier audit cited any
Paparazzi version (zero hits). Also unsourced, do not quote as measurements:
the "8–12 ms per frame" Debug penalty and "~100 ms/screen" Paparazzi figures
(notes §9.4). The §9.2 `adb` commands hardcode LexiForge's serial
(`ZT4222BMWN`) and package (`com.sovereign.lexiforge`) — substitute per repo;
the example test names `CompassHudCanvas` (sensors book), not a Pathfinder
screen.

### C5. Top 10 Golden Rules drop three Top 8 rules
The 10-pack's Top 10 (§10.4) drops, vs the 4-pack's Top 8: the
`matc`-to-SDK version-lock rule (old rule 1), the "prefer `.lottie` over
`.json`" rule (old rule 3), and the "destroy native handles" rule (old rule
8, only partly covered by new rule 7 "SurfaceView for 3D"). **Governs now:**
keep both rule lists. The dropped rules still live in the packs: version-lock
in Pack 1 §1.4's box, `.lottie`-over-`.json` in Pack 2 §2.1, destroy-handles
in Pack 6 §6.3 + Pack 8 §8.2 (reverse-order destroy, `onDestroyed` must
block). No earlier audit cited the Top 8, but the version-lock substance is
live for Pathfinder (C1 above — K3-1/s-m6).

### C6. Lottie loses its gallery panel and its prompt
The 10-pack capstone (§10.1) has 4 blueprints (Filament/SurfaceView,
Zero-Recomp Compose & AGSL, JankStats, Visual CI) — Lottie has no panel;
Prompt 3 (§10.3) is the Filament viewer; Template B (Lottie recoloring +
scrubbing) is gone from the 10-pack and lives only in 4-pack history + Pack
2 §2.4. **Governs now:** this is a capstone reorganization, **not** a
deprecation — Pack 2 is unchanged. No earlier Pathfinder audit proposed
Lottie (zero Lottie hits in the spoke). Do not read the missing panel as
"Lottie is deprecated."

### C7. Pack 1 §1.4 teardown snippet is incomplete
The printed `DisposableEffect` destroys only the material instance and the
material — never the `Engine`, `Renderer`, `Scene`, `View`, or
`ModelViewer`/surface — while Prompt 3 (§10.3) promises it "destroys all
Filament resources cleanly in `DisposableEffect`". **Governs now:** treat
the snippet as the material half only; full destroy order is Pack 6 §6.3
(SwapChain, View, Scene, Assets BEFORE `engine.destroy()`) + Pack 8 §8.2
(`onDestroyed` must block until the render thread releases the surface). No
earlier audit cited the Pack 1 snippet. Pathfinder's real Filament teardown
lives in `FilamentPit.kt:299-318` and `MapDiorama.kt:659-694`
(composition-dispose paths) and is verified correct (see §Verified-clean);
K1-m1/KP-B cover cancellation in pit prep, not this snippet. Related
still-open gap: no IBL loading code anywhere — `KTX1Loader` is named but the
`IndirectLight` construction call is still never shown (Pack 6 only partially
closes 4-pack caveat 4).

### C8. Pack 8 snippet omits zstd decompression (KG notes §11.2) — no Pathfinder surface
The KG book's Pack 8 Kotlin snippet says "stream-decompress
`knowledge.db.zst` to a `.tmp` file" but opens
`ctx.assets.open("knowledge.db")` and copies it raw — no `ZstdInputStream`,
no decompression stage. **Governs now:** do not paste verbatim; add the
decompression stage or ship the uncompressed DB. **Pathfinder impact:
none.** KG audit C3 (verified): no earlier audit cites or proposes that
snippet, and the spoke's live unpack is **gunzip + rename**, not zstd
(`DatabaseAssetManager.kt:36-38` `GZIPInputStream` + `.tmp` + rename; perf
audit verified-clean). The shipped `.bin` is a gzipped rules extract,
`BUNDLE_VERSION = 4` (KG-M2).

### C9. Decoder row 11 wording sloppiness — linkage error, not shader crash
"Neon ripple shader crashes API 31 — guard `RuntimeShader` with `SDK_INT >=
33`." `RuntimeShader` does not exist before API 33, so on API 31 the failure
is a **class-linkage error at load**, not a shader crash. **Governs now:**
the guard is correct; the symptom description is not. Do not "debug the
shader" on API 31 — guard or fall back to `Brush`. No earlier Pathfinder
audit cited decoder row 11; the spoke has zero `RuntimeShader`/AGSL hits
(only `ImageShader`-based `ShaderBrush` in `GodTexture.kt:88`), so there is
no live surface — the wording matters for any future AGSL work (Pack 3
§3.4).

### C10. Further notes-correct-the-book items (no audit collision)
- **PR-number correction** (notes §3.5): the brief's "PR #13 did
  drawWithCache" was wrong — that work is LexiForge **PR #18, commit
  `d35c313`**; PR #13 was the Settings apply fix. LexiForge-only; no
  Pathfinder audit cited PR #13.
- **Template B resource reference invalid** (notes §2.4):
  `R.raw.voice_orb.lottie` cannot exist — the file is
  `res/raw/voice_orb.lottie`, the reference is `R.raw.voice_orb`.
- **Pack 7 reduce-motion claim unverified** (notes §7.2): "Compose's
  `Animatable` respects `ANIMATOR_DURATION_SCALE == 0f` automatically" — do
  not rely on it without a device check; read the scale yourself (see
  GF-M2).
- **"70–85% smaller" (.lottie vs .json) is an unsourced range** (notes
  §2.1) — directional only.
- **No dependency versions pinned** (Corrections item 7): Filament `1.x.y`,
  `lottie-compose`/`dotlottie-android` unpinned — verify current releases
  before adding any of the three.
- **Book-layout facts:** the 10-pack reuses the 4-pack pages verbatim for
  Packs 1–3 (footers still read "Pack 1 of 4" etc.); Pack 10 is printed
  first in the PDF; neither PDF carries date/version metadata — cite packs
  by number, not footer.
- **Collision warning — "decoder row N" means different things per book:**
  QA Pack 4 decoder row 12 = CI Truth Rule; perf Pack 10 decoder row =
  "20% p95 margin"; graphics *new* decoder row 12 = springs; graphics
  *old* decoder row 12 = `drawText`; Kotlin 10-pack decoder dropped
  `productFlavors`/`@Keep`/`adb reverse` rows (K10 C3, a *different*
  table). Always name the book with the row number.

### C11. Per-repo table flags (GF5)
- **F1 — "Paparazzi goldens for GodCard/DiceCanvas; gfxinfo on device":
  WRONG if read as existing state.** "GodCard already uses `drawWithCache`,
  DiceCanvas uses Canvas" is TRUE at `804b345` (with the nuance that
  DiceCanvas still allocates a fresh `Stroke` per frame and uses native
  `drawText`, not Compose `drawText`). But zero Paparazzi/Roborazzi hits
  repo-wide, zero goldens, `gfxinfo` never run. As a *prescription* (what
  Pack 9 recommends doing) it is accurate. It must not be quoted as "goldens
  exist," and **no plan owns Paparazzi goldens** — fixed by GF-B in this
  audit.
- **F2 — Pack 8 "Not applicable" for Pathfinder is overstated.** The spoke
  **does** host Filament in `SurfaceView` in two places —
  `MapDiorama.kt:138` (`SurfaceView(ctx)` in `AndroidView`) and
  `FilamentPit.kt:477` (same shape). Pack 8's SurfaceView-vs-TextureView
  matrix, the `onDestroyed`-must-block rule, and the one-EGL-context-per-
  thread rule therefore *do* apply to those two sites. What is genuinely
  N/A: Pack 6 glTF/IBL/picking (zero `AssetLoader`/`ModelViewer`/glTF hits)
  and `AndroidExternalSurface` (zero hits — the spoke uses hand-rolled
  `AndroidView(SurfaceView)`, not the Compose 1.7+ host). Adjacent live
  question (not a finding): Pack 1 §1.4 says use `TextureView` in Compose
  when rounded clips/alpha are needed — the pit/diorama chose `SurfaceView`,
  which cannot do rounded clips. Worth noting when either screen is next
  touched; the notes' "N/A" should read "Pack 6 N/A; Pack 8 applies to the
  two existing SurfaceView hosts."
- **F3 — LexiForge boundary: clean.** Grep across all eleven Pathfinder
  audit files: **zero hits** for `G1-1`, `G1-2`, `G1-3`, and the only `T2`
  hits are the morning audit's track label ("T2 5 MAJOR / 12 MINOR") and the
  chain fixture "ORPHAN TASK: T2" — never LexiForge's T2 (NEITHER). The
  boundary is already explicit in the corpus: KG audit C9/C10 fence
  PF-M12/PF-M13/PF-M15 and MC-M8 as LexiForge-only; MCP audit D6 fences
  X-M1 (`allowBackup="false"`) as the LexiForge 10-pack shape; KG C4 warns
  the "Kotlin K1" 16 KB citation is LexiForge's K1, while Pathfinder's 16 KB
  finding is **K3-7**. **Do not import LexiForge's G1-1/G1-2/G1-3/T2 as
  Pathfinder findings** — those are LexiForge positions (main `269d193`,
  verified in gfx notes §10.6), and the Pathfinder analogues are different
  items under different IDs: the closest Pathfinder shapes are morning
  m1/m2 (per-frame Canvas allocs), morning m3 (map recompose per frame),
  PP-M1 (broken pit telemetry), and PP-m2 (pit per-frame allocs) — none of
  which is G1-1/G1-2/G1-3. The gfx notes' LexiForge material (§1–§3.5,
  §10.6, the LexiForge per-repo row) is LexiForge-only; only the Pathfinder
  per-repo row applies here.

## Verified-clean areas under the graphics lens

- **`GodCard` `drawWithCache` done right.** `GodCard.kt:68` builds
  strokes/paths in `drawWithCache`, reads the animated border `State` inside
  `onDrawBehind` (DRAW phase only); plain `GodCard` uses it at `:118`. The
  doc comment at `:58-63` states this explicitly and the code matches.
  Morning + PP verified-clean agree. **No G1-1-shape finding exists in this
  spoke.**
- **Draw-phase discipline (BP-08 O7/O8, verified in code, not just
  comments).** Ghost HP bar, animated border, shake, floater, and dice values
  are all sampled in `graphicsLayer {}` lambdas / `drawBehind` /
  `onDrawBehind` / Canvas DrawScope. No animated value is read in a
  composable body to compute width/padding/size; no animated
  `Modifier.width()`/`padding()` exists anywhere in the spoke. `GodWidgets.kt:125`
  draws the ghost bar as `drawRect(size = Size(size.width * g, …))` in
  `drawBehind`, explicitly avoiding a `fillMaxWidth(ghost)` layout child
  (comment `:127-130`).
- **DiceCanvas exemplary except the one Stroke.** `Canvas(modifier.graphicsLayer
  { rotationZ/scale/translationY })` (`DiceCanvas.kt:120-126`, lambda form);
  `Path` remembered (`:71`) and `rewind()`ed per frame (`:132`); `Paint`
  remembered (`:72-76`); face glyph drawn with `nativeCanvas.drawText`
  (`:156-160`) in the draw phase — no composable, no re-layout. **Labels —
  VERIFIED CLEAN, no G1-3-shape finding:** `rememberTextMeasurer` / Compose
  `drawText`: zero hits. Map labels: none — map prompt is a static `Text`
  above the canvas (`MapViewerScreen.kt:230-235`); zoom percentage exists only
  as a semantics `stateDescription` (`:146`, `:151`); live-region `Text` is
  0dp and static. No per-node/per-token composable is positioned per
  pan/zoom frame.
- **Springs where they matter.** Dice throw (drop/rotation/scale/glyph, all
  `spring(DampingRatioMediumBouncy)`), combat shake
  (`spring(HighBouncy, Medium)`), all four NavHost transitions
  (`spring(stiffness=400f)`) — rapid tab switches interrupt cleanly with
  velocity preserved. Combat tweens that restart on re-tap
  (`CombatantCard.kt:102,106,125`, `snapTo(0f)` first) are a deliberate
  restart of a discrete event, not a gesture-flow snap — observation, not a
  defect. Filament pit settle is a fixed-duration smoothstep
  (`FilamentPit.kt:326-335`), interruptible without a snap, with exponential
  velocity decay in the tumble phase — not a "tween that snaps"; no action.
- **Infinite transition clean.** `GodLoadingBook` outputs (`sweep`, `glow`)
  are read only in draw code — no per-frame recomposition, despite the `by`
  reads. The file's own doc comment ("Drawn on the Canvas so it runs at draw
  time without recomposition") is accurate.
- **`StaggerIn` (`Motion.kt:29-44`) sound.** One-shot enter,
  `rememberSaveable(index)` prevents replay on Lazy scroll-back, delay capped
  at 560 ms; used at 10 call sites across 8 screens. Fixed-duration tween is
  correct for an enter transition.
- **Filament teardown complete and correctly reversed.**
  `PitRig.destroy()` (`FilamentPit.kt:299-320`): `pause()` →
  `destroySwapChain` → `flushAndWait()` → `releaseRenderables()` →
  `releaseScene()` → `releaseBuffers()` → `releaseMaterials()` →
  `destroyView` → `destroyScene` → `destroyRenderer` → `flushAndWait()` →
  `engine.destroy()`. `releaseMaterials()` (`:442-451`) destroys all 3
  `MaterialInstance`s *and* all `Material`s. The Pack 1 §1.4 snippet gap is
  **not** present in the spoke. Pack 8 surface rule vacuous here, no SIGSEGV
  path found: no separate render thread (Choreographer + `SurfaceHolder`
  callbacks both run on the main thread); `surfaceDestroyed` (`:497-506`)
  destroys the swapchain + `flushAndWait()` without pausing the loop, but
  `step()` early-returns when `swapChain == null` and `beginFrame` is
  guarded (`:240`); `DisposableEffect.onDispose` (`:588-592`) detaches the
  governor client, removes the lifecycle observer, and calls `rig.destroy()`
  synchronously on the main thread; post-dispose `install()` is not
  reachable (dispose cancels the `LaunchedEffect`, `withContext` rethrows
  cancellation at resume).
- **Shadow cap met; hosting correct.** `SHADOW_MAP_SIZE = 1024`
  (`PitGeometry.kt:50`), `shadows.mapSize = 1024`, `shadowCascades = 1`
  (`FilamentPit.kt:705-706`). MSAA 4 with `SwapChain.isMSAASwapChainSupported`
  probe and FXAA fallback (`:264-267`, `applyAntiAliasing`); temporal
  dithering, ACES tone mapping, post-processing on. Hosting: `AndroidView` +
  `SurfaceView` (`FilamentPit.kt:475-477`, `PixelFormat.RGBA_8888`), hosted by
  `DiceScreen.kt:176` in a 220 dp box. Not `TextureView` /
  `AndroidExternalSurface`. Governor wired:
  `MainActivity.kt:30,40,44,49` calls `PitFrameGovernor.bind/onHostResume/
  onHostPause/release`.
- **No half-adopted graphics APIs.** Zero `JankStats`/`FrameMetrics`/
  `metrics-performance`, zero Paparazzi/Roborazzi/Macrobenchmark/
  `FrameTimingMetric`, zero `RuntimeShader`/AGSL, zero `sharedElement`/
  `SharedTransitionLayout`/`rememberTextMeasurer`, zero
  `AndroidExternalSurface`, zero `AssetLoader`/glTF/`ModelViewer`. The
  absence itself is the gap (owned by PP/K10-J/GF-B), not a broken adoption.
  `GodTexture.kt:88` `ShaderBrush` is `ImageShader`-based, not AGSL.
  `releaseSourceData` N/A confirmed — `.filamat`-only loads; vertex data is
  a local `FloatBuffer`, GC'd after `setBufferAt`. `IndirectLight`: SH-based
  builder (`FilamentPit.kt:690-702`), no IBL texture; `LightManager`:
  directional key (castShadows) + fill lights.
- **Version catalog exists and is actually used** (GR C1 + verified-clean):
  `spoke_kt/gradle/libs.versions.toml` full (AGP 9.0.1, KSP 2.3.4, Room
  2.7.0, Compose BOM 2024.10.01, Filament 1.76.0, NGA 3500400); `alias()` +
  `libs.*` throughout, zero hardcoded dependency versions.
- **Filament AAR `.so` `0x4000` on all four ABIs** (GR-M2, G3 `readelf -lW`
  on the exact pinned AARs from Maven Central): `libfilament-jni.so` +
  `libfilamat-jni.so`; NGA `libsqliteX.so` `0x4000` on 64-bit. No dynamic
  timestamps in BuildConfig (zero `buildConfigField`s, zero `BuildConfig`
  references repo-wide); `buildConfig` disabled — nothing to bust the cache.
  No native packaging surface: no `jniLibs/`, no `externalNativeBuild`, no
  `src/main/cpp/`; no `pickFirsts` needed (neither Filament AAR ships
  `libc++_shared.so`).
- **Image downsampling correct** (K10 §9 item 15, PP verified-clean, N5-8):
  `MapImageDecoder.kt:24-29` `inJustDecodeBounds` + power-of-2 `inSampleSize`,
  viewer 2048 px, thumbnails 512 px, decode on IO.
- **`MapDiorama.project()` allocation-free per frame** (PP verified-clean)
  — the contrast to PP-m2's `FilamentPit.project()` per-frame `FloatArray`s.
- **Lazy lists keyed** (morning + PP verified-clean): all 17 call sites
  keyed; 14/17 by stable id. Exception is PP-m3 (index keys in
  RuleSearchScreen) → PP-F.
- **Dispatcher split correct** (PP + K10 verified-clean): bitmap decode +
  rules-DB extract on IO; WS JSON decode off-Main; no Room-on-Main found.
- **Lifecycle-aware collection complete:** 0 bare `collectAsState`, 32
  `collectAsStateWithLifecycle` sites (Kotlin + K10 verified-clean).
- **`PitFrameGovernor` lifecycle hygiene sound** (PP verified-clean): weak
  host ref, `bind`/`release`, `ON_START`/`ON_STOP` loop control — the
  *values* are broken per PP-M1, the lifecycle is not.
- **Rules-asset unpack atomic** (perf + KG verified-clean): gunzip + `.tmp`
  + rename in `DatabaseAssetManager.kt:31-49`.
- **CI honest** (QA verified-clean): zero `continue-on-error`, zero `|| true`;
  script injection clean.
- **Zero shared-element / Lottie surface:** nothing to migrate, no
  half-adopted dependency, no dead Lottie code. The only loading state is
  the hand-drawn Canvas shimmer `GodLoadingBook` (`:36`), used at exactly
  one site — `RuleSearchScreen.kt:138` (240 dp during rulebook extraction).
  A DotLottie loading pulse *could* replace it, but the current one is
  Draw-only and costs nothing in Composition, so there is no performance
  case — only a visual-fidelity one, and it would add a dependency for a
  single screen. No card→detail destination exists to morph into
  (`MonsterCard` list row, `VaultRow` `onSelect = { viewModel.inspect(saved)
  }` — no navigation route, no dialog/sheet destination).

## Known-unknowns needing Glenn's device / laptop / CI run

- **JankStats p95 on Moto G / BLU:** no JankStats anywhere; no p50/p90/p95/
  p99 frame time has ever been captured for any screen. Needs the Pack 4
  wiring (Prompt 1, `metrics-performance:1.0.0`, route tags,
  `FrameDataApi31` overrun) + device runs. Decision perf D5: accept
  dumpsys-only (K10-J) or commission JankStats.
- **`dumpsys gfxinfo` on Release:** zero hits for `gfxinfo`/`meminfo`/
  `am start -W` in `spoke_kt/` + `.github/` (K10 N5-6). Blocked upstream by
  no release lane (house rule AGENTS.md:43; decision GR D3) — Debug builds
  run 3–5× slower, so no perf claim may rest on a debug APK. K10-J owns the
  dumpsys half; QP-I's `scripts/adb-smoke.sh` is the vehicle once a release
  APK exists.
- **Overdraw audit:** `debug.hwui.overdraw` never run; red (4x+) zones
  unknown on any screen. Pack 9 §9.2 (blue/green only; strip stacked
  backgrounds, `windowBackground = null` when Compose fills the screen).
  K10-J/PP-G territory.
- **Paparazzi goldens:** none exist; pin 1.3.5 + AGP/Gradle/Kotlin compat
  check still to do. **Unowned until GF-B** — QP-G covers instrumented
  Compose tests, not JVM Paparazzi.
- **Filament pit frame times:** the only in-app telemetry (PP-M1) reports
  `jankPct` always 100% and `worstTenthsMs` as device uptime; PP-A fixes the
  math, but the device run confirming the log is still needed. The
  `MapDiorama` loop has zero in-app instrumentation at all.
- **120 Hz VSYNC budget 8.3 ms vs 60 Hz 16.6 ms:** the Moto G 2025 panel is
  120 Hz (gfx notes §4.4), so the real budget there is 8.3 ms — a frame
  "passing" at 16.6 ms still drops. `PitFrameGovernor` targets the maximum
  refresh rate, up to 360 Hz (PP-m1); whether m3 breaks even the 16.6 ms
  budget is SUSPECTED. Needs Perfetto/`gfxinfo` on device.
- **Cold-start TotalTime (`am start -W`):** no measurement exists;
  handbook <500 ms target is unsourced. Blocked by no release APK
  (Q3-F5/K2).
- **Baseline Profiles / Macrobenchmark:** none — no `baseline-prof.txt`, no
  benchmark module (PP-M2, K10 N5-5). Device-gated follow-up inside K10-J;
  decision K10 D5.
- **`<profileable>` flag:** absent from the manifest (PP-m9, 0 hits) —
  Perfetto can't attach to a non-debuggable release APK without it. One
  line, inside PP-B.
- **Thermal step-down:** no `PowerManager.addThermalStatusListener`
  anywhere (PP-m1, API 29+ guard needed, minSdk 26); sustained-run behaviour
  on a Moto G unknown → PP-H, device-gated.
- **16 KB device check:** `adb shell getconf PAGE_SIZE` on Moto G / BLU
  unknown; whether the Filament `.so` loads on a 16 KB device unknown
  (GR known-unknown 4; KP-H/GR-D). The **filamat-android** AAR's own `.so`
  alignment is not separately evidenced in-repo — needs assembled-APK proof.
- **Whether Compose animations honor the system animator-duration-scale:**
  the framework claim is unverified and the spoke reads no scale itself
  (GF-M2). Device check: set animator scale to off, observe.
- **Whether the MapViewerScreen per-gesture recomposition is perceptible:**
  Composition-only, no Layout — likely invisible, but only a device profile
  confirms (morning m3).
- **Whether the diorama reset snap (GF-M3) feels abrupt in hand:** a
  Filament-side snap, invisible to Compose tooling.
- **Pit frame times / jank at max refresh (GF4-4); first-launch die-compile
  latency (GF4-2); visual check of mip-less minification aliasing (s-m5).**
- **No animation behavior is covered by tests** (zero animation-API hits in
  `app/src/test`); all motion findings are static-verified only.
- **Carried device/laptop unknowns from earlier audits:** `am kill`
  process-death test (K10 §10 item 1); FGS 6-hour quota behaviour (K10-A,
  `FGS_INTRODUCE_TIME_LIMITS` compat flag); StrictMode logcat (K10 §10 item
  3); full instrumented suite on device (13 files, QP-J nightly decision);
  coverage baseline measurement (QP-E); runtime `PRAGMA journal_mode` under
  the NGA factory (spec §4 item 4, code-verified absent); `git lfs pull` for
  the rules asset (S2 — worktree asset still the 132-byte pointer);
  real-device LAN auth + release TLS smoke (S1, Glenn's call); G1-m1
  PNG↔diorama orientation parity + G1-m3 pinch-zoom pixelation (device
  look); pit glyph-orientation check (Glenn's phone); `EXPLAIN QUERY PLAN`
  on a device with the real (LFS-pulled) rules asset (PP-m16).

## Ranked implementation-PR plans (GF-A…GF-F — drafts only, build decision is Glenn's)

Suggested order: **GF-C + GF-D first** (code-only, no decisions), then
**GF-E**, then **GF-A after perf D5**, then **GF-B**, then **GF-F after the
wire-vs-delete call**. Workflow-file parts are marked **draft-from-here /
Glenn-applies-it via browser** — this VM's token cannot push
`.github/workflows/*` (verified 30 Nov 2026); the full YAML goes in the plan.

### GF-A — JankStats wiring (Pack 4 route to close PP-M2's measurement half)
**Closes:** the Pack 4 half of PP-M2 (no in-app frame measurement); GF1's
"MAJOR-1" in its implementable form. **Gated on:** perf D5 (Glenn's call —
JankStats vs dumpsys-only; K10-J owns dumpsys measurement only).
**Scope (spoke only):**
- Add `androidx.metrics:metrics-performance:1.0.0` (**stable 1.0.0, released
  8 Oct 2025** — NOT the book's printed `1.0.0-beta01`; see C2) to the
  version catalog + `app/build.gradle.kts`.
- Wire `JankStats` in `MainActivity.onCreate` (window already accessed at
  `:29`, `PitFrameGovernor.bind(this)` at `:30` — the natural wiring point;
  there is no existing `isTrackingEnabled` toggle hook: the governor's
  `telemetryEnabled` is `private set`, driven solely by `FLAG_DEBUGGABLE`).
  Follow the book's §4.2 Prompt 1 shape, with the §4.5 fixes: pin 1.0.0,
  write the elided `onDispose { removeState("Screen") }` tag-removal half
  (or the tag leaks into the next route's frames), route-tag via
  `PerformanceMetricsState` per navigation route.
- Add `FrameDataApi31` overrun reporting (the Pack 4 complement to PP-M1's
  delta fix — PP-A fixes the math; this adds the API-31 frame-overrun
  signal).
- Extend coverage to the MapDiorama loop (currently zero instrumentation)
  as a second tagged route; keep the pit's `sampleFrame` path as PP-A owns
  it.
- Add a `docs/` runbook: how to read p50/p90/p95/p99 on device, 120 Hz
  8.3 ms vs 60 Hz 16.6 ms budget note for the Moto G 2025 panel.
**Acceptance:** `JankStats` reports per-route p95 on a debug build on
Glenn's device; no new per-frame allocation in the measurement path itself;
route tags change on navigation (verified by a tagged frame log); no
regression in hub suite / spoke unit tests / ruff. **Device-gated:** p95
numbers only exist after a device run; do NOT assert thresholds in CI —
ratchet from the measured baseline (QA ratchet rule), no fixed number day
one. **Does NOT include:** PP-A's `sample()` delta fix (separate plan),
Baseline Profiles / Macrobenchmark (PP-B), `<profileable>` (PP-B, one line),
release-lane work (GR D3).

### GF-B — Paparazzi goldens + visual CI job + profiling runbook (GF-M4, GF-M5)
**Closes:** GF-M4 (no screenshot/visual QA), GF-M5 (no profiling practice).
**Scope:**
- Add Paparazzi, pin **1.3.5** (stable, Oct 2026) from current releases;
  check AGP 9.0.1 / Gradle 9.1.0 / Kotlin 2.3.20 compatibility before adding
  (1.4.0 adds Compose Multiplatform; 2.0.0-alpha05 exists — do not pin an
  alpha without Glenn's nod). Goldens first for `GodCard` (both variants),
  `DiceCanvas` (settled + mid-roll), `GodLoadingBook` (one frozen frame —
  the shimmer is infinite, so the golden must pin the transition state).
- Add a `docs/` profiling runbook: `dumpsys gfxinfo` / `meminfo` /
  `am start -W` commands (substitute this repo's package/serial — the
  book's §9.2 commands hardcode LexiForge's), `debug.hwui.overdraw`
  procedure (blue/green only; strip stacked backgrounds,
  `windowBackground = null` when Compose fills the screen), Perfetto
  capture note. Do NOT quote the book's "8–12 ms/frame" or "~100 ms/screen"
  figures — unsourced.
- **Workflow part (draft-from-here, Glenn applies via browser):** a visual
  QA job in `ci.yml` running Paparazzi verification on PRs (JVM-only, no
  emulator). Full YAML in the PR body; SHA-pin actions per Glenn's recorded
  decision; `paths:` filter to the spoke; `concurrency:` cancel-in-progress.
**Acceptance:** `verifyPaparazzi` green in CI on the PR head; goldens
committed and passing on a second run (no flake); runbook commands verified
against the actual package name; hub suite / spoke unit tests / ruff green.
**Device-gated:** goldens are JVM renders; on-device `gfxinfo`/overdraw
numbers still need Glenn's phone + a release APK (GR D3).

### GF-C — `GlassCard` drawWithCache (GF-M1)
**Closes:** GF-M1. **Scope (one file):** `ui/designsystem/GodWidgets.kt:154-171`
— move the `Brush.verticalGradient` + `Stroke` construction into
`drawWithCache`, reading only size-stable inputs in the cache block (same
pattern as `GodCard.kt:68`). **Explicitly NOT in scope:** morning m1
(GodLoadingBook) and m2 (DiceCanvas Stroke) — deliberately unplanned per
reconciliation spec §10; do not re-file them inside this PR.
**Acceptance:** `GlassCard` renders identically (Paparazzi golden before/
after, or a screenshot pair from Glenn's device); zero `Brush`/`Stroke`
allocation in the draw block on re-invalidation; hub suite / spoke unit
tests / ruff green.

### GF-D — Reduce-motion + animation polish (GF-M2, GF-M3, dead imports)
**Closes:** GF-M2, GF-M3. **Scope:**
- Read the system animator scale (`Settings.Global.ANIMATOR_DURATION_SCALE`
  via a small `CompositionLocal` or a `remember`-ed snapshot) and branch:
  when the scale is 0/off, skip the infinite `GodLoadingBook` shimmer
  (static frame), skip combat tweens and dice springs (snap to end state),
  skip NavHost spring transitions. Do NOT rely on the handbook's
  unverified "Animatable respects it automatically" claim (C10) — read the
  scale yourself.
- Diorama reset: replace the instant snap (`MapDiorama.kt:278-282`) with a
  Choreographer-side lerp over ~300 ms (Filament-side, not `Animatable`).
  Map zoom buttons (`MapViewerScreen.kt:144,149`): animate the ×1.5 step
  with a spring `animateTo` instead of an instant jump.
- Delete the dead imports left by the removed fling block
  (`MapViewerScreen.kt:11` `animateDecay`, `:59` `Velocity`).
**Acceptance:** with animator scale off, no infinite animation runs and no
spring/tween animates (verified on device — Glenn's side, or a Robolectric
check if the harness exists by then); reset/zoom animate smoothly with no
snap; dead imports gone; hub suite / spoke unit tests / ruff green.
**Device-gated:** the animator-scale behaviour check needs a device run.

### GF-E — Filament version-lock enforcement + partial-failure fix (GF-M7, GF-M8)
**Closes:** GF-M7, GF-M8. **Scope:**
- Add a unit test asserting `PitMaterial.VERSION`'s `1.76.0` prefix matches
  the catalog `filament` version (read the catalog or a shared constant —
  do not hardcode the version twice; s-m6's shared-constant shape is the
  alternative, Glenn's call inside the PR).
- **CI part (draft-from-here, Glenn applies via browser):** a CI step on
  Filament-bump PRs (or every spoke PR) that `matinfo`s each shipped
  `.filamat` and asserts `Version: 76` + program name matches
  `PitMaterial.NAME` / the expected kind; fail the job on mismatch. Full
  YAML in the PR body; SHA-pin actions; note the VM cannot run `matc`/
  `matinfo` (Filament release URL is unreachable through this VM's proxy —
  the working route is the API asset endpoint).
- `PitMaterial.prepare` (`PitMaterial.kt:65-88`): on compile failure return
  the already-resolved materials instead of `emptyMap()`, and let the caller
  install what loaded (or fail per-material with the missing kind named in
  the retry UI). Add a unit test: felt+shadow load, die compile fails →
  result contains felt+shadow and names DIE as missing.
- Also assert the **filamat-android** AAR's `.so` alignment in the assembled
  APK (`zipalign -c -P 16`) once a release lane exists — until then, record
  it as an open check in the PR body, not a passing gate.
**Acceptance:** version-prefix test green; `matinfo` CI step green on the
PR head; partial-failure test green; hub suite / spoke unit tests / ruff
green. **Does NOT include:** re-baking die r4 (KP-H), deleting the r3
files or fixing the bake script (PR-M #70 / morning s-m1).

### GF-F — AGDK wire-or-delete (GF-M6)
**Closes:** GF-M6. **Scope:** either (a) wire Swappy frame pacing
(`games-frame-pacing` 2.1.2) into the pit and diorama Choreographer loops,
replacing the hand-rolled `doFrame` repost with a paced loop; or (b) delete
both AGDK deps (`games-activity`, `games-frame-pacing`) from the catalog +
`app/build.gradle.kts` and delete the `androidx.tracing` 1.2.0 workaround
with them. Either way, fix the stale comment at
`ComposeTestActivity.kt:24` (MainActivity extends `ComponentActivity`, not
AGDK GameActivity). **Decision:** wire vs delete is Glenn's call — present
the choice, wait for his nod; do not settle it inside the PR body.
**Acceptance:** per the chosen branch — (a) pit/diorama frame pacing
exercised on device with no dropped-frame regression vs the current loop,
or (b) clean build with zero `androidx.games` references and the tracing
workaround gone; comment fixed; hub suite / spoke unit tests / ruff green.

## Decisions needed from Glenn

- **Perf D5 (carried, gates GF-A):** in-app jank measurement — accept
  dumpsys-only (K10-J) or commission JankStats (GF-A)? No source in any
  handbook set owns this decision; K10-J owns dumpsys measurement only.
- **GF-F wire-vs-delete:** wire Swappy pacing into the pit/diorama loops,
  or delete both AGDK deps (+ the tracing workaround)? Present the choice;
  do not settle it inside a PR body.
- **GF-B Paparazzi pin:** 1.3.5 stable vs 1.4.0 (Compose Multiplatform) vs
  2.0.0-alpha05 — 1.3.5 is the default; say so if a newer pin is wanted.
- **Carried decisions that gate this lens's follow-ups:** GR D3 release-lane
  authorization (the central decision — without it K2, GR-M1, GR-M3, GR-E
  cannot close, K10-J/QP-I stay blocked upstream, and no `gfxinfo`/overdraw/
  cold-start number may rest on anything but a release APK); K10 D1
  targetSdk 35 timing (K10-A must land before any 35 bump); QA D1 Turbine +
  runTest + MockWebServer adoption; QA D3 nightly emulator job; GR D9 32-bit
  ABI drop (BLU B160V architecture unverified from this VM); PR-C #58
  execution-risk go-ahead (blocks the merge loop — asked 4 Dec 2026 21:07
  CST, no answer); whether to merge PR #71 out of sequence or wait for the
  PR-C decision (CI on head `5509b5a` never seen).
- **Batch order (suggested):** GF-C + GF-D first (code-only, no decisions),
  then GF-E, then GF-A after perf D5, then GF-B, then GF-F after the
  wire-vs-delete call. GF-A/GF-B/GF-E workflow parts are draft-from-here;
  Glenn applies them via browser.

## Method note

Tracks: GF1 Pack 4 JankStats + Pack 9 profiling; GF2 Pack 5
graphicsLayer/RenderEffect + Pack 3 drawWithCache; GF3 Pack 7 motion +
Pack 2 Lottie; GF4 Pack 1/6/8 Filament pit + surfaces; GF5 dedupe +
corrections. Each track reported file:line + severity + verified-vs-
suspected with evidence quoted from code, not from the handbook. The
coordinator spot-verified the load-bearing claims listed at the top of this
report (zero-hit greps, `GodCard`/`GodLoadingBook`/`MapViewerScreen`/
`GlassCard`, `PitMaterial` + bake script + `assets/pit/` contents,
teardown order, `uploadMips` + samplers, governor `sample()`,
`MapDiorama.reset()`, AGDK wiring + stale comment) and made two dedupe
corrections of its own: GF4-5 is morning s-m5 (GF5's table missed it — the
sampler half is a verified extension of s-m5, not a new finding), and
GF1's "MAJOR-1/MAJOR-2" are PP-M2 and a PP-A extension (cited, not
re-counted). No LexiForge finding was imported: zero `G1-1`/`G1-2`/`G1-3`
hits across all eleven Pathfinder audit files (GF5 F3). Baseline re-verified
by `git fetch origin --prune` + rev-parse before and after: main stayed
`804b345` throughout; worktree removed; main clone untouched and clean.
