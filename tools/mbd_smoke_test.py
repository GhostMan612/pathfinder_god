#!/usr/bin/env python3
# ============================================================
# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.
# ============================================================
"""Stdio smoke test for the MB-D grunt-server hardening batch.

Drives both MCP servers over JSON-RPC 2.0 on stdin/stdout against
throwaway temp dirs. No network, no Ollama, no repo writes outside
the temp dir. Every check that would need the model is shaped to fail
before the Ollama call (secret-file refusal, argument validation,
confirm gate) or to not need it at all (apply writes locally).

Covers (audit #22, plan MB-D):
  MB3-M1  never-crash guard (malformed args -> isError, server alive)
  MB3-m2  schema bounds + mode-conditional required + declared knobs
  MB3-m3  base_url / model / timeout_s declared in the schema
  MB3-m4  chain_append_decision idempotency (same 4 fields -> same D-####)
  MB3-m5  batch / unknown-tool / non-dict-params match the chain server
  MB3-m6  shutdown / exit removed (unknown-method -32601, server alive)
  MB3-m7  unknown protocol version warns on stderr, falls back
  MB4-MINOR-3  read mode refuses secret files (.env, local.properties)
  MB4-MINOR-4  apply requires confirm=true, recorded in the call

Usage:
    python3 tools/mbd_smoke_test.py [--grunt PATH] [--chain PATH]

Exit 0 = every check passed. Prints one PASS/FAIL line per check.
"""

from __future__ import annotations

import argparse
import json
import os
import select
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve()
DEFAULT_GRUNT = HERE.parent / "local_grunt_mcp.py"
DEFAULT_CHAIN = HERE.parent / "chain-mcp" / "server.py"

CHECKS: list[tuple[str, bool, str]] = []


def check(name, condition, detail=""):
    CHECKS.append((name, bool(condition), detail))
    status = "PASS" if condition else "FAIL"
    suffix = (" — " + detail) if detail and not condition else ""
    print(f"{status} {name}{suffix}")


class Client:
    def __init__(self, argv, cwd=None):
        self.proc = subprocess.Popen(
            argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, text=True, bufsize=1, cwd=cwd)
        self.next_id = 1

    def request(self, method, params=None):
        rid = self.next_id
        self.next_id += 1
        payload = {"jsonrpc": "2.0", "id": rid, "method": method}
        if params is not None:
            payload["params"] = params
        self.proc.stdin.write(json.dumps(payload) + "\n")
        self.proc.stdin.flush()
        line = self.proc.stdout.readline()
        if not line:
            raise RuntimeError(f"server closed stdout during {method}")
        return json.loads(line)

    def raw_line(self, text):
        self.proc.stdin.write(text + "\n")
        self.proc.stdin.flush()
        line = self.proc.stdout.readline()
        if not line:
            raise RuntimeError("server closed stdout after raw input")
        return json.loads(line)

    def read_stderr(self, timeout=1.0):
        """Drain whatever the server wrote to stderr (non-blocking).

        Uses os.read, not the buffered text stream: read(n) on the text
        wrapper would block until n bytes or EOF.
        """
        out = ""
        fd = self.proc.stderr.fileno()
        while True:
            ready, _, _ = select.select([fd], [], [], timeout)
            if not ready:
                break
            chunk = os.read(fd, 4096)
            if not chunk:
                break
            out += chunk.decode("utf-8", errors="replace")
            timeout = 0.2
        return out

    def tool(self, name, arguments):
        resp = self.request("tools/call", {"name": name, "arguments": arguments})
        if "error" in resp:
            return {"_rpc_error": resp["error"]}
        result = resp.get("result", {})
        content = result.get("content", [])
        text = content[0].get("text", "") if content else ""
        try:
            parsed = json.loads(text)
        except (json.JSONDecodeError, TypeError):
            parsed = {"_text": text}
        if isinstance(parsed, dict):
            parsed["_is_error"] = result.get("isError", False)
            parsed["_text"] = text
        return parsed

    def close(self):
        try:
            self.proc.stdin.close()
        except BrokenPipeError:
            pass
        return self.proc.wait(timeout=10)


