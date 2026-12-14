# Kotlin & Android Complete 10-Pack Masterbook (Dec 2026)

Reference set handed over by Glenn, 4 Dec 2026. Keep in repo so any agent working the spoke or the hub's Android surface can read the same source.

- `kotlin_android_complete_10_pack_masterbook_6_b7lf.pdf` — Kotlin & Android Complete 10-Pack Masterbook, all 10 packs, 25 pp (Core Kotlin/Coroutines/Flow; Architecture/Room/Hilt/WorkManager; Gradle/NDK/16KB/ADB; Networking/OkHttp/Offline-First Sync; Lifecycle/Process Death/SavedState/Navigation; Foreground Services/Notifications/Doze; Scoped Storage/MediaStore/SAF/DataStore; Performance/Memory/StrictMode/Baseline Profiles; Kotlin Testing/Turbine/Migrations/Compose UI QA; Visual Gallery/Decoder/Index)

This 10-pack SUPERSEDES the 4-pack set previously on this branch (master + 4 individual pack PDFs, removed in this commit). Packs 1–3 are unchanged from the 4-pack; Packs 4–9 are new; Pack 10 is the revised gallery.

New packs that matter most here: Pack 4 Networking (spoke Ollama client — DTO/Entity split, safeApiCall, Outbox + Idempotency-Key for chronicle sync, dedicated long-timeout client), Pack 5 Lifecycle (long GM sessions), Pack 9 Testing (MockWebServer Ollama tests).

Working notes (tuned to this repo): `~/workspace/research_notes/kotlin-android-master-handbook-notes.md` (1,539 lines) on Phoenix's side, with a changelog at the top.

# Spoiler-Safe Literary RAG & Strict Grounding Guardrails Complete 10-Pack Masterbook (Dec 2026)

Reference set handed over by Glenn, 7 Dec 2026. Written for SovereignStoryWeaver (book-reader companion) and re-read for Pathfinder God — the spoiler dimension translates from "future chapters" to "unrevealed campaign content". Keep in repo so any agent working the hub's RAG recall and GM narration can read the same source.

- `spoiler_safe_literary_rag_strict_grounding_complete_10_pack_masterbook.pdf` — Spoiler-Safe Literary RAG & Strict Grounding Guardrails Complete 10-Pack Masterbook, all 10 packs, 11 pp (Position-Gated SQLite RAG Architecture; Literary Chunking & Dialogue Context; Hybrid RRF Scoring Lexical+Semantic; Strict Text-Only System Prompting; Temporal Character Entity State Ledger; Progressive Chapter Recap Engine; Inline Vocabulary Context Lookup; Conversation Memory & Turn Pruning; Grounding Verifier & Claim Audit; Anti-Spoiler Eval Harness & CI)

