# MCP Tool Bridges & Multi-Agent Complete 10-Pack Masterbook (Dec 2026)

Reference set handed over by Glenn, 5 Dec 2026. Keep in repo so any agent working the hub can read the same source.

- `mcp_tool_bridges_multiagent_complete_masterbook_3_5mtm.pdf` — MCP Tool Bridges & Multi-Agent Orchestration — Complete 10-Pack Masterbook, all 10 packs, 12 pp (A4; Pack 10 sits first in file order, 3 pp, then Packs 1–9 at 1 pp each). Packs: 1 MCP Transports (2026); 2 Tools, Resources & Schemas; 3 Localhost Security; 4 Studio REST/MCP Bridges; 5 Multi-Agent Orchestration; 6 Context & Compaction; 7 Timeouts & Process Groups; 8 Injection & Sandboxing; 9 Inspector & Contract CI; 10 Gallery, Decoder & Index (4 blueprints, 22-row decoder, 4 agent prompts, Ten Golden Rules).

Fit here: Pack 3, Pack 4, Pack 5, Pack 6. The hub has ZERO MCP surface (the only "mcp" hit in the repo is `memcpy` in store.py:448) — this book lands on the hub as a REST/localhost-security and orchestration spec, not as MCP code.

HEADLINE C1 (live, verified in code 5 Dec): the hub's unauthenticated POST endpoints are exactly what Pack 3 describes. `/ask` (hub/app/api/ask.py:66) and `/map/generate` (hub/app/api/maps.py:147) take no credentials at all — no `require_auth` on the endpoints or the routers, and zero Origin/Host validation middleware anywhere in hub/app/. A malicious page can DNS-rebind to 127.0.0.1:8000 and POST; CORS does not stop it (simple POSTs execute; CORS only blocks reading the response). Blast radius is bounded (local tool, no money, no deletion). Pack 3's middleware + Pack 9's 403 test is the direct fix shape. The fix must allow the legitimate origins (Command Center on localhost:8000; the Android spoke sends no Origin header, which the book's snippet correctly permits by only rejecting a *present-but-bad* Origin).

Also: Pack 4 — stage.js:320 POST `/map/generate` still has no `AbortSignal.timeout()` (D9); Pack 5 — the "1 Git Job per Clone" + git-worktree-isolation rules codify the 5 Dec Recovery collision lesson and the reconciliation loops' operating model; Pack 6 — disk handoffs + self-contained subagent prompts are the spawn contract the handbook program itself runs on.

Corrections: C9 — the book names the protocol version, 2026-07-28, verified real against the live spec (set #21 never named one; the vault/overlay pin 2024-11-05); DNS-rebinding CVE-2025-66416 real, CVSS 8.1, fixed in SDK 1.23.0. C6 — retry budget: the book says 3–5 tries, Glenn's rule is 2 — Glenn wins. C5 — Pack 3's middleware has an IPv6 bug as printed (`"[::1]:8000".split(":")[0]` is `"["` — do not paste verbatim). C3 — Pack 4's JS snippet names the wrong auth header for the vault (`X-Bridge-Token` does not exist; the vault takes `X-Vault-API-Key` or `Authorization: Bearer`).

Decisions for Glenn: D1 hub Origin/Host 403 middleware + 403 test; D2 vault MCP 8790 guard (different repo); D3 vault header rename (different repo); D4 TCS 75-tool consolidation (different repo); D5 protocol-version migration 2024-11-05 → 2026-07-28; D6 retry budget (Glenn's 2 stands); D7 killpg adoption; D8 adopt Pack 5/6 as the written orchestration rules; D9 stage.js AbortSignal.timeout(); D10 golden-transcript replay CI.

Working notes (tuned to this repo): `~/workspace/research_notes/mcp-tool-bridges-multiagent-master-handbook-notes.md` (605 lines) on Phoenix's side.