def test_grunt(server_path):
    tmp = Path(tempfile.mkdtemp(prefix="mbd-grunt-"))
    (tmp / "note.txt").write_text("alpha\nbeta\n", encoding="utf-8")
    (tmp / ".env").write_text("SECRET=do-not-read-me\n", encoding="utf-8")
    (tmp / "local.properties").write_text("key=do-not-read-me\n", encoding="utf-8")
    client = Client([sys.executable, str(server_path)], cwd=str(tmp))
    try:
        tools = client.request("tools/list")
        schema = tools["result"]["tools"][0]["inputSchema"]
        props = schema.get("properties", {})
        check("schema declares base_url/model/timeout_s/confirm",
              all(k in props for k in ("base_url", "model", "timeout_s", "confirm")),
              json.dumps(sorted(props)))
        check("schema bounds match the code caps",
              props.get("paths", {}).get("maxItems") == 8
              and props.get("context", {}).get("maxLength") == 4000
              and props.get("edits", {}).get("maxItems") == 20
              and props.get("edits", {}).get("items", {}).get("properties", {})
              .get("old", {}).get("maxLength") == 20000,
              json.dumps(schema.get("properties", {}).get("paths")))
        check("schema has mode-conditional required (if/then/else)",
              schema.get("if", {}).get("properties", {}).get("mode", {}).get("const") == "apply"
              and schema.get("then", {}).get("required") == ["edits", "confirm"]
              and schema.get("else", {}).get("required") == ["task", "paths"],
              json.dumps({k: schema.get(k) for k in ("if", "then", "else")}))

        init = client.request("initialize", {"protocolVersion": "2026-07-28"})
        check("unknown protocol version falls back to 2024-11-05",
              init.get("result", {}).get("protocolVersion") == "2024-11-05",
              json.dumps(init)[:200])
        stderr = client.read_stderr()
        check("unknown protocol version warns on stderr",
              "unknown protocolVersion" in stderr and "2026-07-28" in stderr,
              repr(stderr[:200]))

        secret = client.tool("local_grunt", {
            "mode": "read", "task": "read it", "paths": [".env"]})
        check("read mode refuses .env before any model call",
              secret.get("_is_error") is True
              and "refusing to read protected path" in secret.get("_text", ""),
              json.dumps(secret)[:200])
        secret2 = client.tool("local_grunt", {
            "mode": "read", "task": "read it", "paths": ["local.properties"]})
        check("read mode refuses local.properties",
              secret2.get("_is_error") is True
              and "refusing to read protected path" in secret2.get("_text", ""),
              json.dumps(secret2)[:200])

        bad_paths = client.tool("local_grunt", {
            "mode": "read", "task": "t", "paths": 123})
        check("paths=123 becomes an isError result, not a crash",
              bad_paths.get("_is_error") is True, json.dumps(bad_paths)[:200])
        bad_timeout = client.tool("local_grunt", {
            "mode": "read", "task": "t", "paths": ["note.txt"], "timeout_s": {}})
        check("timeout_s={} becomes an isError result, not a crash",
              bad_timeout.get("_is_error") is True, json.dumps(bad_timeout)[:200])
        ping = client.request("ping")
        check("server alive after malformed calls", ping.get("result") == {})

        batch = client.raw_line(json.dumps([
            {"jsonrpc": "2.0", "id": 900, "method": "ping"}]))
        check("batch request rejected with -32600",
              batch.get("error", {}).get("code") == -32600, json.dumps(batch)[:200])
        ping = client.request("ping")
        check("server alive after batch", ping.get("result") == {})

        unknown = client.tool("nope_tool", {})
        check("unknown tool returns JSON-RPC -32602",
              unknown.get("_rpc_error", {}).get("code") == -32602,
              json.dumps(unknown)[:200])
        non_dict = client.request("ping", "not-a-dict")
        check("non-dict params returns JSON-RPC -32602",
              non_dict.get("error", {}).get("code") == -32602,
              json.dumps(non_dict)[:200])

        shutdown = client.request("shutdown")
        check("shutdown is now unknown method -32601",
              shutdown.get("error", {}).get("code") == -32601,
              json.dumps(shutdown)[:200])
        exit_call = client.request("exit")
        check("exit is now unknown method -32601 (and answered)",
              exit_call.get("error", {}).get("code") == -32601,
              json.dumps(exit_call)[:200])
        ping = client.request("ping")
        check("server alive after shutdown/exit (no silent kill)",
              ping.get("result") == {})

        no_confirm = client.tool("local_grunt", {
            "mode": "apply",
            "edits": [{"path": "note.txt", "old": "alpha", "new": "gamma"}]})
        check("apply without confirm is refused before any write",
              no_confirm.get("_is_error") is True
              and "confirm" in no_confirm.get("_text", ""),
              json.dumps(no_confirm)[:200])
        check("refused apply left the file untouched",
              (tmp / "note.txt").read_text(encoding="utf-8") == "alpha\nbeta\n")
        applied = client.tool("local_grunt", {
            "mode": "apply",
            "edits": [{"path": "note.txt", "old": "alpha", "new": "gamma"}],
            "confirm": True})
        # run_grunt's apply result text is human-readable, not JSON:
        # success is isError=false plus the replacement count in the text.
        check("apply with confirm=true writes the edit",
              applied.get("_is_error") is False
              and "1 replacement(s)" in applied.get("_text", ""),
              json.dumps(applied)[:200])
        check("file content after confirmed apply",
              (tmp / "note.txt").read_text(encoding="utf-8") == "gamma\nbeta\n")

        garbage = client.raw_line("this is not json")
        check("parse error returns -32700 with null id",
              garbage.get("error", {}).get("code") == -32700
              and garbage.get("id") is None, json.dumps(garbage)[:200])
        ping = client.request("ping")
        check("server alive after parse error", ping.get("result") == {})
    finally:
        code = client.close()
        check("grunt server exits 0 on stdin EOF", code == 0, f"code={code}")


