# ============================================================
# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.
# ============================================================
"""Startup guard for where the hub listens (WO-02, audit H2/L9).

The hub used to bind every interface by default and only log a warning when
that happened without an API key. This guard turns those cases into a refusal
to start, with a message that names the setting to change:

- a non-loopback bind with no PFGOD_API_KEY_SHA256;
- an IPv6 bind (or a hostname, which may resolve to one) unless
  PFGOD_ALLOW_IPV6=true;
- a link-local bind (169.254.0.0/16), which no phone on the Wi-Fi can reach;
- an address this machine does not have, which is what a changed Wi-Fi lease
  looks like.

No address is hardcoded here. The one the laptop uses comes from PFGOD_HOST.
"""
from __future__ import annotations

import ipaddress
import logging
import socket
from collections.abc import Callable

from app.config import Settings

logger = logging.getLogger(__name__)

LINK_LOCAL_V4 = ipaddress.ip_network("169.254.0.0/16")
# A wildcard bind is every address the machine has, so the "is it ours" probe
# would pass trivially. Docker runs the hub this way inside its container.
WILDCARD_HOSTS = {"0.0.0.0"}


def normalize_host(host: str) -> str:
    return (host or "").strip().strip("[]").lower()


def is_loopback_bind(host: str) -> bool:
    """True for 127.0.0.0/8 and "localhost"; never for a wildcard."""
    host = normalize_host(host)
    if host == "localhost":
        return True
    try:
        addr = ipaddress.ip_address(host)
    except ValueError:
        return False
    return addr.version == 4 and addr.is_loopback


def ipv4_literal(host: str) -> ipaddress.IPv4Address | None:
    try:
        addr = ipaddress.ip_address(normalize_host(host))
    except ValueError:
        return None
    return addr if isinstance(addr, ipaddress.IPv4Address) else None


def host_is_local(host: str) -> bool:
    """True when this machine owns `host`, tested by binding a socket to it.

    Binding to port 0 succeeds only on an address assigned to one of this
    machine's adapters, so no interface list is needed.
    """
    host = normalize_host(host)
    family = socket.AF_INET6 if ":" in host else socket.AF_INET
    try:
        with socket.socket(family, socket.SOCK_STREAM) as probe:
            probe.bind((host, 0))
    except OSError:
        return False
    return True


def startup_guard(settings: Settings, *, is_local: Callable[[str], bool] | None = None) -> None:
    """Raise SystemExit with a plain message when the bind is unsafe."""
    if is_local is None:
        is_local = host_is_local
    host = normalize_host(settings.host)
    if not host:
        raise SystemExit("PFGOD_HOST is empty; set it to 127.0.0.1 or the Wi-Fi address")

    if is_loopback_bind(host):
        return

    v4 = ipv4_literal(host)
    if v4 is None and not settings.allow_ipv6:
        raise SystemExit("PFGOD_HOST must be an IPv4 address; IPv6 is off unless PFGOD_ALLOW_IPV6=true")

    if v4 is not None and v4 in LINK_LOCAL_V4:
        raise SystemExit("PFGOD_HOST is a link-local address; use the Wi-Fi address")

    if not (settings.api_key_sha256 or "").strip():
        raise SystemExit(
            f"PFGOD_HOST={host} exposes the hub; set PFGOD_API_KEY_SHA256 or bind 127.0.0.1"
        )

    if host not in WILDCARD_HOSTS and not is_local(host):
        raise SystemExit(
            f"PFGOD_HOST={host} is not an address of this machine; "
            "check the Wi-Fi address (the lease may have changed) and update PFGOD_HOST"
        )

    if not settings.allowed_client_cidrs:
        logger.warning(
            "Hub listens on %s with no PFGOD_ALLOWED_CLIENT_CIDRS: any device on that network can try the key",
            host,
        )
