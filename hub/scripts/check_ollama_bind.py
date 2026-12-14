# ============================================================
# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.
# ============================================================
"""Check the address Ollama will listen on before the start scripts launch it.

Reads PFGOD_OLLAMA_BIND (default 127.0.0.1:<PFGOD_OLLAMA_PORT>, port default
11450) and prints the value to use for OLLAMA_HOST, or prints why it is
refused and exits 1. Ollama has no authentication, so it must listen on one
IPv4 address that is not reachable from the Wi-Fi:

- IPv4 host:port only (no IPv6, no hostname);
- never 0.0.0.0 (every interface);
- never the hub's own bind address (PFGOD_HOST) unless that is loopback,
  because the hub's address is the one the Wi-Fi reaches.

Run from the hub folder so the hub's .env is read for PFGOD_HOST:
    python scripts/check_ollama_bind.py
"""
from __future__ import annotations

import ipaddress
import os
import sys
from pathlib import Path
from urllib.parse import urlparse

DEFAULT_PORT = "11450"


def resolve_bind(env: dict[str, str]) -> str:
    port = (env.get("PFGOD_OLLAMA_PORT") or DEFAULT_PORT).strip()
    return (env.get("PFGOD_OLLAMA_BIND") or f"127.0.0.1:{port}").strip()


def check_bind(bind: str, hub_host: str) -> tuple[str | None, str | None]:
    """Return (value, None) when the bind is allowed, else (None, reason)."""
    host, sep, port = bind.rpartition(":")
    if not sep or not host or not port.isdigit() or not 0 < int(port) < 65536:
        return None, f"PFGOD_OLLAMA_BIND={bind!r} must be IPv4 host:port, e.g. 127.0.0.1:11450"
    try:
        addr = ipaddress.ip_address(host)
    except ValueError:
        return None, f"PFGOD_OLLAMA_BIND={bind!r} must use an IPv4 address, not a name or IPv6"
    if not isinstance(addr, ipaddress.IPv4Address):
        return None, f"PFGOD_OLLAMA_BIND={bind!r} must use an IPv4 address, not a name or IPv6"
    if addr.is_unspecified:
        return None, "PFGOD_OLLAMA_BIND must not be 0.0.0.0: Ollama has no auth, so it listens on one address"
    hub = (hub_host or "").strip().strip("[]")
    if hub and host == hub and not addr.is_loopback:
        return None, (
            f"PFGOD_OLLAMA_BIND={bind!r} is the hub's own address (PFGOD_HOST), which the Wi-Fi reaches; "
            "keep Ollama on 127.0.0.1"
        )
    return f"{addr}:{int(port)}", None


def hub_points_at(bind: str, ollama_url: str) -> bool:
    """True when the hub's PFGOD_OLLAMA_HOST reaches an Ollama bound at `bind`."""
    parsed = urlparse(ollama_url)
    host, _, port = bind.rpartition(":")
    url_host = (parsed.hostname or "").strip()
    url_port = parsed.port or 80
    if str(url_port) != port:
        return False
    if url_host == host:
        return True
    loopback_names = {"127.0.0.1", "localhost"}
    return host.startswith("127.") and url_host in loopback_names


def main() -> int:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from app.config import Settings

    settings = Settings()
    value, reason = check_bind(resolve_bind(dict(os.environ)), settings.host)
    if reason:
        print(reason, file=sys.stderr)
        return 1
    if not hub_points_at(value, settings.ollama_host):
        print(
            f"WARNING: the hub looks for Ollama at {settings.ollama_host} but Ollama will listen on {value}; "
            "set PFGOD_OLLAMA_HOST to match",
            file=sys.stderr,
        )
    print(value)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
