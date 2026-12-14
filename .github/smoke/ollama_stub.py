# ============================================================
# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.
# ============================================================
"""A stand-in Ollama for the CI docker-smoke job (WO-12).

It answers the few read-only calls the hub makes at boot and for /health, so
the smoke test proves the image starts and serves keyed routes without pulling
a model. Generation calls get 503, the same as a real Ollama with no model.
Standard library only; it runs inside the compose network and publishes no
port.
"""

from __future__ import annotations

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = int(os.environ.get("PFGOD_OLLAMA_PORT", "11450"))


class StubHandler(BaseHTTPRequestHandler):
    def _send(self, status: int, payload: object) -> None:
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if self.path.startswith("/api/tags"):
            self._send(200, {"models": []})
        elif self.path.startswith("/api/version"):
            self._send(200, {"version": "0.0.0-stub"})
        elif self.path in ("/", ""):
            self._send(200, {"status": "Ollama is running"})
        else:
            self._send(404, {"error": "not found"})

    def do_HEAD(self) -> None:
        self.send_response(200)
        self.end_headers()

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length") or 0)
        if length:
            self.rfile.read(length)
        self._send(503, {"error": "stub ollama has no model"})

    def log_message(self, fmt: str, *args: object) -> None:
        print(f"ollama-stub: {fmt % args}", flush=True)


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", PORT), StubHandler).serve_forever()
