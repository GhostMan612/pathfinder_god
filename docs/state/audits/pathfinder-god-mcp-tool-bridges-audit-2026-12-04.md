# Audit #22 — MCP Tool Bridges / Multiagent 10-pack lens
## GhostMan612/pathfinder_god, main `804b345`

**Verdict: NOT RECONCILED — 3 NEW majors, 19 NEW minors, 8 infos. No green light.**

Worktree `~/workspace/pfg-mcp-audit-worktree` (pristine, detached HEAD `804b345`, removed after the audit). Read-only; hub suite never run (execution-risk hold); PR #58's branch never fetched/diffed/checked out; PR #71 untouched; no merges, edits, commits, or pushes anywhere. Four tracks: MB1 Pack 3 DNS-rebinding (hub), MB2 Packs 4+7 timeouts/abort/retry/subprocess, MB3 Packs 1+2+9 MCP surfaces/protocol, MB4 Packs 5+6+8 worktrees/handoffs/approval-tiers + full dedupe pass over all twenty earlier reports. Each finding counted once even when two tracks found it (the A7 correction is recorded once, in Corrections; the grunt silent-fallback is counted once as MB3-m7).

## Headlines — the three majors

### MB1-M1 — MAJOR, VERIFIED, NEW: No Origin/Host validation middleware anywhere in the hub; DNS-rebinding POSTs execute against every unauthenticated endpoint

Zero `Origin`/`Host` header reads in `hub/app/` (grep-verified; the only "Origin" mentions are the CORS comment at `main.py:80-103` and the `Referrer-Policy` header value at `security.py:279`). Middleware mounted in `main.py:73-76,116-125` — `SecurityHeadersMiddleware`, `RequestLoggingMiddleware`, `RateLimitMiddleware` (100/min), `MetricsMiddleware`, `CORSMiddleware` — none reads Origin or Host. Uvicorn has no Host allowlist anywhere. Bind is `0.0.0.0:8000` (`config.py:107-108`).