Packs that matter most here: Pack 1 (position-gated recall — the campaign-turn cursor already exists as `reserve_turn_num`; the gate itself does not), Pack 5 (entity state ledger — `Fact` has no `source_turn_num` today, so the ledger cannot answer "who is X as of turn N"), Pack 9 (grounding verifier — the abstention gate guards rules turns only; narration turns bypass it), Pack 3 (hybrid RRF — matches the hub's RRF k=60 exactly). The rules corpus has no spoiler dimension; the spoiler dimension lives only in campaign narrative.

Working notes (tuned to this repo): `~/workspace/research_notes/spoiler-safe-literary-rag-master-handbook-notes.md` (694 lines) on Phoenix's side.

# Expressive Neural TTS, Realtime Voice & Barge-In Complete 10-Pack Masterbook (Dec 2026)

Reference set handed over by Glenn, 7 Dec 2026. Written for SovereignStoryWeaver (ebook/comic narration) and re-read for Pathfinder God — the narration seam already exists in the hub's solo loop. Keep in repo so any agent working the hub's /voice endpoints and the spoke's audio surface can read the same source.

- `expressive_neural_tts_realtime_voice_barge_in_complete_10_pack_masterbook.pdf` — Expressive Neural TTS, Realtime Voice & Barge-In Complete 10-Pack Masterbook, all 10 packs, 11 pp (NarrationEngine Provider Abstraction; Prosody/Cadence/Emotion Tagging; Lookahead Prefetch & Gapless Queue; Realtime Voice WebSockets/WebRTC; VAD/AEC Hands-Free Barge-In; Media3/MediaSession/Lockscreen; Multi-Character Voice Casting; Audio-Text Sync & Word Highlighting; Offline Degradation/Retry/Resilience; Voice QA & Latency Benchmarks)

Packs that matter most here: Pack 1 (provider abstraction — the solo loop already splits turns into speakable narration chunks; a stable `sentenceId` on those events unlocks streaming, prefetch, rewind-to-sentence, and highlighting at once), Pack 4 (realtime voice — the hub's STT → LLM → TTS three-hop pipeline is the pack's auditable shape; its hybrid-cascade note is the argument against any future voice-to-voice swap), Pack 5 (barge-in — the spoke has no voice at all today; hold-to-talk first, always-on VAD is a Glenn privacy decision). `/voice/speak` is synchronous whole-WAV via pyttsx3 today — no streaming, no word offsets, so word highlighting is blocked on that field and sentence-level interpolation is the honest v1 tier.

Working notes (tuned to this repo): `~/workspace/research_notes/expressive-neural-tts-master-handbook-notes.md` (855 lines) on Phoenix's side.

# Adaptive Soundscapes, Generative SFX & Godot 4 Virtual Room Sync Complete 10-Pack Masterbook (Dec 2026)

Reference set handed over by Glenn, 7 Dec 2026. Written for SovereignStoryWeaver (Godot virtual reading room) and re-read for Pathfinder God — Pathfinder has no Godot by terminal decision until the 3D dungeon-world RTS phase, so Packs 6–8 are gated, not buildable, and the transferable half is the audio/mixer/LLM-Director shape. Keep in repo so any agent working the encounter stage, the spoke's audio, and the later Godot direction can read the same source.

- `adaptive_soundscapes_generative_sfx_godot4_virtual_room_complete_10_pack_masterbook.pdf` — Adaptive Soundscapes, Generative SFX & Godot 4 Virtual Room Sync Complete 10-Pack Masterbook, all 10 packs, 11 pp (Three-Bus Dynamic Audio Mixer; LLM Director & Scene Timeline; Hybrid Soundbank & Generative SFX Cache; Seamless Loops/Crossfades/Transitions; LUFS Loudness Normalization & Safety; Godot4 Android Embedding & Kotlin Bridge; Virtual Reading Room Scene State; Interactive Room Companion & Voice Orb; Asset Manifest & Procedural Fallbacks; Thermal/Battery Audio Room QA)

Packs that matter most here: Pack 2 (LLM Director — `MapScene` already carries biome, lights, and fog; the GM narration stream is the look-ahead window), Pack 4 (crossfades — `AudioService.playBgm()` ramps linearly today; the pack's equal-power cos/sin pair is a five-line drop-in), Pack 5 (LUFS — no loudness normalization anywhere in the clone, a real hearing-safety gap). Pack 3's generative-SFX tier conflicts with the lane's local-only rule; `tools/gen_audio.py` was deliberately deleted and must not be resurrected.

Working notes (tuned to this repo): `~/workspace/research_notes/adaptive-soundscapes-godot-room-master-handbook-notes.md` (656 lines) on Phoenix's side.

# Metered AI Proxy, Trial Guardrails & Audio FinOps Complete 10-Pack Masterbook (Dec 2026)

Reference set handed over by Glenn, 7 Dec 2026. Written for SovereignStoryWeaver (cloud TTS + 10-day trial + Play Billing) and re-read for Pathfinder God — Pathfinder is single-user, local-only, no accounts, no billing, no trial, no metering anywhere in the hub, so Packs 2–4 are do-not-build and only the proxy shape, quota metering, breaker, and zero-retention logging transfer to the planned cloud-LLM brain port. Keep in repo so any agent working the brain port can read the same source.

- `metered_ai_proxy_trial_guardrails_audio_finops_complete_10_pack_masterbook.pdf` — Metered AI Proxy, Trial Guardrails & Audio FinOps Complete 10-Pack Masterbook, all 10 packs, 11 pp (Zero-Key Thin Proxy Architecture; Ten-Day Trial Entitlement State Machine; Play Billing RTDN & Webhook Verification; Trial Abuse Prevention & Play Integrity; Unit Economics Cost Per Listening Hour; Shared Audio Script Caching Strategy; Redis Quota Metering & Soft/Hard Limits; Privacy Zero-Retention Book Handling; Multi-Provider Failover & Circuit Breakers; FinOps Telemetry Alerts & Launch Checklist)

Packs that matter most here: Pack 1 (thin proxy — the shape for the hub holding cloud credentials server-side), Pack 7 (quota metering — the gateway already has the admission path and `X-RateLimit-*` headers; use SQLite/in-process counters, not Redis, for a single user), Pack 9 (failover/breakers — the brain-port version degrades the *next* turn to local Ollama instead of cutting a turn mid-stream). Gate first: `POST /ask` is unauthenticated today (keyless-local defaults) and must be closed before any cloud credential lands in the hub.

Working notes (tuned to this repo): `~/workspace/research_notes/metered-ai-proxy-master-handbook-notes.md` (705 lines) on Phoenix's side.

# Jetpack Compose Cheat Sheets Complete 10-Pack Masterbook (Dec 2026)

Reference set handed over by Glenn, 7 Dec 2026. The spoke IS Jetpack Compose — `MainActivity.kt`, `PathfinderGodTheme`, `NavigationShell` — so this is the UI reference for every spoke surface. Keep in repo so any agent working the spoke can read the same source.

- `jetpack_compose_complete_10_pack_masterbook.pdf` — Jetpack Compose Cheat Sheets Complete 10-Pack Masterbook, all 10 packs, 63 pp (UI & Screen Architecture; Canvas HUDs, Maps & Audio EQ; Motion, Gestures & AGSL Shaders; Architecture, StateFlow & Offline Data; Testing, ADB QA & Release Hardening; Material 3 Theming & Adaptive Layouts; AI, Voice & Hardware Visual Quick-Peek; Visual UI Wireframe Gallery; Full-Screen App Archetypes Gallery; Master Call-It-By-Name Index & Prompt-Builder)

Packs that matter most here: Pack 4 (Architecture/StateFlow/offline data — the spoke's state shape), Pack 2 (Canvas HUDs, maps & audio EQ — the pit and map surfaces), Pack 3 (Motion/gestures/AGSL shaders — Filament pit and Compose canvas), Pack 5 (Testing/ADB QA — the spoke unit-test surface), Pack 6 (Material 3 theming/adaptive layouts). One adoption note: the book's `installSplashScreen()` pattern is a pattern to adopt — the spoke's `MainActivity.kt` does not call it today.

Working notes (tuned to this repo): `~/workspace/research_notes/jetpack-compose-master-handbook-notes.md` (416 lines, adopted 7 Dec 2026 from `~/workspace/knowledge/jetpack-compose-handbook-notes.md` and verified against the Drive PDF) on Phoenix's side.

# Creative & Hardware MCPs — Blender, REAPER, Godot 4.7 & Android ADB Complete 10-Pack Masterbook (Dec 2026)

Reference set handed over by Glenn, 7 Dec 2026. Godot 4.7 + Android ADB is the 3D/spoke leg; Blender/REAPER are adjacent (asset pipeline / audio). Keep in repo so any agent working the later Godot direction, the dual-device QA loop, and the hub's MCP surface can read the same source.

- `creative_hardware_mcps_complete_10_pack_masterbook.pdf` — Creative & Hardware MCPs — Blender, REAPER, Godot 4.7 & Android ADB Complete 10-Pack Masterbook, all 10 packs, 12 pp (Blender MCP Live Viewport Addon vs Headless Batch; Blender-to-Godot 4.7 GLB Pipeline & Mobile Budgets; REAPER (REA) MCP Bridges, Setup & Tool Profiles; DAW Audio QA, Stem Export & Tracktion A-B Workflows; Godot 4.7 MCP Authenticated Editor & Headless Control; Godot 4.7 Scene Automation, GodotFragment & Release Filters; Android ADB MCP Hardened adbmcp & android-pilot; Dual-Device Hardware QA Loop & QA D15 Run Records; Security, Licensing & Multi-Repo AGENTS.md Governance; Visual Capstone, Architecture Gallery & Prompt-Builder)

Packs that matter most here: Pack 8 (dual-device QA loop — QA D15 is decided but has zero run files; `docs/qa/` does not exist yet, and Pack 8's `gfxinfo` framestats + screenshot-proof steps have never run here), Pack 7 (Android ADB MCP — a new tool on the bench, not a replacement for the proven Gradle + raw-`adb` path; adopt only with `ALLOW_SHELL=0` and the serial pinned; the Moto G serial is recorded nowhere in the repo), Pack 5 (Godot 4.7 MCP — its HTTP leg runs on `:8000`, which is the hub's port; any future Godot leg must re-port that side or stay stdio-only, like the hub's own six-tool MCP server). Pack 9's drop-in AGENTS.md is reference only and explicitly NOT applied — this repo keeps its own AGENTS.md. Pack 4's DAW/Tracktion material is Toxic Creationz territory, not Pathfinder's.

Working notes (tuned to this repo): `~/workspace/research_notes/creative-hardware-mcps-master-handbook-notes.md` (585 lines) on Phoenix's side.

# Godot 4 Cheat Sheets (4-Pack) — Master Handbook v1.1 (Dec 2026)

Reference set handed over by Glenn, 7 Dec 2026. Godot is the later 3D vehicle for Pathfinder's dungeon-world RTS direction — GATED today (`KOTLIN_PORT_SPEC.md` §4: "No Unity, no Godot, no game engine"; `docs/FOR_MUSE.md` Phase 2, trigger is Glenn's call). Keep in repo so any agent working the 3D leg can read the same source when the gate opens.

- `godot4_complete_4_pack_masterbook.pdf` — Godot 4 Cheat Sheets, all 4 packs combined v1.1, 14 pp (Pack 1 UI, Menus, HUDs & Transitions Quick-Peek; Pack 2 Shaders, Lighting, Particles, Camera Juice & Audio FX; Pack 3 Architecture, Signals, Resources, FSMs & Save/Export; Pack 4 Capstone Visual Node Gallery & Prompt-Builder)

v1.1 patch (Drive, 7 Dec 2026): Pack 2 §07 16 KB Android export row corrected from "Godot 4.4+" to "Godot 4.5+ / NDK r28b export templates + zipalign -P 16" — the only change vs the pre-patch PDF (verified by full-text diff). The ITU-R BS.1770 / -1.5 dBTP clarification lives in the 10-Pack edition, not this 4-pack. Not the nested "10-Pack Masterbook (Complete Box Set)" subfolder in the same Drive folder — that is a different expansion.

Packs that matter most here: Pack 3 (architecture/signals/FSMs/save-export — transfers to the encounter/stage design), Pack 2 (camera juice/audio FX — the pit and SFX direction), Pack 4 (node gallery/prompt-builder — the "call it by name" index for the 3D leg). One live note even while gated: the 16 KB rule already applies to the spoke's own APK via its native Filament libraries.

Working notes (tuned to this repo): `~/workspace/research_notes/godot4-master-handbook-notes-pathfinder-god.md` (964 lines) on Phoenix's side.

# Performance Profiling Complete 10-Pack Masterbook (Dec 2026)

Reference set handed over by Glenn, 4 Dec 2026. Keep in repo so any agent working the spoke or the hub can read the same source.

- `performance_profiling_complete_masterbook_7_mxry.pdf` — Performance Profiling Complete 10-Pack Masterbook, all 10 packs, 21 pp (Profiling Mindset/Metrics/Flamegraphs; Android Perfetto/Trace/Frame Jank; Android Startup & Baseline Profiles; Memory/GC/Native Heaps/Leaks; Real-Time C++ & Audio DSP/JUCE; Python/FastAPI/Async I/O; SQLite/Room/sqlite-vec; GPU/Compose/Shaders/Thermals; Benchmarks/Load Tests/CI Gates; Visual Gallery/Decoder/Index)

Fit here: Pack 2 Perfetto/Jank (spoke), Pack 3 Startup/Baseline Profiles (spoke), Pack 7 SQLite/Room (hub), Pack 9 Benchmarks. Caveats: the book's figures are unsourced ranges — guidance, not measurements; JankStats/FrameMetrics are NOT covered.

Working notes (tuned to this repo): `~/workspace/research_notes/performance-profiling-master-handbook-notes.md` on Phoenix's side.

# MCP Servers & Agent Orchestration Complete 10-Pack Masterbook (Dec 2026)

Reference set handed over by Glenn, 4 Dec 2026. Keep in repo so any agent working the spoke or the hub can read the same source.

- `mcp_servers_agent_orchestration_complete_masterbook_8_vmad.pdf` — MCP Servers & Agent Orchestration Complete 10-Pack Masterbook, all 10 packs, 21 pp (MCP Architecture/JSON-RPC/Transports; Python FastMCP Servers; TypeScript MCP SDK; Tool Schema Design; Security/Sandboxing/Path Guards/Auth; Hybrid MCP + REST Bridges, DAW/Godot/Ollama; Multi-Agent Orchestration/State Machines/Handoffs; Context Management/RAG/Memory Hygiene; Testing/Debugging/Evaluating MCP Servers; Visual Gallery/Decoder/Index)

Fit here: Pack 7 (spoke/hub orchestration, evaluator-optimizer), Pack 6 (SSE hub → spoke; the spoke already has OkHttp callbackFlow), Pack 8 (chronicle RAG). Caveat: Pack 2's FastMCP templates do not apply verbatim to Glenn's hand-rolled stdlib MCP servers (vault + overlay, protocol 2024-11-05) — migration target, not current code.

Working notes (tuned to this repo): `~/workspace/research_notes/mcp-servers-agent-orchestration-master-handbook-notes.md` on Phoenix's side.

# Windows Desktop Packaging Complete 10-Pack Masterbook (Dec 2026)

Reference set handed over by Glenn, 4 Dec 2026. Keep in repo so any agent working the hub can read the same source.

- `windows_desktop_packaging_complete_masterbook_11_1x8h.pdf` — Windows Desktop Packaging Complete 10-Pack Masterbook, all 10 packs, 21 pp (Packaging Formats & Strategy; MSVC/DLLs/Portable ZIPs; Inno Setup; MSIX & Microsoft Store; Code Signing & SmartScreen; Flutter/Python/Godot Windows; Paths/DPI/UAC/Defender; Auto-Updates & GH Releases; Windows CI/CD & WinGet; Master Index & Visual Gallery)

Fit here (hub only — the spoke is Android; AGENTS.md: native lane ends at assembleDebug, no release builds): Pack 6 (hub --onedir), Pack 3 (Inno for hub + Command Center), Pack 8 (GH Releases JSON banner first), Pack 9 (release.yml for the hub), Pack 5 (hub + Command Center exe unsigned today). The hub runs from C:\venv-hub + Start_*.bat today; the rules DB (44,620 FTS5 rows, gitignored, laptop-only) must never be bundled.

Corrections, verified in code: the Pathfinder Command Center IS the book's anti-pattern, live — tools/command_center/command_center.spec folds binaries into one EXE(...) with no COLLECT (PyInstaller --onefile shape) plus upx=True, console=False, ~48 MB single exe; Pack 6 calls --onefile the #1 Defender false-positive trigger. (The spec is otherwise careful: chat_history.json deliberately NOT bundled.) Pack 9's workflow pins windows-latest + Visual Studio 17 2022 — today's windows-latest is the VS 2026 image with no VS 2022 instance (copy the job shape, not the runner pin). The book's workflow examples are tag-pinned, not SHA-pinned — re-pin to full 40-char SHA per Glenn's recorded decision. No release.yml / signing config exists in this repo (chain-eval.yaml + ci.yml only).

Decisions for Glenn: D4 Command Center onefile → onedir? (single-file convenience vs the book's #1 Defender trigger); D5 hub packaging route (PyInstaller --onedir + Inno vs current C:\venv-hub + .bat launchers; rules DB never bundled); D1 signing route (Azure ~$10/mo vs SignPath free for OSS vs unsigned).

Working notes (tuned to this repo): `~/workspace/research_notes/windows-desktop-packaging-master-handbook-notes.md` (922 lines) on Phoenix's side.

# Android Gradle KTS / NDK / 16 KB Complete 10-Pack Masterbook (Dec 2026)

Reference set handed over by Glenn, 4 Dec 2026. Keep in repo so any agent working the spoke can read the same source.

- `android_gradle_kts_ndk_16kb_complete_masterbook_13_4qnk.pdf` — Android Gradle KTS / NDK / 16 KB Complete 10-Pack Masterbook, all 10 packs, 21 pp (Gradle KTS & Version Catalogs; Build Types & Product Flavors; BOMs/KSP/Convention Plugins; R8 Shrinking & ProGuard Rules; Android NDK/CMake/ABIs; Play Store 16 KB Compliance; APK/AAB Signing & Bundletool; Build Speed & Cache Isolation; Android CI/CD & Release Gates; Master Index & Visual Gallery)

Fit here (spoke only): Pack 1 (no libs.versions.toml anywhere), Pack 3 (BOMs/KSP), Pack 9 (CI/release gates). Packs 5/6 (NDK/16 KB) apply only if native code is added — the spoke is Kotlin-only as described. No release.yml or signing config exists in this repo.

Corrections: the Pack 6 CI script is BROKEN as written — strtonum() is a gawk extension; ubuntu-latest runners have mawk. Do not copy the script verbatim. Pack 9's workflow is tag-pinned (not SHA-pinned), has no paths: filter and no concurrency: cancel-in-progress.

Working notes (tuned to this repo): `~/workspace/research_notes/android-gradle-kts-ndk-16kb-master-handbook-notes.md` (1,142 lines) on Phoenix's side.

# Offline Knowledge Graph / sqlite-vec / ETL Complete 10-Pack Masterbook (Dec 2026)

Reference set handed over by Glenn, 4 Dec 2026. Keep in repo so any agent working the hub can read the same source.

- `offline_kg_sqlite_vec_etl_complete_masterbook_16_f3cb.pdf` — Offline Knowledge Graph / sqlite-vec / ETL Complete 10-Pack Masterbook, all 10 packs, 21 pp (Single-File Graph + Vector DB; Graph Schema & Recursive CTEs; sqlite-vec Vector Search; Hybrid FTS5 + vec0 + Graph; Idempotent Python ETL; Embeddings/Chunking/Caching; Packaging Read-Only SQLite DBs; Android Prebuilt DB + sqlite-vec; ETL Testing & Golden QA; Master Index & Visual Gallery)

Fit here (hub first): Pack 3 (vec0 is float32-only — no int8, no PARTITION KEY; the upgrade is the gap), Pack 4 (RRF already built Python-side; the SQL form is the alternative), Pack 6 (model/dims/chunking live; the SHA-256 embedding cache is the gap), Pack 1 (vec0 shape live), Pack 5 (spine build idempotency), Pack 9 (vec test exists; golden Recall@5 is the gap), Pack 7 (rules DB laptop-only).

CORRECTION — READ FIRST: sqlite-vec + RRF k=60 are ALREADY BUILT in the hub. hub/app/rag/semantic_spine/store.py (561 lines) imports sqlite_vec, loads it with the exact Pack 1 enable → load → disable pattern, creates chunk_vectors USING vec0(embedding float[{dimensions}]); hub/tests/test_semantic_sqlite_vec.py tests it. RRF k=60 is implemented (fusion.py, reciprocal_rank_fusion(..., rrf_k=60), lexical 1.0 / semantic 0.8), wired in adapter.py:81. The hub runs EmbeddingGemma-2:270m (ollama.py:57), dims 128/256/512/768 default 256, chunking 1800 chars / 200 overlap. Rules DB: pathfinder_rag.db, 58 MB, 44,620 FTS5 rows, data/ laptop-only, gitignored. Do NOT propose adding sqlite-vec or RRF to the hub — they exist. The book's remaining hub value is the int8 + PARTITION KEY upgrade, the SHA-256 embedding cache, and the golden Recall@5 gate.

Decisions for Glenn: D4 hub int8 + PARTITION KEY; D5 hub SHA-256 embedding cache.

Working notes (tuned to this repo): `~/workspace/research_notes/offline-kg-sqlite-vec-etl-master-handbook-notes.md` (1,338 lines) on Phoenix's side.

# Android Graphics Complete 10-Pack Masterbook (Dec 2026)

Reference set handed over by Glenn, 4 Dec 2026. Keep in repo so any agent working the spoke can read the same source.

- `android_graphics_complete_masterbook_17_vmh9.pdf` — Android Graphics Complete 10-Pack Masterbook, all 10 packs, 21 pp (Filament & .filamat PBR; Lottie & DotLottie; Compose Canvas, Path & AGSL; JankStats & FrameMetrics; Compose Layer & RenderEffect; Filament glTF, IBL & Picking; Compose Motion & Shared Elements; Surfaces, Vulkan & GLES; GPU Profiling & Screenshot QA; Master Index & Visual Gallery). This is the 10-pack EXPANSION of the original 4-pack (Packs 1–3 reproduced verbatim; Packs 4–9 new; Pack 10 revised).

Fit here (spoke): Pack 4 (JankStats & FrameMetrics — FIRST in-app frame measurement coverage in ANY set; window-level, applies to the spoke), Pack 5 (graphicsLayer/RenderEffect — fix direction for the spoke's drawWithCache use), Pack 7 (springs, sharedElement card→detail hero), Pack 9 (Paparazzi goldens for GodCard/DiceCanvas; gfxinfo p95 on Release). The spoke already uses drawWithCache (GodCard.kt) and Canvas (DiceCanvas.kt, GodLoadingBook.kt). Pack 6 (Filament glTF) has no fit here; Pack 8's Filament half has no fit here.

Corrections: the new 15-row decoder is NOT a superset of the 4-pack's 13-row decoder — 7 rows dropped (including the matc version-mismatch row — the single most important Filament survival rule — and the drawText row); both decoders are kept in the notes (§10.7). Pack 4's version pin is stale — book prints metrics-performance:1.0.0-beta01; stable 1.0.0 released 8 Oct 2025. Pack 7's shared-element example has a real code bug as printed (itemId undefined — fixed to "card-$id" in the notes). Pack 9 pins no Paparazzi version (stable 1.3.5, Oct 2026).

Working notes (tuned to this repo): `~/workspace/research_notes/android-gfx-master-handbook-notes.md` (757 → 1,697 lines) on Phoenix's side.

# Python API Complete 10-Pack Masterbook (Dec 2026)

Reference set handed over by Glenn, 4 Dec 2026. Keep in repo so any agent working the hub can read the same source.

- `python_api_complete_masterbook_0_i0le.pdf` — Python API Complete 10-Pack Masterbook, all 10 packs, 24 pp (Routes, Pydantic v2 & Async; Auth, Databases, Streaming & Background Jobs; Testing, uv/ruff, MCP Tools & Production Pitfalls; SSE Streaming, Backpressure, Heartbeats & WebSockets; Advanced Asyncio: TaskGroups, Semaphores & Offloading; Production Security: JWT, RBAC, Rate Limits & SSRF Defense; Background Jobs, Idempotency, Webhooks & Queues; Resilient httpx, Retries, Circuit Breakers & Ollama Bridges; Observability, structlog, Alembic & SHA-Pinned CI/CD; Architecture Gallery & Master Index). This is the 10-pack EXPANSION of the original 4-pack (Packs 1–3 reproduced verbatim; Packs 4–9 new; Pack 10 revised — all 4 blueprints rewritten).

Fit here (hub first): Pack 4 (SSE + WS live here, with live gaps — see below), Pack 5 (TaskGroup is the new half; to_thread and Semaphore lanes are live), Pack 6 (mostly already built — SSRF guard, Argon2id, refresh-token jti revocation are the genuinely new parts), Pack 7 (idempotency guard already built; the queue is not), Pack 8 (gateway is the live implementation; missing: shared jittered-retry helper, circuit breaker), Pack 9 (structlog/Alembic/tenacity are all new here), Pack 2 (WAL/FTS5). The hub is a real FastAPI app (fastapi 0.141.1, starlette 1.6.0, httpx 0.28.1, pydantic 2.13.5, PyJWT 2.14.0, pytest 9.1.1; routers in hub/app/api/; real lifespan at main.py:42).

Corrections, verified in code: C2 — Pack 4's own RoomHub example violates Pack 4's own WebSocket auth rule (accept first, authenticate after/never) — and the hub does the same thing live: hub/app/api/ask.py:121 /stream accepts at :127 and checks websocket_authorized only after the first JSON message. Fix both the same way: authorize before accept(), close 1008 on failure. C3 — Pack 4's bounded-queue rule is a live gap: face.py:392 creates an unbounded asyncio.Queue(); zero Queue(maxsize hits anywhere in the hub; no heartbeat, no is_disconnected() check, no Last-Event-ID resume (the X-Accel-Buffering: no header IS already there, face.py:416). C4 — Pack 9's CI template contradicts the hub's actual CI (book: 40-char SHA pins + uv sync --frozen; hub ci.yml: tag-pinned actions + pip install -r requirements.txt; no uv.lock exists — the SHA-pin half matches Glenn's recorded decision, the uv half requires the pip → uv migration first; the book's workflow also has no paths: filter and no concurrency: cancel-in-progress). C5 — Pack 6 mostly already built (HS256 JWT with explicit algorithms allowlist, API keys + compare_digest, require_auth, sliding-window rate limiter, SecurityHeadersMiddleware, CORS pinned origins with credentials off); genuinely new: the SSRF guard (zero is_private/is_loopback hits — highest-value new control, since Ollama lives on 127.0.0.1:11450), Argon2id, refresh-token jti revocation. C6 — Pack 7's idempotency guard already built (campaign.py:751 idempotency_key + base.py:53 IdempotencyConflictError); missing: lease/claim loop, DLQ, retry counting, HMAC webhook verification. C7 — zero TaskGroup hits (only asyncio.gather in tests). C8 — the orchestrator's close() docstring (orchestrator.py:303–312) records that per-request orchestrators each created their own httpx.AsyncClient whose pool was never closed. C9 — zero Alembic/structlog/tenacity hits anywhere. C10 — the book gets Ollama's port right everywhere (127.0.0.1:11450). NOTE: no pack in this book speaks to the hub's sqlite-vec/RRF — the KG book owns that (Pack 1/3/4); this book covers the API surface around the RAG spine.

Working notes (tuned to this repo): `~/workspace/research_notes/python-api-master-handbook-notes.md` (477 → 1,523 lines) on Phoenix's side.

# SQL / SQLite Complete 10-Pack Masterbook (Dec 2026)

Reference set handed over by Glenn, 4 Dec 2026. Keep in repo so any agent working the hub can read the same source.

- `sql_sqlite_complete_masterbook_2_1837.pdf` — SQL / SQLite Complete 10-Pack Masterbook, all 10 packs, 24 pp (Core Queries, Joins, Grouping & CTEs; FTS5, JSONB, sqlite-vec & Graph CTEs; Indexing, WAL PRAGMAs, Migrations & Pitfalls; Window Functions & Keyset Pagination; Transactions, WAL & Lock Elimination; Schema Craft: STRICT & Triggers; Covering Indexes & EXPLAIN PLAN; Migrations, Backups & Recovery; Python, Room, Node & CI Gates; Schema Gallery & Master Index). This is the 10-pack EXPANSION of the original 4-pack (Packs 1–3 reproduced verbatim; Packs 4–9 new; Pack 10 revised — decoder is a TRUE superset, all 10 original rows preserved + 8 new, unlike the Graphics book's decoder regression).

Fit here: Pack 2 (vec0/RRF already built — do not re-propose), Pack 9 (hub first — Python factory + plan-gate tests), Pack 5 (single-writer queue; the DEFERRED-upgrade mechanism is the S1 mechanism — fix is BEGIN IMMEDIATE + one writer, not a bigger timeout), Pack 7 (rules-DB index discipline), Pack 8 (VACUUM INTO snapshots), Pack 4 (feed pagination keyset). The hub runs sqlite_vec + RRF k=60 already (store.py, fusion.py); rules DB pathfinder_rag.db 58 MB, 44,620 FTS5 rows, data/ laptop-only, gitignored.

Corrections, verified in code: Pack 9's plan-gate test assertion is BROKEN as printed (asserts "SCAN" not in plan, but a covering-index scan prints as "SCAN … USING COVERING INDEX" — it rejects even the fastest scan form; same flaw in the Pack 10 decoder row). Pack 8's 12-step rebuild omits trigger/view re-creation (DROP TABLE also drops dependent triggers and views). Pack 5's BEGIN DEFERRED → instant SQLITE_BUSY mechanism is correct (SQLITE_BUSY_SNAPSHOT on the upgrade path is not covered by busy_timeout). The single-writer rule is now agreed by three books (KG book's WAL serialization note, Python Pack 7's SQLite WAL queue, this Pack 5) — house rule for any WAL-mode writer. Pack 9's Node row has no home in Glenn's TS code (node:sqlite vs Bun runtime — do not re-platform).

Decisions for Glenn: D7 hub — plan-gate tests for rules-DB queries + WAL shutdown hook (optimize + wal_checkpoint(TRUNCATE)), plus audit GM paths for the Pack 5 WAL-starvation pattern.

Working notes (tuned to this repo): `~/workspace/research_notes/sql-sqlite-master-handbook-notes.md` (297 → 1,103 lines) on Phoenix's side.

# Git / GitHub Actions Complete 10-Pack Masterbook (Dec 2026)

Reference set handed over by Glenn, 4 Dec 2026. Keep in repo so any agent working the hub can read the same source.

- `git_github_actions_complete_masterbook_5_xshs.pdf` — Git / GitHub Actions Complete 10-Pack Masterbook, all 10 packs, 20 pp (Git Mastery, Branching, Undo/Rescue & gh CLI; Actions Workflows, Matrix & Caching; Security, OIDC, Releases & Reusable; Worktrees, Bisect & Clean Rebase; Supply-Chain & 40-Char SHA Pinning; Release Engineering & Attestations; Portability & Composite Actions; Rulesets, CODEOWNERS & PR Hygiene; .gitattributes, Hooks & Secret Purge; Gallery & Master Index). This is the 10-pack EXPANSION of the original 4-pack (Packs 1–3 reproduced verbatim — footers still read "Pack n of 4"; Packs 4–9 new; Pack 10 revised — 20-row superset decoder, all 13 original rows preserved + 7 new).

Fit here: Pack 5 (SHA pinning — the hub's ci.yml is tag-pinned: checkout@v4, setup-python@v5; no uv.lock; no paths: filter, no concurrency: cancel-in-progress), Pack 6 (release.yml — none exists anywhere), Pack 7 (composite shape only — its uv sync --frozen example does NOT apply until the pip → uv migration is decided), Pack 9 (this repo is one of only two WITH a .gitattributes), Pack 4 (loop vocabulary — rebase --onto, git bisect run, pre-PR bleed check).

Corrections: Pack 8 §2 names the token-scope limit IN THE BOOK ITSELF (first handbook to state it: standard fine-grained PATs without the workflows scope cannot push edits to .github/workflows/*.yml — agents draft workflow patches for human review and local push). Pack 8's draft-PR lifecycle command VIOLATES Glenn's Rule 11 (gh pr ready && gh pr merge --squash --delete-branch chains the branch delete after the merge — the && does not save it — ready → verify the merge commit on main → delete as a separate step). All three SHAs printed in Packs 5–7 are REAL (verified live via gh api). Template 2's hostile audit was run against current heads — headline items clean (no pull_request_target anywhere; no raw ${{ github.event.* }} in run: blocks; the two continue-on-error hits are benign, both on upload-artifact steps). Glenn's Rules 9–12 still need appending (the 10-pack absorbed only one — the token limit).

Working notes (tuned to this repo): `~/workspace/research_notes/git-cicd-master-handbook-notes.md` (595 → 1,320 lines) on Phoenix's side.

# Testing / QA Master Complete 10-Pack Masterbook (Dec 2026)

Reference set handed over by Glenn, 4 Dec 2026. Keep in repo so any agent working the hub can read the same source.

- `testing_qa_master_complete_masterbook_4_u7fo.pdf` — Testing / QA Master Complete 10-Pack Masterbook, all 10 packs, 21 pp (Test Pyramid, Unit Tests & Doubles; Integration, Contract, DB/API & Flow Testing; E2E, Compose UI, ADB Device QA & CI Gates; Property-Based Testing, Fuzzing & Mutation Testing; Snapshot, Visual Regression & Golden-File Testing; Async, Concurrency, Race-Condition & Stress Testing; AI, RAG & Agent Evaluation: Golden Sets & Recall@K; Performance, Load & Soak Testing; Flaky-Test Triage, Coverage Strategy & Quality CI; QA Strategy Gallery & Master Index). This is the 10-pack EXPANSION of the original 4-pack (Packs 1–3 reproduced verbatim; Packs 4–9 new; Pack 10 revised — 20-row superset decoder, all 13 original rows preserved + 7 new; the 4-pack's Top 8 Golden Rules and Templates A–C are NOT reprinted — retained in the notes §10.5/§10.6, still valid).

Fit here: Pack 7 (the build spec for the hub's missing golden Recall@5 CI gate — the hub already computes recall_at_5 at benchmark.py:209/:396/:405, GoldenCase NamedTuple already in the file — but there is no committed golden JSONL, a synthetic 10-record corpus instead of 50–200 real queries, a FakeBenchEmbedder instead of the real EmbeddingGemma spine, no 15–20% negatives, and no CI gate), Pack 9 (PR-B is NOT a flake — deterministic Spoke-Unit-Tests failure on two heads matches none of the 5 flake root causes; past the 24-hour quarantine SLA; needs a tracked issue and a bug hunt, not re-runs), Pack 2 (hub TestClient shape already there — the gap is running it), Pack 8 (k6 + tracemalloc soak — zero hits today), Pack 4 (adoption — zero PBT/mutation tooling; highest ROI: hub FTS5 query build/parse).

Corrections: internal contradiction resolved in favor of Pack 9 (Pack 3 §4 CI starter is tag-pinned @v4 while Pack 9 §2 template is SHA-pinned — both Pack 9 pins VERIFIED real: checkout v4.2.2, upload-artifact v4.6.2 19 Mar 2025; first CI template in any handbook SHA-pinned as printed; caveats: v4.6.2 predates the Dec 2025 punycode fix — v7 exists; template assumes uv while the hub has no uv.lock; no paths: filter, no concurrency:). Decoder is a strict superset — no regression. Pack 8's p95<150 ms is a template number, not a measured baseline (Perf audit: everything unquantified); Pack 8's k6 example port 8000 is a placeholder — the Perf notes' 8787 production-port warning still stands.

Working notes (tuned to this repo): `~/workspace/research_notes/qa-master-handbook-notes.md` (627 → 1,611 lines) on Phoenix's side.

## v1.2 (6 Dec 2026) — Patched (Full QA-M14/QA-M15)

- **File:** `testing_qa_complete_masterbook_v1_2.pdf` (replaces the v1.0 PDF; the v1.1 update never landed on this branch — it arrives with v1.2, jumping v1.0 → v1.2).
- **Exactly ONE content change site** vs v1.1: the Pack 9 p.1 QA-M15 callout revised.
- **C2 FIXED** — the QA-M15 callout now names `docs/qa/device_results.json`, requires `timestamp_utc` + `suite_name`, and prints a JSON object (the v1.1 gaps — no timestamp, no test/suite name, no storage location, no example JSON — are closed).
- **C4 partially restored** — the 24-hour quarantine SLA is back, for flakes only.
- **C5 still dropped** — test-data builders remain out of the book; carried as standing practice.
- **C6/C7 still wrong** — Pack 3 §4 YAML starter still tag-pinned `@v4`; `--cov-fail-under=80` still a hard gate as printed.
- **C10 new** — the v1.2 title overstates ("Full QA-M14/QA-M15"): QA-M14 is still a callout, not a section, with no example test body, no CI placement, no decoder row.
- **New decisions D15–D17** — see the notes (v1.2 section).
- **Lens:** delta track against the v1.2 section; the v1.0 findings stand as filed.

# Android Security Hardening Complete 10-Pack Masterbook (Dec 2026)

Reference set handed over by Glenn, 4 Dec 2026. Keep in repo so any agent working the hub can read the same source.

- `android_security_hardening_complete_masterbook_3_lky8.pdf` — Android Security Hardening Complete 10-Pack Masterbook, all 10 packs, 21 pp (Secrets, Keystore & Cryptography; Network, TLS, OkHttp & WebView; Manifest, IPC, Storage & Release; Biometrics, CryptoObject & StrongBox; SQLCipher, Scoped Storage & Privacy; Deep Links, Intent Redirection, Tapjacking & Providers; NDK Memory Safety, JNI & ELF; OAuth2 PKCE, Passkeys & Sessions; Security Testing, R8 & SHA CI; Threat Gallery & Master Index). This is the 10-pack EXPANSION of the original 4-pack (Packs 1–3 reproduced verbatim; Packs 4–9 new; Pack 10 revised — 20-row superset decoder, all 13 original rows preserved + 7 new; Top 8 Golden Rules retained).

Fit here: Pack 2 (the direct LAN Ollama hit — 11450), Pack 6, Pack 8 (single-flight Authenticator, spoke-side), Pack 9 (SHA-pin gap matches the hub CI's tag-pinned + pip shape), Pack 10. The hub's authenticated REST 401s on the documented keyless local hub (get_current_user raises 401 with no key/JWT while websocket_authorized passes keyless) is the live auth split this book's Pack 8 speaks to.

Corrections: Pack 9's CI template has the same two gaps as the Gradle book's Pack 9 (no paths:, no concurrency:); its checkout SHA (11bd7190…) is the real v4.2.2 SHA. Pack 4's Play Integrity + key attestation demand a server-side verifier Glenn's apps don't have (offline-first). Pack 5's finally { passphraseBytes.fill(0) } reproduces IndiOSINT's confirmed SEC-H3 bug — do NOT paste it onto a SupportFactory (Room opens connections lazily, SupportFactory retains the passphrase).

Working notes (tuned to this repo): `~/workspace/research_notes/android-sec-master-handbook-notes.md` (836 → 1,914 lines) on Phoenix's side.

# Docker / DevOps Complete 10-Pack Masterbook (Dec 2026)

Reference set handed over by Glenn, 5 Dec 2026. Keep in repo so any agent working the hub can read the same source.

- `docker_devops_complete_masterbook_0_7kkb.pdf` — Docker / DevOps Complete 10-Pack Masterbook, all 10 packs, 21 pp (Core, Images & Dockerfiles; Compose, Network & GPU; Proxies, Hardening & Logs; BuildKit, Cache & Multi-Arch; Profiles, Watch & Secrets; WSL2, Disk Isolation & GPU; Local TLS, Tunnels & Ports; Backups, Migrations & Logs; Scanning, Pinning & CI; Gallery, Decoder & Index). This is the 10-pack EXPANSION of the original 4-pack (Packs 1–3 reproduced verbatim — footers still read "Pack n of 4"; Packs 4–9 new; Pack 10 revised — 23-row strict-superset decoder, all 13 original rows preserved + 10 new).

Fit here — all 10 packs touch the hub. Corrections, verified in code: C1 the hub's CI ALREADY has a Docker Build & Push job (ci.yml:120-152, docker-build, needs hub-test, main-only: Buildx + GHCR login + metadata-action + build-push-action@v5 + GHA cache, plus a manual deploy job via SSH to SERVER_HOST /opt/pathfinder-god; image ghcr.io/ghostman612/pathfinder_god-hub) — Pack 9 is an upgrade to this job, not a new workflow, and the template is a downgrade in one respect (push: false, no deploy); the hub has TWO runtimes (laptop C:\venv-hub + Start_*.bat, and the GHCR image on a server). C2 Pack 9's three SHAs are all REAL (checkout v4.2.2; setup-buildx-action v3.10.0; build-push-action v6.18.0). C3 Pack 8's sqlite3 backup command is broken twice over (no service named api — services are hub + ollama; the hub image installs only libsqlite3-0, NOT the sqlite3 CLI — correct form is a Python one-liner in the notes §8.1). C4 Pack 6's disk relocation moves the wrong WSL2 distro (wsl --export Ubuntu moves Ubuntu; Docker Desktop's ext4.vhdx lives in the docker-desktop-data distro; wsl --unregister is destructive — back up first). C5 Pack 6's .wslconfig numbers don't fit the Latitude (memory=12GB, processors=6 vs a 16 GB / 4-core i5 8th gen box; sparseVhd/autoMemoryReclaim need WSL 2.3+ / Win11 24H2, unverified). C6 Pack 5's Ollama pin is 22 months stale (ollama/ollama:0.5.7, Feb 2025; current stable 0.40.21, published 2026-12-04, verified live on Docker Hub). C7 /healthz appears in THREE places; Glenn's endpoint is /health (live compose healthcheck and Dockerfile HEALTHCHECK both use /health). C8 Pack 9's distroless row breaks the hub's healthcheck (distroless has no shell/curl; the hub's HEALTHCHECK is curl-based — keep python:3.14-slim + non-root). C9 Pack 4's cache mounts need two changes the hub lacks (no # syntax=docker/dockerfile:1.7 directive; builder uses --no-cache-dir twice). C10 the 4-pack's .dockerignore question is ANSWERED (hub/.dockerignore EXISTS and excludes .env, *.db, data/ — the rules DB cannot be baked into the image; it arrives via the ./data:/data bind mount; remaining smell: COPY .env.example .env and .git not excluded). C11 "Never raw-tar a live SQLite WAL" is the live rule for the hub (./data bind-mounts live WAL-mode DBs; raw cp/tar while the hub runs can be silently corrupt — use .backup / VACUUM INTO). C12 Pack 7's Tailscale Serve resolves the §2.2 localhost trade-off (bind ports 127.0.0.1-only + tailscale serve --bg https / http://127.0.0.1:8000 gives the phone tailnet access with auto-certs, no router holes — caveat: serves the keyless-local hub to anyone on the tailnet). C13 Profiles have a real Glenn use, not GPU (profiles: ["monitoring"] for Dozzle/cAdvisor; an Ollama-gated profile — hub-alone vs host daemon on 11450, saves 4 GB RAM). C14/C15 Multi-arch inert (amd64-only world); Pack 9's template gaps (no paths:, no concurrency:, no permissions:, smoke test prose-only) shared by the live job, which additionally has no scan gate and tags latest on main.

Decisions for Glenn: D1 Ollama pin 0.40.21 vs :latest; D2 Tailscale Serve vs LAN-bound ports (needs Tailscale on the Moto G — unverified — plus the tailnet-exposure call); D3 tuned .wslconfig caps + does the Latitude even have a D: drive (unverified); D4 Pack 9 adoption on the existing docker-build job (SHA pins + trivy/hadolint + /health smoke test; workflow edits token-blocked — draft-from-here, Glenn applies); D5 delete COPY .env.example .env, add .git to hub/.dockerignore; D6 monitoring + Ollama-gated profiles; D7 rules-DB backup runbook (.backup / VACUUM INTO, test restores); D8 add Dozzle (~15 MB, localhost-only); D9 develop.watch for hub dev; D10 spec a vault forge image (headless godot --headless multi-stage).

Working notes (tuned to this repo): `~/workspace/research_notes/docker-devops-master-handbook-notes.md` (469 → 1,215 lines) on Phoenix's side.

# Local AI Complete 10-Pack Masterbook (Dec 2026)

Reference set handed over by Glenn, 5 Dec 2026. Keep in repo so any agent working the hub can read the same source.

- `local_ai_complete_masterbook_3_ib7k.pdf` — Local AI Complete 10-Pack Masterbook, all 10 packs, 24 pp. Packs 1–3 reproduced VERBATIM (same sections, numbers, examples; only visible change is a "KV Cache Preservation Rule" callout on Pack 3 p.1). All four 4-pack errors carried over unchanged: Ollama 11434 in the chooser, "nomic (384d)", "pin n_threads to your 4 performance cores", 3B "mobile sweet spot". Packs 4–9 NEW (2 pp each): 4 KV-Prefix Caching & Sessions (llama_memory_seq_rm, slot pinning cache_prompt/id_slot, compaction at 75% n_ctx, llama_state_seq_save_file); 5 Android NDK llama.cpp (atomic abort, single-slot JNI Mutex, onTrimMemory(), 16 KB ELF); 6 Structured Output & Speculative Decode (-md draft, --draft-max 8, DRY sampler); 7 Embeddings, VLMs & Rerankers (int8 + L2 norm, --mmproj, --reranking); 8 Model Delivery & SHA-256 (Range resume, .part, atomic rename, 1.5x free-space check); 9 Benchmarking & CI (llama-bench -r 3 -o json, VmHWM, zero-GPU SHA-pinned CI gate). Pack 10 revised gallery: 4 blueprints rewritten (A/B updated, C now the RAG vault, D new — "Measured & Verified AI Pipeline"); 18-row strict-superset decoder — all 10 original rows preserved + 8 new, verified row-by-row, no regression (unlike the Graphics book); tier chooser unchanged; 2 new templates (hardened Android JNI engine; hostile read-only audit). The 4-pack's Templates 1–3 + 5 power phrases are retained in the notes §10.5.

Fit here — strongest fit. Corrections, verified in code: C9 — LIVE mixed-embedding-spaces problem in the hub. Chat client defaults embeddings to nomic-embed-text (hub/app/llm/ollama_client.py:95) while the semantic spine embeds with embeddinggemma-2:270m at 256d (hub/app/rag/semantic_spine/ollama.py:57). Two models, two spaces (768d vs 256d). Pack 7's "Never Mix Embedding Models in One Index" is the exact warning. Highest-value new finding. C2 — Pack 7 gets the port AND model right (POST http://127.0.0.1:11450/api/embed, {"model": "embeddinggemma"} — first handbook code to use Glenn's actual port and embedding model). But Pack 2 still shows 11434, so the book contradicts itself; 11450 wins. C7/C8 — Pack 7 int8 is not a hub drop-in (hub vec0 is float32-only, store.py:76, struct.pack at :240; int8 needs a store change; the book's "3 KB/chunk" math is full-768d — the hub truncates to 256d by default, so 1 KB/chunk). C10 — hub has Pack 7's index-hygiene half, not the ETL half (model_identity + dimensions ARE recorded in the spine manifest; no per-chunk SHA-256 skip cache — only a source-level _source_stamp). C12 — Pack 4's llama_memory_seq_rm verified current (upstream: old llama_kv_cache_seq_rm removed, llama_kv_self_seq_rm also deprecated; new API takes llama_memory_t via llama_get_memory). Caveat: slot-pinning/cache_prompt is llama-server-only; the hub runs Ollama. C5/C6 — Pack 6 is GPU-shaped and one generation behind (speculative example uses -ngl 99 -ngld 99 + 14B target; Latitude is CPU-only, -ngl 0; interactive ceiling 9–12B; example model is qwen3:8b — real tag, but not Qwen3.5; hub still defaults qwen2.5:3b and phi4-mini). C13 — Pack 9 CI template: checkout SHA 11bd7190… is the real v4.2.2 SHA, but it assumes uv (hub has no uv.lock — Python D10), no paths:/no concurrency:, and is a token-blocked workflow-file change. Its recorded-stream test half is directly the hub's /stream gap (unbounded asyncio.Queue() at face.py:392, no heartbeat, no Last-Event-ID). C14/C15 — verify-don't-assume: Pack 7's query/doc-prefix claim for EmbeddingGemma needs a model-card check (Ollama /api/embed takes no task parameter). Reranker + VLM are new capabilities with zero presence in any repo.

Decisions for Glenn: D1 hub embedding-model pin (C9, live); D2 hub per-chunk SHA-256 cache; D3 hub int8 adoption; D4 hub reranker second stage after RRF k=60; D5 LexiForge downloader Pack 8 adoption (K3); D6 Pack 10 Template 1 as the LexiForge/Tagger engine work order; D7 VLM scope for Vision-Engine; D8 speculative decode on the Latitude (9B + 0.8B draft at -ngl 0); D9 model swaps (qwen2.5:3b → qwen3.5:4b hub + TCS); D10 llama-bench acceptance run on Moto G + Latitude (still unrun); D11 Pack 9 zero-GPU CI gate (Python D10 rides along).

Working notes (tuned to this repo): `~/workspace/research_notes/local-ai-master-handbook-notes.md` (580 → 1,509 lines) on Phoenix's side.

# HTML/CSS/JS Complete 10-Pack Masterbook (Dec 2026)

Reference set handed over by Glenn, 5 Dec 2026. Keep in repo so any agent working the hub can read the same source.

- `html_css_js_complete_masterbook_0_j1hh.pdf` — HTML/CSS/JS Complete 10-Pack Masterbook, all 10 packs, 17 pp. Packs 1–3 reproduced VERBATIM (same sections, code blocks, diagrams; footers still read "Pack n of 4"), including the Pack 3 cover-line glitch "Async &WriteStorage" — still present, unfixed by the reprint. Packs 4–9 NEW: 4 @layer, Nesting, Popovers & @starting-style; 5 Web Components & Shadow DOM; 6 Offline Web — IndexedDB, Web Workers, OPFS & Service Workers; 7 Constraint Validation, FormData, Observers & View Transitions; 8 Canvas 2D (HiDPI), Inline SVG, Web Audio API & Browser I/O; 9 Web Security (XSS, CSP, CORS), DevTools Profiling & CI. Pack 10 revised gallery (first in file order): 4 blueprints rewritten (A Semantic Shell + @layer CSS; B Portable Web Component Widget; C Offline-First PWA & Worker Engine; D Hardened Canvas/Audio Web Tool); 23-row strict-superset decoder — all 13 original rows preserved + 10 new, verified row-by-row, no regression; 3 prompt templates rewritten (Template 3 is now "Hardened Offline Vanilla ES Module App" — Worker + IndexedDB/OPFS + strict CSP + html-validate + Playwright); Top 8 Golden Rules revised (rules 1, 3, 4 kept; 2 merged with flat-specificity; 5 expanded with CSP; 6 kept; 7 replaced — delegate events → "Keep Main Thread Free"; 8 replaced — delegate events → "Verify Before Shipping").

Fit here — strongest fit; the only repo with a real plain-HTML/CSS/JS surface (hub/app/static/face.js, face.css, stage.js, templates/face/*.html, vendored htmx 2.0.4). Corrections, verified in code: C2 — the hub's own JS is already textContent-clean; htmx is the innerHTML exception (face.js 303 lines and stage.js 342 lines contain zero innerHTML hits, but vendored htmx 2.0.4 defaults to defaultSwapStyle: "innerHTML", allowEval: true, allowScriptTags: true — swaps via innerHTML by design; mitigation is server-side escaping (Jinja autoescape) + CSP, not removing htmx). C3 — the hub ALREADY has a CSP, and the book's template would break it (hub/app/api/security.py:282 sets a full CSP — style-src 'self' 'unsafe-inline', script-src 'self' https://cdn.jsdelivr.net, connect-src 'self' ws: wss:, etc. Pack 9's template has no style-src (htmx injects an inline <style> for indicator classes) and drops the jsdelivr allowance (possibly dead — htmx is vendored locally, needs verification before removal). Pack 9 is an upgrade input to the live CSP, not a replacement. C4 — neither hub fetch has AbortSignal.timeout(): face.js:141 SSE stream — no timeout, legitimately (long-lived stream); stage.js:320 POST /map/generate — no timeout, real gap, Pack 3 rule 6 applies. C5 — face.css already uses the Pack 1/2 vocabulary (color-scheme: dark, clamp(), min-width: 0) — but zero @layer/@container/light-dark()/:has()/@starting-style/popover hits; Pack 4 is entirely new for it. C6 — no offline primitives in the hub frontend at all (zero serviceWorker/Worker/indexedDB/localStorage hits outside vendored htmx) — Pack 6 is a capability decision, not a fix. C7 — Pack 8's AudioContext snippet contradicts the book's own table (creates the context at module top level, never calls resume(); the table says always create/resume inside a user click gesture). C8 — Pack 6's SW snippet caches without checking r.ok — a 404 gets cached. C9 — Pack 9's printed CSP would break Glenn's plain-HTML artifacts (no style-src → inline <style> blocks blocked; Tailwind Play CDN blocked too). C10 — Pack 9's CI line doesn't run as written (npx playwright install needed first; bunx is Glenn's equivalent of npx). C11 — Pack 5's snippet uses innerHTML — and that is fine (static template literal, no user input; the rule is about interpolation, not the API). Still holding: Bun, not pnpm; dark-mode mechanism differs from React notes (light-dark() = OS-following, no manual toggle); modal primitive differs (<dialog> vs Radix); state model is opposite (DOM-first vs state-re-render).

Decisions for Glenn: D1 hub CSP — tighten the live one (add object-src 'none', verify whether the jsdelivr allowance is dead) vs adopt the book's template (recommended: keep live, don't paste the template); D2 AbortSignal.timeout() on the stage.js /map/generate POST (SSE stream is a documented carve-out); D4 TCS Web Companion — Template 3 (hardened) still the pick for its first screen, or trim the hardening half for v1; D5 hub frontend — adopt @layer + @container for face.css, and Web Components vs htmx partials; D6 hub offline story — Service Worker + IndexedDB; D7 overlay shelf — swap the 4-pack copy for the 10-pack (recommended, same pattern as repo PRs).

Working notes (tuned to this repo): `~/workspace/research_notes/html-css-js-master-handbook-notes.md` (488 → 1,148 lines) on Phoenix's side.

# Offline Document Publishing Complete 10-Pack Masterbook (Dec 2026)

Reference set handed over by Glenn, 5 Dec 2026. Keep in repo so any agent working the hub can read the same source.

- `offline_document_publishing_complete_masterbook_3_h06h.pdf` — Offline Document Publishing & Export (PDF, EPUB3, DOCX & Print) — Complete 10-Pack Masterbook, all 10 packs, 12 pp (A4; Pack 10 sits first in file order, 3 pp, then Packs 1–9 at 1 pp each). Packs: 1 Canonical Manuscript AST; 2 Android PdfDocument; 3 CSS Paged Media & Engines; 4 EPUB 3.3 Packaging; 5 OOXML .docx; 6 Trim, Bleed & Spine Math; 7 Fonts, 300 DPI & PDF/A; 8 Metadata & Bookmarks; 9 Preflight & Golden CI; 10 Gallery, Decoder & Index (4 architectures, 22-row decoder, 4 agent prompts, 10 Golden Rules).

Fit here: hub exports are JSON + SQLite .db, not documents (hub/app/api/campaign.py: /export (:243) returns application/json; /backup (:521), /export-db (:552) return databases). Pack 1/3 are a capability spec for a printable chronicle, not a description of current code.

Corrections: C2 — KDP spine calipers VERIFIED against KDP's own help page (white 0.002252", cream 0.002500", premium color 0.002347" — the book's dict matches KDP exactly). C10 — spec facts check out (mimetype is exactly 20 bytes; 6×9" = 8640 × 12960 twips; ISBN-13 check-digit formula standard; 5-part minimal DOCX package correct; dcterms:modified required by EPUB 3.3).

Decision for Glenn: D6 Pathfinder — printable chronicle export (Pack 1 + Pack 3), or keep JSON/.db only?

Working notes (tuned to this repo): `~/workspace/research_notes/offline-document-publishing-master-handbook-notes.md` (382 lines) on Phoenix's side.

# MCP Tool Bridges & Multi-Agent Complete 10-Pack Masterbook (Dec 2026)

Reference set handed over by Glenn, 5 Dec 2026. Keep in repo so any agent working the hub can read the same source.

- `mcp_tool_bridges_multiagent_complete_masterbook_3_5mtm.pdf` — MCP Tool Bridges & Multi-Agent Orchestration — Complete 10-Pack Masterbook, all 10 packs, 12 pp (A4; Pack 10 sits first in file order, 3 pp, then Packs 1–9 at 1 pp each). Packs: 1 MCP Transports (2026); 2 Tools, Resources & Schemas; 3 Localhost Security; 4 Studio REST/MCP Bridges; 5 Multi-Agent Orchestration; 6 Context & Compaction; 7 Timeouts & Process Groups; 8 Injection & Sandboxing; 9 Inspector & Contract CI; 10 Gallery, Decoder & Index (4 blueprints, 22-row decoder, 4 agent prompts, Ten Golden Rules).

Fit here: Pack 3, Pack 4, Pack 5, Pack 6. The hub has ZERO MCP surface (the only "mcp" hit in the repo is `memcpy` in store.py:448) — this book lands on the hub as a REST/localhost-security and orchestration spec, not as MCP code.

HEADLINE C1 (live, verified in code 5 Dec): the hub's unauthenticated POST endpoints are exactly what Pack 3 describes. `/ask` (hub/app/api/ask.py:66) and `/map/generate` (hub/app/api/maps.py:147) take no credentials at all — no `require_auth` on the endpoints or the routers, and zero Origin/Host validation middleware anywhere in hub/app/. A malicious page can DNS-rebind to 127.0.0.1:8000 and POST; CORS does not stop it (simple POSTs execute; CORS only blocks reading the response). Blast radius is bounded (local tool, no money, no deletion). Pack 3's middleware + Pack 9's 403 test is the direct fix shape. The fix must allow the legitimate origins (Command Center on localhost:8000; the Android spoke sends no Origin header, which the book's snippet correctly permits by only rejecting a *present-but-bad* Origin).

Also: Pack 4 — stage.js:320 POST `/map/generate` still has no `AbortSignal.timeout()` (D9); Pack 5 — the "1 Git Job per Clone" + git-worktree-isolation rules codify the 5 Dec Recovery collision lesson and the reconciliation loops' operating model; Pack 6 — disk handoffs + self-contained subagent prompts are the spawn contract the handbook program itself runs on.

Corrections: C9 — the book names the protocol version, 2026-07-28, verified real against the live spec (set #21 never named one; the vault/overlay pin 2024-11-05); DNS-rebinding CVE-2025-66416 real, CVSS 8.1, fixed in SDK 1.23.0. C6 — retry budget: the book says 3–5 tries, Glenn's rule is 2 — Glenn wins. C5 — Pack 3's middleware has an IPv6 bug as printed (`"[::1]:8000".split(":")[0]` is `"["` — do not paste verbatim). C3 — Pack 4's JS snippet names the wrong auth header for the vault (`X-Bridge-Token` does not exist; the vault takes `X-Vault-API-Key` or `Authorization: Bearer`).

Decisions for Glenn: D1 hub Origin/Host 403 middleware + 403 test; D2 vault MCP 8790 guard (different repo); D3 vault header rename (different repo); D4 TCS 75-tool consolidation (different repo); D5 protocol-version migration 2024-11-05 → 2026-07-28; D6 retry budget (Glenn's 2 stands); D7 killpg adoption; D8 adopt Pack 5/6 as the written orchestration rules; D9 stage.js AbortSignal.timeout(); D10 golden-transcript replay CI.

Working notes (tuned to this repo): `~/workspace/research_notes/mcp-tool-bridges-multiagent-master-handbook-notes.md` (605 lines) on Phoenix's side.

# Handbooks

## TypeScript MCP Servers / Zod Schemas / Local Tool Bridges — 10-Pack Masterbook (v1.1 Patched)

- **File:** `typescript_mcp_servers_zod_schemas_complete_masterbook_v1_1.pdf`
- **Source:** Wave 5 Part 2 (6 Dec 2026) — v1.1 revision of set #57
- **Status:** Draft PR — Glenn is sole merge authority

### What this book is for this repo

The Pathfinder hub is the HIGH port target for this book — it has a live DNS-rebinding hole: `/ask` and `/map/generate` take no credentials at all, with zero Origin/Host validation middleware anywhere in `hub/app/`. Pack 3 is the fix shape.

**Correction — read this first:** the hub is **Python FastAPI, NOT TS/JS** (189 `.py`, 0 `.ts`; only `stage.js`/`face.js` are JS). There is NO TS MCP server anywhere in the program. This book is a **port target**, not a spec of existing TS code — **nothing in it pastes verbatim** into the hub. The fix is a FastAPI port of Pack 3's middleware, not a TypeScript import.

### v1.1 verdicts

- **C1 FIXED** — Pack 3's Origin check now parses the URL and compares hostname exactly (no more `startsWith` prefix bypass); exact-set Host check; localhost accepted.
- **C6 FIXED** — the SDK pin is now `@^2.4.0` with CVE-2026-111770 named (the v2 rewrite reintroduced the cross-client leak; 2.3.0 refuses sharing).
- **C7 FIXED** — the example header now defaults to `X-Vault-API-Key` (the vault's real header; the old `X-API-Key` example was wrong for the third time).
- **N1 NEW — do not paste the v1.1 import line:** the v1.1 snippet imports `toNodeHandler` from `@modelcontextprotocol/server`; every source says `@modelcontextprotocol/node`. Never paste the v1.1 import line (D12).
- **Still wrong:** C3 (Pack 1 `ping` example passes a raw shape as inputSchema), C4 (Pack 9 tests reference undefined variables), C5 (Pack 3 middleware IPv6 bug), C8 ("35×" is `.validate()`+compile on invalid input, never pin Zod 4.5), C9 (book never describes what 2026-07-28 changed on the wire).

### Decisions

- **D3** — hub DNS-rebinding fix via FastAPI port of Pack 3.
- **D5** — `stage.js:320` `/map/generate` `AbortSignal.timeout()`.
- **D11–D14** — see the notes (v1.1 section).
- **D12** — never paste the v1.1 `toNodeHandler` import line (N1).

### Lens

Delta track against the v1.1 section — the rest of the book is unchanged from v1.0, and the v1.0 findings stand as filed.

### Notes

`~/workspace/research_notes/typescript-mcp-servers-zod-schemas-master-handbook-notes.md` (v1.1 section).

# Offline Backup, Restore, Encrypted Portability & Schema Migration Complete 10-Pack Masterbook (Dec 2026)

Reference set handed over by Glenn, 8 Dec 2026. Written for local-first apps with on-device SQLite stores and portable snapshots — which is exactly the Pathfinder God hub: campaign state, rules corpus, and FTS5 indexes all live in SQLite, and encrypted portability is the shape any campaign export/import takes. Keep in repo so any agent working the hub's persistence, backup, or migration seams can read the same source.

- `offline_backup_restore_portability_complete_10_pack_masterbook.pdf` — Offline Backup, Restore, Encrypted Portability & Schema Migration Complete 10-Pack Masterbook, all 10 packs, 12 pp (Archive Format/Manifest/ZipSlip; SQLite Hot Backup VACUUM INTO; Encrypted Archives Argon2id AEAD; Android SAF Streaming Bundles; Atomic Staged Restore Rollback; Schema Versioned Restore Upcasters; Media Bundling Content Dedup; Android Auto Backup Rules; Golden RoundTrip Fuzz CI; Master Index Backup Gallery)

Packs that matter most here: Pack 2 (VACUUM INTO hot backup — the hub's SQLite stores are WAL-mode and need a crash-safe snapshot path), Pack 3 (Argon2id + AES-256-GCM encrypted archives — the zero-knowledge shape for any campaign export that leaves the device), Pack 5 (atomic staged restore with rollback — restore must never half-apply over a live campaign), Pack 6 (versioned restore upcasters — the migration seam every schema change in `schema/user_state_v1.sql` and the hub's own migrations has to honour).

# Android Background Work, Foreground Services, Sensors & Thermal Complete 10-Pack Masterbook (Dec 2026)

Reference set handed over by Glenn, 8 Dec 2026. Written for the Android spoke: foreground services, WorkManager, Doze/standby buckets, GNSS and hardware sensors, and thermal-aware compute — the whole background surface the spoke runs on, including on-device Ollama inference. Source is the v1.1 combined PDF on Drive (the older non-versioned combined PDF in the same folder is superseded by it). Keep in repo so any agent working the spoke's background work, location, or on-device inference can read the same source.

- `android_background_sensors_thermal_complete_10_pack_masterbook.pdf` — Android Background Work, Foreground Services, Sensors & Thermal Complete 10-Pack Masterbook v1.1, all 10 packs, 12 pp (Background Execution Decision Tree API36; FGS Types Permissions 6Hr onTimeout; WorkManager 2.12 Unique Constraints; Location Raw GNSS Geofencing GPS; Hardware Sensors Compass Barometer; bigLITTLE PCore Threading Affinity; Thermal Headroom API36 Shedding; Doze Standby Buckets WakeLocks; ADB Hardware Profiling Perfetto QA; Master Index Decoder Systems Gallery)

Packs that matter most here: Pack 2 (FGS types and the 6-hour timeout — any long GM session or audio leg on the spoke lives or dies on this), Pack 3 (WorkManager unique constraints — the offline sync/outbox shape), Pack 7 (thermal headroom and the shed ladder — on-device LLM inference is exactly the workload that trips thermal throttling), Pack 4 (raw GNSS and geofencing — the field-use surface the spoke shares with the HuntingDog/Atlas lineage).

# Python Stdlib CLI & Subprocess Hardening Complete 10-Pack Masterbook (Dec 2026)

Reference set handed over by Glenn, 8 Dec 2026. Written for zero-dependency Python CLIs — which is the hub's own shape: the FastAPI hub, its CLI entry points, and every scripted leg around it (chain checks, evals, migrations) run as Python processes that shell out, read files, and write state. Keep in repo so any agent working the hub's CLI surface, subprocess calls, or file writes can read the same source.

- `python_stdlib_cli_subprocess_hardening_complete_10_pack_masterbook.pdf` — Python Stdlib CLI & Subprocess Hardening Complete 10-Pack Masterbook, all 10 packs, 12 pp (Zero-Dependency CLI Architecture & argparse Subcommands; subprocess.run Hardening Fixed argv, shell=False & Timeouts; Sanitized Environment Dicts & Popen Process Control; pathlib Path-Jailing, Symlink Defenses & Safe Traversal; Atomic JSON & File Writes Zero Partial-Write Corruption; SHA-256 Integrity Verification & Streaming Hashing; Cross-Platform Windows & POSIX CLI Traps; Structured Logging, Stdout-Stderr Discipline & Exit Codes; unittest Mastery Isolation, subTest, Mocks & Dual-OS CI; Visual Capstone, Architecture Gallery & Prompt-Builder)

Packs that matter most here: Pack 2 (subprocess.run hardening — fixed argv, shell=False, timeouts; the hub shells out to Ollama-adjacent tooling and must never pass unsanitised input), Pack 4 (pathlib path-jailing — the same jail shape the vault's sandboxed read path already enforces), Pack 5 (atomic JSON/file writes — campaign state and outbox writes must never half-land), Pack 6 (SHA-256 integrity verification — the hash discipline every placed handbook PDF in this repo is already verified by).

# PowerShell 5.1 Module Authoring, Session Isolation & Stdlib CLI Toolchains Complete 10-Pack Masterbook (Dec 2026)

Reference set handed over by Glenn, 8 Dec 2026. Written for the Windows leg of the toolchain: PowerShell 5.1 modules with session-only environment isolation, plus the Python stdlib CLI depth and the PowerShell-Python JSON bridge — the shape of Glenn's laptop-side tooling (Windows 11 + WSL2) around the hub and the SVTC OS work. Keep in repo so any agent working the Windows/laptop legs, dual-OS CI, or the PS-Python bridge can read the same source.

- `powershell_51_module_authoring_stdlib_cli_complete_10_pack_masterbook.pdf` — PowerShell 5.1 Module Authoring, Session Isolation & Stdlib CLI Toolchains Complete 10-Pack Masterbook, all 10 packs, 12 pp (Module Anatomy (.psm1-.psd1) & Explicit Exports; Session-Only Env Control, PATH Prepend & Exact Restore; Shadowing Guards & Command Collision Protection; PS 5.1 StrictMode, Error Handling & Native Exit Codes; Advanced Functions, Validation & Safe Argument Passing; ExecutionPolicy, Profile Bootstrapping & Distribution; Pester 5 Unit Testing & PSScriptAnalyzer CI Gates; Python Stdlib CLI Depth argparse, Subprocess & unittest; PowerShell-Python JSON Bridge & Dual-OS CI; Visual Capstone, Architecture Gallery & Prompt-Builder)

Packs that matter most here: Pack 2 (session-only env control with exact restore — the isolation discipline for any laptop-side script that touches PATH), Pack 3 (shadowing guards — command collisions are the classic silent failure on a shared Windows box), Pack 8 (Python stdlib CLI depth — the companion to the Python Stdlib CLI book placed alongside this one), Pack 9 (PowerShell-Python JSON bridge with dual-OS CI — the seam between the Windows shell leg and the Python hub).
