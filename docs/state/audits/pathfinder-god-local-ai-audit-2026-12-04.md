# Pathfinder God — Adversarial Deep Audit #19: Local AI 10-pack lens

**Verdict: NOT RECONCILED — 8 NEW majors, 16 NEW minors. No green light.**

- **Baseline:** main `804b345f0b6c13c5fc0bc747cc0e1737a88d2af1` ("Merge pull request #56", PR-A ruff + ci.yml `.bin` fix; main CI fully green). Verified in the pristine worktree `~/workspace/pfg-localai-audit-worktree` (detached at `804b345`, clean tree). Read-only throughout: no edits, commits, pushes, or PRs; the hub suite was NOT run (execution-risk hold stands); spoke builds/tests cannot run from this VM (no Android SDK).
- **Lens:** Local AI 10-pack master handbook (notes `~/workspace/research_notes/local-ai-master-handbook-notes.md`, 1,509 lines; source `local_ai_complete_masterbook_3_ib7k.pdf`, 24 pp, no date/version/metadata).
- **Scope:** hub first — Ollama client and model defaults, semantic spine (embeddings, vec0 store, RRF fusion, benchmark), GM prompt assembly and builder loops, `/stream` SSE surface, spoke's (non-)existent on-device LLM surface. Hub Python logic beyond its LLM surface and spoke Kotlin logic beyond its LLM surface are out of scope. LexiForge/Tagger/IndiOSINT findings in the notes were NOT imported; every claim below was verified against this repo's code.
- **Dedupe:** read all eighteen earlier audits (#1 morning, #2 Kotlin 4-pack, #3 Docker, #4 Geo+CI/CD, #5 QA, #6 Kotlin 10-pack, #7 Perf, #8 MCP, #9 Windows, #10 Gradle, #11 KG/sqlite-vec, #12 Graphics, #13 Python API, #14 SQL/SQLite, #15 Git/CI-CD, #16 Testing/QA, #17 Android Sec, #18 Docker/DevOps 10-pack — its report exists at `~/workspace/your_files/pathfinder-god-docker-devops-audit-2026-12-04.md`) plus the reconciliation spec. Items already owned by an earlier plan are cited, not re-filed (§5).
- **Tracks:** LA1 Pack 7 embeddings · LA2 Pack 6 structured output + Pack 3 guardrails + Pack 1 sampling · LA3 Pack 4 KV-prefix + Pack 9 benchmarks/CI · LA4 Pack 2 runtimes + Pack 8 delivery + Pack 5 NDK · LA5 dedupe + corrections.
- **Severity key:** VERIFIED = seen in code at `804b345`. SUSPECTED = needs a laptop/device/CI run to confirm. File:line references are to the worktree at `804b345` unless noted.

## 1. Counts

| Class | Count |
|---|---|
| NEW majors | 8 |
| NEW minors | 16 |
| Cited, not re-filed (owned by earlier plans) | 24 items (§5) |
| Verified-clean areas under this lens | 11 (§7) |
| Decisions needed from Glenn | 11 (§8; D1–D11, several cross-repo) |
| Known-unknowns needing laptop/device/CI | 10 (§9) |

One gap found with **no owning plan at all**: TQ1-F6 (no exact tool-call assertion for the hub agent's own tool loop) — see §5.3. It needs an owner, not a re-file.

## 2. Headlines

1. **C9 is real but latent, not live (LA1-C9, MAJOR, latent).** The notes call the mixed-embedding-spaces problem "LIVE". It is not live at `804b345`: `OllamaClient.embeddings()` (default `nomic-embed-text`, `hub/app/llm/ollama_client.py:95`) has **zero production callers**, and every live embedding path uses the spine `OllamaEmbedder` with `embeddinggemma-2:270m` @ 256d (`hub/app/rag/semantic_spine/ollama.py:57`). The index is not currently mixed. But the trap is armed: `search_vector()` (`hub/app/rag/semantic_spine/store.py:329-343`) checks no model identity, `normalize_vector` (`hub/app/rag/semantic_spine/model.py:98`) silently truncates over-long vectors, and `hybrid_search_v2`'s `query_embedding` parameter is untyped. The next caller that wires the chat client's embeddings into the spine silently corrupts retrieval. Pin one model everywhere (notes D1).
2. **Three builder-truth defects (LA2-N4/N5/N6, MAJOR).** The character builder's docstring claims feat-prerequisite, ancestry-HP, bulk, and speed validation the code does not perform; the world builder persists LLM-invented quest-giver names as real campaign rows; and the `save_npc_to_db` GM tool path bypasses all builder validation. These are the Pack 6 "schema validity ≠ semantic truth" failure in live code — and they are distinct from morning H4/PR-F (which owns `process_session` provenance), not duplicates of it.
3. **No KV-prefix discipline at all on the GM path (LA3-1/2/3, MAJOR).** The static system head is cache-friendly in shape, but the appended chronicle/combat tail mutates on every fold/combat change; no `keep_alive`/`num_ctx` is set anywhere on the GM path, so every turn likely pays full prefill; no `n_past`/`n_eval`/KV-hit metric exists and the gateway discards Ollama timing metadata; and there is no compaction trigger at any threshold — the chronicle is unbounded and `_AUTO_FOLD_EVERY = 8` is a turn count, not context pressure.
4. **No measured performance anywhere (LA3-6, MAJOR; LA3-4, minor).** None of Pack 9's four budgets is asserted or mostly measured; zero `llama-bench`/VmHWM/model-RSS measurement exists repo-wide. Every fit claim about the Latitude and the Moto G remains inferred, not measured (notes D10, still unrun).
5. **Container Ollama wiring is dead as written (LA4, MAJOR — shared with Docker audit D2-F1/C8, cited not counted).** `docker-compose.yml:17` and `hub/.env.example:14` set bare `OLLAMA_HOST`, which `Settings` (`env_prefix="PFGOD_"`, `hub/app/config.py:25-30`) ignores; the hub would fall back to in-container `127.0.0.1:11450`. The whole `.env.example` is effectively dead (only `PFGOD_DATA_DIR` carries the prefix; `OLLAMA_TIMEOUT_S=120` disagrees with the code default `600.0`). The native laptop path is unaffected, which is presumably why it went unnoticed. Runtime effect SUSPECTED (needs a compose run).
6. **The hub still defaults to qwen2.5:3b / phi4-mini; the qwen3.5:4b swap has not landed (LA4, confirmation).** Zero `qwen3` hits repo-wide. No Modelfile exists for any hub serving model (the one Modelfile in the repo, `tools/ollama/Modelfile.local-grunt`, is `FROM qwen2.5:3b` for the `local_grunt` dev tool only — the brief's "zero Modelfiles" was wrong literally; see §6.6).
7. **Pack 5 / Pack 8 have no surface in this repo at all (LA4, confirmation).** Zero llama.cpp/JNI/GGUF/`n_threads`/`onTrimMemory` in the spoke; zero Range resume / `.part` / SHA-256 download verification in hub or spoke. The spoke is a state/rendering client; the hub never pulls a model. The one exception to "the hub downloads nothing" is library-internal: faster-whisper's first-use Whisper `tiny` download (`hub/app/api/voice.py:208`), unverified on-device (minor at most).

## 3. NEW findings — majors

### LA1-C9 — Mixed-embedding-spaces default is latent, not live (MAJOR, latent — VERIFIED in code)

- `hub/app/llm/ollama_client.py:95`: `async def embeddings(self, text, model="nomic-embed-text")`.
- `hub/app/llm/gateway.py:376`: `model: str = "nomic-embed-text"` (legacy `/api/embeddings` with `{"model", "prompt"}`, `:376-385`).
- `hub/app/rag/semantic_spine/ollama.py:57`: `model: str = "embeddinggemma-2:270m"`, `dimensions: int = 256` (`:58`); endpoint `http://127.0.0.1:11450` (`:56`); new `/api/embed` with `{"model", "input", "dimensions", "truncate": False, "options": {"num_ctx": ...}}` (`:146`).
- `hub/app/config.py:137-138`: `semantic_model = "embeddinggemma-2:270m"`, `semantic_dimensions = 256`.
- **Why latent, not live:** `OllamaClient.embeddings()` has zero production callers in `hub/` (only its own passthrough at `ollama_client.py:98` → `gateway.embeddings`); `gateway.embeddings()` is called only from that passthrough; `store.search_vector()` is called only from `hybrid_search_v2` (`hub/app/rag/search.py:423`), which has zero production callers passing `query_embedding` (defaults `None` → lexical-only return at `:416-417`). Every live embedding path uses the spine `OllamaEmbedder` with `settings.semantic_model` (`semantic_spine/adapter.py:66-68`, `hub/app/db/repos/sessions_repo.py:238-246`). No nomic vector can reach the spine index at this head.
- **Why still MAJOR:** the guard rails are absent, not present. `search_vector()` (`store.py:329-343`) checks no model identity, and `normalize_vector` (`model.py:98`) silently truncates over-long vectors — a 768d nomic vector would be truncated to 256d and stored without complaint. Pack 7's "Never Mix Embedding Models in One Index" is the exact warning, and the code has no defence against the next caller doing exactly that. No earlier audit named the nomic-vs-embeddinggemma split (KG audit: 0 hits for `nomic`; morning/MCP/Git/CI-CD/SQL/Android-Sec/recon spec: 0; Python API audit's single `nomic` hit only inventories it in verified-clean).
- **Fix shape:** pin `embeddinggemma-2:270m` as the single embedding default (delete or re-point the dead nomic default in `ollama_client.py:95` / `gateway.py:376`) and add a model-identity check to `search_vector()`. Plan LA-A.

### LA2-N4 — Character builder docstring claims validation the code does not perform (MAJOR, VERIFIED)

- `hub/app/agents/character_builder.py:10-11` (docstring) claims feat-prerequisite, ancestry-HP, bulk, and speed validation; the implementation at `:133-186` performs none of it. `CharacterSheetModel` is `extra="allow"` with defaults, so unvalidated fields pass through silently.
- Pack 6 angle: this is the "schema parses, therefore valid" failure — a Pydantic model that accepts anything is not a schema constraint. Distinct from H4/PR-F (provenance), this is about the builder's own contract lying about itself.

### LA2-N5 — World builder persists LLM-invented quest-giver names as real campaign rows (MAJOR, VERIFIED)

- `hub/app/agents/world_builder.py:53-58`: LLM-invented quest-giver names are written into canonical campaign rows. `hub/app/api/generate.py:247-258` is the serving path.
- Pack 6 angle: no post-parse allowlist/grounding check distinguishes an LLM invention from a real entity before it becomes state. The schema is satisfied; the semantics are fabricated — and now durable.

### LA2-N6 — `save_npc_to_db` GM tool path bypasses all builder validation (MAJOR, VERIFIED)

- `hub/app/llm/orchestrator.py:1007-1008` routes the GM tool call to `npc_compiler.py:556-576`, which writes the NPC without going through the builder validation that `character_builder.py` (nominally) provides.
- Pack 6 angle: a second, unvalidated write path to the same tables the builders guard. Any validation added to the builders must also cover this path, or the tool path remains the bypass.

### LA3-1 — No KV-prefix discipline on the GM path; every turn likely pays full prefill (MAJOR, VERIFIED in code; runtime effect SUSPECTED)

- The static system head is cache-friendly in shape: `_build_system_prompt` (`hub/app/llm/orchestrator.py:1262`) is fixed text, and the dynamic `_campaign_block` (chronicle/combat, fenced as untrusted data, `:1346`) is appended after it at `:680` and `:1149`. No timestamp/datetime at line 1 (no datetime refs in prompt construction). The layout half of Pack 4 is satisfied in structure.
- But the tail mutates on every fold/combat change, and **no `keep_alive`/`num_ctx` is set anywhere on the GM path** — zero `keep_alive` hits in `hub/app/` (the only one in the repo is the dev tool `tools/local_grunt.py:214`, `"keep_alive": "30m"`). Hub generate/chat payloads carry only `temperature`/`num_predict`. On the single-resident-model CPU laptop, every hub call can cold-load/evict. Whether every turn actually pays full prefill is SUSPECTED (needs a laptop timing experiment, turn-1 vs turn-2 prefill — see §9.7); the code sets up nothing to prevent it.
- Caveat: slot-pinning/`cache_prompt`/`id_slot` is llama-server-only; the hub runs Ollama, so Pack 4's slot API does not apply verbatim. What applies is `keep_alive` + `num_ctx` + stable-prefix hygiene, all absent.

### LA3-2 — No KV-hit / timing metric anywhere; gateway discards Ollama timing metadata (MAJOR, VERIFIED)

- Zero `n_past`/`n_eval`/KV-hit-metric hits repo-wide. Zero `prompt_eval`/`eval_count` hits — the gateway discards Ollama's timing metadata on every call.
- Pack 4 §4.3's "log n_past vs n_eval" cannot be applied verbatim to Ollama (Ollama exposes no such counters — see §9.7), but the hub does not even retain the timing fields Ollama *does* return. KV reuse is unmeasurable from the hub's side today.

### LA3-3 — No compaction trigger at any threshold; chronicle unbounded (MAJOR, VERIFIED)

- No compaction trigger at any threshold exists. The chronicle is unbounded; "concise" is only a prompt instruction. `_AUTO_FOLD_EVERY = 8` is a turn count, not context pressure — it fires on cadence, not on context fullness.
- Pack 4's 75%-of-`n_ctx` compaction rule has no counterpart anywhere in the hub. Overlaps MP-M4 (GM chat entries grow unbounded in memory, owned by MP-C) at the memory half; this finding is the *context-window* half — the prompt itself grows without a pressure-based trigger.

### LA3-6 — None of Pack 9's four budgets is asserted or mostly measured (MAJOR, VERIFIED)

- The four Pack 9 budgets (decode ≥8–15 tok/s, KV-hit <50 ms, cancel <150 ms, RSS <35% of device RAM) are asserted nowhere and mostly unmeasured. Cancel <150 ms and RSS <35% are N/A for the hub (no native loop; the laptop is not the phone). Decode and KV-hit are the applicable pair — and neither is measured.
- This is the measurement half of PP-M6/PP-M7 (zero deterministic perf metrics; no measured baseline — cited, not re-filed); the Local AI angle is that Pack 9 gives the *specific* budgets and the llama-bench harness shape, neither of which exists here.

## 4. NEW findings — minors

### LA1-m1 — `hybrid_search_v2`'s `query_embedding` parameter is untyped (MINOR, VERIFIED)

- `hub/app/rag/search.py`: `hybrid_search_v2` accepts `query_embedding` with no type, no model-identity check, and no dimension check. Today it has no production caller passing one (defaults `None` → lexical-only). It is the exact seam through which a mixed-space vector would enter the spine — the typed, guarded version of this parameter belongs in plan LA-A alongside the C9 pin.

### LA2-N1 — Only the solo loop passes `attempt_timeout_s`; 7 REST builders rely on the 600 s gateway timeout (MINOR, VERIFIED)

- Only the solo loop passes `attempt_timeout_s`. Seven REST builders rely on the single 600 s gateway timeout (`hub/app/llm/gateway.py:209`, `httpx.Timeout(self._s.ollama_timeout_s)`, `config.py:53` `ollama_timeout_s: float = 600.0`), worst case 3×600 s sequential on a foreground request path. The time half of H3/PR-E owns the unboundedness; this is the per-builder parameterisation gap (Pack 3 guardrail: bound every call site, not just the gateway).

### LA2-N2 — Continuity's 4 LLM calls are unparameterised, with no deadline (MINOR, VERIFIED)

- The continuity path makes 4 LLM calls with no per-call parameters and no deadline. Same family as N1; the continuity loop is the highest-call-count foreground path after the solo loop.

### LA2-N3 — No `repeat_penalty` / `min_p` / `top_p` / seed anywhere (MINOR, VERIFIED)

- Zero hits repo-wide for `repeat_penalty`, `min_p`, `top_p`, or per-call `seed`. Sampling is temperature + `num_predict` only, and the two default sets disagree: config `0.3`/`1200` vs client `0.6`/`700` (see §6.5). Pack 1's "pinned presets per endpoint" half is unmet; Pack 6's DRY sampler is entirely absent. Folds into plan LA-C (presets) — the DRY/repeat_penalty half is new detail, not a separate plan.

### LA2-N7 — Loot/monster free-string traits and runes are unallowlisted (MINOR, VERIFIED)

- Loot and monster builders accept free-string traits/runes with no allowlist check. A builder endpoint with no post-parse allowlist check is the specific Pack 6 angle the brief asked for — verified here, not just in the world/character builders (N4/N5).

### LA2-N8 — `run_with_tools` is a dead prompt-dump stub (MINOR, VERIFIED)

- `hub/app/agents/rules_lawyer.py:443` (per TQ1-F6's citation) — `run_with_tools` currently makes a *single* `generate` call, not a loop; zero callers. It is a dead prompt-dump stub, not an agent loop. There is no multi-step loop to cap in the hub today (`_agentic_chat` is a fixed 2-call sequence, not a loop — no `max_steps`). Pack 6's `max_steps = 5` as a named number is therefore new detail with nothing to attach to yet; if a real loop is ever built, the cap belongs in its spec from day one.

### LA2-N9 — `_agentic_chat` silently replaces unparseable tool args with `{}` (MINOR, VERIFIED)

- On unparseable tool arguments, `_agentic_chat` substitutes an empty dict and proceeds. Silent degradation of a tool call into a no-arg call — the tool runs with invented (empty) inputs rather than failing visibly. Pack 3 guardrail angle: fail the call, don't fabricate its arguments.

### LA3-4 — Zero llama-bench / VmHWM / model-RSS measurement repo-wide (MINOR, VERIFIED)

- Zero hits for `llama-bench`, `VmHWM`, or model-RSS measurement anywhere. No `llama-server`/`llama-bench` shell-out exists (`subprocess`/`os.system`/`Popen`/`llama-server`/`llama-bench`/`llama.cpp`/`llama_cpp`: zero hits across `hub/app`, `hub/*.py`, `spoke_kt`). Pack 9 D10 remains unrun *and* unbuilt here. Folds into plan LA-E.

### LA3-5 — No prompt-budget / schema-contract / recorded-NDJSON stream tests (MINOR, VERIFIED)

- Zero hits for prompt-budget tests, schema-contract tests, or recorded-stream tests. `hub/tests/test_llm_budget.py` pins a 30 s wall-clock turn budget, not a token budget. The recorded-NDJSON replay test shape for `/stream` is new (surface owned by PA-B; the test shape is the new angle). Folds into plan LA-E. Note: `face.py:392`'s unbounded `asyncio.Queue()` is PA-M3 → PA-B (cited, §5).

### LA4-m1 — `hub/gm_local.py:22` hardcodes `localhost:11434` (MINOR, VERIFIED live code)

- Standalone legacy CLI script; bypasses `config.py`; on Glenn's laptop (daemon on 11450) `requests.post` raises a connection error (no try/except in `ask_ollama`). Not the served hub path. One-line fix in plan LA-F. (Also noted by the Python API audit as PA-m18's stale `11434`.)

### LA4-m2 — `tools/command_center/hub_api.py:18` defaults to `127.0.0.1:11434` (MINOR, VERIFIED live code)

- Shipped standalone desktop tool: `raw = os.environ.get("OLLAMA_HOST", "127.0.0.1:11434")`. `installed_models()` (`:49`, `/api/tags`) then silently returns `[]`, and `_pull()` (`tools/command_center/main.py:258`, `/api/pull`) targets the dead port too, unless `OLLAMA_HOST` is set in the environment. Plan LA-F.

### LA4-m3 — `hub/scripts/benchmark_semantic_real.py:70` defaults to `127.0.0.1:11434` (MINOR, VERIFIED)

- Benchmark script `--ollama-url` default is the dead port; overridable via flag. Plan LA-F. (Ironic: the benchmark that would measure the spine defaults to a port nothing listens on.)

### LA4-m4 — No `keep_alive` / `num_keep` / `num_ctx` on any hub Ollama call; no gateway retry; single scalar 600 s timeout vs 30 s turn budget (MINOR, VERIFIED)

- No `keep_alive`, `num_keep`, or `num_ctx` on any hub Ollama call (see LA3-1). **No retries in `gateway.py` or `ollama_client.py`** — zero `retry`/`tenacity`/`backoff` hits; a failed call raises `httpx.HTTPError` → `OllamaError` after a single attempt. Retries exist only at higher layers: `json_builder.py:35` `MAX_ATTEMPTS = 3` with error-feedback (`:82-97`), and `semantic_spine/ollama.py:85-118` `_request` (`max_retries = 3`, sleeps 1 s/2 s, refuses conn-refused and non-429 4xx). A transient Ollama 500/timeout on a chat/generate call fails the turn outright unless the caller retries.
- Single scalar timeout, no connect/read/write split (`gateway.py:209`); only exception is `tags()` overriding `timeout=3.0` (`:393`). Semantic spine uses its own `timeout_s: float = 120.0` (`semantic_spine/ollama.py:60`). `config.py:54` defines `llm_turn_budget_s: float = 30.0`, referenced as a deadline in `solo_loop.py:800,2075,2129` — a 20× mismatch vs the 600 s gateway timeout; whether the budget actually aborts an in-flight gateway call is SUSPECTED (enforcement mechanism not traced).

### LA4-m5 — `OllamaClient(host=…)` parameter is dead; 13 call sites pass a host that is never used (MINOR, VERIFIED)

- `OllamaClient.__init__` stores `self.host = host.rstrip("/")` (`ollama_client.py:33`) but `self.host` is never read anywhere — all traffic goes through `get_gateway()`, which uses `settings.ollama_host`. Thirteen call sites pass `settings.ollama_host` into `OllamaClient(...)` (`npc_compiler.py:270`, `rules_lawyer.py:336`, `solo_loop.py:455`, `campaign.py:230,1077`, `encounter.py:55`, `generate.py:117,175,214`, `loot.py:40`, `maps.py:153`, `orchestrator.py:279,412`) — all misleading no-ops. Plan LA-F (delete the parameter or wire it).

### LA4-m6 — Two embedding endpoints/models; the gateway half looks dead (MINOR, VERIFIED; deadness: no caller found)

- Gateway `embeddings()` uses legacy `/api/embeddings` + `nomic-embed-text` (`gateway.py:376-385`); the live semantic path uses `/api/embed` + `embeddinggemma-2:270m` (`semantic_spine/ollama.py:146`). Both are real Ollama endpoints, but the gateway path's only caller is its own definition (`ollama_client.py:95-98`). The nomic default is configured but (apparently) never invoked in the served hub. This is the dead-code half of LA1-C9; plan LA-A deletes or re-points it.

### LA4-m7 — Whitepaper still claims Ollama on `11434` (MINOR, VERIFIED; docs, already tracked)

- `docs/WHITEPAPER_ARCHITECTURE_v1.md:174` (`nomic-embed-text` on `:11434`) and `:455` (`ollama serve` on `0.0.0.0:11434`). Already recorded as out-of-scope in `VERIFY.md:125` (BP-06 WP-9 truth pass). Plan LA-F (docs sweep).

## 5. Dedupe — cited, not re-filed

Every item below is owned by an earlier plan. Do not re-plan it; the Local AI lens adds at most the noted angle.

| Local AI item | Owning plan | Evidence |
|---|---|---|
| KG-M1 two Retrievers disagree | **KG-A** | "Two live Retrievers disagree on schema; one path is dead or silently empty on the live DB" — gates on the laptop `.tables` check (§9.6) |
| KG-M3 no embedding cache / per-chunk SHA-256 cache (notes C10, D2) | **KG-B** (KG-M22 rides same pass) | "No embedding cache anywhere in the spine; every rebuild re-embeds the full corpus" — see §6.2 |
| KG-M5 `search_vector()` bypasses model-identity guard | **KG-C** | Guard bypass at `store.py:329-343`; the fix pass is KG-C's, LA-A only adds the nomic-default pin |
| KG-M7 1.0/0.8 RRF weight unjustified | **KG-D** | "The 1.0/0.8 RRF weighting is unjustified by any test, benchmark, or comment" — any reranker/RRF second stage (notes D4) must go through KG-D's weight-sweep first |
| KG-M8 1-hop graph expansion absent | **KG-E** | "1-hop graph expansion is absent from hub RAG; the infrastructure is built and dead" |
| KG-M11 task prefixes never used (notes C14, D8) | **KG-F** | "Task prefixes are never used; EmbeddingGemma expects them" — `query_prefix`/`document_prefix` default `""` (`ollama.py:60-61`), zero `search_document`/`search_query` hits |
| KG-M13 no golden Recall@5 | **KG-G + TQ-A** | "No golden Recall@5 test against the real rules DB or a real embedder"; TQ-A: "Golden Recall@5 CI gate (TQ1-F1, TQ1-F2, TQ1-F4, TQ1-F5, TQ1-F3 minor; KG-M13 cited)" |
| KG-M22 sessions cache keys by sha256(text) only | **KG-B** (same pass) | "The sessions embedding cache keys by text only — a live instance of the §11.6 bug class" (`sessions_repo.py:209,231,275`); adjacent: `session_embeddings` exported/imported via `portability.py` with no model provenance |
| MP-M4 GM chat entries unbounded | **MP-C** | "GM chat entries grow unbounded in memory; no cap, eviction, paging, or persistence" — the Pack 3 §3.3 / Pack 4 §4.2 context-budget surface |
| MP-M5 spoke sends zero turn context | **MP-C** | "Spoke sends zero turn context and cannot see, bound, or resume the hub's context" |
| MP-M6 no response-size cap | **MP-C** | "No response-size cap on any GM/ask/turn path; narration accumulates with O(n²) per-chunk work" |
| PA-M1 WS Q&A never authenticates | **PA-A** | "The WebSocket Q&A path never authenticates — VERIFIED (worst finding in this audit)" |
| PA-M2 WS accepts before authenticating | **PA-A** | "WebSocket accepts before authenticating — VERIFIED" (`ask.py:127` accept precedes the check at `:139`) |
| PA-M3 unbounded SSE queue | **PA-B** | "Unbounded SSE queue — VERIFIED" (`face.py:392` creates an unbounded `asyncio.Queue()`) |
| PA-M4 no SSE heartbeat | **PA-B** | "No SSE heartbeat — VERIFIED" |
| PA-M5 no disconnect check | **PA-B** | "No disconnect check on the SSE path — VERIFIED" (zero `is_disconnected` hits in `hub/`) |
| TQ1-F1 no recall threshold gate | **TQ-A** (real-data half KG-G) | "No recall threshold gate — the only recall assertion is `> 0.0`" (`test_semantic_benchmark.py:43`) |
| H3 unbounded LLM calls | **PR-E** | "Session-continuity LLM calls are unbounded (up to 600 s each, 3× sequential) on a foreground request path — VERIFIED" — owns the Pack 3 pitfall #6 / Pack 6 `max_tokens` *time* half; the step-count cap (`max_steps=5`) as a named number is new detail (§4, LA2-N8) |
| H4 fabricated records persisted | **PR-F** | "`process_session` GM tool persists LLM-fabricated session records into canonical state — VERIFIED" — Pack 6's own rule (schema validity ≠ semantic truth) does not replace PR-F's validate-before-`save_session`; LA2-N5/N6 are the *other* fabrication write paths |
| M3 sqlite-vec silently degrades | **PR-J** | "sqlite-vec: silent no-vec build + silent per-query fallback to a full-corpus scan… — VERIFIED" — the Pack 7 int8/vec0 shape question is *not* M3; M3 is the fail-loud half |
| Pack 7 int8 vectors (notes C7, D3) | **KG-D4 (decision, already recorded)** | KG audit: "The book's remaining hub value is the int8 + PARTITION KEY upgrade…" and D4: "Hub int8 + PARTITION KEY for `chunk_vectors`? Float32 only today; int8 is ~4× smaller on the vec0 copy (~33 MB at 43k chunks, 256-d)…" — with the qualifier the notes repeat (the `entries.embedding` float32 blob is a second copy that would still dominate; recall impact unmeasured) |
| Pack 7 768-dim math vs hub 256d (notes C8) | **Already computed in KG audit** | "Sizing arithmetic (256-d default): float32 = 1,024 B/vec, int8 = 256 B/vec (4×). At 43k chunks: float32 vector bytes ≈ 44.0 MB, int8 ≈ 11.0 MB" — do not re-quote the book's 300 MB figure. Hub vec0 is float32-only (`store.py:76`, `struct.pack` at `:240`); int8 needs DDL + scale column + dequantize + manifest bump + rebuild — not worth it at 1 KB/chunk |
| Pack 9 CI template: SHA real, `uv` assumed, no `paths:`/`concurrency:` (notes C13, D11) | **GC-A + GC-B + PA-J** | GC-A owns `paths:`/`concurrency: cancel-in-progress`/`permissions`/`timeouts`; GC-B owns SHA pinning incl. verified `actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683 # v4.2.2` (same SHA notes C13 verifies; `ci.yml` still shows `actions/checkout@v4` at :23/:50/:82); pip→`uv` migration undecided (Python D10, carried in notes D11) |
| Port split in compose (11434 vs 11450) | **Docker audit D2-F1/C8** | "The compose stack does not point the containerised hub at either working endpoint" — host-Ollama half is verified-clean (§7.1). LA4's container major (§2.5) is the same root cause; the `.env.example`-wide deadness (§4, LA4-m4's timeout mismatch) rides in the same fix |
| Temperature-default drift (0.6 vs 0.3) | **Docker audit D-m3** | "`OLLAMA_NUM_PREDICT=700` / `OLLAMA_TEMPERATURE=0.6` vs code defaults 1200 / 0.3 (`config.py`)" — `.env.example` drift, not a new Local AI finding |

### 5.1 Genuinely new angles from the Local AI lens (not owned by any earlier plan)

Zero hits across all nine earlier PFG audit reports + recon spec for each of: `speculative`, `llama-bench`, `KV-prefix`/`kv-cache`/`n_past`/`cache_prompt`/`id_slot`, `qwen3`, `json_schema`, `max_tokens`/`num_predict`, `Modelfile`. The new angles are: C9 never-mix rule (latent, LA1-C9); Pack 6 `response_format: json_schema` strict + `additionalProperties: false` (hub uses Ollama `format="json"` only — see §7.6; grammar-constrained, not schema-constrained); Pack 1 sampling presets per endpoint + model swap qwen2.5:3b → qwen3.5:4b (notes F3/C6, D9); Pack 4 KV-prefix layout + 75% compaction trigger + log-`n_past`-vs-`n_eval` verification (structure satisfied, verification missing); Pack 6 DRY sampler / `repeat_penalty` (zero hits anywhere); Pack 6 `max_steps = 5` as a named loop cap (no loop to cap today); Pack 7 reranker second stage (notes C15, D4 — decision, not a drive-by); Pack 9 `llama-bench` acceptance run + four budgets (unrun); Pack 9 recorded-NDJSON stream-parser tests (new test shape; surface PA-B).

### 5.2 Not findings in this repo

- **Pack 7 VLM / `--mmproj`** — NEW as a capability, but zero VLM hits anywhere; no home in this repo (Vision-Engine decision D7 in the notes). Do not file as a PFG finding.
- **Pack 6 speculative decode** (notes C5, D8) — NEW as a decision; N/A as work (llama-server flags, hub is Ollama, Latitude CPU-only — `-ngl 0`, ceiling 9–12B not 14B).
- **Pack 5 n_threads correction** — repeat, not new; N/A for this repo (see §6.4).

### 5.3 TQ1-F6 has NO owning plan — gap, not dedupe

TQ1-F6: "No exact tool-call assertion for the hub agent's own tool loop" (`rules_lawyer.py:443` `run_with_tools`; `test_tool_loop.py:26-90` asserts execution results only, never selection). It appears in the TQ audit only as a finding — **no TQ-A…TQ-H plan lists it**. TQ-A covers F1/F2/F4/F5/F3; MP-F owns golden tool-selection evals for "chain-mcp's 6 tools + local_grunt's 1 tool only — it does not cover the hub's in-process agent tools." The Local AI lens's Pack 6 / Pack 3 tool-call-accuracy angle therefore lands on an **unplanned** finding. Recommend the coordinator assign TQ1-F6 to a plan (or fold its assertion into TQ-A) rather than letting this audit re-file it. Plan LA-H below is the draft assignment.

## 6. Corrections — to earlier audits, to the notes, and to the brief

### 6.1 C9 "LIVE" → latent (notes correction, VERIFIED)

The notes' C9 calls the mixed-embedding-spaces problem LIVE. At `804b345` it is latent: zero production callers of `OllamaClient.embeddings()`, every live path on `embeddinggemma-2:270m`. The notes' own hedge ("verify whether the chat path's embeddings ever land in the spine index") resolves to **they don't**. The finding survives at MAJOR-latent because the guard rails are absent (§3, LA1-C9), not because the index is mixed today.

### 6.2 C10 per-chunk cache vs KG phrasing — notes accurate, but not new (KG-M3 already drew the distinction)

KG-M3 heading (verbatim): "No embedding cache anywhere in the spine; every rebuild re-embeds the full corpus (VERIFIED, cost only)". Body: "The only `sha256` uses in the spine are `model.py:39` (`RuleRecord.identity()`…), `store.py:52` (`_source_stamp`), and `store.py:298-300` (`row_digest`, a post-build integrity fingerprint, not a cache key)." And: "`_source_stamp` (`store.py:44-52`) hashes file stats only — `(path.name, info.st_size, info.st_mtime_ns)`… so any `rebuild_rags.py` run changes mtime, the stamp changes, and the spine goes stale… the stamp is stat-based by construction, not a content proof."

Worktree confirms both halves of C10: manifest hygiene exists (`store.py:147-148, 182-183, 211-212, 304-305` record `model_identity` + `dimensions`; `search()` fail-fasts at `:554-555`); per-chunk skip cache does not (no `emb_cache`/`embedding_cache` in the spine). KG-M16 adds the same point from the manifest angle ("`source_stamp` is size+mtime, not content"). **Verdict: notes C10 is correct; do not re-file as a new finding — it is KG-M3/KG-B, with the KG-M22 key fix riding in the same pass.** New angle only: content-derived chunk IDs already exist (`RuleRecord.identity()`, `ChunkRecord.chunk_id()`) but `build()` never skips unchanged chunks, so every ETL rebuild forces a full ~43k-chunk re-embed.

### 6.3 Pack 2's 11434 vs the notes' own 11450 — book contradicts itself three ways; 11450 wins

Notes locations (verified in the notes file): §2.1 runtime chooser shows Ollama at `http://127.0.0.1:11434/v1`; §2.3 names `OLLAMA_HOST=127.0.0.1:11450`; §7.1 code posts to `http://127.0.0.1:11450/api/embed`. Worktree: `hub/app/` is uniformly 11450 — `config.py:49`, `ollama_client.py:30`, `semantic_spine/ollama.py:56`; `hub/tests/test_config_ollama.py:24-44` asserts 11450 as default; PA audit: "zero `11434` hits in `hub/app/`". Worktree `AGENTS.md`: "do not let a local `.env` override it with `11434`". Stray 11434s are all outside the served hub path: `hub/gm_local.py:22` (legacy script), `hub/scripts/benchmark_semantic_real.py:70` (script default), `hub/tests/test_config_ollama.py:39` (fixture), `docker-compose.yml:17` (in-container service DNS — Docker D2-F1/C8), `tools/command_center/hub_api.py:18` (desktop tool default), whitepaper `:174`/`:455` (stale docs). 11450 wins everywhere for host Ollama.

### 6.4 Pack 5 n_threads 2–4 vs Dimensity 6300's 2 performance cores — REPEAT, not new; N/A for this repo

Android Audio notes §11.13 (verbatim): "`n_threads = 4` is wrong for the Dimensity 6300's core layout… The Moto G 2025's Dimensity 6300 has **2× Cortex-A76 performance cores + 6× Cortex-A55 efficiency cores** — there are only two performance cores. Four threads means two land on A55s. `n_threads = 2` may beat 4 on RTF…" Local AI notes C3 repeats the same correction (and notes the Audio book itself still prints `n_threads=4` in its tables — the correction lives only in §11.13/→Glenn). For Pathfinder God this is **N/A**: zero `llama.cpp`/`libllama`/`llama_memory` hits anywhere in `hub/`, `spoke_kt/`, `tools/`; zero GGUF hits in the spoke (the two `llama` grep hits are just the string `"ollama"` as a backend label, `HubApi.kt:174`, `GmChatScreen.kt:428`); no `onTrimMemory` in the spoke. The correction belongs to LexiForge/Tagger, not this repo.

### 6.5 Pack 5 <1.2 GB peak RSS vs Pack 1's 2.2 GB for 3B — internal contradiction confirmed; Pack 1 wins

Pack 1 §1.3: 3B Q4_K_M ≈ **2.2 GB at 4K ctx**. Pack 5 §5.3: peak RSS **"<1.2 GB for 1B–3B Q4_K_M"**. Pack 9 §9.3 RSS budget <35% of device RAM (= 1.4 GB on a 4 GB phone) sides with Pack 5. Dec 3 deep dive: "A 3B model (Qwen2.5:3B, Phi-4-mini, SmolLM3-3B) is **not a realistic daily phone model on 4GB** — file 1.9–2.5GB plus KV cache/runtime exceeds usable RAM"; "Android + OS leave roughly 2–2.5GB usable for an app." 2.2 GB loaded vs 2–2.5 GB usable leaves nothing for the OS — consistent with Pack 1, inconsistent with <1.2 GB. **Verdict: Pack 1's figure wins; read Pack 5's budget as a 1–1.7B budget.** Caveat (deep dive's own): fit is "inferred from file size + published RAM guidance… labelled **unverified on this exact hardware** throughout" — nothing was measured on Glenn's Moto G. Also N/A for this repo in the on-device sense (no on-device model; the hub runs on the Latitude, not the phone).

### 6.6 Brief correction — a Modelfile DOES exist (dev tool only)

The brief said "verify no Modelfile pattern (expected none)". One Modelfile exists: `tools/ollama/Modelfile.local-grunt` — `FROM qwen2.5:3b`, `PARAMETER num_ctx 16384`, `PARAMETER temperature 0.2` — consumed by `tools/ollama/Create_Local_Grunt.ps1:11-16` (`ollama create pf-grunt:3b -f $modelfile`). It belongs solely to the `local_grunt` dev tool; the hub's serving models (`phi4-mini`, `qwen2.5:3b`, `embeddinggemma-2:270m`) have no Modelfile and are used as stock Ollama pulls. No finding; the record is corrected.

### 6.7 Brief correction — "the hub downloads nothing" has one library-level exception

Faster-whisper's first-use Whisper `tiny` download: `hub/app/api/voice.py:208` (`_ASR_MODEL = WhisperModel(_ASR_SIZE, device="cpu", compute_type="int8")`, `_ASR_SIZE = os.environ.get("PFGOD_ASR_MODEL", "tiny")` at `:86`). No SHA/Range handling in repo code; whether the model is already cached on Glenn's laptop / whether the library verifies it was not verified (read-only, no laptop run). MINOR at most; it is the one exception to "the hub downloads nothing". (Campaign-backup `download_*` endpoints in `campaign.py:522,558,630` are server→client exports, not model delivery.)

### 6.8 Pack 4 slot-pinning is llama-server-only; the hub runs Ollama (notes C12 caveat stands)

Pack 4's `llama_memory_seq_rm` is verified current (upstream: old `llama_kv_cache_seq_rm` removed, `llama_kv_self_seq_rm` also deprecated; new API takes `llama_memory_t` via `llama_get_memory`). But slot-pinning/`cache_prompt` is llama-server-only; the hub runs Ollama and has no such API. Do not file the missing slot API as a hub gap — the applicable Pack 4 surface is `keep_alive` + `num_ctx` + stable-prefix hygiene (LA3-1) and the 75% compaction trigger (LA3-3).

### 6.9 Pack 6 is GPU-shaped and one generation behind (notes C5/C6 stand)

Speculative example uses `-ngl 99 -ngld 99` + 14B target; Latitude is CPU-only, `-ngl 0`; interactive ceiling 9–12B; example model is qwen3:8b — real tag, but not Qwen3.5; hub still defaults qwen2.5:3b and phi4-mini. The hub's model table (VERIFIED): `ollama_client.py:43` `model: str = "phi4-mini"` (`generate`), `:76` same (`stream`), `:106` `model: str = "qwen2.5:3b"` (`chat`), `:136` same (`chat_stream`); `config.py:50` `ollama_model = "phi4-mini"`, `:72` `model_chat = "qwen2.5:3b"`, `:73` `model_reasoning = "phi4-mini"`, `:74` `model_builders = "qwen2.5:3b"`, `:75` `model_continuity = "qwen2.5:3b"`, `:137` `semantic_model = "embeddinggemma-2:270m"`. Repo-wide literal counts: `qwen2.5:3b` 15, `embeddinggemma-2:270m` 15, `phi4-mini` 13, `pf-grunt:3b` 8, `nomic-embed-text` 2, `deepseek-chat` 1 (commented-out only, `hub/.env.example:24-27`). `qwen2.5-coder:1.5b`: zero code hits — prose only, a model observed resident on Glenn's laptop, not a configured model. Cloud fallback: none in code (VERIFIED) — `hub/app/llm/backends.py` documents a local-only 2-tier fallback (1. Ollama, 2. raw FTS5 excerpts).

### 6.10 Pack 9 CI template (notes C13 stands)

Checkout SHA `11bd7190…` is the real v4.2.2 SHA, but the template assumes uv (hub has no uv.lock — Python D10), has no `paths:`/no `concurrency:`, and is a token-blocked workflow-file change (draft-from-here; Glenn applies via browser). Its recorded-stream test half is directly the hub's `/stream` gap (unbounded `asyncio.Queue()` at `face.py:392`, no heartbeat, no Last-Event-ID) — surface PA-B, test shape new (LA3-5).

### 6.11 Stale framing corrected (carried from audits #16/#17)

The notes' Pack 9 PR-B framing ("needs a bug hunt, job logs are 403 unauthenticated") is stale — the browser read DID happen and found the root cause (orphaned `@Composable`, compile failure, not a test failure); the fix is in at head `5509b5a`, CI on it unchecked. The "not a flake" classification was right; the "bug hunt needed" part is done. PR-C #58 remains blocked on the execution-risk flag — its branch content was not fetched, diffed, checked out, or otherwise processed in this audit.

## 7. Verified-clean areas under the Local AI lens

1. **Ollama port 11450 uniform in `hub/app/`** — `config.py:49`, `ollama_client.py:30`, `semantic_spine/ollama.py:56`; asserted by `hub/tests/test_config_ollama.py:24-44`. Native Ollama API throughout; zero `/v1/chat/completions` hits in `hub/app/`. Tool-calling supported via `payload["tools"]` (`gateway.py:331-357`; `ollama_client.py:114` docstring).
2. **Spine manifest hygiene (notes C10 "DONE" half)** — `model_identity` + `dimensions` recorded at `store.py:147-148, 182-183, 211-212, 304-305`; `search()` fail-fasts on mismatch at `:554-555` ("Embedding model or dimensions changed; rebuild index"). Caveat, not clean: `search_vector()` bypasses the guard — owned as KG-M5 → KG-C.
3. **L2 normalisation on all embedding paths** — `model.py:100-114` (rejects non-finite/zero-magnitude, divides by magnitude), applied at `ollama.py:162`, `store.py:240`, `store.py:364`. Pack 7's "L2-normalize for cosine == dot product" is already the code. (KG verified-clean.)
4. **Chunking inside the book's band, context-prefixed** — target 1800 chars / overlap 200 (`chunker.py:13-14`, `store.py:150-151`) ≈ 450 tokens, ~11% overlap vs the book's 350 tok + 15%; `ChunkRecord.embedding_text` prepends `Edition/Category/Name/Source` header (`model.py:70-74`). Pack 2's 350-token size is tuning, not a gap. (KG verified-clean.)
5. **Static system prefix first, dynamic state after (Pack 4 layout already satisfied in structure)** — `_build_system_prompt` (`orchestrator.py:1262`) is fixed text; the dynamic `_campaign_block` (chronicle/combat, fenced as untrusted data, `:1346`) is appended *after* it at `:680` and `:1149`. No timestamp/datetime at line 1. What is missing is only verification (§3, LA3-1/2/3).
6. **`format="json"` grammar-constrained JSON on all builder paths** — `json_builder.py:88-89`, `continuity.py:313,318,458` (with `temperature=0.0`), documented at `ollama_client.py:53`. Pack 1 §1.6 / Pack 3 pitfall #5 (markdown-fenced JSON) is substantially addressed for *syntax*; Pack 6's schema-constrained upgrade (`response_format: json_schema`, strict + `additionalProperties: false`) is the new angle (§5.1), not a re-file.
7. **`num_predict` (max_tokens) caps on every builder call site** — 400–1500 (`character_builder.py:113`, `continuity.py:556`, `encounter_builder.py:301`, `loot_generator.py:125`, `map_maker.py:1052`, `monster_builder.py:162`, `npc_compiler.py:302`, `solo_loop.py:654,2085`, `world_builder.py:120`); `config.py:51` `ollama_num_predict = 1200`. Pack 6's "always set explicit cap" is met; the unboundedness in this repo is *time* (H3 → PR-E), not tokens.
8. **FTS5 sanitisation on live MATCH paths** — `hub/app/rag/_fts.py:47-86` (`build_match_query`); all live paths go through it (KG verified-clean; legacy fallback survives only as KG-M9 → KG-D).
9. **SSE endpoint is auth-gated (contrast PA-M1)** — `hub/app/api/face.py:386-387` returns 401 via `face_authorized` before streaming; `X-Accel-Buffering: no` already present (`:416`). (PA verified-clean.)
10. **sqlite-vec + RRF k=60 already built** — `store.py:76` (`chunk_vectors USING vec0(embedding float[…])`), `fusion.py` `rrf_k=60`, wired in `adapter.py:81`. Pack 2/7's RAG pipeline shape is present; the gaps are the ones already owned (KG-B/C/D/G). Failure mode is silent degradation (M3 → PR-J), not absence.
11. **Pack 4 slot-pinning / Pack 5 NDK / Pack 6 speculative decode / Pack 8 model delivery — N/A, not gaps.** Hub runs Ollama (no `cache_prompt`/`id_slot` API, no llama-server flags); no llama.cpp, no GGUF, no model downloads in this repo (§6.4, §6.7). The spoke is a state/rendering client per worktree `AGENTS.md` ("no LLM, no rules logic on-device beyond the bundled FTS5 read path"). Docker audit G4 owns the adjacent question (how models get into `ollama_data`).

### 7.1 Gateway shape (VERIFIED, for the record)

- Base URL: `gateway.py` builds every call as `f"{self._s.ollama_host}/api/..."` — `_post_generate` (`:217`, `/api/generate`), `stream` (`:289`, `/api/generate`), `chat` (`:331`, `/api/chat`), `chat_stream` (`:357`, `/api/chat`), `embeddings` (`:384`, `/api/embeddings`), `tags` (`:393`, `/api/tags`).
- Pooled client: one shared lazy `httpx.AsyncClient` (`gateway.py:201-214`, `trust_env=False`), process-wide singleton via `get_gateway()` (`lru_cache`, `:~440`); semaphore `llm_gateway_max_inflight = 1` (`config.py:58-59`), priority queue `maxsize=100` (`config.py:60`), result cache for `builder`/`json`/`rules`/`reasoning` tasks, TTL 600 s / 256 entries (`config.py:63-65`).
- Two competing default sets exist (config `0.3`/`1200` vs client `0.6`/`700`) — see LA2-N3 / §6.5-adjacent; the presets plan (LA-C) reconciles them.
- `POST /generate/{kind}` is free-text (no schema); the gateway cannot pass a schema through (`gateway.py:225-258` `format: str | None` passthrough; `chat()`/`chat_stream()` have no `format` param). Zero `response_format`/`json_schema`/GBNF hits anywhere in the hub.

## 8. Decisions needed from Glenn (D1–D11, from the notes §12 — carried, with this audit's evidence attached)

- **D1 Hub embedding-model pin (gates LA-A).** Pin one model everywhere, or confirm the chat path never writes to the spine index? This audit confirms the latter at `804b345` (zero callers) — the pin is hygiene against the next caller, not a live fix. Options: (a) re-point `ollama_client.py:95` / `gateway.py:376` to `embeddinggemma-2:270m` @ 256d; (b) delete the dead nomic default and the gateway `embeddings()` path entirely.
- **D2 Hub per-chunk SHA-256 cache (KG-B, gates KG-M3/KG-M22).** Already recorded as KG D5. This audit adds: content-derived chunk IDs already exist (`RuleRecord.identity()`, `ChunkRecord.chunk_id()`), so the cache key exists — `build()` just never skips.
- **D3 Hub int8 adoption (KG D4).** Already recorded. This audit confirms int8 is not a drop-in (float32-only vec0, `store.py:76, :240`; needs DDL + scale column + dequantize + manifest bump + rebuild) and not worth it at 1 KB/chunk unless the `entries.embedding` second copy is also addressed; recall impact unmeasured (§9.8).
- **D4 Hub reranker second stage after RRF k=60 (gates LA-G).** Zero `rerank` hits anywhere in this repo. Decision, not a drive-by: adopt a reranker (book's "~40 ms for top-30 → top-5" is the book's figure, untested here) or declare RRF k=60 the final stage. Any reranker work must go through KG-D's weight-sweep first (KG-M7).
- **D5 LexiForge downloader Pack 8 adoption (K3 — cross-repo).** Not a Pathfinder decision; recorded for the LexiForge thread. Tagger already built it (WhisperModel.isReady() SHA-256 + `.part` + installVerifiedPart).
- **D6 Pack 10 Template 1 as the LexiForge/Tagger engine work order (cross-repo).** Not a Pathfinder decision.
- **D7 VLM scope for Vision-Engine (cross-repo).** No VLM surface in this repo; do not file here.
- **D8 Speculative decode on the Latitude (gates nothing here).** 9B + 0.8B draft at `-ngl 0`; llama-server flags, hub is Ollama, Latitude CPU-only, ceiling 9–12B not 14B. N/A as work unless the hub ever grows a llama-server path.
- **D9 Model swaps — qwen2.5:3b → qwen3.5:4b, hub + TCS (gates LA-C).** Vault already done (qwen3.5:4b since PR #30); hub and TCS still pin qwen2.5:3b. Zero `qwen3` hits in this repo — the swap has not landed anywhere here. Also decides the sampling presets (config 0.3/1200 vs client 0.6/700) and whether the `local_grunt` Modelfile (`FROM qwen2.5:3b`, `num_ctx 16384`, `temperature 0.2`) moves with it.
- **D10 llama-bench acceptance run on Moto G + Latitude (gates LA-E).** Still unrun. `llama-bench -p 512 -n 128 -t 2 -fa 1 -ctk q8_0 -ctv q8_0 -r 3 -o json` on the Moto G (Termux/adb) and the Latitude (WSL2), plus VmHWM across 5 turns. All fit claims are inferred, not measured, on Glenn's exact hardware.
- **D11 Pack 9 zero-GPU CI gate (Python D10 rides along; gates LA-E's CI half).** Checkout SHA verified real; the template assumes uv (hub has no uv.lock), no `paths:`/no `concurrency:`; workflow edits are token-blocked — draft-from-here, Glenn applies via browser. GC-A/GC-B own the workflow shape.

## 9. Known-unknowns (need Glenn's laptop, device, or a CI run)

1. **llama-bench acceptance run — still unrun** (notes D10; §8 D10). All fit claims inferred, not measured, on Glenn's exact hardware.
2. **Ollama on 11450 live behaviour** — is the daemon up, which models are actually pulled (`phi4-mini`, `qwen2.5:3b`, `embeddinggemma-2:270m` per `config.py:71-75,137` + Docker G4), and does `/api/tags` agree with `config.py`'s `model_for()` table (`:104`)? Laptop check only.
3. **EmbeddingGemma model-card prefix check** (notes C14 / KG-F / KG-M11) — whether `search_document:`/`search_query:` prefixes help Recall@5 via Ollama `/api/embed` (which takes no task parameter; prefixes would be manual text prepends). Needs a laptop recall measurement before/after, not a blind flip. (Cross-repo note: the vault's Local AI track verified the prefix claim against the model card on the web, 5 Dec 2026 — queries `"task: search result | query: {content}"`, documents `"title: {title | "none"} | text: {content}"`; that verification is for the vault's use, not a Pathfinder measurement.)
4. **PR-C #58 content still blocked** (recon spec §12, 5 Dec ~03:10 UTC): branch `feat/wal-connect-vacuum-exports`, head `7018a25`, tripped an execution-risk flag on fetched content. Merge loop stopped at C; SQ-A (shared connect factory) gated on Glenn's fresh go-ahead; #59, #61–#65, #67–#70 unattempted in sequence. Not verified by this audit; recorded from the spec — do not fetch/diff/check out.
5. **PR #71 head `5509b5a` CI unchecked.** The orphaned-`@Composable` root cause was found by a browser read of the failed job log and fixed by a one-line removal; CI on the new head has not been seen. (The recon spec's "PR-B #71 red, deterministic" entry describes the old heads `bd50d12`/`081498f`, not `5509b5a`.)
6. **Live rules-DB shape, v1 vs v2** (KG-M1 / KG-A): `sqlite3 data/pathfinder_rag.db ".tables"` on the laptop — decides which Retriever lives. Unresolvable from the worktree (`data/` gitignored/absent).
7. **KV-prefix hit rate on Ollama** — Ollama exposes no `n_past`/`n_eval` counters, so Pack 4 §4.3's "log n_past vs n_eval" cannot be applied verbatim to the hub; reuse can only be inferred from TTFT measurements. Needs a laptop timing experiment (turn-1 vs turn-2 prefill), not a code read.
8. **int8 recall impact on 256d EmbeddingGemma vectors** (KG D4) — unmeasured; needs a laptop comparison before any store change.
9. **Reranker latency/accuracy** (notes: "top-30 → rerank top-5 in ~40 ms") — no reranker exists to measure; the 40 ms figure is the book's, untested here.
10. **WS auth behaviour on the LAN with a key configured** (PA-M1/PA-M2 laptop run, AS D-8) — confirms how much of PA-A/AS-A is real vs theoretical. Also: whether the 30 s `llm_turn_budget_s` actually aborts an in-flight 600 s gateway call (LA4-m4, SUSPECTED).

## 10. Ranked implementation-PR plans (drafts only — plans, not builds)

Suggested order: **LA-A + LA-F first** (code-only, no decisions), then **LA-B**, then **LA-D**, then **LA-E** after D10/D11, then **LA-C** after D9, then **LA-G** after D4 + KG-D, with **LA-H** assigned to the TQ coordinator. Workflow-file parts are draft-from-here (token lacks workflow scope — Glenn applies via browser, with the full YAML in the plan).

### LA-A — Pin one embedding model; guard `search_vector()` (LA1-C9, LA1-m1, LA4-m6)

- Re-point or delete the dead nomic default (`ollama_client.py:95`, `gateway.py:376`); type `hybrid_search_v2`'s `query_embedding` and check model identity + dimensions in `search_vector()` (`store.py:329-343`); add a regression test that a 768d vector is rejected, not silently truncated (`model.py:98`).
- Acceptance: zero `nomic-embed-text` defaults in `hub/app/`; a mismatched-dimension embedding raises instead of truncating; hub suite green.
- Gated by D1 (pin choice).

### LA-B — Builder validation truth (LA2-N4/N5/N6 + json_schema upgrade)

- Fix or retract the character-builder docstring claims (`character_builder.py:10-11` vs `:133-186`); add the claimed feat-prereq/ancestry-HP/bulk/speed checks or document them as unvalidated. Add a grounding/allowlist check before the world builder persists invented quest-giver names (`world_builder.py:53-58`, `api/generate.py:247-258`). Route `save_npc_to_db` (`orchestrator.py:1007-1008`, `npc_compiler.py:556-576`) through the same validation as the builders.
- Upgrade builder JSON from Ollama `format="json"` to schema-constrained output (`response_format: json_schema`, strict + `additionalProperties: false`) where the gateway supports it; thread a `format` parameter through `gateway.chat()`/`chat_stream()` (`gateway.py:225-258` currently passthrough-only). Note: schema validity ≠ semantic truth — this plan does not replace PR-F's validate-before-`save_session`.
- Acceptance: docstring matches code (or the checks exist); an invented quest-giver name is rejected or flagged before persistence; an NPC written via the tool path passes the same validation as via the builder; a builder response violating the schema is rejected, not repaired silently; hub suite green.

### LA-C — Sampling presets per endpoint + model swap (LA2-N1/N2/N3, D9)

- Reconcile the two default sets (config `0.3`/`1200` vs client `0.6`/`700`) into pinned presets per endpoint (GM chat, builders, continuity, JSON); add `repeat_penalty`/`min_p`/`top_p`/seed where Ollama honours them; parameterise the continuity calls (LA2-N2) and pass `attempt_timeout_s` from the REST builders (LA2-N1).
- Acceptance: every LLM call site names its preset from one table; no bare temperature/`num_predict` defaults diverge; hub suite green.
- Gated by D9 (qwen3.5:4b swap + preset values are Glenn's call).

### LA-D — KV-prefix discipline, compaction trigger, timing retention (LA3-1/2/3, LA4-m4)

- Set `keep_alive` + `num_ctx` on GM-path calls; retain Ollama timing metadata (`prompt_eval_count`, `eval_count`, `total_duration`) from gateway responses and log TTFT per turn; add a context-pressure compaction trigger (75% of `num_ctx`, replacing/augmenting the turn-count `_AUTO_FOLD_EVERY = 8`); add the missing gateway retry (single-attempt today) with jitter, or document the single-attempt contract per call site.
- Acceptance: a second turn reuses the cached prefix (TTFT measurement on the laptop, §9.7); timing fields are logged; chronicle folds on pressure, not only on cadence; a transient Ollama 500 does not fail a turn outright where a retry is specified; hub suite green.

### LA-E — Pack 9 measurement harness (LA3-4/5/6, D10/D11)

- Add a `llama-bench` acceptance script + recorded TTFT/decode measurements (laptop-run, results committed as a baseline JSON); add prompt-budget tests (token budget, not just the 30 s wall-clock in `test_llm_budget.py`), schema-contract tests, and recorded-NDJSON stream-parser tests for `/stream`; assert the two applicable Pack 9 budgets (decode ≥8–15 tok/s, KV-hit <50 ms) as ratchets from the measured baseline (PP-M7 rule: ratchet from measured, never impose the book's numbers).
- Acceptance: baseline measurements exist for Latitude (and Moto G, if Glenn runs it); budgets asserted in CI where measurable without hardware; hub suite green.
- Gated by D10 (llama-bench run is Glenn's hardware) and D11 (CI gate shape); workflow parts draft-from-here.

### LA-F — 11434 stragglers + dead host parameter + docs sweep (LA4-m1/m2/m3/m5/m7)

- `hub/gm_local.py:22` → `127.0.0.1:11450`; `tools/command_center/hub_api.py:18` default → `127.0.0.1:11450`; `hub/scripts/benchmark_semantic_real.py:70` default → `127.0.0.1:11450`; delete or wire the dead `OllamaClient(host=…)` parameter (`ollama_client.py:33`, 13 call sites); whitepaper `:174`/`:455` → 11450.
- Acceptance: zero `11434` hits in code paths (tests/fixtures excepted); `installed_models()` returns the real model list on Glenn's laptop; hub suite green.
- Note: the compose/`.env.example` half of the port story is Docker D2-F1/C8's, not this plan's — coordinate, don't duplicate.

### LA-G — Reranker second stage (notes D4; NEW capability)

- Evaluate a reranker after RRF k=60 (top-30 → rerank top-5) on the laptop against the golden set; measure latency/Recall@5 before/after.
- Acceptance: measured Recall@5 delta + latency on Glenn's hardware; decision recorded.
- Gated by D4 and by KG-D's weight-sweep (KG-M7) — do not build before the weights are justified.

### LA-H — Assign TQ1-F6 an owner (gap, not a re-file)

- TQ1-F6 (no exact tool-call assertion for the hub agent's own tool loop, `rules_lawyer.py:443`, `test_tool_loop.py:26-90`) has no owning plan. Recommend folding its assertion into TQ-A (golden Recall@5 CI gate plan) or opening a TQ plan line for it. The Local AI angle is the assertion shape: assert *selection* (which tool, with which args), not just execution results — and assert that unparseable args fail rather than becoming `{}` (LA2-N9).

## 11. Method note

Five read-only tracks ran in parallel against the pristine worktree at `804b345`. Every finding above carries a file:line verified in that worktree. The Docker/DevOps audit (#18) finished during this audit; its report was read for dedupe (D2-F1/C8, D-m3, G4). The main clone was left untouched (it sat on `docs/handbooks-local-ai-10pack-2026-12-04` at `0554a99`, PR #84's branch, throughout — not touched, not checked out over). PR #58's branch was not fetched, diffed, checked out, or processed. The hub suite was not run. No code was written anywhere except this report file.

*— Audit #19 coordinator, 5 December 2026. Report: `~/workspace/your_files/pathfinder-god-local-ai-audit-2026-12-04.md`.*
