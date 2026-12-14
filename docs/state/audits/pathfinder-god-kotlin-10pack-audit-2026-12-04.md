# Pathfinder God — Adversarial Deep-Audit #6: Kotlin & Android 10-Pack Lens

**Date:** 4 December 2026
**Baseline:** main `804b345f0b6c13c5fc0bc747cc0e1737a88d2af1` ("Merge pull request #56", PR-A ruff + `ci.yml` `.bin` fix; main CI fully green)
**Lens:** Kotlin & Android 10-Pack Masterbook (`~/workspace/research_notes/kotlin-android-master-handbook-notes.md`, 1,539 lines) — **NEW Packs 4–9 only**. Packs 1–3 are unchanged from the 4-pack (verified section by section in the notes' changelog) and were not re-audited except where the 10-pack changes something.
**Scope:** spoke (`spoke_kt/`) only. The hub is NOT re-audited.
**Method:** read-only. Worktree `~/workspace/pfg-k10-audit-worktree`, detached HEAD `804b345`; main clone untouched. Hub suite NOT run (execution-risk hold stands; this audit has no go-ahead for it). Spoke tests cannot run from this VM (no Android SDK). Every finding carries a code location verified in the worktree and is labelled VERIFIED (seen in code) or SUSPECTED (needs a device/run).

## Verdict: NOT RECONCILED — no green light

**13 MAJOR, 26 MINOR, all new** (deduplicated against the five earlier 4 December 2026 audits: morning, 4-pack Kotlin, Docker/DevOps, geo + CI/CD, QA), **plus 1 extension** of an already-filed minor (morning Compose m3, new Pack 8 angles). One MAJOR (N3-1) is latent — it activates on the `targetSdk 35` bump.

Count basis: N1 3/7, N2 2/3, N3 1 (latent)/4, N4 0/3, N5 3/6, N6 4/3. (N6's track header counted 3 majors; its body carries 4 major items — N6-1, N6-2, N6-3, N6-6 — and this report counts the inventory.)

No finding here changes the severity of any finding in the five earlier audits, and no earlier plan's content changes. The 10-pack's corrections to the 4-pack audit are quantification, a softened caution, citation remaps, and one notes error (§5). Every KP / QP / GP / DP / PR-A–PR-M plan stands as written.

**Headlines:**

1. **The GM can play the wrong campaign after process death (N2-M2).** The selected campaign ID is written to prefs but never read back; `GmChatViewModel` defaults to campaign 1, and `setCampaignId()` has zero callers. Combat-scene POSTs also always carry campaign 1. No crash — a silent wrong-campaign turn.
2. **The `dataSync` foreground service has no `onTimeout()` (N3-1).** Latent at `targetSdk 34`; on the `targetSdk 35` bump Android 15's 6-hour-per-24h `dataSync` quota calls `onTimeout()`, and the service has no override — the OS kill path is unassessed. The code's own comment misattributes the quota to Android 12.
3. **Networking is one shared client with no idempotency and no long-timeout path (N1-M1/M2/M3).** Zero `coerceInputValues` anywhere; several DTOs have zero-default required fields, so one hub-side field removal breaks parsing. Zero `Idempotency-Key` headers on any request (party sync is a JSON body field only), with `retryOnConnectionFailure = true` able to re-send repeatable-body POSTs. One shared OkHttpClient at 10/60/30 s, no `callTimeout`, no dedicated LLM client — a first-byte delay over 60 s fails the read timeout.
4. **No StrictMode, no `onTrimMemory`, `largeHeap = true` (N5-1/M2/M3).** Zero StrictMode in any source set; nothing is evicted under memory pressure while a 2048 px map bitmap (~16 MB) and Filament native memory stay resident in the background; `largeHeap` raises the Java heap cap without raising the LMK kill threshold on a 4 GB device — the opposite of the handbook's 4 GB discipline.
5. **7 of 9 ViewModels cannot be driven in a JVM unit test as written (N6-1), and `MigrationTestHelper` is not even importable (N6-3).** No `MainDispatcherRule` / `setMain` anywhere; only GmChat and Character have a dispatcher seam. `room-testing` exists nowhere — no catalog entry, no dependency. QP-F's plan is missing the catalog-entry step (correction C-N6-3).
6. **No HubApi call is ever executed over HTTP (N6-6).** Zero MockWebServer; the only HTTP servers in tests are JDK `HttpServer` on `/health` or `/test`. Per-method 401 / 503 / malformed-JSON / timeout behaviour of all 9 LLM-backed methods is untested at the wire level.

**Not re-filed here (deduplicated):** zero `SavedStateHandle` (K2-M4 → KP-D); zero Turbine / `runTest` (Q2-1/Q2-2 → QP-A); zero `MigrationTestHelper` + `exportSchema = false` (Q2-5/K3-5 → QP-F); no minified release (K2 → KP-H/QP-I); homebrew `/api`-prefix 404s + keyless-local 401s (K4-M1/M3 → KP-A); dead `_events` SharedFlow (K1-M1 → KP-B); GM chat / loot no persistence (K2-M1/M2 → KP-D); no Hilt / no DataStore in production (K2-M3 → KP-E); missing `die-1.76.0-r4.filamat` (K3-1 → KP-H); `MigrationTestHelper` caution softened, not the gap (C2).

---

## 1. MAJOR findings (13)

### N1-M1 — `coerceInputValues` absent from every `Json` instance; DTOs have zero-default required fields (Pack 4 §4.2) — VERIFIED

- **Evidence:** 0 hits for `coerceInputValues` repo-wide. Several DTOs have required fields with zero defaults: `StrikeResponse` (`HubApi.kt:27-33`), `TurnResponse` (`:200-221`), `SoloStateResponse` (`:223-240`), `CreateCampaignResponse` (`:188-197`) — all required, zero defaults. `StreamEvent` (`:60-65`) is the good counterexample (only `type` required).
- **Why it matters:** `ignoreUnknownKeys = true` is set (verified clean), so extra hub fields are tolerated — but a hub-side field removal or a null where a value was expected throws `SerializationException` at parse time instead of degrading. One hub response-shape change breaks the spoke's GM turn parsing.
- **Plan:** K10-C.

### N1-M2 — No `Idempotency-Key` HTTP header on any request; retry amplifier on (Pack 4 §4.3) — VERIFIED

- **Evidence:** 0 hits for `Idempotency-Key` as a header. Idempotency exists only as a JSON body field, party-sync only (`PartySyncRequest.idempotencyKey`, `HubApi.kt:253`). Every other mutating call — `takeSoloTurn`, `ask`, `generateLoot`, `generateMap`, `generateEncounter`, `summarizeSession`, `setCombatScene`, `endTurn`, `resolveStrike`, all homebrew PUT/POST/DELETE — has no idempotency. `HubTlsClient.kt:88,100-101`: `retryOnConnectionFailure = true` — OkHttp can re-send a repeatable-body POST after a connection failure.
- **Why it matters:** duplicate-on-retry outcome is SUSPECTED (not proven — no wire test exists, see N6-6). A retried `takeSoloTurn` after a committed turn is the sharpest case (adjacent: K1-M4 WS→REST double-submit → KP-C).
- **Plan:** K10-C.

### N1-M3 — One shared OkHttpClient, 10/60/30 s, no `callTimeout`, no dedicated long-timeout LLM client (Pack 4 §4.4) — VERIFIED

- **Evidence:** `HubTlsClient.kt:29-31,96-99` — connect 10 s / read 60 s / write 30 s. 0 hits for `callTimeout` in main. 0 hits for `newBuilder`. Single `@Volatile OkHttpClient` in `HubApiFactory.kt:19-20,84-100`; the WebSocket reuses the same instance (`HubWebSocketClient.kt:120`).
- **Why it matters:** a REST LLM call whose first byte takes > 60 s fails on read timeout. The hub side has a 600 s gateway timeout; the spoke side has no matching long-timeout path. The timeout half of K1-M3 is already KP-C; the dedicated-client-sharing-the-pool nuance is inside KP-C's acceptance as written — no separate plan needed beyond K10-C's `callTimeout` item.
- **Plan:** K10-C (with KP-C).

### N2-M1 — No type-safe Navigation 2.8+ anywhere; string routes + manual Bundle parsing (Pack 5 §5.2) — VERIFIED

- **Evidence:** `navigation-compose` pinned at **2.8.4** (`gradle/libs.versions.toml:24`) — type-safe routes landed in 2.8.0, so the API is available — and the kotlinx-serialization plugin is already applied (`app/build.gradle.kts:9`), so migration is code-only. `NavRoutes` string constants (`NavigationItem.kt:14-40`, e.g. `HERO_DETAIL = "hero/detail/{characterId}"`); string builders; `navController.navigate("${NavRoutes.DICE}?die=${die.name}")` (`NavigationGraph.kt:72`); manual Bundle parsing helpers (`:229-237`, `arguments?.getLong(name) ?: -1L`); deep-link patterns duplicated as strings in two places (drift risk, no compile-time check). Zero `@Serializable` route classes, zero `composable<T> {}` (all 13 destinations use string routes).
- **Why it matters:** structural, low value — the current shape is clean (primitive IDs only, verified clean §5) and nothing is broken. Migrating is a refactor, not a defect fix. Needs Glenn's call (decision D2).
- **Plan:** K10-K (only if Glenn wants it).

### N2-M2 — GM campaign ID silently resets to 1 after process death; a turn can go to the wrong campaign (Pack 5 §5.1/§5.2) — VERIFIED

- **Evidence:** `GmChatViewModel.kt:43` — `GmCampaignStateUi(val campaignId: Int = 1, ...)`. The VM has **no `init` block at all**. `GmChatScreen.kt:80-92` writes the selected campaign to prefs but **never reads `prefs.selectedCampaignId()` back**. `setCampaignId()` (`GmChatViewModel.kt:367`) has **zero callers** repo-wide. Contrast: the Character tab rehydrates (`CharacterViewModel.kt:79`). Second instance: `CombatSceneProducer.kt:31-32` (`private val campaignId: Int = 1`), constructed without a campaign argument (`CombatTrackerScreen.kt:101-103`), so combat-scene POSTs also always carry campaign 1.
- **Why it matters:** after `am kill` + reopen on the God tab, the GM plays campaign 1 regardless of selection. No crash — a silent wrong-campaign turn, and combat scenes posted against the wrong campaign. The sharpest process-death finding in this audit.
- **Plan:** K10-B.

### N3-1 — No `onTimeout()` override for the `dataSync` FGS; 6-hour quota unhandled (Pack 6 §6.2) — VERIFIED, latent at `targetSdk 34`

- **Evidence:** 0 hits for `onTimeout` in main. The service is designed to run indefinitely: persistent WS link, `START_STICKY` (`HubForegroundService.kt:51-52,145-155` reconnect loop). Current pins (`libs.versions.toml:29-31`: `compileSdk = "37"`, `targetSdk = "34"`) mean the quota does not bite today. Android 15 permits `dataSync` services 6 hours per 24 h **for apps targeting API 35+**, then calls `Service.onTimeout(int, int)`; the service has a few seconds to call `stopSelf()`, otherwise the system throws an internal exception (`RemoteServiceException`); a restart after quota exhaustion throws `ForegroundServiceStartNotAllowedException` unless the user foregrounds the app.
- **Code comment is wrong on the trigger:** `HubForegroundService.kt:100-104` — "// With a dataSync foreground type Android 12+ kills it after ~6h" — Android 12 has no 6-hour `dataSync` quota. Reconcile the comment when filing.
- **Why it matters:** the only Pack 4–9 rule with a live, long-running subject in this repo and zero plan coverage. The `targetSdk 34` hold is the only reason this is latent rather than live. **Any future `targetSdk 35` PR must take the `onTimeout()` override with it.**
- **Plan:** K10-A. Test via `adb shell am compat enable FGS_INTRODUCE_TIME_LIMITS com.pathfindergod.spoke`.

### N5-1 — No StrictMode anywhere, in any source set (Pack 8 §8.2) — VERIFIED

- **Evidence:** 0 hits for `StrictMode` in main + debug + androidTest. `PathfinderGodApp.onCreate` (`:14-25`) does vault init + `HubApiFactory.init` + WorkManager scheduling with no debug guard. No LeakCanary either (0 hits repo-wide; `app/build.gradle.kts` has only `debugImplementation(libs.androidx.compose.ui.tooling)`).
- **Why it matters:** detection tooling, not a defect — but it is exactly the tool that would have caught K4-m5 (vault Keystore load on Main at cold start → KP-H) and the Main-thread JSON parses in N5-4 at dev time.
- **Plan:** K10-E (as a KP-H/QP-I adjunct, not a standalone defect).

### N5-2 — No `onTrimMemory` / `onLowMemory` / `ComponentCallbacks2` anywhere; nothing evicted under memory pressure (Pack 8 §8.2/§8.4) — VERIFIED

- **Evidence:** 0 hits in main. Map bitmaps: the viewer holds one 2048 px `ImageBitmap` (~16 MB ARGB_8888) in `produceState` (`MapViewerScreen.kt:163-169`); each visible `MapCard` holds a 512 px thumbnail (`MapListScreen.kt:173-178`) with no shared cache. Filament native memory: `rig.pause()` on `ON_STOP` (`FilamentPit.kt:286-289`, `MapDiorama.kt:300-303`) only removes the Choreographer callback — engine, swapchain, textures, buffers stay alive while backgrounded; full release only on composition dispose (`FilamentPit.kt:299-318`, `MapDiorama.kt:659-694`), i.e. tab switch, not `onStop`/`onTrimMemory`. Material disk cache (`filesDir/filament/*.filamat`) is version-keyed and never pruned.
- **Mitigating:** the `ON_STOP` pause does stop background GPU/CPU burn in both rigs.
- **Plan:** K10-E.

### N5-3 — `android:largeHeap="true"`, no justification comment (Pack 8 §8.4) — VERIFIED

- **Evidence:** `app/src/main/AndroidManifest.xml:33`.
- **Why it matters:** under the Pack 8 §8.4 4 GB LMK rule (~600–900 MB RSS kill threshold on a Moto G-class device), `largeHeap` does NOT raise the LMK threshold — it raises the Java heap cap, letting the app grow fatter before GC pressure while the LMK threshold stays fixed. Combined with N5-2, this is the opposite of the handbook's 4 GB discipline.
- **Plan:** K10-E (remove it, or record a measured justification).

### N6-1 — No `MainDispatcherRule`, no `setMain`; 7 of 9 ViewModels cannot be driven in a JVM unit test as written (Pack 9 §9.2) — VERIFIED

- **Evidence:** `grep MainDispatcherRule|setMain|resetMain` across `spoke_kt/app/src/` = 0 hits; `testImplementation` is one line, JUnit only (`app/build.gradle.kts:119`). Only 2 VMs have a dispatcher seam: `GmChatViewModel` (`:104`, `private val dispatcher: CoroutineDispatcher = Dispatchers.Main`, used at `:128,:180,:334`) and `CharacterViewModel` (`:71`, `dispatcher: CoroutineDispatcher? = null`). The other 7 launch bare `viewModelScope` (real `Dispatchers.Main`): Campaign `:32,40,53`, Combat `:72,206`, Dice `:76,148,170`, Encounter `:49,58,102`, Loot `:48`, Map `:37,46,79`, RuleSearch `:118,153` (+ `dispatch()` `:303-328`). Verified zero JVM constructions of all seven in tests; the single `CombatViewModel(` hit is the instrumented `CombatTrackerSmokeTest.kt:38`.
- **Why it matters:** the rule alone (via `setMain`) DOES unblock basic tests of the 7 — `viewModelScope` would run on the test dispatcher with no constructor change; a constructor seam is only needed for per-test virtual-time control. Whether driving one of the 7 on the JVM today throws is SUSPECTED (standard mechanism, no run possible). This is the narrower, unfiled prerequisite to QP-A (which plans Turbine/`runTest` adoption); QP-A does not name the rule itself.
- **Plan:** K10-F.

### N6-2 — Turbine transition table: the specific ViewModel sequences Pack 9's pattern would cover (Pack 9 §9.2) — VERIFIED

- **Evidence (zero Turbine itself is Q2-1, NOT re-filed — this is the per-VM enumeration):**
  - GmChat: `isBusy`/`isThinking` (`GmChatViewModel.kt:90-97`); `ask()`: `isBusy=true` at `:122-127` → `false` at `:151/:155`; `takeTurn()`: `isBusy=true, isThinking=false` at `:173-179` → `"status"` `isThinking=true` at `:249` → `"end"` `isThinking=false` at `:262`, `isBusy=false` at `:329`. Existing `GmChatViewModelTest.kt` (11 `@Test`) asserts only `vm.state.value` after the call.
  - Loot: sealed `LootState` (`:31-35`), zero tests. Campaign: `isSummarizing` false→true→false + error (`:51-65`), zero tests. Combat: init Room-flow collect (`:72-75`), `publish()` fan-out, `isProcessing` (`:40-47`), zero VM tests. Encounter: sealed `EncounterPhase` (`:24-28`), zero tests. RuleSearch: `isLoading` false→true→false (`:303-328`) with 250 ms debounce (`:350`); `searchNow()` is the 0 ms path — the debounce is the strongest `StandardTestDispatcher` case in the repo. Character: init `isLoading=true → false` (`:76-96`); existing hub-binding test (5 `@Test`) asserts final state; one existing mid-flight pattern (`:196-213`) — the repo's only Turbine-free mid-flight assertion. Map: `isGenerating` false→true→false (`:44-76`), zero tests. Dice: synchronous — Turbine N/A.
  - `SyncRetryWorker`: Turbine does not apply (`doWork()` returns `Result.success()`/`Result.retry()`); Pack 9-add is that worker-state testing needs `androidx.work:work-testing` (`TestListenableWorkerBuilder`), 0 hits — the 30 s exponential backoff and retry-vs-failure branch have no test at all (folded into N6-2 as a MINOR-weight sub-item; counted here as part of this MAJOR's enumeration, not a separate finding).
- **Plan:** K10-F (with QP-A).

### N6-3 — `MigrationTestHelper` is not even importable; `room-testing` exists nowhere (Pack 9 §9.2/§9.4) — VERIFIED

- **Evidence:** 0 hits repo-wide for `MigrationTestHelper|room-testing`; no `androidx-room-testing` entry in `libs.versions.toml`; neither `testImplementation` nor `androidTestImplementation` declares it. Per-migration gaps beyond Q2-5's seed-DDL point: isolated per-step tests missing for `MIGRATION_1_2` (campaigns table, `AppDatabase.kt:70-74`), `MIGRATION_2_3` (roll_history, `:76-80`), `MIGRATION_3_4` (`maps.scene_json`, `:82-86`), `MIGRATION_6_7` (sync_outbox, `:131-153`). What exists: chain-contiguity only (`AppDatabaseMigrationChainTest.kt:15-31` — asserts version numbers, never executes SQL) and end-to-end v1→v8 / v4→v5 / v5→v6 / v7→v8 in `RoomMigrationSafetyTest.kt` (7 tests). Helper tests must live in `androidTest` (they need an instrumentation `Context` — `RoomMigrationSafetyTest.kt:11` already uses `ApplicationProvider.getApplicationContext()`), not `src/test`; Pack 9 §9.4's snippet omits that placement rule.
- **Dedupe:** `exportSchema = false` on both DBs (`AppDatabase.kt:28`, `RulesDatabase.kt:17`), no `schemas/` dir, hand-rolled seed DDL, Rules-DB `V0_TO_V2`/`V1_TO_V2` having no success test are already Q2-5/K3-5 — cited, not re-filed. New here is only the importability gap and the per-migration enumeration.
- **Plan:** K10-G (amends QP-F's first step — see correction C-N6-3).

### N6-6 — MockWebServer for the Ollama-backed client: no HubApi call is ever executed over HTTP (Pack 9 §9.3) — VERIFIED

- **Evidence:** MockWebServer = 0 hits repo-wide. **The spoke has no direct Ollama client class.** The Ollama-backed surface is `HubApi` Retrofit suspend funs (`ask`, `takeSoloTurn`, `getSoloState`, `resolveStrike`, `setCombatScene`, `generateLoot`, `generateMap`, `generateCharacter`, `summarizeSession`, `generateEncounter`, `syncPartyMember`, `listCampaigns` — `HubApi.kt:311-372`) plus `HubWebSocketClient.streamTurn()` (`:83-93,:182-190`). Zero real-HTTP coverage of any HubApi method: `HubApiFactoryTest.kt` only asserts `get(...)` is non-null / rejects bad URLs. The only HTTP servers in tests are JDK `HttpServer`/`HttpsServer` on port 0, asserting TLS/header behaviour on `/health` or `/test` — never a HubApi endpoint.
- **Missing cases, per method (all VERIFIED absent):** (a) 401 — `ask`/`takeSoloTurn`/`generateLoot`/`generateEncounter`/`generateCharacter`/`generateMap`/`summarizeSession`/`resolveStrike`/`syncPartyMember`: VMs catch generic `Exception` and collapse to generic errors — no wire-level test that a 401 yields the generic error (vs a 503). Repo-level half IS covered with thrown fakes (`CharacterRepositorySyncTest.kt:217,255,801`, `SyncOutboxTest.kt:213-214,545` throw `HttpException(401)`) — the untested part is wire-level. (b) 503/retries — `retryOnConnectionFailure=true` retries connection failures only, never 503s; no test enqueues a 503 and asserts single-attempt behaviour — matters because a `takeSoloTurn` retry after a committed turn double-submits (K1-M4). (c) Malformed JSON — `Json { ignoreUnknownKeys = true }` (no `coerceInputValues`); a malformed body throws `SerializationException`, caught as generic `Exception` — zero tests for any of the 9 LLM methods. (d) Timeouts — connect 10 s / read 60 s / write 30 s, no `callTimeout`; no delayed-response test for any LLM call. Already covered, not a gap: WS handshake 401 (`HubWebSocketAuthTest.kt:165-186`).
- **Dedupe:** the infra half ("no MockWebServer; no test enqueues 503/401 and asserts retry/auth path") is already Q2-3/QP-G — cited; new here is the per-method enumeration, the malformed-JSON and `callTimeout` cases, and the proof that no HubApi call runs over HTTP at all.
- **Plan:** K10-H (extends QP-G).

---

## 2. MINOR findings (26)

### Pack 4 — Networking

**N1-M4 — No `safeApiCall` / `NetResult` anywhere (Pack 4 §4.4) — VERIFIED.** 0 hits for either. Ad-hoc `catch (_: Exception)` is the typed-error system outside `CharacterRepository` (which does it well at `:405-451` and `:685-717`). New ground (structural): the typed `NetResult` shape itself is adopted nowhere; KP-B covers the cancellation behaviour, not the return-type shape. Plan: K10-D.

**N1-M5 — No `Authenticator`; 401 detection is string-matching on the exception message (Pack 4 §4.3) — VERIFIED.** 0 hits for `Authenticator`. `HubWebSocketClient.kt:158-160` and `:238-240`: `t.message?.contains("401")`. (An Authenticator has no refreshable token to refresh — static API key — so the fix shape is typed 401 surfacing, already KP-A for the REST side.) Plan: K10-D.

**N1-M6 — No connectivity observation at all (Pack 4 §4.3) — VERIFIED.** 0 hits for `ConnectivityManager` / `NetworkCapabilities` / `NetworkCallback` / `NET_CAPABILITY_VALIDATED` / `NetworkInfo`. Only gating is WorkManager's `NetworkType.CONNECTED`. Adjacent: s-m3 (GM chat never enforces `HubEndpoint.isStreamPermitted` — only caller is `HubForegroundService.kt:108`) is in spec §10 with no plan. Plan: K10-D (assess whether online/offline observation belongs in the spoke at all).

**N1-M7 — Retrofit config minimal (Pack 4 §4.1) — VERIFIED.** Single converter, no logging interceptor, no call adapter, no validation (`HubApiFactory.kt:74-78`). Retrofit 2.11.0 / OkHttp 4.12.0 / kotlinx-serialization 1.8.1, pinned and consistent. Plan: K10-D (low priority).

**N1-M8 — No SSE anywhere; malformed WS frames silently dropped (Pack 4 §4.4) — VERIFIED.** 0 hits for SSE. Streaming is raw OkHttp WebSocket JSON frames via `callbackFlow` (`HubWebSocketClient.kt:123,197`). New sub-gap: malformed frames silently dropped (`:147-152`, `:227-232` — `runCatching { decode }.getOrNull()`, no error/log/close; a hub change making every frame undecodable would present as a hung stream with `isBusy=true`). Note: no SSE/token-streaming guidance exists in any handbook — the spoke's stream has no handbook rule to grade against; this is filed on the spoke's own behaviour, not as a handbook violation. Plan: K10-D.

**N1-M9 — Homebrew sync has no outbox and no idempotency (Pack 4 §4.3) — VERIFIED.** 0 `Idempotency`/`idempot` hits in `HomebrewRepository.kt` — homebrew PUT/POST pushes send no Idempotency-Key header. PUT-by-id makes it mostly harmless. Plan: K10-C.

**N1-M10 — Raw `Map<String, JsonElement>` parsing survives alongside the DTOs (Pack 4 §4.2) — VERIFIED.** `getCampaignParty()`, `TurnResponse`/`SoloStateResponse` list fields, `BuildCharacterResponse.character`, parsed ad hoc in `GmChatViewModel.kt:470-520` — a hub rename silently zeroes rolls instead of failing loudly. Plan: K10-C.

### Pack 5 — Lifecycle / Process Death

**N2-m3 — No `BackHandler` anywhere (Pack 5 §5.3) — VERIFIED.** 0 hits even though the manifest opts into predictive back (`AndroidManifest.xml:32`); system back pops the whole Rules destination instead of one detail level. Nothing to fix unless a screen wants custom back handling. Plan: none / K10-K if Glenn wants it.

**N2-m4 — No `SavedStateHandle.getStateFlow` drafts (Pack 5 §5.1) — VERIFIED.** 0 hits; 49 `rememberSaveable` sites preserve form text but detached from VM state — after `am kill` the typed-but-unsent message survives while the conversation it belonged to is gone. Covered in substance by KP-D (K2-M4). Plan: KP-D.

**N2-m5 — One unbounded string crosses Binder in a share Intent (Pack 5 §5.4) — SUSPECTED.** `ExportService.kt:41-46` puts the full character sheet text incl. unbounded user `notes` field into `Intent.EXTRA_TEXT`. Needs a giant-notes device check (Binder 1 MB shared buffer, C1). Plan: K10-K (cap or file-share the sheet).

### Pack 6 — FGS / Notifications / Doze

**N3-2 — FGS notification is a static placeholder, never updated with live link status (Pack 6 §6.4) — VERIFIED.** "Hub link idle" (`strings.xml:438`); `grep "notify("` 0 hits; `status: StateFlow<HubConnectionStatus>` (CONNECTING/CONNECTED/RETRYING/AUTH_FAILED/DISCONNECTED) observed in Settings but never pushed into the notification; no content PendingIntent; generic `android.R.drawable.ic_dialog_info` icon. Plan: K10-K.

**N3-3 — Reconnect loop has no connectivity/Doze gating (Pack 6 §6.2/§6.4) — VERIFIED structure, battery cost SUSPECTED.** Retries the WS connect every ≤ 30 s indefinitely while offline (`HubForegroundService.kt:139-175`, `MAX_BACKOFF_MS = 30_000L`); 0 hits for ConnectivityManager/NetworkCallback/NetworkCapabilities/Doze in service code. Contrast: `SyncRetryWorker.kt:66-71` gates on `NetworkType.CONNECTED`. Plan: K10-K.

**N3-4 — "Immediate" sync lane is not expedited WorkManager (Pack 6 §6.4) — VERIFIED.** `scheduleNow()` (`SyncRetryWorker.kt:53-64`) is a plain OneTimeWorkRequestBuilder; 0 hits for `setExpedited`/`OutOfQuotaPolicy`. Under Doze the "immediate" run is deferred like any other work. Plan: K10-K.

**N3-5 — `restartLink` always fires two `startForegroundService` calls even when the service isn't running (Pack 6 §6.1) — VERIFIED.** `SettingsScreen.kt:480-489` — DISCONNECT start then CONNECT start; on a Connect tap with the service stopped, the DISCONNECT start creates the service only for the CONNECT start to immediately recreate it. Plan: K10-K.

### Pack 7 — Storage / SAF / DataStore

**N4-1 — No SAF at all; no durable campaign export/import (Pack 7 §7.2) — VERIFIED.** 0 hits for `takePersistableUriPermission|OpenDocument|CreateDocument|GetContent|PickVisualMedia|READ_MEDIA|READ_EXTERNAL|WRITE_EXTERNAL|MANAGE_EXTERNAL|DocumentsContract|MediaStore` in main; 0 hits for `rememberLauncherForActivityResult|ActivityResultContracts`. `ExportService.kt` has exactly two public functions: `shareCharacter()` (text/plain ACTION_SEND, no file) and `shareMapImage()` (PNG to `cacheDir/exports/`). Nothing asks the user to pick a save location; no URI grant exists to persist. Feature decision for Glenn, not a fix (D6). Plan: none unless Glenn calls it.

**N4-2 — Filament material caches written directly to target, no tmp+rename, no validity check on read (Pack 7 §7.4) — VERIFIED structure, trigger SUSPECTED.** `PitMaterial.kt:132` `File(dir, fileName(kind)).writeBytes(bytes)`; `MapDioramaMaterial.kt:38` same shape; read side accepts any non-empty bytes (`PitMaterial.kt:100-108` `readCache` returns `file.readBytes().takeIf { it.isNotEmpty() }`). A kill mid-write leaves a truncated `.filamat` served as valid on next launch. Mitigating (why MINOR): caches are regenerable — `PitMaterial.prepare()` prefers the shipped asset (`shipped ?: cached`, `:76-77`) and recompiles on a miss; a corrupt cache only bites kinds with no shipped asset, which today is exactly the die kind (K3-1 already filed the missing `die-1.76.0-r4.filamat`). Fix: write to `fileName + ".tmp"` + `renameTo`, or `AtomicFile`; validate bytes on read. Contrast, verified clean: `DatabaseAssetManager.kt:31-49` does tmp+rename correctly for the rules-DB extract — the house pattern exists; the pit/diorama caches just don't use it. Plan: K10-I.

**N4-3 — Map export PNG written directly to its target file (Pack 7 §7.4) — VERIFIED.** `ExportService.kt:70-76`, `FileOutputStream(file).use { bitmap.compress(...) }`, no tmp+rename, no fsync. Impact low and self-healing: `writeMap` rewrites the file from the in-memory base64 on every share before `FileProvider.getUriForFile`, so a partial file is never actually shared. Plan: K10-I.

### Pack 8 — Performance / Memory

**N5-4 — JSON parsing on `Dispatchers.Main` in 5 sites, zero parse sites off-Main (Pack 8 §8.1) — VERIFIED.** `EncounterViewModel.kt:89` (decode in `inspect()`, from a UI click handler); `CombatViewModel.kt:213` (inside `loadEncounter()`'s `viewModelScope.launch` on Main, followed by `flatMap` + dice rolls on Main `:218-228`); `RuleSearchViewModel.kt:287` (`RuleMechanicsParser.parse` in `viewModelScope.launch` on Main); `MapViewerScreen.kt:119` (`remember(map.sceneJson) { MapSceneCodec::decode }` during composition); `CharacterDetailScreen.kt:147` (`CharacterEquipmentParser.parse` during composition). MINOR, not MAJOR: every payload is small, so per-call cost is likely sub-ms to low-ms — a pattern violation with no ANR evidence. Exonerated: WS `onMessage` decode on OkHttp's dispatcher thread; `MapImageDecoder.decode`, `DatabaseAssetManager.ensureExtracted`, `ExportService.writeMap` on IO; `RuleRepository` wraps DAO queries in IO. Plan: K10-J.

**N5-5 — No Baseline Profiles, no Macrobenchmark, no `BaselineProfileRule` (Pack 8 §8.3) — VERIFIED.** 0 hits under `spoke_kt/`; no benchmark module, no `profileinstaller`/`macrobenchmark` dependency. Can't even be consumed yet: with no release lane (N5-6/K2), there is no release install for ART to AOT-compile profiles into. The handbook's "20–40% cold-start cut" / "30%+ faster launch" figures are unsourced ranges per the notes themselves — do not adopt as targets. Plan: K10-J (device-gated follow-up; decision D5).

**N5-6 — Zero release-perf verification of any kind (Pack 8 §8.3) — VERIFIED.** 0 hits for `dumpsys gfxinfo|meminfo`, `am start -W`, `TotalTime`, `Perfetto`, `JankStats`, `FrameMetrics`, `addThermalStatusListener` across `spoke_kt/` + `.github/workflows/`; CI only runs `testDebugUnitTest` and `assembleDebug assembleDebugAndroidTest`; no release job, no perf job. Only frame instrumentation is `PitFrameGovernor` telemetry (debug-gated, pit-only, Logcat-only). Structural cause, verified in the worktree's own house rules: `AGENTS.md` "Native lane ends at `assembleDebug`" — no release builds, no committed APKs — so by policy there is no lane in which release perf could ever be measured. Debug builds run 3–5× slower, so no future perf claim may be based on a debug APK. New Pack 8 angle on K2, not a K2 duplicate. Plan: K10-J (with KP-H/QP-I).

**N5-7 — Unbounded in-memory chat list; bitmaps never recycled; no shared image cache (Pack 8 §8.2/§8.4) — VERIFIED.** `GmChatViewModel.kt:124,174` append with no cap or trim, while sibling `askHistory` IS capped at 20 at `:139-140`; bitmaps never recycled (only `.recycle()` calls in main are `ExportService.kt:76` and `DieTexture.kt:111`; neither MapViewerScreen nor MapListScreen recycles a superseded `ImageBitmap`); no shared/memory image cache — every `MapCard` appearance re-decodes from Base64 (`MapListScreen.kt:173-178`). Not unbounded (verified): chronicle is Room-backed; roll history capped at 200; `askHistory` capped at 20. Plan: K10-J.

**N5-8 — Export path decodes the full-resolution bitmap into RAM, no downsample (Pack 8 §8.4) — VERIFIED.** `ExportService.kt:69` `BitmapFactory.decodeByteArray(raw, 0, raw.size)` with no `inSampleSize` (e.g. ~64 MB for a 4096×4096 map) plus the Base64 `byte[]` plus PNG re-encode. Mitigations: runs on `Dispatchers.IO` and the bitmap IS recycled (`:76`), so exposure is transient. Display paths verified-clean: hand-rolled downsampling is correct (`inJustDecodeBounds` + power-of-2 `inSampleSize`, `MapImageDecoder.kt:24-29`, `MapSampling.kt:mapSampleSize`; thumbnails 512 px, viewer 2048 px, decode on IO). Plan: K10-J.

**N5-9 — Zero `@Immutable` / `@Stable` anywhere (Pack 8 §8.3) — VERIFIED.** 0 hits in main; state classes holding `List<>` are Compose-unstable (e.g. `GmChatUiState` holds `entries: List<GmChatEntry>`); the `key` half is done (all 17 lazy-list call sites keyed — morning m5); distinct from morning m5 (which filed the `contentType` half) — this is the `@Immutable` half of the same §8.3 table row. Plan: K10-J.

### Pack 9 — Testing

**N6-4 — Robolectric + `createComposeRule()` feasibility: a11y components can move to JVM; every screen is blocked (Pack 9 §9.2) — VERIFIED.** Robolectric 0 hits; `createComposeRule()` 0 hits; `ui-test-junit4` exists only in `androidTestImplementation` (`:125`); `src/test/` has zero `androidx.test` imports; `ui-test-manifest` deliberately absent (documented in `app/build.gradle.kts` ~:110-118); no `testOptions.unitTests.isIncludeAndroidResources` (Robolectric needs that flag). Feasible on JVM: the 5 a11y component files (37 tests) — zero references to `AppDatabase`/`HubApiFactory`/`SpokeCredentialVault`/Room/Filament. Blocked: all 3 screen smoke tests and every production screen — screens construct VMs via manual factories with real platform deps (live `HubWebSocketClient()` in `remember`, `AppDatabase.get(...)`, `SpokeCredentialVault.get(context)` → `KeyStore.getInstance("AndroidKeyStore")`, `FilamentPit`/`MapDiorama`). `MainActivity` is an AGDK `GameActivity` with a native surface and cannot host Compose tests. Robolectric cannot supply real Room (NGA driver), Keystore, or Filament native libs — those stay `androidTest`/device by Pack 9 §9.1's own rule. Dedupe: the 3-screen coverage gap itself is already Q2-6/QP-G — cited; new here is only the feasibility split. Plan: K10-K (decision D4).

**N6-5 — No `HiltAndroidRule` / `@TestInstallIn`: no instrumented test swaps a production module for a fake (Pack 9 §9.3) — VERIFIED.** 0 hits for hilt/HiltAndroidRule/TestInstallIn/UninstallModules across `app/src/`, gradle files, `build.gradle.kts`; no Hilt plugin; 9 manual `ViewModelProvider.Factory` classes. `grep -l Fake src/androidTest/` = none. The 3 smoke tests build production VMs with real clients (`CharacterForgeSmokeTest.kt:34`, `CombatTrackerSmokeTest.kt:36` `HubApiFactory.get("http://10.0.2.2:8000")`). Dedupe: production-side "no Hilt" is already K2-M3; new here is only the test-side consequence — without Hilt (or a manual test seam), instrumented tests cannot substitute fakes for the real Room/HubApi/Keystore graph; QP-G's planned screen tests will hit this first. Gated on Glenn's Hilt decision D2 (carried from the Kotlin audit). Plan: K10-K.

**N6-7 — Unconfined vs Standard: no `runTest` usage to examine; eager execution is production `Dispatchers.Unconfined` (Pack 9 §9.2) — VERIFIED.** `grep runTest` = 0; `StandardTestDispatcher`/`TestDispatcher`/`TestScope`/`advanceTimeBy`/`advanceUntilIdle` = 0. The 16 `Unconfined` sites are production `Dispatchers.Unconfined` passed as a constructor arg (11 in `GmChatViewModelTest.kt`, 5 in `CharacterViewModelHubBindingTest.kt`), NOT `UnconfinedTestDispatcher`. Three consequences: (a) tests assert synchronously immediately after the VM call — under `StandardTestDispatcher` these would need `advanceUntilIdle()` and would fail without it, so a mechanical swap is unsafe; (b) the only two mid-flight assertions in the repo depend on eager Unconfined + manual `CompletableDeferred` gating — under Standard they'd need `advanceTimeBy`; (c) Pack 9 §9.2's own `MainDispatcherRule` snippet defaults to `UnconfinedTestDispatcher()` — copying it verbatim bakes eager execution in, while the time-dependent cases (RuleSearch 250 ms debounce, `SyncRetryWorker` 30 s backoff, WS-turn timeout) need `StandardTestDispatcher` + a shared `runTest` scheduler. Plan: K10-F (implementation detail for QP-A).

---

## 3. Extension of an already-filed minor (not a new finding)

**Morning Compose m3 — map pan/zoom recomposition, Pack 8 angles (Pack 8 §8.3) — VERIFIED still present at `804b345`.** `MapViewerScreen.kt:318-324` argument-form `.graphicsLayer(scaleX = scale, ...)` recomposes the whole `MapCanvas` per gesture event. New angles: per-recomposition waste beyond the Image (`zoomLabel` recomputed via `stringResource` per scale change `:133`, `zoomActions` list and `clamp` lambda recreated per recomposition `:141-156,:271-282`); in-repo proof the lambda form exists (`DiceCanvas.kt:120-127`); the decoded 2048 px bitmap is NOT re-decoded per frame (`produceState` keyed, `:163-169`). Whether it actually breaks the 16.6 ms budget on device remains SUSPECTED. Do not re-file m3; the `dumpsys` measurement half is new ground (§7, item 5). Plan: measurement first (K10-J), fix only if the budget is actually broken.

---

## 4. Already-covered in the five earlier audits (cited, not re-filed)

| Finding | Plan |
|---|---|
| K1-M2 / K1-m1 / K1-m7 — `runCatching` swallowing `CancellationException` (11 sites); dead `_events` SharedFlow; FilamentPit `Throwable` catches | KP-B (+ K10-D for the one unlisted site: `ExportService.writeMap`, `ExportService.kt:56-80`, no `CancellationException` rethrow) |
| K1-M3 (timeout half), K1-M4 — WS→REST double-submit, 60 s read timeout | KP-C |
| K2-M1 / K2-M2 / K2-M4 — GM chat + loot no persistence, zero `SavedStateHandle` | KP-D |
| K2-M3 — no Hilt, no DataStore | KP-E (DataStore named, no standalone acceptance — D7) |
| K2-M5 / K2-M6 — `SyncRetryWorker` REPLACE + unconditional `Result.retry()` | KP-F |
| K2-M13 — POST_NOTIFICATIONS, no result handling | KP-H |
| K3-1 — missing `die-1.76.0-r4.filamat` | KP-H |
| K3-5 / Q2-5 — `exportSchema = false`, no schemas, hand-rolled seed DDL, Rules-DB migration tests | QP-F (+ KP-H half) |
| K4-M1 / K4-M3 / K4-m4 — homebrew `/api`-prefix 404s, keyless-local 401s, 401s collapse to generic failure | KP-A |
| K4-m11 — encounter/loot retry duplication | KP-I (symptom via prompt+response-hash dedupe, not a general Idempotency-Key rule) |
| Q2-1 / Q2-2 — zero Turbine / `runTest` / `kotlinx-coroutines-test` | QP-A |
| Q2-3 — MockWebServer infra generally | QP-G |
| Q2-6 — Compose screen coverage (3 screens; ~50 testTags, no test) | QP-G |
| Q3-F5 / Q3-F6 — `lintVitalRelease` + ADB smoke release gate | QP-I (+ KP-H) |
| Morning m1/m2/m4/m5/m6/m7, K1-m9, K4-m5, s-m5, K1-m8 — per-frame Canvas allocations, stagger, zero `contentType` (all keyed), no `installSplashScreen`, pit-prep I/O on `Default`, vault Keystore load on Main, discarded `pyramid()` mips, 4 dashboard `StateFlow` collects | (as filed in the morning / Kotlin audits) |
| PR-A–PR-M — morning-audit fix batches (#56 merged at `804b345`; #58 blocked; #59, #61–#65, #67–#70 open; #71 fixed at `5509b5a`, CI on the new head unchecked — not this audit's job) | — |

---

## 5. Corrections to the 4-pack Kotlin audit and to the notes (N7)

**None changes any finding's severity or any KP plan's content** — quantification, a softened caution, citation remaps, and one notes error.

### C1 — Binder limit quantified: 1 MB shared buffer (Pack 5 §5.1, §5.4) vs 4-pack "< 50 KB guidance"
- Old: 4-pack notes Pack 2 §2.2 — `SavedStateHandle` holds "tiny … IDs (< 50 KB)"; the notes' own caveat called < 50 KB "guidance, not a platform constant."
- New: 10-pack Pack 5 §5.1 — "Never store large bitmaps or lists in `SavedStateHandle` (1 MB Binder transaction limit); store IDs and re-query Room. … Android shares a **1 MB Binder transaction buffer across the whole app**; passing full JSON payloads or Bitmaps in Navigation routes or `SavedStateHandle` triggers `TransactionTooLargeException`." Pack 5 §5.4 repeats it as the "Binder Limit Rule." Decoder row 7 (Pack 10 §10.2) still states the rule as "< 50 KB", and correction item 6 still says "< 50 KB is guidance, not a constant."
- Verification: worktree has 0 `SavedStateHandle` / `getStateFlow` hits in main — K2-M4 is unaffected. The fix shape is unchanged. The 1 MB figure is mechanism, not a loosened limit — the < 50 KB rule stands. KP-D still passes IDs only + Room rehydration.

### C2 — `MigrationTestHelper` now treated as current practice (Pack 9 §9.2) — softens the 4-pack caution
- Old: 4-pack notes Pack 3 §3.6, quoted verbatim in the Kotlin audit's K3-5 — "`MigrationTestHelper`'s status has shifted across Room versions; confirm the signature in the Room version actually pinned in each repo."
- New: 10-pack changelog item 10 and Pack 9 §9.2 — "Pack 9 treats `MigrationTestHelper` as current practice — this softens the 4-pack's 'status has shifted across Room versions' caution." Pack 9 §9.4 and decoder row 2 prescribe `Migration(1, 2)` + `MigrationTestHelper` outright.
- Verification: the underlying facts are unchanged — both DBs still `exportSchema = false`, no `schemas/` dir, 0 `MigrationTestHelper` hits. The gap (K3-5 / Q2-5) is real; only the caution about the helper's status is withdrawn. K3-5 stays MINOR; QP-F already plans exactly this, minus its "confirm signature" caveat. Note the 10-pack's own gap (Pack 9 §9.4 note): `MigrationTestHelper` needs exported schemas — never stated in the pack itself; QP-F already includes the `exportSchema = true` step.

### C3 — Decoder 13 → 15 rows: two rows added, three dropped (Pack 10 §10.2; changelog item 7)
- Added — row 9, FGS `SecurityException` (Pack 6): "Declare `foregroundServiceType` + verify runtime perm." Added — row 10, `dataSync` 6-hour timeout (Pack 6): "Override `onTimeout()` + `stopSelf()` / use WorkManager."
- Dropped — `productFlavors`, `@Keep`, `adb reverse` rows. The notes state explicitly (Pack 10 §10.2): "those APIs still appear in Packs 3/5 — only the decoder rows are gone."
- Verification: `productFlavors` 0 hits (verified-clean "No flavors"); `@Keep` 0 hits — K3-4 rests on Pack 3 §3.4 and the verified absence of `proguard-rules.pro`, not on the decoder row; `adb reverse` 0 hits in production code (KDoc mentions only). Row 9: no severity change — no microphone/location FGS exists; the only FGS is `dataSync`, type + permission match; K2-M13 (KP-H) untouched. Row 10: no existing finding covers it — new ground (N3-1); it does not change K1-M1/KP-B.

### C4 — Templates A–C rewritten (Pack 10 §10.3; changelog item 7) — citation remap, fix shapes unchanged
- Old: 4-pack Templates 1–3. New: Template A (offline-first feature vertical slice, Packs 1/2/4/5), Template B (API 34–36 FGS + scoped storage, Packs 6/7), Template C (perf, migration & zero-flake QA gate, Packs 3/8/9).
- The Kotlin audit cites "Blueprint A" for the one-shot-effect fix (K1-m5) and sealed `UiState` (K1-m6). In the 10-pack the gallery is reorganized: Blueprint A is now the **Offline-First SSOT Stack**, Blueprint B is **Process Death & Nav Guard** (Pack 10 §10.1). The one-shot pattern now lives in Pack 5 §5.4 (`Channel(BUFFERED)`, "explicitly NOT `SharedFlow(0)`") and sealed `UiState` in Pack 1 §1.2. **The citations remap; the KP-G fix shapes are identical.**
- **One substantive correction inside the rewrite:** correction item 3 — Pack 2 §2.5's `SyncWorker` snippet omits `@HiltWorker` and the `HiltWorkerFactory` / `Configuration.Provider` setup and "will not wire up"; "Pack 10's Template B does name `@HiltWorker`. Use the template, not the snippet alone." This corrects the fix shape for **KP-E's Hilt half**: any Hilt worker wiring must follow Template B. KP-E's scope is unchanged; its reference implementation is corrected.
- Pack 5 §5.4 also hardens the one-shot guidance: the handbook "explicitly says NOT `SharedFlow(0)`", aligning with the 4-pack notes' caveat that `SharedFlow(replay = 0, extraBufferCapacity = 1)` is an accepted alternative. K1-m5/KP-G's `Channel<Effect>` fix is unchanged; the `SharedFlow(0)` variant is now explicitly ruled out rather than merely dispreferred.

### C5 — Top 8 → Top 10 Golden Rules (Pack 10 §10.4; changelog item 7) — both new rules already planned
- New — Rule 9 "Test Real Migrations" (export schemas + `MigrationTestHelper`) — already **QP-F**. New — Rule 10 "Verify Real Hardware" (`lintVitalRelease` + physical ADB smoke) — already **QP-I** + **KP-H**. The new rules ratify existing plans; they add no finding and change no severity.

### C6 — Correction to the notes themselves: the spoke IS Retrofit-based (Pack 4 §4.1–§4.4)
- Old claim (notes, Pack 4 §4.1): "The handbook names Retrofit + TLS 1.3; none of Glenn's repos is Retrofit-based as far as the notes record — treat Retrofit as illustrative, OkHttp as the operative client."
- Correction, verified in the worktree: the spoke is Retrofit-based. `HubApi.kt:11-15` imports `retrofit2.http.Body/DELETE/GET/POST/PUT`; `libs.versions.toml:69,103-104` pins `retrofit = "2.11.0"` and `retrofit-serialization` (`converter-kotlinx-serialization`). The Kotlin audit's verified-clean list already records "Retrofit 2.11.0 / OkHttp 4.12.0" and "`@Serializable` in `data/network/HubApi.kt`".
- Consequence: Pack 4 §4.4's `safeApiCall` is directly applicable, not illustrative — its `HttpException` is `retrofit2.HttpException` (notes gap 22 already flags this), and the spoke's Retrofit/OkHttp stack is the exact substrate the wrapper assumes. This removes the notes' "Retrofit is illustrative" hedge for Pathfinder. It does not change any finding's severity. (The notes' other Pack 4 gaps stand: no Retrofit builder code shown, no SSE/streaming guidance — the spoke's Ollama SSE stream is still uncovered by any handbook.)

### C7 — Pack 10 Blueprint reorganization (Pack 10 §10.1) — no finding changes
- Old gallery (UDF loop / SSOT / process-death safety net / JNI pipeline) → four new blueprints: A. Offline-First SSOT Stack; B. Process Death & Nav Guard; C. API 34–36 FGS & Scoped Storage; D. Perf, 16 KB & Verified QA. Blueprint D's caption ("60fps on 4 GB Moto G hardware with green CI & Play compliance") and contents (StrictMode + BaselineProf, 16 KB ELF + R8 Full, `runTest` + Turbine + `MigrationTestHelper` + ADB Smoke) restate KP-H / QP-A / QP-F / QP-I scope. Re-index, not new rules.

### Corrections explicitly NOT applicable to Pathfinder (checked, no change)
- Changelog item 12 / Pack 7 gap: "`DocumentsContract` still absent — the Vision-Engine renamer gap stands." Verified: 0 `DocumentsContract` hits anywhere in the spoke — the spoke has no SAF document-picking surface, so this is a Vision-Engine gap, not a Pathfinder one.
- Pack 2 §2.2 "< 50 KB" caveat and Pack 1 §1.5 "`StateFlow` conflates duplicates" imprecision, `Channel`-is-not-the-only-pattern caveat (notes corrections 6–8): already recorded in the 4-pack notes; the 10-pack carries them forward unchanged. No Kotlin-audit finding rested on any of them.

### Corrections to the QA audit (from track N6, code-verified)
- **C-N6-1** — Q2-1 "isThinking never asserted at all" is overstated: `GmChatViewModelTest.kt:611` has `assertFalse(vm.state.value.isThinking)` (final state, after the turn completes). What is missing is the mid-flight `true` assertion after a `"status"` event.
- **C-N6-2** — QA's `testImplementation` line number is stale: QA cites `app/build.gradle.kts:130`; at `804b345` it is **`:119`** (androidTestImplementation lines are `:121-125`). Content claim (one line, JUnit only) confirmed correct.
- **C-N6-3** — QP-F's plan is missing a step: it says "add room-testing to `androidTestImplementation`" but `gradle/libs.versions.toml` has no `androidx-room-testing` entry at all — the catalog entry must be added first (see K10-G).

---

## 6. Coverage map — Pack 4–9 rules vs existing plans (condensed)

**COVERED (= already satisfied):** see §9 — the 18 verified-clean areas.

**COVERED by an existing plan:** see §4 — KP-A (401 surfacing), KP-B (cancellation), KP-C (timeouts), KP-D (SavedState/persistence), KP-E (Hilt/DataStore), KP-F (SyncRetryWorker), KP-H (POST_NOTIFICATIONS, K4-m5), QP-A (Turbine/`runTest`), QP-F (migrations), QP-G (MockWebServer, Compose screens), QP-I (release gate).

**NEW GROUND for this audit:** every finding in §1–§2 (N1-M1–M10, N2-M1/M2/m3–m5, N3-1–N3-5, N4-1–N4-3, N5-1–N5-9, N6-1–N6-7) — see the finding IDs there.

**Do-not-misfile (no spoke subject):** Pack 7 SAF / MediaStore / `DocumentsContract`; Pack 6 `microphone` / `location` / `mediaPlayback` / `shortService`; Pack 4 SSE guidance (absent from every handbook); Pack 4 hub-side Outbox/auth/timeout rules (already owned — hub dedupe verified-clean; K4-M3 Glenn's D1; H3 → PR-E #61; h-m13 → PR-M #70 + QP-B); Pack 5 predictive back (S-M3 is PR-H #64, a modal gap, not a predictive-back gap).

**Pack 9 vs QP-A / QP-F / QP-G overlap:** §9.2 Turbine/`runTest` ≡ QP-A exactly (the 10-pack adds only the `Unconfined`-vs-`Standard` note; QP-A already specifies `StandardTestDispatcher`). `MigrationTestHelper` ≡ QP-F exactly (K3-5 half in KP-H); QP-F already includes the `exportSchema = true` prerequisite the pack never states. Compose UI semantics ≡ QP-G exactly, plus the Robolectric item, which QP-G does not cover. No Pack 9 rule is double-planned.

---

## 7. Ranked implementation-PR plans (K10-A…K10-K — drafts only)

Suggested first batch: **K10-A + K10-B**. Nothing here is built; Glenn decides batch order and build authorization, as with KP / QP / GP / DP. Workflow-file fixes cannot be pushed from this VM (token lacks workflow scope) — any plan touching workflow files is marked draft-from-here / Glenn-applies-it via browser, with the full YAML in the plan.

### K10-A — FGS `onTimeout()` + 6-hour `dataSync` quota (N3-1)
- **Scope:** override `onTimeout()` in `HubForegroundService` → `dropLink()` + `stopSelf()`; correct the wrong `onStartCommand` comment (`HubForegroundService.kt:100-104`, "Android 12+" → Android 15+); add the `FGS_INTRODUCE_TIME_LIMITS` compat test to the device checklist.
- **Acceptance:** `adb shell am compat enable FGS_INTRODUCE_TIME_LIMITS com.pathfindergod.spoke` then hold the link past the quota — service stops cleanly (no `RemoteServiceException`, no crash), restart after quota exhaustion surfaces a clean "reconnect from the app" state instead of `ForegroundServiceStartNotAllowedException`; comment corrected; `targetSdk 34` unchanged in this PR.
- **Note:** must land before any `targetSdk 35` bump. If the 35 bump lands first, this PR becomes the blocker, not a follow-up.

### K10-B — GM campaign ID survives process death (N2-M2)
- **Scope:** `GmChatViewModel` reads `prefs.selectedCampaignId()` on init (or takes the campaign ID via `SavedStateHandle` — KP-D's shape); wire `setCampaignId()` (`GmChatViewModel.kt:367`) to the campaign picker; pass the campaign ID into `CombatSceneProducer` instead of the hardcoded `1` (`CombatSceneProducer.kt:31-32`, `CombatTrackerScreen.kt:101-103`).
- **Acceptance:** `am kill` mid-GM-turn, reopen from Recents — GM resumes on the previously selected campaign, not campaign 1; combat-scene POSTs carry the selected campaign ID; a JVM test asserts the VM initialises from the stored ID (needs K10-F's dispatcher seam or a fake prefs).

### K10-C — Networking hardening: `coerceInputValues` + Idempotency-Key + dedicated LLM client (N1-M1/M2/M3/M9/M10)
- **Scope:** add `coerceInputValues = true` to every `Json` instance; audit zero-default required fields in `StrikeResponse`, `TurnResponse`, `SoloStateResponse`, `CreateCampaignResponse` (defaults or nullable where the hub may omit); send `Idempotency-Key` headers on all mutating calls (reuse `CharacterRepository.computeIdempotencyKey`'s SHA-256 shape); add `callTimeout` + a dedicated long-timeout LLM client sharing the connection pool (coordinate with KP-C — do not duplicate); replace raw `Map<String, JsonElement>` parsing in `getCampaignParty()` / `GmChatViewModel.kt:470-520` with typed DTOs.
- **Acceptance:** a hub response with a removed optional field parses instead of throwing; a retried `takeSoloTurn` after a committed turn does not double-submit (wire test — needs K10-H); an LLM call with first byte at 90 s completes on the long-timeout client; no mutating POST is re-sent without an idempotency key.

### K10-D — Typed errors + cancellation rethrow gaps (N1-M4/M5/M6/M7/M8)
- **Scope:** adopt a `safeApiCall` / `NetResult` shape per Pack 4 §4.4 (Retrofit `HttpException` — see C6) across the ad-hoc `catch (_: Exception)` sites, starting with the WS client; replace 401 string-matching (`HubWebSocketClient.kt:158-160, :238-240`) with typed status handling; add `ConnectivityManager` + `callbackFlow` observation and enforce `HubEndpoint.isStreamPermitted` in GM chat (s-m3); log or close on malformed WS frames instead of silently dropping (`:147-152, :227-232`); add the missing KP-B site `ExportService.writeMap` (rethrow `CancellationException`); Retrofit config: debug-only logging interceptor + validation.
- **Acceptance:** a 401 from any LLM method surfaces a distinct auth error, not a generic failure; offline GM chat shows an offline state instead of hanging; a malformed WS frame produces a visible error/log, not a hung `isBusy=true` stream; cancelling `writeMap` cancels instead of returning null.

### K10-E — StrictMode + `onTrimMemory` + `largeHeap` (N5-1/N5-2/N5-3)
- **Scope:** debug-only StrictMode policy (`detectDiskReads/Writes/Network`, `detectLeakedClosableObjects`, `penaltyLog`) in `PathfinderGodApp` (debug source set); `onTrimMemory` eviction — release the 2048 px viewer bitmap and Filament native resources at `TRIM_MEMORY_RUNNING_LOW` / `UI_HIDDEN` (or document why the `ON_STOP` pause suffices); remove `android:largeHeap="true"` (`AndroidManifest.xml:33`) or record a measured justification.
- **Acceptance:** cold-start logcat shows zero StrictMode violations after the K4-m5 fix (KP-H) lands; backgrounding with a 2048 px map + Filament engine resident drops RSS measurably (`dumpsys meminfo` before/after); `largeHeap` gone or justified with numbers.
- **Note:** StrictMode is a KP-H/QP-I adjunct, not a standalone defect.

### K10-F — `MainDispatcherRule` + dispatcher seams (N6-1/N6-2/N6-7) — prerequisite for QP-A
- **Scope:** add `kotlinx-coroutines-test` + `MainDispatcherRule` (with `StandardTestDispatcher`, NOT the Pack 9 snippet's `UnconfinedTestDispatcher()` default — see N6-7); add a dispatcher constructor seam to the 7 ViewModels without one (Campaign, Combat, Dice, Encounter, Loot, Map, RuleSearch); write the Turbine transition tests from N6-2's table (GmChat `isBusy`/`isThinking` incl. the mid-flight `true` after a `"status"` event — C-N6-1; RuleSearch 250 ms debounce via `advanceTimeBy`; Loot/Campaign/Combat/Encounter/Map state transitions); add `work-testing` (`TestListenableWorkerBuilder`) coverage for `SyncRetryWorker`'s 30 s backoff and retry-vs-failure branch.
- **Acceptance:** all 9 ViewModels constructible on the JVM under `runTest`; the N6-2 transition table is covered by Turbine tests; existing synchronous-after-call tests are migrated to `advanceUntilIdle()` (no mechanical swap — N6-7(a)); QP-A's Turbine adoption lands on top of this PR.
- **Note:** needs Glenn's decision D1 (adopt Turbine + `runTest` + MockWebServer) — same decision as QP-A/QP-G.

### K10-G — `MigrationTestHelper` importability: catalog entry + room-testing + per-migration tests (N6-3) — amends QP-F step 1
- **Scope:** add `androidx-room-testing` to `gradle/libs.versions.toml` (correction C-N6-3 — QP-F omits this step), add `room-testing` to `androidTestImplementation`, write isolated per-step `MigrationTestHelper` tests in `androidTest` for `MIGRATION_1_2`, `MIGRATION_2_3`, `MIGRATION_3_4`, `MIGRATION_6_7` (with `exportSchema = true` + `schemas/` from QP-F).
- **Acceptance:** each migration runs standalone against a real DB and asserts its schema/data change; `MigrationTestHelper` imports; tests live in `androidTest` (instrumentation `Context`), not `src/test`.

### K10-H — MockWebServer HubApi wire tests, per method (N6-6) — extends QP-G
- **Scope:** add MockWebServer; for each of the 9 LLM-backed methods + `syncPartyMember` / `listCampaigns`: enqueue 401 (assert generic-error surfacing, distinct from 503), 503 (assert single-attempt, no retry), malformed JSON (assert `SerializationException` → generic error, not a hang), delayed response past the read timeout (assert timeout behaviour).
- **Acceptance:** at least one wire-level test per method per case class; `takeSoloTurn` 503 test proves no double-submit; no test touches a live hub.
- **Note:** needs Glenn's decision D1 (same as QP-A/QP-G).

### K10-I — Storage atomicity: tmp+rename for material caches + map export (N4-2/N4-3)
- **Scope:** `PitMaterial.kt:132` and `MapDioramaMaterial.kt:38` — write to `fileName + ".tmp"` + `renameTo` (house pattern already in `DatabaseAssetManager.kt:31-49`); validate cached bytes on read (reject truncated `.filamat`); `ExportService.writeMap` (`ExportService.kt:70-76`) — tmp+rename + fsync.
- **Acceptance:** kill mid-write leaves no truncated `.filamat` served as valid; a corrupt cache triggers recompile/re-extract; map export is atomic.
- **Note:** small PR; pairs naturally with KP-H's die-asset work (K3-1).

### K10-J — Perf hygiene + release measurement (N5-4/N5-5/N5-6/N5-7/N5-8/N5-9 + m3 measurement)
- **Scope:** move the 5 Main-thread JSON parses off Main (`Dispatchers.Default` or IO): `EncounterViewModel.kt:89`, `CombatViewModel.kt:213`, `RuleSearchViewModel.kt:287`, `MapViewerScreen.kt:119`, `CharacterDetailScreen.kt:147`; cap the in-memory GM chat list (mirror `askHistory`'s 20-cap); recycle superseded `ImageBitmap`s or document the shared-cache shape; downsample in `ExportService.writeMap` (`inSampleSize`); add `@Immutable`/`@Stable` to state classes holding `List<>` (starting with `GmChatUiState`); measure before fixing m3 (`dumpsys gfxinfo` + `meminfo` on device — fix the `.graphicsLayer` lambda form only if the 16.6 ms budget is actually broken).
- **Acceptance:** zero JSON parse sites on Main; chat list bounded; export peak RAM measured and reduced; `@Immutable` on the listed state classes; m3 decision (fix or close as measured-clean) recorded with device numbers.
- **Note:** Baseline Profiles (N5-5) and release-perf verification (N5-6) are device-gated follow-ups inside this plan — they need a release lane first (KP-H/QP-I). Do not adopt the handbook's unsourced "20–40%" / "30%+" ranges as targets. Draft-from-here for any workflow-file part (Glenn applies via browser).

### K10-K — Structural / low-value batch — Glenn's call whether to build (N2-M1/N2-m3/N2-m5/N3-2/N3-3/N3-4/N3-5/N6-4/N6-5)
- **Scope:** type-safe Navigation 2.8+ migration (13 destinations); `rememberLauncherForActivityResult` migration; cap or file-share the unbounded character-sheet share text (N2-m5, Binder 1 MB); live FGS notification (`HubConnectionStatus` + content PendingIntent + proper icon); connectivity/Doze gating for the reconnect loop; expedited WorkManager for `scheduleNow()`; single `startForegroundService` in `restartLink`; Robolectric for the 5 a11y component files (37 tests) on JVM (D4); `HiltAndroidRule` / `@TestInstallIn` test seams (gated on Glenn's Hilt decision D2).
- **Acceptance:** per item; type-safe nav compiles with zero string routes; Robolectric a11y tests run on JVM; notification reflects live link status.
- **Note:** this is a bundle of structural items, each individually low value. Build only on Glenn's explicit nod per item — do not build the bundle as one PR.

---

## 8. Decisions needed from Glenn

- **D1 — `targetSdk 35` timing.** K10-A must land before any `targetSdk 35` bump (N3-1 goes live on the bump). Is a 35 bump planned, and when?
- **D2 — Type-safe Navigation 2.8+ migration (N2-M1).** Refactor, low value, nothing broken. Build (K10-K) or record string routes as the deliberate house pattern?
- **D3 — Hilt vs manual DI (carried from the Kotlin audit, D2).** Gates N6-5 test seams, KP-E, and the Template B `@HiltWorker` correction (C4). Adopt Hilt, or record hand-rolled DI as deliberate?
- **D4 — Robolectric adoption (N6-4).** Alongside QP-G's instrumented Compose tests, or out of scope? Needs `testOptions.unitTests.isIncludeAndroidResources` + the a11y-component split.
- **D5 — Baseline Profiles + release perf measurement (N5-5/N5-6).** Needs a release lane first (KP-H/QP-I). Measure on device, or defer until the release gate exists?
- **D6 — SAF durable campaign export (N4-1).** Feature, not a fix. Build a save-location picker + persistable URI grants, or keep share-only exports?
- **D7 — DataStore migration acceptance.** KP-E names DataStore inside its Hilt module sketch with no standalone acceptance criterion. Standalone criterion, or leave inside KP-E?
- **D8 — Batch order for the K10 plans.** Suggested first batch: K10-A + K10-B. Confirm, or reorder?
- **D9 — PR-C #58 go-ahead (carried, still blocked).** The execution-risk flag still stands; M1+N7 remain unlanded and the merge loop cannot proceed past C without Glenn's explicit go-ahead. (Not this audit's finding — it bounds what any downstream report may claim as assessed.)
- **D10 — Turbine / `runTest` / MockWebServer infra (carried from QA audit D1).** Gates K10-F, K10-H, QP-A, QP-G. Without it, N6-1/N6-2/N6-6 stay unfixable by construction.
- **Carried, still unanswered:** morning S1 (LAN auth), D-M2 (openapi_client delete vs keep); Kotlin D1 (keyless-local auth), D4 (createSoloCampaign wire vs delete); Docker G1–G5; geo/CI-CD D1–D6; QA D2–D5.

---

## 9. Verified-clean areas under Packs 4–9

1. **Pack 4 §4.2** — DTO/Entity split + `ignoreUnknownKeys`: all DTOs match hub Pydantic models; hub extras safely ignored.
2. **Pack 4 §4.1** — SSOT-clean screens (Campaign, Characters, Encounters, Maps, Rolls, Rules): all read Room Flows and persist network generations into Room.
3. **Pack 4 §4.3** — Outbox design (party sync): one entry per character, idempotency key + digest, hub dedupes replays, 409/401/404 never queued, backoff 30 s→1 h.
4. **Pack 5 §5.2/§5.3** — Lifecycle-aware collection complete: 0 bare `collectAsState`, 32 `collectAsStateWithLifecycle` sites (worktree recount confirms the Kotlin audit).
5. **Pack 5 §5.1/§5.4** — Navigation passes primitive IDs only (`NavType.LongType` / `StringType`); no JSON/Bitmap in nav args; no `TransactionTooLargeException` surface.
6. **Pack 5 §5.4** — `rememberSaveable` form state (the part that survives): 49 sites; form flags/inputs survive (domain state does not — KP-D).
7. **Pack 6 §6.1/§6.2** — Typed FGS wiring correct for API 34: manifest `FOREGROUND_SERVICE` + `FOREGROUND_SERVICE_DATA_SYNC`, service `foregroundServiceType="dataSync"`, `ServiceCompat.startForeground` in `onCreate`; `POST_NOTIFICATIONS` declared with SDK guard; one intent-filter (`MainActivity`, MAIN/LAUNCHER).
8. **Pack 6 §6.4** — NotificationChannel exists before posting (`HubForegroundService.kt:69-74`, `IMPORTANCE_LOW`, in `onCreate` before `startForeground`).
9. **Pack 6 §6.1** — `START_STICKY` + reconnect backoff sound: service owns `CoroutineScope(SupervisorJob() + Dispatchers.IO)`, cancels in `onDestroy`, `dropLink()` cancels `linkJob` + closes socket, reconnect rethrows `CancellationException` first, backoff 400 ms doubling to 30 s cap. (The 6-hour quota / `onTimeout()` half is NOT clean — N3-1.)
10. **Pack 7 §7.4** — FileProvider sharing clean: `exported="false"`, authority `com.pathfindergod.spoke.fileprovider`, `file_paths.xml` exposes only `cache-path exports/`; no `File(uri.path)` on `content://` anywhere (0 hits).
11. **Pack 7 §7.2** — Atomic write for the rules asset: `.tmp` + `renameTo` (+ fallback copy + `tmp.delete()`), the tmp+rename shape Pack 7 prescribes, with no `AtomicFile` class needed. (Map-export atomicity is the exception — N4-3.)
12. **Pack 7 §7.1/§7.3** — No SAF/MediaStore surface to get wrong: 0 hits for SAF/MediaStore/`content://` reads in main. (Absence of a surface is not a pass on a rule that applies — but no Pack 7 rule is violated by omission here except DataStore, KP-E partial.)
13. **Pack 8 §8.1/§8.2** — Dispatcher split correct; no Main-thread I/O (DAO queries, asset extraction, map decode, export all on IO; 0 `GlobalScope` / `runBlocking` in main). Only exception is K1-m9 (KP-G).
14. **Pack 8 §8.2** — Leak (1): no Activity Context into singletons — `AppPreferences` takes `context.applicationContext` immediately.
15. **Pack 8 §8.4** — Image downsampling in substance: `MapImageDecoder.kt:16,27` downsamples to `VIEWER_PX = 2048` via `mapSampleSize` — the Coil-downsample rule's substance without Coil (0 Coil/`AsyncImage` hits). Residual is G1-m3 (zoom upscale), already filed.
16. **Pack 9 §9.1** — Test source-set shape real: 32 unit files / 265 `@Test`, 13 instrumented / 54 `@Test`; `testDebugUnitTest` runs in CI as its own job (`ci.yml:43`); hermetic unit tests (JDK `HttpServer` on port 0, no live hub).
17. **Pack 9 §9.2/§9.4** — TestTag hooks ready (~50 stable `GodTags`, 13 screens); migration chain real (`AppDatabaseMigrationChainTest` 1→8 + `RoomMigrationSafetyTest` data preservation). Gaps are QP-F/QP-G, not clean items.
18. **Pack 3-adjacent (Pack 10 Blueprint D)** — `android:exported` discipline: every Activity/Service/Receiver with an intent-filter sets `exported` explicitly (`AndroidManifest.xml:36,47,52`).

---

## 10. Known-unknowns needing Glenn's device / laptop

No Android SDK, no device, no ADB, no Docker daemon, no AARs/`llvm-readelf` on this VM. Each item names the Pack 4–9 claim it blocks.

1. **Pack 5 §5.2 — `am kill` process-death test results.** No `am kill` test exists in the repo. Device: background the app (Home), `adb shell am kill com.pathfindergod.spoke`, reopen from Recents; check every screen for null-ID crashes (GM chat, loot hoard, encounter display, rule-search results, dice selection, hub-campaign picker — the K2-M4 inventory). KP-D's acceptance covers a manual kill-and-relaunch; the 2-second `am kill` variant is unowned.
2. **Pack 6 §6.2 — FGS 6-hour quota behaviour on Android 15+.** Does the service hit the quota, and does the OS kill or cleanly stop it (no `onTimeout()` — 0 hits in main)? Needs a device run holding the link > 6 h, or a `logcat` observation of a quota timeout. Also reconciles the code comment ("Android 12+") against the handbook's Android 15+ attribution. `startForeground` 5-second timing is structurally satisfied (called in `onCreate`) but timing itself is device-only.
3. **Pack 8 §8.2 — StrictMode logcat output.** 0 `StrictMode` hits; no logcat run exists from this VM. Device: enable the Pack 8 §8.2 debug policy, cold-start the app, capture `logcat` for Main-thread disk/network violations — the direct check for K4-m5 and any other Main I/O the static audit missed.
4. **Pack 8 §8.3 — Cold-start timing (`am start -W`).** No measurement exists. Device (Moto G): `adb shell am start -W com.pathfindergod.spoke/.MainActivity` (activity class from the manifest, not the handbook's `com.app/.MainActivity` placeholder); handbook gate is TotalTime < 500 ms. QP-I's `scripts/adb-smoke.sh` is the vehicle once it lands; blocked upstream by Q3-F5 (no release APK in CI yet). **Never profile a debuggable APK** (debug builds run 3–5× slower) — measure against the release APK.
5. **Pack 8 §8.3 — `dumpsys gfxinfo` / `meminfo` (jank + RAM).** No measurement exists. Device: `dumpsys gfxinfo … framestats` (janky frames < 5%, p95 < 16 ms) and `dumpsys meminfo` — the check for the 4 GB LMK rule (~600–900 MB RSS) and morning Compose m3. No plan owns the `dumpsys` half.
6. **Pack 8 §8.1/§8.2 — Baseline Profile measurement.** No `baseline-prof.txt` exists; no Macrobenchmark setup (notes Pack 8 gap: Macrobenchmark named, no walkthrough). Device/CI: generate `baseline-prof.txt` via Macrobenchmark and measure cold-start improvement — do not adopt the handbook's unsourced "20–40%" / "30%+" ranges as targets. No KP/QP plan owns this.
7. **Pack 6 §6.2 / Pack 3 §3.3 — 16 KB ELF alignment of shipped `.so` files.** No AARs, no SDK, no `llvm-readelf` on this VM (K3-7, KP-H). Only in-repo evidence is the `libs.versions.toml` header comment claiming 3500400's 64-bit `libsqliteX.so` is 16 KB-aligned; Filament's `libfilament-jni.so` has no in-repo evidence at all. Glenn's machine / CI: run `llvm-readelf -l` over the NGA + Filament AAR `.so` files; add the AGP 16 KB alignment lint gate (KP-H).
8. **Pack 5 §5.1 / Pack 2 §2.3 — Spoke journal-mode / busy-timeout / cache-size reality under the NGA factory.** Code-verified absent (0 `setJournalMode` hits; NGA factory only forwards `setWriteAheadLoggingEnabled`, which Room never invokes without `setJournalMode(WAL)`). The *runtime* `PRAGMA journal_mode` on a real device is still SUSPECTED (spec §4 item 4). Device check only.
9. **Pack 9 §9.1/§9.4 — Instrumented suite on device (13 files) + coverage baseline.** No device run on `804b345` exists (QA audit known-unknown 4). Device: `spoke_kt/scripts/device-test.ps1` (`-Serial 7040016025040287` if both phones attached), full instrumented suite or `-Filter com.pathfindergod.spoke.ui.pit.PitMaterialSmokeTest`. Coverage baseline is unmeasured in CI (Q3-F2, QP-E ratchet-only; needs Glenn's D2).
10. **Pack 4 §4.3 / Pack 6 §6.4 — Real-device LAN auth flow + release-mode TLS smoke.** Unverifiable here by construction (needs a phone on the LAN + a hub with a cert). Spec §1 (S1, Glenn's call) and §4 items 5, 7. `adb reverse tcp:11450 tcp:11450` is documented only in test KDoc; no `adb reverse` in production code or scripts.
11. **Pack 7 §7.1 — LFS rules-asset materialization (S2).** Worktree asset is still the 132-byte LFS pointer (`oid sha256:8e8a966c…`, size 9698327); `git lfs` is not installed on this VM. Glenn's laptop: `git lfs install && git lfs pull`, confirm the file starts `1f 8b` (spec §3). Blocks any Rules-tab device verification, including Pack 9's Rules-DB migration checks.
12. **Pack 8 §8.3 — Thermal-throttle behaviour.** `PowerManager.addThermalStatusListener` has no in-repo subject and no measurement; scaling down LLM threads / GPU FPS at `THERMAL_STATUS_MODERATE` is unobservable from this VM. Device-only, once a release build exists.
13. **PR-C #58 content (M1+N7 WAL work).** Still blocked on the execution-risk flag (spec §12). Any verification of the WAL connect helper, `VACUUM INTO` exports, or its 674-test suite claim requires Glenn's explicit go-ahead. Do not treat PR-C as assessed in any downstream report. (QA audit D6; this track did not touch it.)

---

## 11. Scope notes

- **What was not assessed:** the hub (Pack 4 hub-side rules flagged in §6, not filed); Packs 1–3 except for the changelog deltas in §5; CI on PR #71's new head `5509b5a` (not checked — the fix is verified on the remote; the CI outcome is a merge-loop question, not an audit question); PR-C #58's branch content (blocked — §10 item 13); PR #60's branch (docs/handbooks — not needed).
- **Stale items the tracks did not re-derive:** QA C1 (main CI green at `804b345`, not red), C4 (PR #71 fix real at `5509b5a`), C7 (Kotlin audit's "97 unit + 37 instrumented" counts stale — actual 265/54); geo C-C1 (Pathfinder merges use merge commits, not squash); Docker C12 (W1/W2 fixed by PR-A #56).
- **Tracks:** N1 Pack 4 Networking, N2 Pack 5 Lifecycle/Process Death, N3 Pack 6 FGS/Notifications/Doze, N4 Pack 7 Storage/SAF/DataStore, N5 Pack 8 Performance/StrictMode/Baseline Profiles, N6 Pack 9 Testing (spoke only), N7 Dedupe + corrections. All read-only; worktree removed after the audit; main clone untouched.
- **Files:** this report; earlier audits (`pathfinder-god-adversarial-audit-2026-12-04.md`, `pathfinder-god-kotlin-android-audit-2026-12-04.md`, `pathfinder-god-docker-devops-audit-2026-12-04.md`, `pathfinder-god-geo-cicd-audit-2026-12-04.md`, `pathfinder-god-qa-audit-2026-12-04.md`); reconciliation spec (`pathfinder-god-reconciliation-spec-2026-12-04.md`) — all under `~/workspace/your_files/`.
