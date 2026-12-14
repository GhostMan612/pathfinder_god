# Pathfinder God — Android Security Hardening Audit (audit #17)

- **Repo:** GhostMan612/pathfinder_god
- **Baseline:** main `804b345f0b6c13c5fc0bc747cc0e1737a88d2af1` ("Merge pull request #56"), verified by `git fetch origin --prune` + rev-parse before starting. Main CI fully green at this head (all 7 jobs, verified earlier).
- **Lens:** Android Security Hardening 10-pack master handbook (notes `~/workspace/research_notes/android-sec-master-handbook-notes.md`, 1,914 lines; source PDF in-repo on branch `docs/handbooks-android-sec-10pack-2026-12-04`, draft PR #82, head `d7a006e`, awaiting Glenn's merge).
- **Date:** 5 December 2026 (tracks run 01:13–07:19 UTC; synthesis ~07:30 UTC).
- **Method:** read-only. Five parallel tracks (AS1–AS5) reading a pristine detached worktree (`~/workspace/pfg-andsec-audit-worktree`, detached at 804b345). No edits, commits, pushes, or PRs. Hub suite NOT run (execution-risk hold stands — running it needs Glenn's go-ahead). Spoke builds/tests cannot run from this VM (no Android SDK). Device-dependent claims are labelled SUSPECTED.
- **Scope:** spoke first, hub second. Spoke manifest, network_security_config, OkHttp client, deep-link/pairing surface, PendingIntents, FileProvider, R8/release gate, token storage; hub auth surface only (`get_current_user` vs `websocket_authorized`). Hub Python app logic, spoke Kotlin app logic beyond its security surface, and the sqlite-vec/RRF spine were NOT re-audited. IndiOSINT / LexiForge / Tagger findings in the notes are NOT Pathfinder findings — every claim below was verified against THIS repo's code.
- **Dedupe base:** sixteen earlier audits were assigned for dedupe. Only fifteen report files existed in `~/workspace/your_files/` at check time (~07:18 UTC) and still at synthesis time — the Testing/QA audit (#16) report file (`pathfinder-god-testing-qa-audit-2026-12-04.md`) was absent, so no TQ-A plan could be deduped against; re-verify before citing TQ plans.

## Verdict: NOT RECONCILED — no green light

**0 blockers, 1 NEW major, 15 NEW minors.**

The headline is a correction to what the last three audits believed about the hub's auth split, plus a clean bill for most of the spoke's security surface. The spoke's TLS, vault, manifest, and export discipline are largely real controls, not theatre — pinning is strict, the Keystore vault is AES-256-GCM, the release network config denies cleartext except to the emulator host, and there are no hardcoded secrets anywhere. The one major is on the hub: the "authenticated REST vs keyless WebSocket" split the Kotlin audit (K4-M3) and the Python API audit (PA-M1/PA-M2) described is wrong in shape. Only the campaign/homebrew slice of REST is authenticated at all. The entire generative REST surface — `/ask`, most of `/generate/*`, `/loot`, `/maps/generate`, `/encounter/generate`, `/combat/*` (including a state-writing endpoint), `/rules/search` + `/missed`, `/voice/transcribe` + `/speak` — is unauthenticated **even with a key configured**, on a hub that binds `0.0.0.0:8000` by default with both ports LAN-published (D-F4). Any LAN host can burn LLM/TTS compute and write combat-scene state with no credential. That is the major. Everything else new is minor-grade: a debug network config that opens cleartext globally, a hostname verifier that is unconditionally disabled (mitigated by pinning), a JWT path that 500s instead of 401ing on a default hub, an API key accepted as a URL query parameter, a health endpoint leaking filesystem paths, and the expected absences (no FLAG_SECURE, no tapjacking defence, no biometric/StrongBox binding on the vault key).

## Counts (deduplicated)

| Severity | New in this audit | Cited, not counted (owned elsewhere) |
|---|---|---|
| Blocker | 0 | 0 |
| Major | 1 (AS-M1) | S1, K4-M3 (spoke half), D-F4, PA-M1/PA-M2, GR-M1, GR-M2, K1 16 KB, K2 |
| Minor | 15 (AS-m1–AS-m8, AS2-1–AS2-3, AS3-N1–AS3-N2, AS4-1–AS4-2) | AS3-N3 = AS-m4 (counted once under AS1); AS4-3 = AS2-1; AS4-4 = AS3-N1 (both duplicates, counted once) |

New-minor inventory: AS-m1 `/health/detailed` leak; AS-m2 Bearer JWT → 500; AS-m3 API key as query param; AS-m4 `hostnameVerifier { _, _ -> true }`; AS-m5 no `connectionSpecs`; AS-m6 debug NSC global cleartext; AS-m7 code/manifest cleartext allowlist drift; AS-m8 duplicated WS auth predicate (note); AS2-1 no `FLAG_SECURE`; AS2-2 no tapjacking defence; AS2-3 debug-only exported test activity; AS3-N1 vault key has no user-auth binding / no StrongBox; AS3-N2 API key held as plaintext `String` in memory; AS4-1 no manifest/secret-scan CI guard; AS4-2 plain `System.loadLibrary`, no ReLinker.

## Findings

### MAJOR

#### AS-M1 — The generative REST surface is unauthenticated, even with a key configured (NEW, VERIFIED)

The auth split is not REST-vs-WebSocket. `require_auth` (via `get_current_user`) guards only `campaign.py` (33 routes), `routers/homebrew.py` (7 routes), `/generate/npc`, `/generate/world`, and `/rules/fetch`. Everything else generative is open. Verified by grepping `require_auth` / `Depends` across every router at 804b345 — `generate.py` imports `require_auth` at :21 and applies it only at :142 (`/npc`) and :211 (`/world`); `rules.py` imports it at :16 and applies it only at :79 (`/fetch`); `ask.py`, `loot.py`, `combat.py`, `maps.py`, `encounter.py`, and `voice.py` have zero `require_auth` hits.

Open routes, verified:

- `POST /ask` — `hub/app/api/ask.py:65-68` (LLM GM, no auth).
- `POST /generate/character`, `/monster`, `/boss/statblock`, `/{kind}` — `hub/app/api/generate.py:111,190,198,275` (only `/npc:139` and `/world:208` authed — inconsistent inside one router).
- `POST /loot` — `hub/app/api/loot.py:34-35`.
- `POST /maps/generate` — `hub/app/api/maps.py:147-148`.
- `POST /encounter/generate` — `hub/app/api/encounter.py:49-50`.
- `POST /combat/resolve-strike`, `/end-turn`, `/scene` (GET + POST) — `hub/app/api/combat.py:52,72,98,108`. `POST /scene` **writes campaign state unauthenticated**: `repo.set_combat_json(...)` at `combat.py:99-106`.
- `GET /rules/search` — `hub/app/api/rules.py:43-44`; `POST`/`GET /rules/missed` — `rules.py:109-110,119-120` (POST writes a log). Only `/fetch:77-79` authed.
- `POST /voice/transcribe`, `POST /voice/speak` — `hub/app/api/voice.py:360-361,407-408` (Whisper + TTS compute, open).
- Exception that proves the rule: `face.py` has its own session scheme `face_authorized` (`face.py:94-108`), enforced via `_login_redirect` (`:262,300,320`) and a direct check (`:387`) — not part of the open set.

Consequence: on the default `0.0.0.0:8000` bind (`hub/app/config.py:107-108`) with LAN-published ports (D-F4 — compose publishes `8000:8000` and Ollama `11434:11434`), any LAN host can burn LLM/TTS compute and write combat-scene state with no credential, key configured or not. K4-M3's framing describes only the campaign/homebrew slice; the Python audit's QP-B D4 (keyless intent for mutating POSTs) is the decision this finding now forces.

Qualifications: exposure requires LAN reachability — the hub is a single-user local app, and the default bind is the same `0.0.0.0` the Docker audit already filed (D-F4). This is major, not blocker: no data exfiltration path beyond compute burn and one state write, and no credential is disclosed. The fix is also decision-gated (D1): Glenn must say whether the generative surface is intentionally open on a local hub or must be gated like campaign/homebrew. Do not build AS-A until D1 is answered.

Supporting detail, verified: `get_current_user` (`hub/app/api/security.py:183-224`) — no key + no credentials → 401 "Invalid authentication credentials" (+ `WWW-Authenticate: Bearer`); key present but no `api_key_sha256` configured → 401 "API-key authentication is not configured"; wrong key → 403. `websocket_authorized` (`security.py:51-70`) — returns `True` when no key is configured (keyless pass); when configured accepts `X-API-Key` header, Bearer, or `api_key` query param. The hub half of K4-M3 is therefore verified as stated, and its scope corrected: it covers only the routes that use it.

Also verified, cited not re-filed: WS `/stream` accept-before-auth + Q&A branch never calling `websocket_authorized` (`ask.py:130` accept precedes the check at `:139`; Q&A path from `~261` has no auth call) — PA-M1/PA-M2. Supporting contrast, verified: voice `/asr-stream` checks `_ws_authorized` **before** accept and closes 1008 (`voice.py:255-259`) — the correct ordering already exists in the sibling endpoint; AS-A should copy it, not invent it.

The lifespan warning understates the exposure: `hub/app/main.py:49-53` warns when binding `0.0.0.0` without `api_key_sha256` — but most routes are open with or without a key, so configuring a key does not close the hole this finding describes. Any warning text AS-A writes must say that.

### MINOR

#### AS-m1 — `GET /health/detailed` leaks host fingerprinting data with no auth (NEW, VERIFIED)

`hub/app/api/monitoring.py:258-259` — unauthenticated, returns absolute DB paths + sizes, Ollama host/model, CPU/mem/disk %, platform + Python version (`:295-330`). LAN-reachable host fingerprinting with zero credential. Health/readiness/metrics being public is defensible; `/detailed` leaking filesystem paths is not the same thing. Fix in AS-D: gate it behind `require_auth` or strip paths/sizes from the response.

#### AS-m2 — Bearer JWT on a default hub → 500, not 401 (NEW, VERIFIED)

`decode_token` → `_require_secret_key` raises `RuntimeError` when `secret_key` < 32 chars (`hub/app/api/security.py:69-72`); default `secret_key` is `""` (`hub/app/config.py`). `get_current_user` catches only `HTTPException` (`security.py:205-216`), so the `RuntimeError` propagates → 500. `config.py`'s own comment acknowledges the 500-on-Bearer shape from the earlier `AttributeError` variant; the shape persists via `RuntimeError`. JWT auth is unusable out of the box until `PFGOD_SECRET_KEY` ≥ 32 chars is set. Fix in AS-B: fail fast at startup when a JWT path is reachable with a short/absent secret, or map the error to 401.

#### AS-m3 — API key accepted as a URL query parameter (NEW, VERIFIED)

`hub/app/api/security.py:60-64` and `voice.py:197` — `api_key` query param accepted on both WS auth predicates. Credentials in URLs land in logs/proxies/history (`RequestLoggingMiddleware` logs query strings for HTTP, `security.py:313`). Fix in AS-C: header/Bearer only; update the spoke (which sends the header already) and any docs that show the query-param form.

#### AS-m4 — `hostnameVerifier { _, _ -> true }` on the hub-only OkHttp client (NEW, VERIFIED)

`spoke_kt/app/src/main/java/com/pathfindergod/spoke/data/network/HubTlsClient.kt:110` — hostname authentication fully disabled. Mitigated by two pin layers (see verified-clean C-5): `PinnedTrustManager` (`HubTlsClient.kt:37-55`) throws on empty chain or SPKI-pin mismatch, and `CertificatePinner` (`:67-82`) pins `localhost`, `127.0.0.1`, `10.0.2.2`, `*.local`, `**.local` + per-endpoint hosts. But the pin is the **sole** TLS authentication — no chain validation, expiry, or hostname check anywhere — and `OkHttpTlsCompat.java:17-27` installs a pass-through chain cleaner so self-signed certs reach the pin check uncleaned. Asymmetry that matters: `CertificatePinner` has no entry for a LAN-IP host (`192.168.x.x`), so for real-device HTTPS only `PinnedTrustManager` stands — and it checks the pin, never the hostname. A cert for any host with the same key passes. AS3-N3 is this same finding from the AS3 track — counted once here, AS1-owned. Fix in AS-E: restore a hostname check for non-IP hosts and/or add a per-endpoint LAN-IP pin entry; document pin-only auth as the deliberate posture if kept.

#### AS-m5 — No `connectionSpecs` on the OkHttp client (NEW, VERIFIED)

Exactly two production builder sites: `HubTlsClient.kt:96` (`OkHttpClient.Builder`) and `HubApiFactory.kt:74` (`Retrofit.Builder`). No other HTTP client in main source (no `HttpLoggingInterceptor` / `HttpURLConnection` / Ktor / Coil / Volley anywhere; `logging-interceptor` dep absent — `build.gradle.kts:89` declares only `libs.okhttp` 4.12.0). No `connectionSpecs` anywhere, so OkHttp 4.12 defaults apply (MODERN_TLS + COMPATIBLE_TLS + CLEARTEXT) — no TLS-version/cipher floor in code; TLS 1.0/1.1-era suites are negotiable if the server offers them. Mitigated by pinning + LAN-only; the server-side TLS floor is SUSPECTED (needs a laptop run, not verified). Fix in AS-E: explicit `ConnectionSpec.MODERN_TLS` (plus `CLEARTEXT` only where the NSC already permits it).

#### AS-m6 — Debug network security config opens cleartext globally (NEW, VERIFIED)

`spoke_kt/app/src/debug/res/xml/network_security_config.xml:3` — `<base-config cleartextTrafficPermitted="true"/>` with no domain scoping. Any debug APK on a real network sends all hub traffic in cleartext to any host the user types (API-key attachment is still gated by code — `HubTransportSecurity.kt` — but non-auth traffic is not). The release config is clean (see below). Fix in AS-F: scope the debug config to `10.0.2.2` + `127.0.0.1` + LAN hosts used for testing, matching the release shape.

#### AS-m7 — Code/manifest cleartext allowlist drift: loopback permitted in code, blocked by the release NSC (NEW, VERIFIED)

`HubTransportSecurity.kt:26` treats `http://localhost` and `http://127.0.0.1` as cleartext-permitted (and key-eligible), but the release NSC permits cleartext **only** to `10.0.2.2` (`spoke_kt/app/src/main/res/xml/network_security_config.xml:3-6`). The loopback / `adb reverse` workflow the code assumes works is blocked by the manifest in release builds; it only works in debug (where the debug NSC opens everything). Fix in AS-E, gated on decision D5: either add a `127.0.0.1` domain-config to the release NSC (adopting loopback as a real workflow) or remove loopback from the code allowlist (LAN-IP-only posture). Do not silently pick one — the two halves of the codebase currently disagree, and the choice is Glenn's.

#### AS-m8 — WS auth predicate duplicated in two places (NOTE, VERIFIED)

`hub/app/api/security.py:51-70` (`websocket_authorized`) vs `hub/app/api/voice.py:182-202` (`_ws_authorized`) — the same predicate copied, drift risk (the query-param acceptance in AS-m3 lives in both copies). Fix in AS-K: one canonical predicate in `security.py`, imported by `voice.py`. Small, safe, do-first.

#### AS2-1 — No `FLAG_SECURE` anywhere in the spoke (NEW, VERIFIED)

Zero hits for `FLAG_SECURE` in spoke main. Screenshots / recents can capture character sheets, GM conversation, and vault screens. Fix in AS-G: set `FLAG_SECURE` on the sensitive activities (character/GM/vault); verify on device that recents thumbnails go blank (D-3).

#### AS2-2 — No tapjacking defence anywhere in the spoke (NEW, VERIFIED)

Zero hits for `setHideOverlayWindows` / `filterTouchesWhenObscured` in spoke main. Pack 6 §6.2 is entirely new work here; no plan owns it yet. Fix in AS-G: `filterTouchesWhenObscured` on the sensitive action surfaces (or `setHideOverlayWindows` where the whole window must be protected); device behaviour unverified (D-3).

#### AS2-3 — Debug-only exported test activity (NEW, VERIFIED)

`ComposeTestActivity` is `exported="true"` in `spoke_kt/app/src/debug/AndroidManifest.xml:21` — a bare `ComponentActivity()` subclass, no `setContent`, no data. Debug-only, so minor, but an exported component with no purpose is still an exported component. Fix in AS-J: `exported="false"` or remove it from the debug manifest.

#### AS3-N1 — Vault Keystore key has no user-authentication binding and no StrongBox request (NEW, VERIFIED — design call, not defect)

`SpokeCredentialVault.kt:60-66` — no `setUserAuthenticationRequired`, no StrongBox flag, no biometric invalidation. A device-unlock-level key: anyone holding the unlocked device can use it. Whether that is acceptable is Glenn's call (D4); the device behaviour (StrongBox availability on Moto G / BLU, key survival across updates, CORRUPT-state recovery) is SUSPECTED. Fix in AS-H only after D4.

#### AS3-N2 — API key held as plaintext `String` in memory for process lifetime (NEW, VERIFIED)

`SpokeCredentialVault.kt:104-105` — `@Volatile cachedPayload` holds the key as a plaintext `String`; no `CharArray` / zeroing anywhere in the spoke. Memory-dump exposure only; no evidence of a leak path (no token in logs — verified). Fix in AS-H: `CharArray` + explicit zeroing on eviction, or document the String cache as accepted.

#### AS4-1 — No manifest guard, secret scan, or release-artifact gate in CI (NEW, VERIFIED)

Repo-wide grep for `apksigner|aapt2|gitleaks|trufflehog|secret scan`: 0 hits. CI security shape is absence: no manifest guard, no secret scan, no Android lint job — only hub ruff at `ci.yml:100-118`; no `apksigner`/`aapt2`; no release build step — only `assembleDebug` + `assembleDebugAndroidTest`. MINOR because no release lane exists yet — sequenced after GR-M1/QP-I (and gated on Gradle D3). The one assertion needing a decision is the `10.0.2.2` cleartext exception in `network_security_config.xml:4-6` (emulator-host loopback only, unreachable from a physical device) — a manifest guard must encode it, not flag it. Fix in AS-I: manifest-guard + `apksigner verify` + secret-scan steps, draft-from-here (workflow files are token-blocked; Glenn applies via browser).

#### AS4-2 — Plain `System.loadLibrary` with no ReLinker (NEW, VERIFIED)

Exactly one `loadLibrary` repo-wide: `NgaSQLiteFactory.kt:27` (`"sqliteX"`); ReLinker 0 hits. A corrupt/partial native-lib install fails loudly at load instead of being repaired. Minor; evaluate ReLinker (or document the single load site as accepted) in AS-I.

## Corrections

### Corrections to earlier audits and to the notes (AS5, verified by the dedupe track)

- **A1 — "Global cleartext ban" framing.** The IndiOSINT audit's OkHttp qualifier STANDS over the handbook's framing: `cleartextTrafficPermitted="false"` governs the platform stack, not OkHttp clients built without a hardened spec. Pathfinder consequence (AS5 spot-check): the spoke's OkHttp client has zero `connectionSpecs` / `MODERN_TLS` hits and the manifest has no `usesCleartextTraffic` attribute at all — the spoke's cleartext control is code-level (`HubTransportSecurity.isCleartextPermitted`, `HubEndpoint.isStreamPermitted`), not the config. AS-m5 and AS-m7 are the live forms of this.
- **A2 — Pack 5's `finally { passphraseBytes.fill(0) }` IS the bug, not the fix** (IndiOSINT SEC-H3 — Room opens connections lazily, `SupportFactory` retains the passphrase; wiping keys every database with 32 zero bytes, silently and undetectably). Template 1 (§10.7) inherits the same clause — strip it before pasting. Pathfinder scope: guard only (no SQLCipher / no `SupportFactory` here — verified zero hits).
- **A3 — Pack 7's 16 KB flag matches the Gradle book exactly.** Gradle C2 governs wording: "NDK r27 (with the flag) or NDK r28+ (default)", pass the flag explicitly on r28 too until a readelf gate proves the default. For the spoke this changes the gate, not the build.
- **A4 — Pack 9's "Zero mawk Traps" Python guard vs the Gradle book's `strtonum()` trap** (gawk extension; ubuntu-latest ships mawk; fixed form lives in GR-D). The book's script checks only `lib/arm64-v8a/*.so`, but the spoke ships all four ABIs + universal APK — the gate must readelf every `.so`, scoped to 64-bit ABIs per GR-m16.
- **A5 — Template B / Golden Rule 4 overstate the `src/debug/` shape.** A TLS-wrapped LAN hub (pinned local CA) is equally compliant in `src/main/` and is the better fit where the LAN feature must ship in release. Pathfinder is the case in point (S1 — the LAN hub must work in release; pushing it into `src/debug/` would break the release feature).
- **A6 — Pack 9's CI template has the same two gaps as the Gradle book's Pack 9 workflow** (no `paths:`, no `concurrency:`) — owned by DP-D/GP-B.
- **A7 — "debug-overrides is stripped in release" is loose phrasing** — it is ignored, not stripped.
- **A8 — SPKI placeholder hashes are not pins; the public-pin snippet does not apply to a local LAN hub** (needs pinned local CA `@raw/lan_ca` or mTLS). The spoke's real pin is enforced by `PinnedTrustManager` (Kotlin audit verified-clean), but K3-6 records `CertificatePinner` has no entry for raw LAN-IP hosts — defence-in-depth gap, owned by KP-E.
- **A9 — Argon2id needs a library on Android — N/A for Pathfinder** (no passwords exist in the hub at all, Python C5).
- **A10 — Pack 4 Play Integrity + key attestation demand a server-side verifier Glenn's apps don't have** — new-scope-with-a-backend-decision, not a drop-in control (offline-first).
- **A11 — Pack 8 calls it a "Mutex" but the snippet uses `synchronized(lock)`** — correct, not a bug (`Authenticator.authenticate` is a synchronous blocking API).
- **A12 — The 20-row decoder is a strict superset** — unlike the Graphics 10-pack regression.
- **A13 — Pack 5's SQLCipher description omits the KDF** (PBKDF2-HMAC-SHA512 / iteration count — pin at build time).
- **A14 — Pack 6 §6.1 regex splits mid-character-class in extraction** — joined form `^[A-Za-z0-9_-]{1,32}$` is correct.
- **A15 — Pack 4's snippet references `hasStrongBox` without defining it** (supply via `packageManager.hasSystemFeature(FEATURE_STRONGBOX_KEYSTORE)`); `setUserAuthenticationParameters(0, …)` means per-use authentication, not per-session.

### Corrections to the notes' "Pathfinder spoke + hub" section (AS5, verified)

- **E-1 — Pack 2 LAN-hit claim is conflated (wrong port, wrong hop).** Ollama on 11450 is hub→Ollama loopback only (`hub/app/config.py:49` `ollama_host = "http://127.0.0.1:11450"`; zero 11450 hits in spoke main). The spoke never talks to Ollama. The spoke's LAN hop is spoke→hub on port 8000 (`HubEndpoint.kt:13` `DEFAULT_BASE_URL = "http://10.0.2.2:8000"`). The cleartext-LAN finding is real (S1), but its port is 8000 and its hop is spoke→hub, not Ollama 11450. Correct phrasing: spoke→hub LAN cleartext on :8000 (S1); hub→Ollama loopback on :11450 is not a LAN hop. AS1 independently verified this correction.
- **E-2 — Pack 8 Authenticator claim is wrong as a description of existing state.** Zero `Authenticator` hits in spoke main; no token-refresh flow exists anywhere in the spoke (static X-API-Key via `ApiKeyInterceptor`, vault-stored). Hub-side refresh tokens exist as code (`security.py:93` `create_refresh_token`, 7-day expiry) but are never issued (Python PA-m8, latent) and jti revocation is absent. Decoder row 19 (parallel-401 refresh race) has NO live surface on either side — new-work-if-a-refresh-flow-is-ever-built, not an existing spoke-side half.
- **E-3 — Pack 9 hub-CI claim is VERIFIED correct** (all 16 `uses:` in `ci.yml` tag-pinned + 1 in `chain-eval.yaml:26`; `pip install -r requirements.txt` + unpinned test deps at `ci.yml:91-93,113-115`; no `uv.lock`; owned by DP-D / GC-B; decision still Glenn's — geo D5).
- **E-4 — Pack 6 deep-link / App Links row overstates the surface.** Deep links are internal Navigation deep links with custom scheme `pathfindergod://` (`NavigationItem.kt:35,47`; `NavigationGraph.kt:63-221`); no manifest intent-filter carries the scheme, no `autoVerify`, no `assetlinks.json`. There is no verified App Links surface to harden — applicable Pack 6 rows are the Intent Redirection guard (never forward nested Intents; no evidence of forwarding — unverified, not filed) and tapjacking (D-3, zero hits, new work).
- **E-5 — Pack 3 "FLAG_IMMUTABLE for GM-session PendingIntents/alarms" has no surface.** Zero `PendingIntent` and zero `FLAG_IMMUTABLE`/`FLAG_MUTABLE` hits in spoke main; the spoke has no PendingIntents at all (no alarms; FGS notification path uses no PendingIntent). Decoder row 12's `FLAG_IMMUTABLE` half is vacuous here; only the `allowBackup="false"` half applies (verified clean, C-2).
- **E-6 — Pack 1 "pairing-derived secret replaces the static bearer (SEC-H2 pattern from IndiOSINT)" is mis-framed for Pathfinder.** The spoke has no static bearer literal (auth is X-API-Key from the Keystore vault); the hub's bearer concept does not exist here. The live Pathfinder auth gap is K4-M3 (keyless-hub 401) / S1 (LAN auth), owned by KP-A / Glenn's call — not a "replace the static bearer" fix. The SEC-H2 label should not be carried as a Pathfinder finding.
- **E-7 — Decoder-row mapping over-claims rows 2 and 8.** Row 2 (reversible pairing code): no live surface (Base64 uses are PNG decodes, vault is Keystore AES-256-GCM, C-6). Row 8 (TrustAll/hostname bypass): mitigated-by-design via `PinnedTrustManager` (C-5). Row 19: no surface at all (E-2). The rows that genuinely bite are 7 (cleartext LAN, S1), 9 (OkHttp log redaction — no logging interceptor exists in the spoke at all, so the row is a posture check, not a leak), 16 (tapjacking, D-3, new work), and 20 (SHA pins + apksigner + manifest gate, owned by GC-B/QP-I/GR-E).

### Corrections from AS1's own verification

- **11450 is not the spoke→hub port** (task expectation corrected): spoke→hub default is `http://10.0.2.2:8000`; 11450 is hub→Ollama only. Every "LAN Ollama" phrasing in the task brief and notes should read "LAN hub on :8000".
- **`adb reverse` is NOT the documented workflow.** AGENTS.md says emulator → `10.0.2.2`, real device → LAN IP; "adb reverse" appears only in androidTest comments (`TestHubUrlTest.kt:60`, `LanHubSmokeTest.kt:20`). The task's "already the spoke's workflow" expectation was wrong; AS-m7 is the live consequence (code assumes loopback works, release NSC blocks it).
- **The hub's `/health` vs `/ready` shape:** the Python audit's PA-m15 prescription (rename to `/healthz` + `/readyz`) is wrong for this codebase — Docker C3 governs (adopt `/health` vs `/ready`). AS-m1 is filed against the existing `/health/detailed` route, not a renamed one.

### Already covered — cited, do not re-plan (AS5 mapping)

S1 (no PR — Glenn's call; recon spec §1); K4-M3 → KP-A; PA-M1/PA-M2 → PA-A (note: the spoke has NO Authenticator at all — zero hits); PA-M6 → PA-C; GR-M1/GR-M2/GR-E → GR-E (gated on Gradle D3) / GR-D; QP-I → QP-I (Pack 9 §9.3 adds `aapt2 dump xmltree` + `apksigner verify`; QP-I's ADB smoke script shape is NOT in the book); GC-A/GC-B → GC-A (draft-from-here) / GC-B (gated on Git D1); WP-E → WP-E (signing route still open, Windows D1 / Gradle D6); MP-M3 → MP-D (nothing from the Android Sec book). Further already-owned: K1 16 KB → KP-H (+ GR-D); K2 → KP-H + QP-I; K4-M4 no pin UI → KP-A; K3-6 CertificatePinner LAN-IP gap → KP-E; PA-M8 → PA-E (spoke header sending is K10-C, not PA-E); PA-M9 → PA-F; M4 → no PR, recon spec §10 (SQL audit SQ-F is the Pack 8 spec for it, incl. the trigger/view re-creation step the book omits); M1+N7 → PR-C #58, BLOCKED; `/ready` 503 → PR-M #70 + QP-B; chain-eval D-F12 → DP-D + spec §7 (NOT PR #69); docker-build not gated on hub-lint → DP-D; S1 doc fix → unowned (QA C6).

## Verified clean under the Android Security lens

- **C-1 — Hub JWT / CORS / security headers** (`hub/app/api/security.py:30` HS256, `:108` `jwt.decode` with explicit allowlist, `:48` `compare_digest`, `:270` `SecurityHeadersMiddleware`; `hub/app/main.py:73` middleware outermost, `:106-125` CORS pinned origins with `allow_credentials=False`). Qualifications: auth rate limiter is dead code (PA-m9); "SQLAlchemy select()" phrasing in the notes is wrong — zero SQLAlchemy in `hub/app/` (parameterised sqlite3).
- **C-2 — `allowBackup="false"` + extraction rules** (`AndroidManifest.xml:29-31`, `tools:replace` at :25). Adjacent gap (not a re-file): NO `usesCleartextTraffic="false"` attribute in the manifest — the Pack 3 belt-and-braces row is open, same as LexiForge's verified gap.
- **C-3 — Network-security config strict in main** (base-config `cleartextTrafficPermitted="false"` with a single `10.0.2.2` domain exception; Kotlin audit verified-clean three-way enforcement). Caveat per A1: governs the platform stack, not OkHttp.
- **C-4 — Exported-component discipline** (exactly one `exported="true"`: MainActivity MAIN/LAUNCHER `:34-44`; `HubForegroundService` `exported=false` `:45-47`; FileProvider `exported=false` `:52`; `file_paths.xml` only `cache-path exports/`; latent only GR-M4).
- **C-5 — No TrustAll / hostname bypass as a live hole.** `HubTlsClient.kt:110` `.hostnameVerifier { _, _ -> true }` BUT the compensating control is verified present: `PinnedTrustManager` enforces the SPKI pin on every chain — decoder row 8 mitigated-by-design, not an open finding. Do not file it as a bypass; AS-m4 is the pin-only-auth residual, not a TrustAll.
- **C-6 — Vault secrets Keystore AES-256-GCM, no hardcoded passphrase** (morning audit verified-clean; `ApiKeyInterceptor.kt:19-30` strips a pre-set header when unauthorised; Base64 uses in the spoke are PNG decodes — `ExportService.kt:68`, `MapImageDecoder.kt:23` — not reversible codes; decoder row 2 has no live surface).
- **C-7 — CI honesty** (zero `continue-on-error`, zero `|| true`, script injection clean, no secrets/build output tracked; the gap is absence of gates, owned by QP-I/QP-E).
- **C-8 — Chain-MCP path jail + stdout purity** (`tools/chain-mcp/server.py:69-76` `resolve_inside` rejects absolute paths, resolves symlinks before containment; sole `print()` goes to stderr `:40`; only stdout writes are the two protocol writes; no Pathfinder leak-scan gate exists — QA C9).
- **C-9 — 16 KB ELF at AAR level** (Gradle G3: Filament `libfilament-jni.so` + `libfilamat-jni.so` 0x4000 on all four ABIs; NGA `libsqliteX.so` 0x4000 on 64-bit, 0x1000 on 32-bit exempt — gate must scope to 64-bit, GR-m16; APK/zipalign half never verified — owned by GR-D/KP-H).
- **C-10 — No first-party native code / no JNI surface** (no `jniLibs/`, no `externalNativeBuild`, no `src/main/cpp/`; only `loadLibrary` is NGA sqliteX, `NgaSQLiteFactory.kt:26-28`).
- **Spoke token storage (AS3, verified):** Keystore AES-256-GCM vault (`SpokeCredentialVault.kt:49-73`, alias `spoke_hub_credentials_v1`, 256-bit; AES/GCM/NoPadding, 128-bit tag, 12-byte fresh IV prepended `:311-317`; file `filesDir/security/spoke_vault.enc` with `.bak` rotation + `fd.sync()` `:370-372`; payload JSON `{hubUrl, apiKey, certificatePin}`). `EncryptedSharedPreferences` 0 hits; DataStore 0 hits; plaintext SharedPreferences holds only hub URL + UI toggles + campaign id (`AppPreferences.kt:14-15,:133-142`); Room has no token fields; no token in logs. `HubTransportSecurity.kt:29-33` withholds the key unless https/wss or loopback; `ApiKeyInterceptor.kt:22-27` strips a pre-existing `X-API-Key` when unauthorised; UI masks the key as `••••••••••••` (`SettingsScreen.kt:180-184`), `password=true` input (`:224`).
- **Single-flight Authenticator (AS3, verified):** CLEAN by absence — 0 hits for `Authenticator` / `priorResponseCount` in spoke main; no token-refresh path at all (0 hits `refresh_token` / `access_token` / `jwt` / `Bearer`); 401/403 fail-closed surfacing only (`HubWebSocketClient.kt:158-162,:238-242`; `CharacterRepository.kt:433,:705`). Parallel-401 multiple-refresh cannot happen — there is nothing to refresh.
- **Hardcoded secrets (AS3, verified):** CLEAN — 0 `sk-` literals, 0 `Bearer` literals, only header name `API_KEY_HEADER = "X-API-Key"` (`ApiKeyInterceptor.kt:40`); hub `config.py:124` `secret_key ""` and `:126` `api_key_sha256 ""` (empty = auth disabled); `security.py:76-79` refuses secrets < 32 chars; C5 confirmed (HS256 `:30`, `jwt.encode` `:90/:99`, `jwt.decode` `:108`, `compare_digest` `:48`, `generate_api_key` `token_urlsafe(32)` `:38`, `hash_api_key` SHA-256 `:43`; logs only the first 8 chars of a key `:204`). `HUB_CERT_PIN` at `HubTlsClient.kt:28` is a public SPKI pin, not a secret.
- **`MessageDigest.isEqual` (AS3, verified):** spoke 0 hits; only `MessageDigest` use is `CharacterRepository.kt:217` (SHA-256 over sync idempotency payload, no secret compared).
- **`SecureRandom` (AS3, verified):** sole spoke-main use is `HubTlsClient.kt:63` (TLS); no GM-session/pairing token concept exists (0 hits `pairing` / `pair_code` / `session_token` / `gm_session`); `UUID.randomUUID()` entity IDs only; `kotlin.random.Random` gameplay/cosmetic only (`DiceEngine.kt:77,214`; `AudioService.kt:39`; `FilamentPit.kt:201`). Password hashing: 0 hits Argon2id/PBKDF2/BCrypt; no password concept on the spoke.
- **Exported surface / IPC (AS2, verified):** `MainActivity` launcher-only; `HubForegroundService` + FileProvider `exported=false`; PendingIntents 0 hits; FileProvider narrow (single `<cache-path name="exports" path="exports/" />`); canonical-path guard in `ExportService.kt:72` (checked before write at :73) + filename sanitisation at :54-58; no ZIP extractor in the spoke (only `GZIPInputStream` on the bundled asset in `DatabaseAssetManager.kt:37`, fixed paths); deep links internal-only (no VIEW/BROWSABLE filter, no `autoVerify`, no `assetlinks.json`, no `handleDeepLink`, MainActivity has no `onNewIntent`; `pathfindergod://` scheme in `NavigationItem.kt:35` with exact route templates; 13 `navDeepLink` registrations unreachable from outside); exact hub-URL validation in `HubEndpoint.kt` (`normalize` :13-42, `isStreamPermitted` :61-77; release `ws://` only for emulator `10.0.2.2`, `wss://` any host by design); no `taskAffinity`; launchMode `singleTop` only.
- **Spoke TLS posture (AS1, verified):** manifest permissions minimal (`INTERNET`, `ACCESS_NETWORK_STATE`, `FOREGROUND_SERVICE`, `FOREGROUND_SERVICE_DATA_SYNC`, `POST_NOTIFICATIONS`, `VIBRATE` — no location/Bluetooth/nearby); no logging interceptor; pinning strict (not TrustAll); `ApiKeyInterceptor` strips keys when not permitted; release NSC `10.0.2.2`-only cleartext; Settings/service WS gates (`SettingsScreen.kt:266-274` blocks `10.0.2.2` on physical devices and blocks http non-emulator URLs in non-debuggable builds; `HubForegroundService.kt:108` drops non-permitted streams on `START_STICKY` restore); CORS pinned + security headers present (C-1).
- **Hub network surface (AS1, verified):** `SecurityHeadersMiddleware` at `hub/app/main.py:73`, class at `hub/app/api/security.py:270-294` (nosniff, DENY, XSS, referrer, permissions-policy, CSP). CORS pinned at `main.py:106-122`: origins `localhost:8000`, `127.0.0.1:8000`, `10.0.2.2:8000` + real bind host; `allow_credentials=False`; methods GET/POST/OPTIONS; headers `Content-Type` / `X-API-Key` / `Authorization`. Matches Python API audit C5.
- **Pack 4/5 scope (AS4, verified):** 0 hits `BiometricPrompt` / `BIOMETRIC_STRONG` / `CryptoObject` / StrongBox; no `USE_BIOMETRIC` permission (manifest permissions :5-10 as above); Play Integrity / attestation 0 hits (only `isDatabaseIntegrityOk`, unrelated). SQLCipher / `SupportFactory` 0 hits; Room DBs are plaintext, verified (`AppDatabase.kt:191-197`, `Room.databaseBuilder "pathfinder_spoke.db"`, NGA factory, no passphrase; `RulesDatabase.kt:35-39` same pattern; `exportSchema=false`, `AppDatabase.kt:28`; migrations 1→8 exist) — factual state, do NOT propose SQLCipher without a decision; the book's `finally { passphraseBytes.fill(0) }` zeroize reproduces IndiOSINT's confirmed SEC-H3 bug (A2).
- **NDK / first-party native (AS4, verified):** zero (no `CMakeLists.txt` / `*.cpp` / `*.c` / `*.h` / `*.so` / `*.aar`, no `jniLibs` / `cpp` dirs, no `ndkVersion` / `externalNativeBuild`). Two prebuilt native runtimes ship via AAR and load at runtime: `System.loadLibrary("sqliteX")` (NGA, `mil.nga:sqlite-android:3500400`, `libs.versions.toml:67,101`; catalog comment :11-15 states 3500400 pinned because its 64-bit `libsqliteX.so` LOAD segments are 16 KB aligned — comment VERIFIED present, alignment on the assembled APK SUSPECTED) and Filament 1.76.0 (`filament-android` + `filamat-android`, `libs.versions.toml:63,97-98`; ELF-half verified passing at AAR level per GR-M2 — cite, do not re-file).
- **GR-M1 confirmed still holds verbatim** (AS4): release `buildType` is only `isMinifyEnabled = false`, `build.gradle.kts:25-29`; zero `signingConfig` / `proguard` hits repo-wide. Corroboration for GR-M2: `libs.versions.toml:14` comments NGA 3450200 "was 4 KB only and failed lint [Aligned16KB]" — lint once caught a real 16 KB issue but lint never runs in CI.
- **Manifest permissions (AS1):** no unnecessary LAN-discovery permissions — clean.

## Known-unknowns (need Glenn's laptop, device, or a CI run)

- **D-1** LAN auth / release TLS smoke on Moto G / BLU (S1, spec §1/§4).
- **D-2** Deep-link verification (custom scheme `pathfindergod://`, `NavigationItem.kt:35`, `NavigationGraph.kt:63-221`; no manifest intent-filter carries the scheme, no `autoVerify` / `assetlinks.json` — whether any external app can invoke these links, and whether in-app-only is the intended posture, is unverified).
- **D-3** Tapjacking behaviour on device (zero `setHideOverlayWindows` / `filterTouchesWhenObscured` / `FLAG_SECURE` hits in spoke main — Pack 5 §5.2 / Pack 6 §6.2 entirely new work; no plan owns it yet — AS-G is the first).
- **D-4** Release APK manifest inspection via `aapt2` (cannot run — no release APK exists in CI, K2/Q3-F5, blocked on Gradle D3; `apksigner verify`, `mapping.txt` archive, R8-strip behaviour all unknowable until a release build runs).
- **D-5** 16 KB device check (`adb shell getconf PAGE_SIZE` on Moto G 2025 / BLU B160V unknown; whether Filament `.so` loads on a 16 KB device unknown; `filamat-android` AAR's own `.so` alignment not separately evidenced in-repo — KP-H/GR-D).
- **D-6** PR-C #58 content still blocked — DO NOT fetch/diff/check out (branch `feat/wal-connect-vacuum-exports`, head `7018a25`; execution-risk flag tripped 5 Dec 2026 ~03:10 UTC; merge loop stopped at C, PRs #59–#70 not attempted after the stop; needs Glenn's explicit go-ahead).
- **D-7** PR #71 head `5509b5a` CI unchecked (orphaned-`@Composable` fix verified on the remote; merge-out-of-sequence vs wait is Glenn's call — Gradle D8 / Git D9 / SQL D6).
- **D-8** WS auth behaviour on the LAN with a key configured (Python known-unknown 3 — PA-M1/PA-M2 laptop run).
- **D-9** SSRF live reachability from `POST /rules/fetch` (Python known-unknown 4 — laptop run only; whether `fleet.py`'s `DomainLimiter` restricts target domains was not examined).
- **D-10** `am kill` process-death test, FGS 6-hour quota behaviour, StrictMode logcat, full instrumented suite on device via `spoke_kt/scripts/device-test.ps1` (13 files), coverage baseline measurement (QP-E), spoke runtime PRAGMA `journal_mode` under the NGA factory (spec §4 item 4), `git lfs pull` for the rules asset (S2 — worktree asset still the 132-byte LFS pointer), cold-start TotalTime / Perfetto traces (blocked upstream by no release APK).
- **AS1 SUSPECTED:** whether the hardcoded `HUB_CERT_PIN` matches a cert currently generated by `hub/scripts/make_hub_cert.py` (script prints the SPKI pin at `:46-53` and warns a regen invalidates old pins at `:78-80`; script not executed). Server-side TLS floor (AS-m5 mitigation) unverified.
- **AS3 SUSPECTED:** on-device Keystore behaviour (key survival across updates, StrongBox availability on Moto G/BLU, CORRUPT-state recovery path).

## Ranked implementation-PR plans (drafts only — build decision is Glenn's)

Suggested order: **AS-K + AS-F first** (small, code-only, no decisions), then **AS-A after D1**, then **AS-B + AS-C + AS-D**, then **AS-E after D5**, then **AS-G**, then **AS-H after D4**, then **AS-J**, then **AS-I after D3**. Workflow-file parts are draft-from-here — Glenn applies via browser (token cannot push workflows).

### AS-A — Authenticate the generative REST surface (AS-M1; gated on D1)

Apply `require_auth` to every route AS-M1 lists (`/ask`, `/generate/*` except the two already authed, `/loot`, `/maps/generate`, `/encounter/generate`, `/combat/*`, `/rules/search` + `/missed`, `/voice/transcribe` + `/speak`) — or, if D1 says the surface is intentionally open on a local hub, document that decision in `hub/app/api/security.py` + AGENTS.md and close AS-M1 as accepted-risk, not as fixed. Copy the voice `/asr-stream` auth-before-accept ordering for any WS touch. Update the lifespan warning (`main.py:49-53`) to state that a configured key does not close the generative surface until this lands. Verify `shared/openapi.yaml` coverage for these routes in the PR (several hub routes are absent from it today — MP-M1 pattern).
Acceptance: with a key configured, unauthenticated `POST /ask` → 401; keyless hub behaviour unchanged (or changed only as D1 directs); hub suite green; `openapi.yaml` updated.

### AS-B — Bearer JWT 500 → 401 + secret-key startup guard (AS-m2)

Fail fast at startup when a JWT path is reachable with `secret_key` < 32 chars, or map the `_require_secret_key` `RuntimeError` to 401 inside `get_current_user`. Acceptance: Bearer token on a default hub → 401, never 500; hub suite green.

### AS-C — Drop `api_key` query-param acceptance (AS-m3)

Remove the query-param branch from `websocket_authorized` (`security.py:60-64`) and `_ws_authorized` (`voice.py:197`); header/Bearer only. Update any docs showing the query-param form. Acceptance: `?api_key=` no longer authenticates on either WS predicate; spoke (header sender) unaffected; hub suite green.

### AS-D — Restrict `/health/detailed` (AS-m1)

Gate `GET /health/detailed` behind `require_auth`, or strip absolute DB paths/sizes and host resource stats from the response. Acceptance: unauthenticated `GET /health/detailed` returns 401 or a path-free payload; `/health` + `/ready` unchanged.

### AS-E — Spoke TLS hardening batch (AS-m4, AS-m5, AS-m7; gated on D5)

Explicit `ConnectionSpec.MODERN_TLS` on the OkHttp client (plus `CLEARTEXT` only where the NSC already permits it); restore a hostname check for non-IP hosts and/or add a per-endpoint LAN-IP pin entry (KP-E owns the `CertificatePinner` LAN-IP gap — coordinate, do not duplicate); reconcile the loopback allowlist with the release NSC per D5 (add a `127.0.0.1` domain-config, or remove loopback from `HubTransportSecurity.kt:26`). Document pin-only TLS auth as the deliberate posture if kept. Acceptance: TLS floor explicit in code; loopback behaviour identical in debug and release (whichever D5 picks); spoke unit tests green; CI green.

### AS-F — Scope the debug network security config (AS-m6)

Debug NSC permits cleartext to `10.0.2.2` + `127.0.0.1` (+ LAN test hosts) only — same shape as release, not global. Acceptance: debug NSC has no global `<base-config cleartextTrafficPermitted="true"/>`; emulator + LAN-device flows still work in debug.

### AS-G — `FLAG_SECURE` + tapjacking batch (AS2-1, AS2-2)

`FLAG_SECURE` on character/GM/vault activities; `filterTouchesWhenObscured` on sensitive action surfaces (or `setHideOverlayWindows` where the whole window must be protected). Device verification (D-3): recents thumbnails blank, overlay taps blocked. Acceptance: flags present in code; device check recorded by Glenn (Moto G / BLU).

### AS-H — Vault key hardening (AS3-N1, AS3-N2; gated on D4)

Per D4: `setUserAuthenticationRequired` and/or StrongBox request on the vault key (with a per-device fallback path — StrongBox availability is SUSPECTED on both test phones); `CharArray` + explicit zeroing for the in-memory key cache, or document the `String` cache as accepted. Do NOT paste the book's `finally { passphraseBytes.fill(0) }` onto any `SupportFactory` (A2 — there is none here; keep it that way). Acceptance: per D4; device check recorded.

### AS-I — Manifest / CI security gates (AS4-1, AS4-2; gated on D3)

`aapt2 dump xmltree` manifest guard (encoding the `10.0.2.2` exception as expected, not a failure) + `apksigner verify` on the release artifact + a secret-scan gate, sequenced after the release lane (GR-M1/QP-I, Gradle D3). Evaluate ReLinker for the single `System.loadLibrary("sqliteX")` site, or document it as accepted. Workflow parts are draft-from-here — full YAML in the plan, Glenn applies via browser. Acceptance: gates run in CI on the release lane; manifest guard green on the current manifest.

### AS-J — Debug manifest hygiene (AS2-3)

`ComposeTestActivity` `exported="false"` in `spoke_kt/app/src/debug/AndroidManifest.xml:21`, or remove it. Acceptance: zero `exported="true"` components outside MainActivity in any manifest variant.

### AS-K — Dedupe the WS auth predicate (AS-m8; do-first)

One canonical `websocket_authorized` in `hub/app/api/security.py`; `voice.py` imports it and deletes `_ws_authorized`. Acceptance: single definition repo-wide; hub suite green.

## Decisions needed from Glenn

- **D1 — WS/REST auth posture (carried from PA D1; tied to S1 + QP-B D4).** Is the Q&A/generative surface's unauthenticated access acceptable on a local hub, or must every generative route be gated like campaign/homebrew? Gates AS-A. (AS-M1 is the finding that forces this; the key-configured case is open either way until D1 is answered.)
- **D2 — LAN hub TLS vs LAN-trust acceptance (carried S1).** Fix shapes: pinned-TLS hub, `src/debug`-only cleartext, or adb-reverse loopback. Template B caveat (A5): a TLS-wrapped LAN hub in `src/main/` is equally compliant and is the better fit where the LAN feature must ship in release.
- **D3 — Release lane (carried GR D3).** Gates AS-I (and K2, GR-M1, GR-E, K10-J, QP-I). Central decision: amend AGENTS.md:43 or keep it.
- **D4 — Vault key user-auth / StrongBox (AS3-N1).** Biometric/StrongBox binding on the Keystore key, or accept device-unlock-level key? Device-dependent (SUSPECTED on both phones). Gates AS-H.
- **D5 — Loopback / adb-reverse workflow vs LAN-IP only (AS-m7).** Add `127.0.0.1` to the release NSC, or remove loopback from the code allowlist? Gates AS-E's drift fix.
- **D6 — PR-C #58 go-ahead (carried).** Execution-risk flag on branch `feat/wal-connect-vacuum-exports` (head `7018a25`); merge loop stopped at C. Do NOT process its content without Glenn's explicit go-ahead.
- **D7 — PR #71 merge-out-of-sequence vs wait (carried).** Head `5509b5a` (orphaned-`@Composable` fix verified on the remote); CI on it never seen.

## Process notes

- Audit worktree `~/workspace/pfg-andsec-audit-worktree` (detached at 804b345) removed after synthesis; main clone untouched and clean (verified).
- The Testing/QA audit (#16) report file was absent from `~/workspace/your_files/` at synthesis time — its plans could not be deduped against. If TQ lands with overlapping plans, its report governs the overlap; nothing here should be re-filed from it.
- No CI green is claimed for anything in this audit — no code was written, no CI run was triggered, and CI on PR #71's head `5509b5a` remains unchecked (D-7).
- Handbook source: draft PR #82 (docs/handbooks-android-sec-10pack-2026-12-04, head `d7a006e`) was not touched except by reading; it awaits Glenn's merge.
