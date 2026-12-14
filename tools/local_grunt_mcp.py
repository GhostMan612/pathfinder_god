#!/usr/bin/env python3
# ============================================================
# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.
# ============================================================
"""Minimal MCP stdio server for the standalone local grunt.

No SDK, no third-party packages. It exposes one tool, ``local_grunt``, backed by
the same Python core as tools/local_grunt.py. OpenCode starts it with:

    python tools/local_grunt_mcp.py

Protocol: MCP legacy initialize handshake (2024-11-05), JSON-RPC 2.0 over stdio.
"""

from __future__ import annotations

import json
import os
import sys
from typing import Any

from local_grunt import DEFAULT_BASE_URL, DEFAULT_MODEL, DEFAULT_TIMEOUT_S, run_grunt

TOOL = {
    "name": "local_grunt",
    "description": (
        "Delegate a small, bounded job to the local Ollama grunt (pf-grunt:3b on 127.0.0.1:11450). "
        "Use for narrow file summaries and symbol lookups when you already know the paths. "
        "Do NOT use for architecture, security, tests, or open-ended exploration. "
        "Pass 1-8 explicit project-relative file paths. "
        "mode=read returns a concise answer. mode=propose asks the local model for exact old/new "
        "replacements and returns a reviewed proposal without writing. mode=apply applies an explicit "
        "edits array that the parent has reviewed, requiring each old string to match exactly once "
        "inside the project root — and requires confirm=true (the review is recorded in the call, "
        "not assumed). Refuses blueprints, data, assets, secrets, binaries, build output, "
        "and paths outside the repo."
    ),
    "inputSchema": {
        "type": "object",
        "properties": {
            "mode": {
                "type": "string",
                "enum": ["read", "propose", "apply"],
                "description": "read = answer; propose = reviewed edit proposal (no writes); apply = apply explicit reviewed edits. Default read.",
            },
            "task": {
                "type": "string",
                "description": "The exact bounded job. Required for read and propose.",
            },
            "paths": {
                "type": "array",
                "items": {"type": "string"},
                "maxItems": 8,
                "description": "Project-relative files to send for read/propose. Max 8; the grunt cannot browse.",
            },
            "edits": {
                "type": "array",
                "maxItems": 20,
                "description": "Reviewed {path, old, new} edits for mode=apply. The parent must verify the proposal first.",
                "items": {
                    "type": "object",
                    "properties": {
                        "path": {"type": "string"},
                        "old": {"type": "string", "maxLength": 20000},
                        "new": {"type": "string", "maxLength": 20000},
                    },
                    "required": ["path", "old", "new"],
                    "additionalProperties": False,
                },
            },
            "context": {
                "type": "string",
                "maxLength": 4000,
                "description": "Optional extra instructions or constraints for the grunt.",
            },
            "base_url": {
                "type": "string",
                "description": "Ollama base URL. Default http://127.0.0.1:11450 (or PFGOD_OLLAMA_URL).",
            },
            "model": {
                "type": "string",
                "description": "Ollama model. Default pf-grunt:3b (or PFGOD_LOCAL_MODEL).",
            },
            "timeout_s": {
                "type": "number",
                "description": "Seconds before the Ollama call is abandoned. Default 120.",
            },
            "confirm": {
                "type": "boolean",
                "description": "Required true for mode=apply: records that the parent reviewed the edits. Apply without confirm=true is refused before any file is touched.",
            },
        },
        # Mode-conditional requirements (MB3-m2): apply needs the reviewed
        # edits plus the recorded confirmation; read/propose need a task
        # and at least the paths to work from. `mode` itself stays
        # optional (default read) — the `if` requires it present so an
        # omitted mode falls through to the read/propose branch.
        "if": {
            "properties": {"mode": {"const": "apply"}},
            "required": ["mode"],
        },
        "then": {"required": ["edits", "confirm"]},
        "else": {"required": ["task", "paths"]},
        "additionalProperties": False,
    },
}


