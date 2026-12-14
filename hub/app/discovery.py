# ============================================================
# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.
# ============================================================
"""Zero-config LAN discovery — the hub announces itself via mDNS/DNS-SD.

The phone (Spoke) browses for `_pathfindergod._tcp.local` instead of asking
a non-technical user to type an IP. TXT record carries version + model so
the app can show "Pathfinder God Hub v0.1.0 (phi4-mini)" in the picker.

Degrades gracefully: if `zeroconf` is not installed, this module is a no-op
and the hub runs normally (manual IP entry still works).
"""
from __future__ import annotations

import ipaddress
import logging
import socket

logger = logging.getLogger(__name__)

SERVICE_TYPE = "_pathfindergod._tcp.local."

_advertiser = None


def _service_name() -> str:
    host = socket.gethostname().split(".")[0]
    safe = "".join(c if (c.isalnum() or c in "-_") else "-" for c in host)[:32]
    return f"PathfinderGod-{safe}.{SERVICE_TYPE}"


def advertisable_address(host: str) -> str | None:
    """The one address to announce, or None when the bind should stay quiet.

    Only a concrete, non-loopback, non-link-local IPv4 bind address is
    announced. Loopback, a wildcard bind (0.0.0.0), link-local
    (169.254.0.0/16), IPv6 and hostnames are never announced (WO-02).
    """
    try:
        addr = ipaddress.ip_address((host or "").strip().strip("[]"))
    except ValueError:
        return None
    if not isinstance(addr, ipaddress.IPv4Address):
        return None
    if addr.is_loopback or addr.is_link_local or addr.is_unspecified or addr.is_multicast:
        return None
    return str(addr)


def start_advertisement(
    port: int,
    version: str,
    model: str,
    tls: bool = False,
    *,
    host: str = "127.0.0.1",
) -> bool:
    """Announce the hub on exactly one address: the bind address `host`.

    The Zeroconf instance is built with interfaces=[host] and IPv4 only, so it
    neither answers nor joins multicast on any other adapter (GhostNet,
    Hyper-V, WSL, a link-local address or IPv6). Interfaces are never
    enumerated. Returns True when the record is live.
    """
    global _advertiser
    if _advertiser is not None:
        return True
    address = advertisable_address(host)
    if address is None:
        logger.info("mDNS advertisement off: bind host %r is not a LAN IPv4 address", host)
        return False
    try:
        from zeroconf import IPVersion, ServiceInfo, Zeroconf
    except ImportError:
        logger.info("zeroconf not installed — LAN auto-discovery disabled (manual IP still works)")
        return False

    zc = None
    try:
        zc = Zeroconf(interfaces=[address], ip_version=IPVersion.V4Only)
        properties = {
            b"version": version.encode("utf-8", "replace"),
            b"model": model.encode("utf-8", "replace"),
            b"app": b"pathfinder_god",
        }
        if tls:
            properties[b"tls"] = b"1"
        info = ServiceInfo(
            SERVICE_TYPE,
            _service_name(),
            addresses=[socket.inet_aton(address)],
            port=port,
            properties=properties,
        )
        zc.register_service(info)
        _advertiser = (zc, info)
        logger.info("mDNS advertising %s at %s:%s", _service_name(), address, port)
        return True
    except Exception as e:
        if zc is not None:
            try:
                zc.close()
            except Exception:
                logger.debug("Failed to close mDNS advertiser after registration error", exc_info=True)
        logger.warning("mDNS advertisement failed (hub still runs): %s", e)
        return False


def stop_advertisement() -> None:
    global _advertiser
    if _advertiser is None:
        return
    zc, info = _advertiser
    _advertiser = None
    try:
        zc.unregister_service(info)
    except Exception:
        pass
    try:
        zc.close()
    except Exception:
        pass