The **auth gap itself is NOT re-filed** — every endpoint in the inventory below is already owned by **AS-M1** (audit #17). What is new is solely the missing *gate*: even if Glenn's D1 decision keeps the generative surface intentionally open for LAN clients, a browser-origin check is a separate, orthogonal control that costs legitimate clients nothing and is the only thing that stops a malicious *web page* from driving the open surface. CORS does not stop it (simple POSTs execute; CORS only blocks reading the response — the book says so itself).

Unauthenticated POST inventory (AST scan of every route decorator, cross-checked by grep; all 14 routers mounted bare in `main.py:143-157`):

| Method + path | File:line | Blast radius |
|---|---|---|
| POST `/ask` | `ask.py:65` | LLM GM turn; reads campaign context; **writes via tool loop** (see MB1-i1) |
| POST `/generate/character` | `generate.py:111` | LLM builder compute |
| POST `/generate/monster` | `generate.py:190` | LLM builder compute |
| POST `/generate/boss/statblock` | `generate.py:198` | LLM builder compute |
| POST `/generate/{kind}` | `generate.py:275` | LLM GM compute (any valid kind) |
| POST `/generate/loot` | `loot.py:34` | LLM + Rules Lawyer compute |
| POST `/map/generate` | `maps.py:147` | LLM + Pillow render; **writes** `attach_encounter_map` when `campaign_id` + active encounter (`maps.py:238`) |
| POST `/encounter/generate` | `encounter.py:49` | LLM compute, no persistence |
| POST `/combat/resolve-strike` | `combat.py:52` | Pure deterministic math, no state |
| POST `/combat/end-turn` | `combat.py:72` | Pure condition math, no state |
| POST `/combat/scene` | `combat.py:98` | **Writes** `repo.set_combat_json(...)` (`combat.py:104`) |
| POST `/rules/missed` | `rules.py:109` | **Writes** appends to `data/misses.jsonl` (`rules.py:110-116`) |
| POST `/voice/transcribe` | `voice.py:360` | Faster-Whisper CPU burn (capped upload) |
| POST `/voice/speak` | `voice.py:407` | pyttsx3/SAPI TTS CPU burn |
| POST `/play/login` | `face.py:215` | The login endpoint itself (takes `api_key` form field); not an open hole |
| POST `/play/logout` | `face.py:247` | No auth check, but pops only the cookie presented; a cross-site POST carries no `SameSite=lax` cookie, so nothing to pop — no effect |

Blast radius (attack model: victim visits an attacker page while the hub runs; the page's origin resolves via attacker DNS to `127.0.0.1`/LAN IP and issues `fetch(..., {mode:'no-cors'})` POSTs): **read campaign data — yes, indirectly** (`/ask` steers the GM with arbitrary prompts against any campaign id; direct campaign reads are all `require_auth` and not reachable); **spend compute — yes, heavily** (gateway serializes at `max_inflight=1`, `config.py:59`, 30 s turn budget — a rebinding loop can monopolize the single LLM slot and DoS the legitimate user; the 100 req/min rate limiter bounds volume but not the DoS, since one `/ask` can occupy the slot for 30 s); **write state — yes** (`/combat/scene` overwrites the combat scene; `/map/generate` persists a map onto the active encounter; `/rules/missed` appends up to 200 entries per call; plus model-mediated writes via `/ask`, see MB1-i1); **delete anything — no** (every destructive route is behind `require_auth`). Authenticated endpoints are unreachable by rebinding (no key/JWT; face cookie is `SameSite=lax` + `httponly`, `face.py:236-244`).

**Correction to the task premise:** `main.py:49-53` is a **warning log only, not a key requirement**. The hub starts and serves all unauthenticated routes on `0.0.0.0:8000` with no key configured — and, per AS-M1, even *with* a key configured the generative surface stays open. There is no bind-time key enforcement anywhere. (AS-M1 already covers the warning understatement — not re-filed.)

Fix shape: a `BaseHTTPMiddleware` (or pure-ASGI) applied to `http` **and** `websocket` scopes (browsers send `Origin` on WS handshakes too) that (a) allows requests with **no** `Origin` header (native spoke, Command Center, curl — see MB1-i3), (b) allows `Origin` in `{http://localhost:8000, http://127.0.0.1:8000, http://[::1]:8000, http://10.0.2.2:8000}` + the configured bind host/LAN origin, (c) 403s any other present `Origin`, (d) validates `Host` against the same expected-host set (backstop for non-browser clients that send no `Origin`). **IPv6 correction — do NOT use the book's snippet verbatim:** the book's `host = ...split(":")[0]` breaks `"[::1]:8000"` (yields `"["`). Parse with `request.url.hostname` (Starlette strips brackets and port correctly) or strip brackets / split on the *last* colon. Pack 9 test: assert 403 for `Origin: http://evil.example` and for a mismatched `Host`, and 200 for missing-Origin and `http://localhost:8000` origins. The book's `X-Bridge-Token` header is a cross-repo (vault) concept, wrong for this hub — already corrected in the notes; do not file it here.

### MB2-MAJOR-1 — MAJOR, VERIFIED, NEW: `POST /map/generate` is sync-held-open with no route-level bound; worst case ≈ 3 × 600 s ≈ 30 min

`hub/app/api/maps.py:147-175` `generate_map()` does `result = await agent.build(...)` inline with **no `wait_for`, no deadline, no 202/job** (see §5), returning 200 `MapResponse` only when the build finishes. The build path escapes every bound that exists: `hub/app/agents/map_maker.py:1047-1055` calls `generate_validated_json(...)` passing **neither `max_attempts` nor `attempt_timeout_s`**, so it takes the defaults (`json_builder.py:36` `MAX_ATTEMPTS = 3`, `json_builder.py:62-63,92-95` `attempt_timeout_s=None` → bare `await generation`). Each attempt's only bound is the per-Ollama-call httpx 600 s scalar (`gateway.py:209`, `config.py:53` `ollama_timeout_s = 600.0`), so one request can hold the browser, the FastAPI worker, and the gateway's single semaphore slot (`config.py:59` `llm_gateway_max_inflight = 1`) for up to ~1800 s + Pillow render. This is the Pack 4 failure mode as specified. The only `attempt_timeout_s=` in the whole hub is `solo_loop.py:2088` (`min(15.0, remaining)`, turn-budget path). Amplifiers, both already owned: no in-flight guard, so double-click = double POST (HJ2-MINOR-4, cite HJ-B); no idempotency key on this route, so a client-timeout retry re-runs the full build (PA-M8 → PA-E). Contrast (verified clean): the solo-turn path *is* bounded — `config.py:54` `llm_turn_budget_s = 30.0`, `solo_loop.py:2079,2133` `wait_for(..., timeout=remaining)` — but that budget applies only to solo turns, not to `/ask` or `/map/generate`.

Fix rides on PR-E (#61, server-side `wait_for` bounds) + HJ-B (client `AbortSignal.timeout()`); the new evidence is that **this specific route/builder call site passes no timeout at all**. The 202/job_id half of the fix is owned in scope by PA-F (durable queue); the per-route bound half rides on PR-E. What is NEW here is the verified per-route evidence (sync + no wait_for + default 3 attempts + no client timeout), not the queue absence itself.

### MB2-MAJOR-2 — MAJOR, VERIFIED (structure), NEW: Command Center `ManagedProcess` has no process-group kill; `terminate`/`kill` hit only the direct child

`tools/command_center/services.py:78-86` starts the hub and Ollama with plain `Popen` (no `start_new_session`, no Windows job object / process group), and `services.py:107-116` `stop()` does `terminate()` → `wait(8)` → `kill()` — all addressed to `self.proc` only. If the child has spawned its own children (uvicorn worker processes; Ollama's runner processes under `ollama.exe serve`), `terminate()`/`kill()` on the parent leaves them running, holding the port (8000 / 11450) and, for Ollama, the model/GPU. The *structure* is VERIFIED in code; whether Ollama actually leaves live grandchildren on Glenn's Windows laptop after a Command Center stop is **SUSPECTED** (needs a Windows run — this VM cannot run it). Platform nuance: `killpg`/`start_new_session` are POSIX-only, so the Windows fix is not a literal `killpg` — it is `CREATE_NEW_PROCESS_GROUP` + console-control, or a Win32 Job Object (`CREATE_BREAKAWAY_FROM_JOB` care needed), or tracking child PIDs. That is a fix-shape decision for the Command Center owner, not a reason to dismiss the gap: the Pack 7 failure mode (hung child leaving grandchildren) is live in this repo's only process manager. Zero `start_new_session` / `killpg` / `setsid` hits in `hub/`, `spoke_kt/`, and `tools/` (grep-verified).

## Minors (19)

### MB1-m1 — MINOR, SUSPECTED, NEW: CORS does not stop the classic simple-request rebinding bypass, and the hub's JSON parsing likely accepts it

A `fetch` with `mode:'no-cors'` and `Content-Type: text/plain` carrying a JSON body is a CORS-simple request (no preflight), so the hub executes it and the page's inability to *read* the response is irrelevant for compute-burn/state-write effects. The remaining link — whether FastAPI parses the body as JSON regardless of `Content-Type` (Starlette's `Request.json()` does no Content-Type check) — could **not** be verified on this VM (Starlette/FastAPI are not installed here; no repo code may be run per task scope). Needs a laptop run: `curl -H 'Content-Type: text/plain' -d '{"query":"hi"}' http://127.0.0.1:8000/ask`. If confirmed, the Pack 9 403 test must include a `text/plain` JSON-body case, since the Origin gate is the only control that stops it.

### MB2-MINOR-1 — MINOR, VERIFIED, NEW: No CI step audits frontend fetches for timeouts

`.github/workflows/ci.yml` contains no `html-validate`, `playwright`, or fetch/timeout grep step, and `hub/tests/test_stage_page.py:66-76` asserts JS behaviour by source substring only (QP-L Q-m5 already owns that test-shape weakness). So the *check* is new as a CI gap — but the workflow-shape half is already owned (PA-m16 / PA-J; GC-A/GC-B + DP-D), and the *fixes* it would enforce are HJ-B/HJ-G. Recommended: ride on HJ-B + HJ-G with a PA-J-shaped workflow step (grep `fetch(` for a `signal:`/`AbortSignal.timeout` + assert `hx-timeout` present), not a standalone plan. Glenn applies workflows via browser (token cannot push them).

Frontend fetch / transport inventory (complete, grep-verified; everything else cites #20):

| # | File:line | Transport | Timeout? | Owner |
|---|---|---|---|---|
| 1 | `face.js:141` | `fetch` GET `/play/turn/stream` (SSE), `cache: 'no-store'`, `credentials: 'same-origin'` | None — deliberate carve-out | HJ2-MAJOR-2 / HJ-A (idle watchdog + Cancel, not a total timeout). Server mirror: no heartbeat, PA-M4 → PA-B. CITE. |
| 2 | `stage.js:320` | `fetch` POST `/map/generate` | **None** | C4 / HJ-B / D2. CITE — see MB2-C1. |
| 3 | `stage.js:265-312` | WebSocket `/stream` (`connectStage`) | n/a; **no reconnect/backoff**, `onclose` → "Disconnected." until user re-clicks; `onmessage` JSON parse fails silently (`:294-295`) | HJ2-MINOR-5 / HJ-B. CITE. |
| 4 | `index.html:17-20` | htmx `hx-get` dashboard refresh, triggered by `pfg-turn-complete` | **None** — vendored htmx 2.0.4 default `timeout: 0`, no `hx-timeout`, no `htmx-config` meta anywhere in templates | HJ2-MINOR-6 / HJ-G. CITE. |
| 5 | `base.html:30` | htmx `hx-post="/play/campaigns"`, `hx-swap="none"` | **None** (same vendored default) | HJ2-MINOR-6 / HJ-G. CITE. |
| 6 | `stage.js:6-8` | Static CDN import, Three.js 0.170.0 from jsdelivr | n/a; **no fallback** — CDN failure kills the whole module, buttons never wired | HJ2-MINOR-8 / HJ-F. CITE. |

No other `fetch(`, `EventSource`, or `XMLHttpRequest` exists in app JS/templates outside `vendor/` (grep-verified). No inline `<script>` fetch anywhere. `login.html:16`, `base.html:48-50` are plain form POSTs (`/play/login`, `/play/logout`) — browser navigation, no action.

### MB2-MINOR-2 — MINOR, VERIFIED, NEW: Every observed client/server timeout pairing is inverted (client shorter than server)

The book wants the server timeout shorter than the client's so the server fails first, gracefully. In this repo it is backwards everywhere it can be measured:

| Pair | Client timeout | Server timeout | Effect |
|---|---|---|---|
| Command Center → `POST /ask`, `POST /generate/*` (`tools/command_center/hub_api.py:61-81`) | `GENERATE_TIMEOUT = 300` s | gateway httpx 600 s per call (× up to 3 JSON attempts on builders; `/ask` via `orchestrator.generate`, `ask.py:65-85`, has no `wait_for` at the route and no timeout parameter — verified by inspection of `orchestrator.py:671-700`) | Client gives up at 300 s; server keeps burning LLM up to 600 s+ per attempt, result discarded. |
| Command Center → `POST /voice/speak` (`main.py:657`) | 60 s | **none** — `voice.py:407-417` `anyio.to_thread.run_sync(_synthesize, ...)` with no `wait_for`; `pyttsx3.runAndWait()` unbounded | Same, plus TTS keeps speaking/running after the client errors. |
| Command Center → `POST /voice/transcribe` (`main.py:790`) | 120 s | **none** — `voice.py:360-377` `to_thread.run_sync(_transcribe_file, ...)` with no `wait_for`; Whisper decode unbounded | Same. (Upload itself is capped — `file.read(_MAX_UPLOAD_BYTES+1)`, `voice.py:371-376` — verified clean.) |
| Command Center WS → `/voice/asr-stream` (`main.py:759`) | `ws.recv(timeout=30)` | server idle timeout 120 s (`voice.py:94,276` `wait_for(receive_json(), timeout=_IDLE_TIMEOUT_S)`) | Client-side 30 s recv timeout fires first on a quiet stream. |
| Spoke OkHttp → hub (`HubTlsClient.kt:30-32,97-99`) | connect 10 s / read 60 s / write 30 s, WS ping 15 s | gateway 600 s; solo-turn budget 30 s (only path where server < client read timeout) | Spoke read timeout (60 s) fires before any server LLM bound except the solo-turn 30 s budget. |

No pairing anywhere has server < client. Severity is MINOR because the failure mode is wasted server work + a client error while the job continues, not data corruption — but it compounds MB2-MAJOR-1 and PA-M8 (unguarded POSTs re-run on retry).

### MB2-MINOR-3 — MINOR, VERIFIED, NEW: `/voice/transcribe` and `/voice/speak` POSTs have no server-side bound at all

As tabulated above (`voice.py:360-377,407-417`): both hand unbounded blocking work (`_transcribe_file`, `_synthesize`/`runAndWait`) to `to_thread` with no `wait_for`. The only bound is the caller's client timeout. Distinct from PA-m17 (BackgroundTasks LLM job) and from the WS idle timeout (`voice.py:276`, the exemplar, 120 s — verified clean). Fix shape: `wait_for` around the `to_thread` call (or a route-level deadline), same family as PR-E.

### MB2-MINOR-4 — MINOR, VERIFIED, NEW: `ManagedProcess.stop()` never reaps after `kill()`

After `proc.kill()` (`tools/command_center/services.py:112-116`) the code closes the log and returns "force-killed" with no `proc.wait()`. `self.proc` was already set to `None`, so nothing ever reaps the killed child (zombie / `ResourceWarning` risk; on CPython the `Popen._active` list / `__del__` is the only backstop). One-line fix: `proc.wait()` after `kill()`.

### MB2-MINOR-5 — MINOR, VERIFIED, NEW: `hub/scripts/build_rag_v2.py:78` `subprocess.run` has no timeout

List-form, `shell=False`, correct shape otherwise — but a hung `git rev-parse` hangs the ETL/build script indefinitely. Scripts-only, never on a request path; fix is `timeout=...`. This is the only `subprocess.run` in the repo.

### MB2-MINOR-6 — MINOR, VERIFIED, NEW (test-only): chain-mcp smoke-test client orphans the server if it hangs on close

`tools/chain-mcp/tests/smoke_test.py:74-80` `close()` does `stdin.close()` then `proc.wait(timeout=10)` with **no `terminate()`/`kill()` fallback** — if the server doesn't exit within 10 s, `wait` raises `TimeoutExpired` and the test errors out leaving the server process running. Test scope only; fix is terminate-then-kill in `close()`.

### MB2-MINOR-7 — MINOR, VERIFIED, NEW: `hub/scripts/fleet.py` retry loop exceeds Glenn's 2 under either counting

`hub/scripts/fleet.py:113-122` `fetch(url, timeout=30.0, retries=3)` — live path: `POST /rules/fetch` via `fetch_one.py:156,164,201`. **4 attempts / 3 retries** (`range(retries + 1)`). Mitigating: it retries idempotent GETs, and it is the best-shaped loop in the repo — jittered (`+ random.uniform(0, 1.0)`, capped 60 s) **and** honors `Retry-After` (`:131-137`), the only jittered + Retry-After-honouring retry in the repo. The fix is `retries=2` (3 attempts), not a redesign. PA-m13 covered only `json_builder` + spine `ollama.py`; this `hub/scripts` loop was not inventoried there.

Retry-budget inventory (full; counting convention is ambiguous — see D10):

| # | Site | Budget (attempts / retries) | Backoff / jitter / Retry-After | vs Glenn's 2 | Status |
|---|---|---|---|---|---|
| 1 | `json_builder.py:36,62,81` `generate_validated_json`, default `MAX_ATTEMPTS = 3` — used by **all 7 builders** (character `:108`, encounter `:296`, monster `:157`, npc `:297`, loot `:120`, world `:115`, map `:1047`); none overrides `max_attempts` | 3 attempts / 2 retries | **None** — immediate retry, no sleep/backoff/jitter | EXCEEDS on attempts-counting (3 > 2); COMPLIES on retries-counting (2 retries) | **CITE PA-m13 / PA-I** for the missing shared jittered-retry helper; the budget number itself is the open counting question, not a re-file |
| 2 | `solo_loop.py:2087-2088` structured-outcome call | 2 attempts / 1 retry, `attempt_timeout_s=min(15.0, remaining)`, outer `wait_for(timeout=remaining)` | n/a (deadline-bounded) | **COMPLIES under either counting** | VERIFIED — the in-repo precedent for "2" |
| 3 | `rag/semantic_spine/ollama.py:83-85,113-116` `OllamaEmbedder._request`, `max_retries = 3` | 3 attempts / 2 retries | Linear `time.sleep(1.0 * (attempt+1))` (1 s, 2 s), **no jitter**, retries `POST /api/embed` incl. 429 **without reading `Retry-After`** (zero `Retry-After` hits in `hub/app/` except emitting it at `security.py:257`) | Same as #1: EXCEEDS on attempts, COMPLIES on retries | **CITE PA-m13 / PA-I** (filed verbatim there) |
| 4 | `hub/scripts/fleet.py:113-122` | 4 attempts / 3 retries | Jittered + honors `Retry-After` | **EXCEEDS under either counting** | **NEW — MB2-MINOR-7** |
| 5 | Gateway `generate`/`chat`/`stream`/`chat_stream` (`gateway.py:216-392`) | 1 attempt / 0 retries (`raise_for_status`, no loop) | n/a | COMPLIES | **CITE PA-m13** (noted there as "no gateway generate/chat retry") |
| 6 | Spoke sync outbox (`CharacterRepository.kt:136-148`, `SyncOutboxEntry.kt:23-26`) | **Unbounded by design** — backoff 30 s → 2 m → 10 m → 1 h forever | Capped delay, not attempts; WorkManager 15-min sweep + `setBackoffCriteria(EXPONENTIAL, 30 s)` (`SyncRetryWorker.kt:45-58`); `doWork` catch-all → `Result.retry()` (`:92`), no attempt cap | EXCEEDS numerically, EXEMPT by design | INFO, no finding — durable outbox, not an in-request retry; replays byte-identical and idempotency-keyed (PA-M8 guard). Flag to Glenn whether "2" reaches the outbox (recommend: no) |
| 7 | Spoke `HubForegroundService.kt:142-168` `maintainLink()` | **Unbounded reconnect loop** — backoff 400 ms doubling to 30 s cap, reset on first event | Exponential, capped, no jitter | EXCEEDS numerically, EXEMPT by design | INFO, no finding |
| 8 | Spoke OkHttp `HubTlsClient.kt:88,101` `retryOnConnectionFailure = true` | +1 silent retry (OkHttp-internal; exact count unverified — SUSPECTED) | OkHttp-internal | COMPLIES (≤ 2 under either counting) | INFO |
| 9 | `tools/local_grunt.py:209-228` `_call_ollama` | 1 attempt / 0 retries | n/a | COMPLIES | VERIFIED clean |
| 10 | `tools/command_center/hub_api.py`, `tools/chain-mcp/server.py` | **No retry loops** | n/a | COMPLIES | VERIFIED clean |

Also verified: zero `tenacity` / `pybreaker` / circuit-breaker hits in `hub/app/` (PA-m13, CITE); `security.py:257` *sets* `Retry-After` on rate-limit responses (emitting, not consuming — not a retry budget). `FilamentPit.kt:468,522,545` `retry++` is a user-tapped manual retry, not a budget — excluded.

### MB3-M1 — MINOR, VERIFIED, NEW: `local_grunt_mcp.py` has no never-crash guard; a malformed argument type can kill the server

`tools/local_grunt_mcp.py:142-161` catches only `(GruntError, OSError, ValueError)` around `run_grunt()`; the `main()` loop (`:194+`) has no `try` around `_handle()`. Concrete vectors (code-read, not executed): `paths=123` → `len()` in `_collect_files` (`tools/local_grunt.py:132`) raises `TypeError`, uncaught; `timeout_s={}` → `float({})` raises `TypeError`, uncaught. Either exits the process mid-session. Contrast: chain server wraps every tool call in `except Exception` (`server.py:595`) plus a last-resort guard (`:617`) and stays alive. Narrow likelihood (typed local client), hence MINOR, but it is the one robustness gap between the two servers. No owning plan — MP-A covers chain hardening only.

### MB3-m2 — MINOR, VERIFIED, NEW: `local_grunt` tool schema is unbounded and declares no `required` fields (grunt-side sibling of MP-m4)

`tools/local_grunt_mcp.py` `TOOL.inputSchema` has no top-level `required` array at all (only `required: ["path","old","new"]` inside the `edits` items, `:65`). `task` is required by code for read/propose (`local_grunt.py` raises `GruntError("task is required")`) but invisible to `tools/list` consumers. No `maxItems` on `paths` (code enforces `MAX_FILES = 8`), no `maxLength` on `task`/`context` (code clips context to 4,000 chars, output to 8,000), no `maxItems` on `edits` (code caps 20 edits, `old`/`new` ≤ 20,000 chars). Same class as MP-m4, which was chain-only — cite MP-m4 as sibling, file this as the grunt instance.

### MB3-m3 — MINOR, VERIFIED, NEW: `base_url`/`model`/`timeout_s` are read from tool arguments but absent from the schema — dead knobs for any conformant client

`tools/local_grunt_mcp.py:142-161` passes `arguments.get("base_url")`, `("model")`, `("timeout_s")` to `run_grunt()`, but none is a declared schema property and `additionalProperties: false` forbids them — a spec-conformant client can never set them, so the MCP server always runs on `DEFAULT_BASE_URL`/`DEFAULT_MODEL`/`DEFAULT_TIMEOUT_S` (`local_grunt.py:25-27`). Either declare them or drop the reads. No owning plan.

### MB3-m4 — MINOR, VERIFIED, NEW: `chain_append_decision` is non-idempotent — a retried call appends a duplicate decision

`server.py:280-345`: `next_decision_id()` is always max+1, with no dedupe on `(question, decision, reason, author)`. A retry after a lost response (the exact case idempotency keys exist for) creates a second `D-####` entry for the same decision. Siblings are guarded — `chain_propose` refuses overwrite without `overwrite=true` (`:330-335`), `chain_review_submit` auto-suffixes `-2`/`-3` (`:428-432`) — but append has no equivalent. The hub already owns the pattern (`hub/app/api/campaign.py:751`, `idempotency_key max_length=64`); it was never applied to MCP. No owning plan (K10-C's Idempotency-Key is hub-API scope). MINOR: append-only log, correctable by a superseding entry.

### MB3-m5 — MINOR, VERIFIED, NEW: the two servers diverge on batch requests, unknown tools, and non-dict params

- Batch: chain rejects a JSON array with `-32600` (`server.py:548-550`, SPEC.md states it); grunt silently *accepts* batches (`local_grunt_mcp.py:~198-203`, `requests = message if isinstance(message, list) else [message]`), and an `exit`/`shutdown` mid-batch kills the server with remaining requests silently dropped.
- Unknown tool: chain returns JSON-RPC `-32602` (`server.py:590-593`); grunt returns a *result* with `isError: true` and text `unknown tool: X`.
- Non-dict `params`: chain returns `-32602`; grunt silently coerces to `{}`.

A client written against one server behaves differently against the other. JSON-RPC 2.0 permits batches, so neither is strictly wrong — the finding is the inconsistency. No owning plan.

### MB3-m6 — MINOR, VERIFIED, NEW: `local_grunt_mcp.py` implements undocumented non-MCP `shutdown`/`exit` methods; `exit` as a *request* gets no response and kills the server

`local_grunt_mcp.py:~164-170`: `shutdown` returns `result: null` (LSP-style, no MCP basis); `exit` returns `False` → `main()` returns 0 without sending any response, even when the caller supplied an `id` — a JSON-RPC violation (requests must get responses). Neither method is documented in `docs/LOCAL_GRUNT.md` or any spec. Harmless under the current OpenCode client, which never sends them; widen the method surface beyond `initialize`/`ping`/`tools/list`/`tools/call` for no benefit. No owning plan.

### MB3-m7 — MINOR, VERIFIED, NEW: grunt's `initialize` silently falls back to `2024-11-05` for any unknown version, including `2026-07-28`

`local_grunt_mcp.py:98-101`: `supported = {"2024-11-05", "2025-06-18", "2025-11-25"}`; anything else → `2024-11-05` with no warning. Same silent-downgrade class as MP-m6 (chain), but the grunt instance is new — MP-m6 was chain-only. A modern client gets a legacy handshake it cannot use and no mismatch signal. The migration *decision* is CITE MP-D2; this finding is only the silent-fallback behavior. (Note: per §3, a modern client that skips `initialize` and sends `tools/call` directly would actually be served today — the servers are already stateless.)

### MB4-MINOR-1 — MINOR, VERIFIED, NEW: `AGENTS.md:69` says `shared/openapi.yaml` has "(26 paths)"; it has 54

`grep "^  /" shared/openapi.yaml` → 54 entries, all 54 distinct paths. Zero hits for "26 paths" in all 20 earlier reports. The file is wrong by 2×; nothing else in the repo states 26. (Neighbouring pins checked clean: Compose BOM `2024.10.01` — `libs.versions.toml:44` — AGP `9.0.1`, Retrofit 2.11.0 / OkHttp 4.12.0 / Room 2.7.0 all match `AGENTS.md`.)

### MB4-MINOR-2 — MINOR, VERIFIED, NEW (as a contradiction; true size unverifiable from VM): rules-DB size is "500MB" in two places and "58MB" in two others

`AGENTS.md:62` ("Hub (laptop) does LLM + RAG + 500MB rules DB") and `RULES.md:184` ("**500MB+ rules DBs** live in `data/`") vs `AGENTS.md:10` ("`pathfinder_rag.db` 58MB / 44,620 rows") and `docs/architecture.md:62-64` ("the ~19MB device extract of the 58MB FTS5 database (44,620 rows)"). Zero hits for "500MB"/"500 MB" in all 20 reports. The 58 MB figure itself is unverifiable from this VM (testing-qa audit line 165 says the same; no DB in the worktree). Not filed: the "19MB gz" figure (`AGENTS.md:76`) — already flagged by the KG audit (line 107: LFS object is 9,698,327 bytes vs "19MB gz", "docs are unreliable on size as well as on the filename"); the "20MB rulebook" in `RULES.md:187` is rounding of the same ~19 MB, not a separate finding.

### MB4-MINOR-3 — MINOR, VERIFIED, NEW: `local_grunt` read mode has no secret-file denylist either — the same class of gap in the *other* MCP server, not covered by MP-m1

`tools/local_grunt.py:46-52` `READ_FORBIDDEN` covers only `.git`, `node_modules`, `build`, `.gradle`; the `.env` / `local.properties` / `data` / `assets` / binary patterns exist only in `EDIT_FORBIDDEN` (`:53-60`). `_collect_files` (`:119`) uses `EDIT_FORBIDDEN` for `propose` but `READ_FORBIDDEN` for `read`, and `run_grunt` (`:377`) sends the collected file text to the local Ollama model unscrubbed. So `mode=read` on `.env` (or any secret file) is accepted and its contents go to the LLM. Live-secret exposure is SUSPECTED, not verified: no `.env` exists in the worktree (only tracked `hub/.env.example`); a laptop `.env` is gitignored and unverifiable from this VM. Sibling of MP-m1, different tool/file — filed as new, not a re-file.

### MB4-MINOR-4 — MINOR, VERIFIED, NEW: `local_grunt` `apply` executes writes with a prose-only approval gate — no in-code confirmation

`tools/local_grunt_mcp.py:35-38` schema text says "mode=apply applies an explicit edits array that the parent has reviewed" and `tools/local_grunt.py:277-326` `_apply_edits` writes with exact-once matching, max 20 edits, `EDIT_FORBIDDEN` paths refused — but `run_grunt` calls it with `dry_run=False` always, the MCP surface exposes no dry-run/confirm argument, and nothing in code asks for or records approval. The gate is entirely the calling agent honouring the schema prose. Tier-2 (local, reversible, git-tracked) so the risk is bounded, but Pack 8's tier-2 expectation of a confirmation step is not met in code. Adjacent to MP-M3 (builder ≠ reviewer is convention only) but a distinct mechanism — filed as new.

## Infos (8)

### MB1-i2 — INFO, VERIFIED, NEW (context, no plan needed): No per-session Bearer mechanism exists for the API

JWT helpers exist (`security.py:95-140` `create_access_token`/`create_refresh_token`/`decode_token`) but have **zero callers repo-wide** — no login endpoint issues tokens, no refresh flow. The only session mechanism is the face cookie: random token, 12 h TTL, in-memory `_FACE_SESSIONS` (`face.py:31-33,61-76`), `/play`-only, and only when a key is configured (`face_authorized` returns `True` unconditionally in keyless mode). Pack 3's "per-session Bearer" row therefore has nothing to reuse on the API surface; the Origin/Host gate (MB1-M1) does not depend on it.

### MB1-i3 — INFO, VERIFIED, NEW (context for the fix): Legitimate clients send no `Origin`, so the gate must allow missing Origin

Spoke: OkHttp/Retrofit, only header-adding interceptor is `ApiKeyInterceptor` (`spoke_kt/.../network/ApiKeyInterceptor.kt:12-34`; `HubWebSocketClient.kt:129,203` adds only `X-API-Key`). No `Origin` header anywhere in `spoke_kt` (the `canonicalOrigin` hits are hub-base-URL bookkeeping, not HTTP headers). Command Center: `requests`-based (`tools/command_center/hub_api.py:12,58-78`), no `Origin`. The `/play` face is same-origin on `localhost:8000` — but note it may also be opened via the laptop's LAN IP, so the Host allowlist must include the configured bind host, not just loopback.

### MB3-m8 — INFO, VERIFIED (partially SUSPECTED), NEW: the OpenCode plugin duplicates the `local_grunt` tool name — possible duplicate-tool ambiguity, unverified

`.opencode/plugins/pf-local-grunt.ts` registers a native (non-MCP) tool named `local_grunt` alongside the MCP server `pf` exposing the same-named tool via `.opencode/opencode.jsonc`. Which registration OpenCode surfaces — or whether both appear — is **SUSPECTED, unverified** (no live run per brief). Corroborating divergence (VERIFIED): the plugin's error path returns `{content: "local-grunt failed: ..."}` with no error flag, while the MCP server returns `isError: true`. Worth one check on the laptop (`opencode mcp list` + tool list), not a code fix. No owning plan.

### MB3-I1 — INFO, VERIFIED, NEW: grunt stdout purity now fully verified — closes audit #8 A5's "partially verified" flag

The only stdout write in `local_grunt_mcp.py` is `_write()` (`:80-81`). The `print()`s in the imported `local_grunt.py` are `:558` (stderr) and `:562`/`:564`, both inside `main()` under `if __name__ == "__main__"` — import-safe. `run_grunt()` never prints; neither file uses the `logging` module. The grunt server is stdout-pure by construction, same as chain. No action.

### MB3-I2 — INFO, VERIFIED, NEW: correction to audit #8 A7 — the grunt server does not pin `2024-11-05` only

A7 says "both servers pin old `2024-11-05`". The grunt server negotiates up to `2025-11-25` (`local_grunt_mcp.py:100-101`), the last legacy revision — only the chain server pins `2024-11-05` alone. A7 survives for chain-mcp; correct it for the grunt server. (Recorded once here and in Corrections; not double-counted.)

### MB4-INFO-1 — INFO, VERIFIED, NEW: No written worktree / serialized-git-job rule exists anywhere in THIS repo; Pack 5's rule is genuinely new as written guidance

Grep over the whole worktree for `worktree` in `.md/.json/.yaml/.yml/.toml` returns only incidental uses, never a rule: `.opencode/agent/bp06-foundation.md:77` ("tracked worktree must be clean" — a gate precondition), `.opencode/agent/session-boot.md:46` ("Dirty worktree warning"), `.opencode/skill/bp06-wp0-foundation/SKILL.md:52` (clean-tree check), `docs/pathfinder-god-checklist.md:171,182,185-187` (secret-scan index-vs-worktree test cases), `artifact-chain/review/findings/2026-11-18-phoenix.md:11` ("pilot branch worktree at `dbd690a`"). Zero hits in `AGENTS.md`, `RULES.md`, `COUNCIL.md`. The reconciliation spec (`~/workspace/your_files/pathfinder-god-reconciliation-spec-2026-12-04.md`) has zero `worktree` hits (only "working tree was left clean", §12) and never says "1 Git Job per Clone". `.gitattributes` is only LFS + EOL rules; local git config has no worktree-related setting.

### MB4-INFO-2 — INFO, VERIFIED: Phase 2 practice was serialized even without the written rule; no "1 Git Job per Clone" break found in Pathfinder

Spec §11 ("Merge-phase rules") prescribes a strictly sequential loop — merge one PR, re-sync main, rebase/recreate the rest one by one, re-verify — and §12's log shows it was followed: PR-A #56 merged at `804b345`, then PR-B → replacement PR #71 rebased/pushed sequentially (heads `bd50d12`, then tree-identical re-push `081498f`), loop moved on to PR-C, stopped on the execution-risk flag. The #71 fix push was sequential within that loop, not a parallel git job. The 5 Dec Recovery collision lesson is cross-repo — **not filed here**.

### MB4-INFO-3 — INFO, VERIFIED: Audit-worktree practice (`pfg-*-audit-worktree`) is tribal, documented nowhere in-repo

Every one of the 20 earlier reports names its worktree path in its header (e.g. MCP audit line 3, QA audit lines 6–7, git-cicd lines 6–7), but no repo doc describes the practice. On disk now only this worktree exists (`ls -d ~/workspace/pfg-*-audit-worktree` → this one only; QA report notes its worktree was "removed after the audit"). The practice survives only in the audit reports themselves.

## MCP surface inventory (MB3)

Exactly **two MCP servers** in this repo. Both are hand-rolled Python stdlib, stdio-only, no SDK. No FastMCP anywhere in-repo (TCS's `daw_mcp_server.py` is genuine FastMCP, but TCS is not this repo — cross-repo context only).

| Surface | File | Transport | Protocol pin | Tools | Framework | Resources / prompts |
|---|---|---|---|---|---|---|
| sovereign-chain (council chain server) | `tools/chain-mcp/server.py` (651 lines) | stdio, NDJSON JSON-RPC 2.0 | `2024-11-05`, pinned, client version ignored (`server.py:28`, `:568-573`) | **6** — within the book's 5–15 ceiling | stdlib only (`argparse, json, os, re, sys, datetime, pathlib`) | None; `capabilities: {"tools": {}}` only; `resources/list` → `-32601` (smoke-tested) |
| pf-local-grunt | `tools/local_grunt_mcp.py` (~210 lines) | stdio, NDJSON JSON-RPC 2.0 | Negotiates `{2024-11-05, 2025-06-18, 2025-11-25}`, silent fallback to `2024-11-05` (`:98-101`) | **1** (`local_grunt`) | stdlib only; imports `tools/local_grunt.py` core | None; `capabilities: {"tools": {}}` only |

**Adjacent non-MCP surface (not a third MCP server):** `.opencode/plugins/pf-local-grunt.ts` registers a *native OpenCode plugin tool* named `local_grunt` (in-process `ctx.tool.transform`, no JSON-RPC/MCP), backed by `.opencode/lib/local-grunt-core.mjs` (`fetch` to `127.0.0.1:11450/api/chat`). Same tool name/description/schema as the MCP `pf` server — see MB3-m8.

**Common to both servers (VERIFIED):** stdout carries protocol responses only; all diagnostics to stderr (chain `server.py:40-41`, `:611`, `:623`; grunt `:80-81`); `isError: true` on tool refusals; no `subprocess`/`socket`/`http` server in either; no idempotency keys anywhere in either (grep `idempot` over `tools/` = zero hits — the hub *does* have the pattern at `hub/app/api/campaign.py:751`, it was just never applied to MCP); no `_meta`, no `server/discover`, no `resultType` (grep = zero hits); no sampling/roots/elicitation/progress.

**Zero-MCP-surface-in-hub — CONFIRMED (VERIFIED):** `grep -rni 'mcp' hub/` returns exactly one hit, and it is the one the notes predicted: `hub/app/rag/semantic_spine/store.py:448` — "the whole edition is one memcpy into a matrix and one BLAS matmul." No MCP client, server, route, or import in `hub/`, `spoke_kt/`, or `shared/`. The hub's SSE endpoint (`hub/app/api/face.py:378` `/play/turn/stream`, per audit #8 MP-M1) is plain application SSE, **not** MCP Streamable HTTP.

**Streamable HTTP vs single-shot POST — neither exists here (VERIFIED):** literal grep for `"/mcp`, `/mcp"`, `/mcp/` across the worktree (excl. `.git`) = zero hits. No `POST /mcp`, no SSE MCP endpoint, no `FastAPI`/`Flask`/`uvicorn` MCP app in `tools/`. Therefore **none** of the 2026-07-28 HTTP deltas has a live surface: `Mcp-Method`/`Mcp-Name` headers (grep zero), `Mcp-Session-Id` (zero), `GET`/`DELETE → 405` (zero — there is no route to return 405 from), header/body mismatch → `-32020` (zero). Per-surface 2026-07-28 touch (stdio only): chain-mcp — add `server/discover`; accept per-request `_meta` protocol version; return `resultType` + `serverInfo` in `_meta`; `initialize` becomes legacy-only dead code for modern clients (dual-era) — or is dropped for modern-only, which would break the current OpenCode client; `ping` must go for modern-only (removed in 2026-07-28) — the smoke test asserts it. **Decision owned by CITE MP-D2 (protocol bump) / MP-D1 (FastMCP migration); do not re-plan.** **Accidentally-almost-stateless (INFO, VERIFIED):** neither server enforces `initialize`-before-`tools/call` and neither holds session state, so a 2026-07-28-style `tools/call` carrying its own `_meta` (no handshake) would already be *accepted* by both servers today — they just wouldn't echo version/`serverInfo`/`resultType`. The migration touch on stdio is small; the decision is the hard part (CITE MP-D2).

## Dedupe — cited, not re-filed

### MB1 dedupe
- **AS-M1** (Android Security audit #17) owns the unauthenticated generative REST surface — it lists exactly the endpoints in the §1 table (`/ask`, `/generate/*` except npc/world, `/loot`, `/maps/generate`, `/encounter/generate`, `/combat/*`, `/rules/search` + `/missed`, `/voice/transcribe` + `/speak`), including the `POST /combat/scene` state write. **All auth-gap items cite AS-M1; none re-filed.** AS-M1 also already covers the `main.py:49-53` warning understatement.
- **PA-M1/PA-M2** (Python API audit #13) own WS `/stream` auth (never-authenticated Q&A branch; accept-before-auth). **Cited, not re-filed.** Note for the fix: the MB1-M1 middleware must also cover the `websocket` scope, since browsers send `Origin` on WS handshakes.
- **Grep across all 21 earlier reports** for `rebind|Origin|Host header`: **no DNS-rebinding finding exists anywhere.** The only `rebind` hits are false positives (settings rebinding in the KG/SQLite audit; close-and-rebind TOCTOU in the QA audit). `Origin` hits are CORS-allowlist notes (adversarial audit:155, android-sec C-1, html-css-js:148 — all record the CORS pinning as *fixed*), `git origin`, and PNG-origin geometry. **No earlier audit filed an Origin/Host validation gate.** MB1-M1 is genuinely new. Several reports treat the pinned CORS config as closing the cross-origin issue. It does not — CORS governs response readability, not request execution. That distinction is the core of MB1-M1.
- **MB1-i1 — INFO, VERIFIED, CITE AS-M1** (blast-radius detail, not a new finding): `/ask` can write campaign state through the LLM tool loop (`orchestrator.py:656,834,1049` — `create_encounter`, `attach_encounter_map`). AS-M1's consequence line ("no data exfiltration path beyond compute burn and one state write") understates this: `/ask` adds a second, model-mediated write path. The auth gap is AS-M1's; this is recorded here only so the rebinding blast radius is not under-scoped.

### MB2 dedupe
- **MB2-C1 — `stage.js:320` POST `/map/generate` still has no `AbortSignal.timeout()` — VERIFIED, CITE #20 C4 / HJ-B / D2.** The fetch at `hub/app/static/stage.js:320-327` passes only `{method: 'POST', headers, body}` — no `signal`, no timeout. Zero `AbortSignal`/`AbortController` hits in all of `hub/app/static/*.js` and `hub/app/templates/` (grep-verified, excluding `vendor/`). Audit #20 §6 C4 already filed this as NEW; its plan HJ-B implements `AbortSignal.timeout()` on this POST once approved, and D2 is Glenn's call on it. **No new evidence on this line itself — do not re-file.** (Side note, unchanged since #20: `stage.js:329-330` still does `resp.json()` before the `!resp.ok` check — HJ2-MINOR-3, already owned by HJ-B.)
- **PA-m5 (CITE PA-G):** zero `asyncio.timeout` hits in `hub/app/` + `hub/tests/` — re-verified at this baseline, still zero. The one unbounded await, `hub/app/llm/gateway.py:113` (`await future` in `_slot()`, no timeout on the dispatch ticket), is still present verbatim.
- **PA-m12 (CITE PA-I):** gateway timeout is a single 600 s scalar, not the book's granular split — re-verified: `hub/app/llm/gateway.py:209` `timeout=httpx.Timeout(self._s.ollama_timeout_s)`, `hub/app/config.py:53` `ollama_timeout_s: float = 600.0`. The only granular override is `gateway.py:393` `timeout=3.0` on `GET /api/tags` (readiness probe).
- **PA-M3/M4/M5 (CITE PA-B):** SSE path — unbounded queue `face.py:392`, no heartbeat, `face.py:400` `await queue.get()` with no timeout and no `is_disconnected()` check. Unchanged.
- **PA-m2 (CITE PA-A):** no per-socket WS send timeouts; `ask.py:131` first `receive_json()` has no timeout (PA-M2, accept-before-auth). Unchanged.
- **PA-m13 (CITE PA-I):** no shared jittered-retry helper; `json_builder` (3 attempts, no backoff) and spine `ollama.py` (3 attempts, linear, no jitter, no Retry-After) budgets as filed. Zero `tenacity` / `pybreaker` / circuit-breaker hits in `hub/app/`.
- **PA-M9 (CITE PA-F):** no durable queue / 202+job_id pattern (class-level); PA-m17 BackgroundTasks LLM job. **VERIFIED: zero `status_code=202`, zero `job_id`, zero `jobs` table, zero `202` hits in `hub/app/api/`** (grep). The only async-ish machinery is FastAPI `BackgroundTasks` (`campaign.py:163,193`) — fire-and-forget, no job id, no polling endpoint.
- **PA §5 verified-clean (CITE):** zero subprocess in `hub/app/` + `hub/tests/`.
- **HJ-A/HJ-B/HJ-G (CITE):** face.js SSE carve-out, stage WS no-reconnect, htmx `timeout: 0` — all already owned.
- Other hub timeouts inventoried (VERIFIED, no action): `ask.py:176-177` resume wait (`RESUME_WAIT_SECONDS = 290.0`, long but deliberate); semantic spine `ollama.py:59,93` `timeout_s=120.0` default, `adapter.py:70` passes `semantic_timeout_s=15.0` (`config.py:141`) — the 15 s live value is the tighter one; `hub/scripts/fleet.py:116-123` aiohttp `ClientTimeout(total=30.0)`; sqlite connect timeouts 8–10 s; `uvicorn.run` (`main.py:167-175`) sets no keep-alive/graceful-shutdown args, so uvicorn defaults apply (SUSPECTED only — defaults not traced).

### MB3 dedupe (verified still true, owned elsewhere — not re-filed)

| Item | Status on `804b345` | Owner |
|---|---|---|
| Chain `initialize` ignores client version | Still true, `server.py:568-573` | CITE MP-m6 / MP-D2 |
| `chain_read` 1 MB cap vs 16 KB rule; 3 of 6 tools uncapped | Still true, `server.py:29`, `:152-154` | CITE MP-m2 / MP-D4 |
| No secret-file denylist on `chain_read` | Still true (zero denylist hits) | CITE MP-m1 |
| Chain schema gaps; no `minLength`/`format` | Still true | CITE MP-m4 |
| Unknown-tool error lists no valid tools | Still true, `server.py:590-593` | CITE MP-m5 |
| No stdin line-length cap (chain) | Still true, `server.py:602-604` | CITE MP-m7 |
| Non-UTF-8 read → untyped `INTERNAL_ERROR` | Still true, `server.py:89-90`, `:595-600` | CITE MP-m8 |
| No stdout-purity / `TOO_LARGE` test in smoke test | Still true (28 checks, neither asserted) | CITE MP-m9 / MP-F |
| SPEC drift: `.mcp.json` / `codex.toml.snippet` claimed, absent | Still true | CITE MP-m10 |
| `.opencode` python3 vs python | Still present, unchanged (`opencode.jsonc:8` `python`, `:15-19` `python3`) | CITE audit #8 known-unknowns |
| chain-eval asserts nothing about MCP protocol | Still true; pilot-branch-only + `check-chain.sh` | CITE MP3-M3 / D-F12 |
| FastMCP migration? Protocol bump? Envelope? | Decisions open | CITE MP-D1 / MP-D2 / MP-D3 |
| Golden tool-selection evals; MCP CI coverage | Nothing beyond the two smoke tests | CITE MP-F (QA #16 TQ overlap noted) |

### MB4 dedupe — 19 keywords × 20 earlier reports (case-insensitive, whole-file)

| Candidate finding | Owning report + plan | Verdict |
|---|---|---|
| DNS rebind | None — zero hits in all 20 | **NEW / N-A.** No MCP HTTP transport exists (both servers stdio-only); nothing to rebind against. File only if an HTTP transport is ever added. |
| Origin (header validation) | Python-API C5 + Android-Sec C-1 (CORS pinned origins) | **CITE for hub HTTP CORS.** As an *MCP* Origin-validation finding: unowned/N-A — no MCP HTTP endpoint exists. |
| Host header | None — zero hits in all 20 | **NEW / N-A**, same reason as DNS rebind. |
| 403 (status) | No finding owner; process notes only (Docker-DevOps :182 workflow-scope 403; Adversarial :167 `ci.yml` 403; Local-AI :242 + Testing-QA :138 job-log 403s, root cause since found) | **CITE the process notes; no 403 finding to merge.** |
| AbortSignal | HTML/CSS/JS audit, HJ-A + HJ-B (D2 Glenn's call) | **CITE HJ-A/HJ-B.** |
| timeout | Multiple lanes, no single owner (MP-m15/MP-B; HJ-A/HJ-B; PA-M3/PA-B; morning H3 → PR-E #61) | **CITE per lane; do not merge into one count.** |
| killpg / start_new_session | None — zero hits in all 20 | **NEW / N-A.** No subprocess spawning in either MCP server; process-group management is the spawning client's side. |
| subprocess | MCP audit :88/:160 (chain-mcp has none — verified clean); Python-API :195 (zero in `hub/app/`); Local-AI :115; Windows :545-547 (Command Center `Popen` — descriptive, not a finding) | **CITE; the MCP-server half is verified-clean, not a finding.** |
| worktree | No finding owner; all 20 reports mention it only as audit-method boilerplate | **NEW (this track, INFO)** — MB4-INFO-1. |
| handoff | MCP audit MP-m17 / MP-D (missing `SESSION_HANDOFF.md` / `CURRENT_STATE.md` / `ROADMAP.md`) | **CITE MP-m17/MP-D.** |
| approval | Adversarial :128 (RSI approval 18 Nov — process note) | **CITE the process note; tier finding = this track, clean.** |
| secret scrub | None — zero hits for the phrase in all 20 | **Substance CITE MP-m1; sibling NEW MB4-MINOR-3 (grunt read).** |
| MCP | MCP Servers audit #8 (MP-M1–M7, MP-m1–m22, MP-A–MP-F) | **CITE audit #8.** |
| protocol 2024-11-05 | MCP audit MP-m6 + A7/D2 | **CITE MP-m6/MP-A + D2**, with the A7 correction (grunt negotiates). |
| Streamable (HTTP) | MCP audit A7 + D2; Python-API :131 | **CITE A7/D2.** |
| stdout purity | MCP audit MP-m9 + Android-Sec C-8 | **CITE MP-m9/MP-A.** |
| tools/list | MCP audit MP-m4 + MP-A acceptance criterion | **CITE MP-m4/MP-A.** |
| golden transcript | None — zero hits in all 20 | **NEW as a phrase.** Adjacent owner: MP-F (golden evals) + `chain-eval.yaml` fixtures. File only as a new item, not a re-file of MP-F. |

### MB4 cites (re-verified still true, do not re-file)
- **MP-m17 / MP-D (MCP audit #8):** the missing-handoff-files gap is already owned. Full-worktree `find` for `SESSION_HANDOFF.md` / `CURRENT_STATE.md` / `ROADMAP.md` returns zero hits; no `blueprints/` directory exists. `AGENTS.md:57` ("Read `blueprints/SESSION_HANDOFF.md` → `RULES.md` → `blueprints/CURRENT_STATE.md`") and `RULES.md:157-165` (§4.1/§4.2 cold-start/session-end) still point at the nonexistent `blueprints/`. `artifact-chain/PILOT.md:56-62` ("What was deliberately NOT installed") still justifies skipping the cold-start triple with "the repo already has `AGENTS.md`, `RULES.md`, and `blueprints/`" — the `blueprints/` half is still false. `artifact-chain/` itself contains only `CHAIN.md`, `PILOT.md`, `README.md`, `RSI.md`, `decisions/`, `evals/`, `hooks/`, `intent/`, `plan/`, `review/`, `spec/`, `templates/` — no handoff files. The only `SESSION_HANDOFF.md` in reach is the unfilled blank template in `~/workspace/council-overlay/` (placeholders `<PROJECT NAME>`, `<YYYY-MM-DD>`). `.opencode/opencode.jsonc` specifies no handoff files (only the two MCP servers, `pf` and `sovereign-chain`).
- **QA audit #5, C5:** the stale-count instance named in the brief is already owned. `AGENTS.md:77` still reads "`pytest hub/tests/` 107/107 green" — re-verified stale by grep count: **597** `def test_` in **58** files (QA audit line 17: "58 + `conftest.py` = 59 | **597**"). C5 also owns `AGENTS.md:36` (Gradle 9.3.1 cached vs wrapper `9.1.0`, `spoke_kt/gradle/wrapper/gradle-wrapper.properties:3`), `AGENTS.md:89` (`mil.nga:sqlite-android:3450200` vs actual `3500400`, `libs.versions.toml:11`), and the stale `pathfinder_rag.db` refs (`AGENTS.md:65`, `RULES.md:184,192`, `docs/architecture.md:63,66-67`, `NOTICE.md:6,22`). C5 notes no PR plan owns the `:77` doc line itself — but the finding is filed there, so it is cited rather than re-filed. Related: the "44,620 rows" figure is owned by KG-M19 / SQL audit (unverified from this VM — no DB in the worktree, only the 132-byte LFS pointer, `oid sha256:8e8a966c…`, size 9,698,327).
- **MP-m1 / MP-A (MCP audit #8):** `chain_read` has no secret-file denylist. `tools/chain-mcp/server.py:69-76` `resolve_inside()` jails paths only; `do_chain_read` (`:140-162`) reads any file under the root up to the byte cap and returns its content verbatim. MP-A's fix (denylist `.env*`, `*.pem`, `*.key`, `.git/config`) is the owning plan.
- **The `github_pat_` scrubber gap is NOT live in this repo — do not file.** Zero hits for `github_pat_`, `ghp_`, `gho_`, `AIza`, or `Bearer` anywhere in `tools/`, `hub/app/`, `hub/scripts/`, `.opencode/`. No repo tool implements a secret scrubber at all (the only "scrubber" in the tree is `hub/app/agents/rules_lawyer.py:284` `InlineCitationScrubber`, which strips citation tags, not secrets). The book's scrubber regex missing `github_pat_` therefore has nothing to attach to here, and no repo tool handles a fine-grained-token shape. The live gap is the *absence* of any scrub/denylist on the read paths — MP-m1 (chain) + MB4-MINOR-3 (grunt) above.

## Verified clean

- **Zero MCP surface in the hub** (sole `mcp` hit is `memcpy`, `store.py:448`); no HTTP MCP surface anywhere; no Streamable HTTP to migrate; both MCP servers are stdio-only and already stateless (a 2026-07-28-style `tools/call` with `_meta` and no handshake would already be accepted — they just wouldn't echo version/`serverInfo`/`resultType`).
- **Chain server stdout purity** (sole `print()` to stderr `:40`, only two protocol writes to stdout) and grunt stdout purity now fully verified (MB3-I1 — closes audit #8 A5's "partially verified" flag).
- **No subprocess in `hub/app/` or `hub/tests/`**; zero `shell=True` in `hub/` + `tools/`; zero subprocess/socket/HTTP server in either MCP server.
- **No tier violation in `tools/`, `hub/scripts/`, or `.github/workflows/`** (Pack 8): no tool sends email/messages or spends — zero `smtplib`/`send_mail`/`sendmail` hits; no `gh pr`/push/delete in any tool. `hub/scripts/backup_campaign.py:82-89` `prune()` deletes old snapshots, but it is a human-run CLI (keep ≥ 1, deletes only inside its own backup out-dir, prints what it removed) — not an MCP tool, not agent-invoked. `tools/command_center/main.py:670` `os.unlink` deletes only its own just-played temp WAV. `ci.yml:149-152` docker build-push `push: true` and the `deploy` job (`:158-162`) run only on main push / `workflow_dispatch` on main — i.e. behind Glenn's merge gate. `chain-eval.yaml` is read-only checks, scoped to `council-chain-pilot`.
- **Solo-turn path is bounded** (30 s budget, `wait_for` at `solo_loop.py:2079,2133`); gateway generate/chat has 1 attempt / 0 retries; `local_grunt` `_call_ollama` 1 attempt / 0 retries; chain-mcp server has zero retry/timeout/subprocess hits.
- **Voice upload capped** (`file.read(_MAX_UPLOAD_BYTES+1)`, `voice.py:371-376`); WS idle timeout (`voice.py:276`, 120 s) is the exemplar.
- **Chain server tool count 6 is inside the 5–15 ceiling**; all six have `additionalProperties: false` and per-tool descriptions; flat schemas, no enums needed, no deep nesting.
- **Subprocess inventory (complete for `hub/` + `spoke_kt/` + `tools/`):** `tools/command_center/services.py:78-86` `ManagedProcess.start()` (list-form Popen, no shell, no timeout, no process group — MB2-MAJOR-2); `services.py:102-116` `stop()` (terminate → wait(8) → kill, direct child only — MB2-MAJOR-2 + MB2-MINOR-4); `hub/scripts/build_rag_v2.py:78-83` `git_commit()` (list-form `subprocess.run`, no timeout — MB2-MINOR-5); `tools/chain-mcp/tests/smoke_test.py:37-40` client spawn + `close()` (`wait(timeout=10)`, no terminate/kill fallback — MB2-MINOR-6); `tools/ollama/Ensure_Local_Grunt.ps1:20` (`Start-Process` Ollama serve, no `-PassThru`, no handle retained — INFO, SUSPECTED whether any other script stops it, not traced, no finding filed); `tools/chain-mcp/server.py`, `tools/local_grunt.py`, `tools/local_grunt_mcp.py`, all of `spoke_kt/` — zero subprocess usage. `tools/chain-watcher.ps1` is a file watcher only; prints commands, starts nothing.

## Corrections

- **Notes §14 — "Pathfinder main e35a952 (PR #86 Doc Publishing merged)" is WRONG on both counts** (MB4, verified): remote HEAD is `804b345` (`git ls-remote origin HEAD` → `804b345f0b6c13c5fc0bc747cc0e1737a88d2af1`); `e35a952` is the PR #86 **branch** head, not main (`git ls-remote origin` returns `e35a9525f5f0497eade865b59f7a4f40725f9eaa` for both `refs/heads/docs/handbooks-offline-document-publishing-10pack-2026-12-04` and `refs/pull/86/head`); `git merge-base --is-ancestor e35a952 HEAD` → **NOT-ANCESTOR-OF-MAIN**. PR #86 is still open at `e35a952`; main is `804b345` (merge of PR #56).
- **Audit #8 A7 — "both servers pin old `2024-11-05`" overstates `local_grunt_mcp.py`** (MB3-I2 + MB4, verified): the grunt server negotiates `{2024-11-05, 2025-06-18, 2025-11-25}` (`local_grunt_mcp.py:97-101`), returns the requested version if supported, else falls back to `2024-11-05`. Only chain-mcp truly pins (`server.py:25/28`, owned by MP-m6, plan MP-A). A7 survives for chain-mcp; it needs rewording for the grunt. Corollary: MP-m6 does **not** apply to `local_grunt_mcp.py` (verified clean on negotiation).
- **Audit #8 smoke-test count:** 28 `check()` calls (29 `check(` grep hits minus the `def`); audit #8 says 27 in MP-m9 and 30 in its verified-clean section — both off by one/two, trivial correction, substance unchanged.
- **Book's Pack 3 middleware has an IPv6 bug as printed — do not paste verbatim** (notes C5, carried): `host = (request.headers.get("host") or "").split(":")[0].lower()` — for a bracketed IPv6 Host header `"[::1]:8000"`, `.split(":")[0]` is `"["`, which is not in `{"localhost", "127.0.0.1", "[::1]"}` — so a legitimate `[::1]:8000` request gets a 403. Fix: strip brackets / split on the *last* colon, or use `request.url.hostname`.
- **Book's Pack 4 JS snippet names the WRONG auth header for the vault** (notes C3, carried, cross-repo): `X-Bridge-Token` is invented; the vault REST API accepts `X-Vault-API-Key` or `Authorization: Bearer`. Do not paste the snippet into a vault bridge client without renaming the header.
- **Book's retry table (3–5) contradicts Glenn's rule (2)** (notes C6, carried): set #21's Pack 7 (`max_retries: 2`) matched Glenn's rules; this book's Pack 7 retry table says max 3–5 tries. Glenn's rule wins — see D10.
- **Book's decoder is NOT a strict superset of set #21's 15-row decoder** (notes §10.4, carried): 5 old rows dropped (esbuild boot, JSON Schema enum, tool consolidation 8–15, FTS5+sqlite-vec RRF, stdout-purity CI test), 1 row changed form (zombie kill: `proc.kill()`+`wait()` → `start_new_session`+`killpg`), 12 rows genuinely new. Keep both decoders; do not discard the 15-row one. Same regression pattern as the Graphics book's decoder.
- **Book is silent on SDK v2 — set #21's §11.2 correction still stands** (notes C8, carried): the book uses `from mcp.server.fastmcp import FastMCP` (Pack 2) — the v1-era spelling — and never mentions SDK v2 or the `FastMCP` → `MCPServer` rename. TCS pins `mcp>=1.2.0,<2`, so the v1 spelling is *correct for TCS today*; the rename applies only when the pin is lifted. Do not "fix" the TCS import to `MCPServer` while the pin is `<2`. Decision D6.
- **Golden Rule "0." is a typesetting bug, not a rule** (notes C13, carried): Pack 10's Ten Golden Rules are numbered 1–9 and then "0. Lock schemas, stdout purity & 403 blocks in CI". The "1" of "10." was dropped in typesetting. The rule itself is sound; cite it as Rule 10.
- **Unsourced figures + a pattern gap in the secret scrubber** (notes C14, carried): "50+ verbose MCP schemas burn 15k tokens", "5–15 cohesive tools", "limit ≤ 50", "last 40 lines" — guidance, not measurements. The Pack 8 secret-scrubber regex covers `ghp_`, `AIza`, and `Bearer` tokens but not Glenn's own credential shapes (`github_pat_` fine-grained tokens, 1Password references, MCP-local tokens) — extend the pattern before adopting it as a guard. In this repo the gap is not live (zero `github_pat_`/`ghp_`/`gho_`/`AIza`/`Bearer` hits in `tools/`, `hub/app/`, `hub/scripts/`, `.opencode/`).

## Plans (drafts only)

Suggested order: **MB-A + MB-D first** (code-only, correctness), then MB-F, MB-E, then MB-B after PR-E (#61), MB-C after the Windows verification, MB-G (draft-from-here), MB-H (verification, Glenn's side / CI).

- **MB-A — Origin/Host 403 middleware + Pack 9 403 test (MB1-M1, MB1-m1).** `BaseHTTPMiddleware`/pure-ASGI on `http` + `websocket` scopes: allow missing Origin; allowlist `{localhost, 127.0.0.1, [::1], 10.0.2.2}` + configured bind host/LAN origin; 403 any other present Origin; Host validated via `request.url.hostname` (not the book's buggy split). Tests: 403 for `Origin: http://evil.example` and mismatched Host; 200 for missing-Origin and `http://localhost:8000`; include the `text/plain` JSON-body case once MB1-m1 is confirmed on the laptop. Acceptance: a rebinding POST from an evil origin gets 403 before any tool/LLM work runs; spoke (no Origin) and Command Center (no Origin) unaffected.
- **MB-B — Per-route bounds on generative POSTs (MB2-MAJOR-1, MB2-MINOR-2, MB2-MINOR-3).** `wait_for`/deadline on `/map/generate` (route-level; the builder call site passes no timeout today), `/ask`, `/voice/transcribe`, `/voice/speak`; re-pair client/server timeouts so the server fails first (Command Center 300 s vs gateway 600 s is inverted today). Sequenced **after PR-E (#61)** — PR-E owns the server-side `wait_for` bounds; MB-B is the per-route application + pairing fix, not a second bounds framework. The 202/job_id half rides on PA-F (durable queue), not this plan.
- **MB-C — Command Center process-group kill (MB2-MAJOR-2, MB2-MINOR-4).** Windows shape (not literal `killpg`): `CREATE_NEW_PROCESS_GROUP` + console-control, or a Win32 Job Object, or child-PID tracking, so `stop()` reaps the whole tree (uvicorn workers, Ollama runners); plus `proc.wait()` after `kill()`. Sequenced **after the Windows verification** (MB-H step 2) confirms live orphans. Command Center owner decides the mechanism.
- **MB-D — Grunt-server hardening batch (MB3-M1–M7, MB4-MINOR-3, MB4-MINOR-4).** Never-crash guard (`except Exception` around `_handle`, mirroring chain `server.py:595,617`); schema bounds + top-level `required` + declare-or-drop `base_url`/`model`/`timeout_s`; idempotency key on `chain_append_decision` (dedupe on `(question, decision, reason, author)`); align batch/unknown-tool/non-dict-params behaviour across the two servers (pick one, document it); remove or document `shutdown`/`exit` (and answer `exit` requests with a response); warn instead of silently falling back on unknown protocol versions; `READ_FORBIDDEN` denylist extended to secret files (`.env`, `local.properties`, …) matching `EDIT_FORBIDDEN`; `apply` gains a real confirmation step (dry-run/confirm argument recorded in code, not prose). Code-only, small, no decisions.
- **MB-E — Retry-budget conformance (MB2-MINOR-7, D10).** `fleet.py` `retries=3` → `2`; define "2" once (recommend: **2 attempts total**, matching the solo-turn precedent at `solo_loop.py:2087`); confirm `json_builder` default 3 and spine `max_retries=3` against the chosen counting (they comply on retries-counting, exceed on attempts-counting). Explicitly out of scope: the spoke outbox and foreground-service reconnect loops (durable/connection maintenance, not in-request retries — see D10).
- **MB-F — Docs sweep + written orchestration rules (MB4-MINOR-1, MB4-MINOR-2, MB4-INFO-1, MB4-INFO-3).** Fix `AGENTS.md:69` (26 → 54 openapi paths); reconcile the 500 MB vs 58 MB rules-DB contradiction (laptop check for the true size); write the Pack 5 rule down ("1 Git Job per Clone" + worktree isolation) in `AGENTS.md`/`RULES.md` and document the audit-worktree practice. Docs-only, committable from this VM, no decisions.
- **MB-G — CI gates (MB2-MINOR-1; Pack 9 403 test rides MB-A).** A CI step auditing every frontend `fetch(` for a `signal:`/`AbortSignal.timeout` and asserting `hx-timeout` presence; MCP contract coverage rides MP-F (do not duplicate). Workflow-shape half owned by PA-J/GC-A/GC-B + DP-D — **draft-from-here**, Glenn applies via browser (token cannot touch `.github/workflows/*`).
- **MB-H — Verification (Glenn's side / CI).** (1) Laptop: `curl -H 'Content-Type: text/plain' -d '{"query":"hi"}' http://127.0.0.1:8000/ask` — confirms or kills MB1-m1. (2) Windows: stop Ollama from Command Center, check for surviving `ollama.exe`/runner children and port 11450 still bound — confirms or kills MB2-MAJOR-2's orphan consequence. (3) Laptop: `opencode mcp list` + tool list — resolves MB3-m8 (which `local_grunt` registration surfaces). (4) CI: the MB-A 403 tests and MB-G fetch-audit step, once Glenn applies the workflow half.

## Decisions for Glenn

- **D1 — Hub DNS-rebinding gate:** adopt Pack 3's Origin/Host 403 middleware on the hub (at minimum for the unauthenticated POSTs `/ask` and `/map/generate`), or accept the exposure (local tool, LAN by design, bounded blast radius)? **Audit evidence:** MB1-M1 is the new major — the gate is orthogonal to the auth decision (AS-M1) and costs legitimate clients nothing (they send no Origin). Recommend adopt (plan MB-A). If adopted, allow missing Origin (native spoke sends none) and pin the Command Center origins.
- **D2 — Vault MCP 8790 guard:** cross-repo, not audited here (no vault surface in this repo). Notes C2 stands: `ForgeHTTPHandler` has no Origin/Host check and no auth while its REST sibling does; the fix needs a `BaseHTTPRequestHandler` port of the middleware, not the FastAPI snippet. Carried.
- **D3 — Bridge-client auth header:** cross-repo (vault header). The book's `X-Bridge-Token` is wrong for the vault — adopt `X-Vault-API-Key` / `Authorization: Bearer` in the bridge-client template? Carried.
- **D4 — TCS 75 tools / vault 20:** cross-repo. Consolidate into 8–15 workflow tools (set #21 Pack 4's shape), or keep the 1-to-1 surface and accept the token cost? The vault's 20 is also over the 5–15 ceiling — same question, smaller. Carried.
- **D5 — Protocol version 2026-07-28:** in this repo the decision is owned by MP-D2 (cite). Audit adds: the stdio migration touch is small (`server/discover`, per-request `_meta`, `resultType`/`serverInfo` echo; servers are already stateless), there is **no HTTP surface to migrate**, and modern-only would break the current OpenCode client (`initialize`/`ping` are asserted by the smoke test). Recommend: keep MP-D2 open, no new decision; do not migrate on this audit's authority.
- **D6 — SDK v2 pin:** cross-repo TCS (`mcp>=1.2.0,<2`). Lift the pin and adopt the `MCPServer` spelling, or stay on v1? Notes C8: do not "fix" the TCS import while the pin is `<2`. Carried.
- **D7 — killpg adoption:** in this repo the live gap is Command Center `ManagedProcess` (MB2-MAJOR-2, Windows shape, not literal `killpg`); the hub has zero subprocess calls and the MCP servers have none. Recommend: adopt process-group reaping in the Command Center (Job Object / `CREATE_NEW_PROCESS_GROUP` / child-PID tracking) after the Windows verification confirms live orphans; vault/TCS halves are cross-repo. Plan MB-C.
- **D8 — Council pilot operating rules:** adopt the new Pack 5 worktree rule + Pack 6 disk handoffs as written pilot rules? **Audit evidence:** MB4-INFO-1 — no written worktree/serialized-git-job rule exists anywhere in this repo, though Phase 2 practice was serialized anyway (MB4-INFO-2) and the audit-worktree practice is tribal (MB4-INFO-3). The pilot still hasn't run (install.ps1 never executed). Recommend adopt as written (plan MB-F writes it down); the handoff-files half stays owned by MP-m17/MP-D.
- **D9 — stage.js timeout:** cite #20 D2 (Glenn's call). **Audit adds:** MB2-MAJOR-1 — the client timeout alone doesn't fix the ~30-min server hold; the server-side bound (PR-E #61) and the client timeout (HJ-B) are both needed, and the 202/job_id half rides PA-F. No new decision; D2 stands.
- **D10 — Retry budget:** confirm Glenn's 2 stands over this book's 3–5 (recommend yes — it matches the RSI pilot and every reconciliation loop). **Open counting question for Glenn:** does "2" mean **2 attempts total** or **2 retries** (3 attempts)? The solo-turn precedent (`solo_loop.py:2087`, `max_attempts=2`) suggests attempts-counting. Under attempts-counting, `json_builder` default 3 and spine `max_retries=3` each exceed by 1; under retries-counting both comply exactly and only `fleet.py` (4 attempts / 3 retries, MB2-MINOR-7) exceeds. And: does the "2" rule reach the spoke's durable outbox / foreground-service reconnect loops (both unbounded by design)? Recommend: no — those are the reconciliation mechanism, not in-request retries.

## Known-unknowns (need Glenn's laptop, browser, or CI)

1. PR-C #58 content still blocked (execution-risk flag, head `7018a25`); may already address MB2-MAJOR-1's server half (PR-E is #61, not #58 — but #58's WAL/connect work touches the same campaign paths). All findings are against main `804b345` only.
2. CI on PR #71 head `5509b5a` still unseen.
3. MB1-m1 confirmation: does FastAPI parse a `text/plain` JSON body on `/ask`? (Laptop curl, MB-H step 1.)
4. MB2-MAJOR-2 live orphan: does stopping Ollama from the Command Center leave live grandchildren / port 11450 bound on Windows? (MB-H step 2.)
5. MB3-m8: which `local_grunt` registration does OpenCode surface — MCP server or native plugin? (`opencode mcp list` + tool list, MB-H step 3.)
6. MB4-MINOR-2: true rules-DB size (500 MB vs 58 MB) — needs the laptop's `data/` (only the 132-byte LFS pointer exists in the worktree).
7. MB4-MINOR-3 live-secret exposure: no `.env` in the worktree; a laptop `.env` is gitignored and unverifiable from this VM.
8. Uvicorn defaults (`timeout-keep-alive`/graceful-shutdown) were not traced into the installed uvicorn — SUSPECTED only.
9. Spoke OkHttp `retryOnConnectionFailure` exact retry count not verified from this worktree — SUSPECTED, not asserted as a number.
10. Suite actually green? Unverifiable — suite never run (execution-risk hold); all "asserts X" claims are read from test source.
11. Whether a crafted `/ask` prompt reliably triggers the model-mediated write path (`create_encounter`/`attach_encounter_map`) — code path verified, prompt reliability model-dependent.

## Cleanup

- Worktree `~/workspace/pfg-mcp-audit-worktree` removed (pruned). Main clone untouched and clean — still on `docs/handbooks-offline-document-publishing-10pack-2026-12-04` at `e35a952` (PR #86's branch, as left by another agent; PR #86 still open, main `804b345`). PR #58's branch never fetched/diffed/checked out. Hub suite never run. No merges, edits, commits, or pushes anywhere.
- Transparency: one MB1 track exec returned exit code 1 during a grep sweep and one process kill returned SIGTERM during cleanup — runtime artifacts (a no-match grep, background-process cleanup); the track's deliverable is complete and every "zero hits" claim was cross-checked by the other tracks' greps. MB2's own count line ("5 NEW minors") disagrees with its findings table (6 rows + the fleet.py row marked NEW in its retry table) — the coordinator counted from the evidence: MB2 contributes 2 majors + 7 minors, and the consolidated totals above (3 majors / 19 minors / 8 infos) reflect the merged evidence, not the track's summary line.
