# MCP Servers & Agent Orchestration Complete 10-Pack Masterbook (Dec 2026)

Reference set handed over by Glenn, 4 Dec 2026. Keep in repo so any agent working the spoke or the hub can read the same source.

- `mcp_servers_agent_orchestration_complete_masterbook_8_vmad.pdf` — MCP Servers & Agent Orchestration Complete 10-Pack Masterbook, all 10 packs, 21 pp (MCP Architecture/JSON-RPC/Transports; Python FastMCP Servers; TypeScript MCP SDK; Tool Schema Design; Security/Sandboxing/Path Guards/Auth; Hybrid MCP + REST Bridges, DAW/Godot/Ollama; Multi-Agent Orchestration/State Machines/Handoffs; Context Management/RAG/Memory Hygiene; Testing/Debugging/Evaluating MCP Servers; Visual Gallery/Decoder/Index)

Fit here: Pack 7 (spoke/hub orchestration, evaluator-optimizer), Pack 6 (SSE hub → spoke; the spoke already has OkHttp callbackFlow), Pack 8 (chronicle RAG). Caveat: Pack 2's FastMCP templates do not apply verbatim to Glenn's hand-rolled stdlib MCP servers (vault + overlay, protocol 2024-11-05) — migration target, not current code.

Working notes (tuned to this repo): `~/workspace/research_notes/mcp-servers-agent-orchestration-master-handbook-notes.md` on Phoenix's side.
