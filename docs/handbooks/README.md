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