def test_chain(server_path):
    tmp = Path(tempfile.mkdtemp(prefix="mbd-chain-"))
    client = Client([sys.executable, str(server_path), "--root", str(tmp)])
    try:
        args = {"question": "Q1?", "decision": "Yes.",
                "reason": "Because.", "author": "smoke-test",
                "model": "test-model/1"}
        first = client.tool("chain_append_decision", dict(args))
        check("chain_append_decision assigns D-0001 first",
              first.get("entry_id") == "D-0001" and first.get("ok") is True,
              json.dumps(first)[:200])
        retry = client.tool("chain_append_decision", dict(args))
        check("identical retry returns the same D-0001, duplicate=true",
              retry.get("entry_id") == "D-0001" and retry.get("duplicate") is True,
              json.dumps(retry)[:200])
        log_text = (tmp / "decisions" / "DECISIONS.md").read_text(encoding="utf-8")
        check("retry appended no second entry",
              log_text.count("## D-0001") == 1 and "## D-0002" not in log_text,
              log_text[:300])
        retry_model = client.tool("chain_append_decision",
                                  dict(args, model="other-model/2"))
        check("retry with a different model still dedupes (model not in key)",
              retry_model.get("entry_id") == "D-0001"
              and retry_model.get("duplicate") is True,
              json.dumps(retry_model)[:200])
        second = client.tool("chain_append_decision",
                             dict(args, question="Q2?", decision="No.",
                                  reason="Because not."))
        check("a different decision still appends as D-0002",
              second.get("entry_id") == "D-0002"
              and second.get("duplicate") is not True,
              json.dumps(second)[:200])
    finally:
        code = client.close()
        check("chain server exits 0 on stdin EOF", code == 0, f"code={code}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--grunt", default=str(DEFAULT_GRUNT))
    parser.add_argument("--chain", default=str(DEFAULT_CHAIN))
    args = parser.parse_args(argv)
    # Resolve to absolute paths: the servers are spawned with a temp
    # dir as cwd, so a relative script path would not resolve there.
    test_grunt(Path(args.grunt).resolve())
    test_chain(Path(args.chain).resolve())
    failed = [name for name, ok, _ in CHECKS if not ok]
    print(f"MBD SMOKE: {len(CHECKS) - len(failed)}/{len(CHECKS)} passed")
    if failed:
        print("FAILED: " + ", ".join(failed), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