def _write(message: dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(message, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def _result(request_id: Any, result: Any) -> None:
    _write({"jsonrpc": "2.0", "id": request_id, "result": result})


def _error(request_id: Any, code: int, message: str) -> None:
    _write({"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}})


def _handle(request: dict[str, Any]) -> None:
    """Handle one JSON-RPC request. The server exits on stdin EOF only.

    Error behaviour matches the chain server (tools/chain-mcp/server.py):
    batch requests are rejected with -32600, non-object params and unknown
    tools with -32602, unknown methods with -32601 (MB3-m5). The server
    never crashes on a tool failure (MB3-M1): unexpected exceptions become
    an isError result and the loop stays alive.
    """
    method = request.get("method")
    request_id = request.get("id")
    # Non-object params are a -32602 error, never silently coerced (MB3-m5).
    # Notifications (no id) get no response either way.
    if "params" in request and not isinstance(request.get("params"), dict):
        if request_id is not None:
            _error(request_id, -32602, "params must be an object.")
        return
    params = request.get("params") if isinstance(request.get("params"), dict) else {}

    if method == "initialize":
        requested = params.get("protocolVersion")
        supported = {"2024-11-05", "2025-06-18", "2025-11-25"}
        version = requested if requested in supported else "2024-11-05"
        if requested is not None and requested not in supported:
            # Warn, never silently downgrade (MB3-m7). stderr keeps
            # stdout pure JSON-RPC.
            print(
                f"[pf-local-grunt] unknown protocolVersion {requested!r}; "
                f"falling back to {version}",
                file=sys.stderr, flush=True,
            )
        _result(
            request_id,
            {
                "protocolVersion": version,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "pf-local-grunt", "version": "1.0.0"},
                "instructions": (
                    "Use local_grunt for bounded file reads and reviewed edit proposals. "
                    "The local model has no tools, no shell, and no web."
                ),
            },
        )
        return

    if method == "notifications/initialized":
        return

    if method == "ping":
        _result(request_id, {})
        return

    if method == "tools/list":
        _result(request_id, {"tools": [TOOL]})
        return

    if method == "tools/call":
        if request_id is None:
            return
        name = params.get("name")
        arguments = params.get("arguments") if isinstance(params.get("arguments"), dict) else {}
        if name != "local_grunt":
            _error(request_id, -32602, f"Unknown tool: {name!r}.")
            return

        try:
            result = run_grunt(
                root=os.getcwd(),
                mode=str(arguments.get("mode") or "read"),
                task=arguments.get("task"),
                paths=arguments.get("paths"),
                edits=arguments.get("edits"),
                context=arguments.get("context"),
                base_url=str(arguments.get("base_url") or DEFAULT_BASE_URL),
                model=str(arguments.get("model") or DEFAULT_MODEL),
                timeout_s=float(arguments.get("timeout_s") or DEFAULT_TIMEOUT_S),
                confirm=arguments.get("confirm") is True,
            )
            _result(
                request_id,
                {
                    "content": [{"type": "text", "text": result["text"]}],
                    "isError": not result["ok"],
                },
            )
        except Exception as exc:  # noqa: BLE001 — never crash the loop
            _result(
                request_id,
                {
                    "content": [{"type": "text", "text": f"local-grunt failed: {exc}"}],
                    "isError": True,
                },
            )
        return

    # No `shutdown` / `exit` methods (MB3-m6): both were undocumented,
    # non-MCP surface, and `exit` as a request got no response at all —
    # a JSON-RPC violation. Clients end the session by closing stdin;
    # anything else falls through to method-not-found below, which
    # DOES answer the request.
    if request_id is not None:
        _error(request_id, -32601, f"method not found: {method}")
    return


def main() -> int:
    try:
        sys.stdin.reconfigure(encoding="utf-8", errors="replace")
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass

    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        try:
            message = json.loads(line)
        except json.JSONDecodeError as exc:
            _error(None, -32700, f"parse error: {exc}")
            continue

        # Never-crash guard (MB3-M1, mirroring chain server.py): a bug
        # in _handle must not kill the server mid-session. Answer the
        # request with -32603 and stay alive for the next line.
        try:
            _dispatch(message)
        except Exception as exc:  # noqa: BLE001 — last-resort guard
            print(f"[pf-local-grunt] handler error: {exc}", file=sys.stderr, flush=True)
            _error(message.get("id") if isinstance(message, dict) else None,
                   -32603, "Internal error.")
            continue
    return 0


def _dispatch(message: Any) -> None:
    """Route one parsed JSON value: reject batches, handle requests."""
    # Batch requests are rejected, never silently accepted (MB3-m5,
    # mirroring the chain server): a batch has no single id to answer,
    # and an exit/shutdown mid-batch used to kill the server with
    # remaining requests silently dropped.
    if isinstance(message, list):
        _error(None, -32600, "Batch requests are not supported.")
        return
    for request in [message]:
        if not isinstance(request, dict):
            _error(None, -32600, "invalid request")
            continue
        _handle(request)


if __name__ == "__main__":
    raise SystemExit(main())
