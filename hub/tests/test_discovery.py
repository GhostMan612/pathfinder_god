# ============================================================
# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.
# ============================================================

"""Tests for mDNS advertisement: one address, IPv4 only, TLS TXT flag (WO-02)."""
from __future__ import annotations

import socket
from typing import ClassVar

import pytest

from app import discovery

# The documented example Wi-Fi address from .env.example (synthetic for tests).
WIFI_HOST = "10.1.10.64"


class _Recorder:
    """Stands in for zeroconf.Zeroconf and records how it was built."""

    instances: ClassVar[list[_Recorder]] = []
    fail: ClassVar[bool] = False

    def __init__(self, *args, **kwargs):
        self.args = args
        self.kwargs = kwargs
        self.closed = False
        self.registered = None
        _Recorder.instances.append(self)

    def register_service(self, info):
        if _Recorder.fail:
            raise OSError("registration unavailable")
        self.registered = info

    def unregister_service(self, info):
        pass

    def close(self):
        self.closed = True


@pytest.fixture
def fake_zeroconf(monkeypatch):
    _Recorder.instances = []
    _Recorder.fail = False
    monkeypatch.setattr(discovery, "_advertiser", None)
    monkeypatch.setattr("zeroconf.Zeroconf", _Recorder)
    yield _Recorder
    discovery.stop_advertisement()


def test_discovery_advertisement_without_tls(fake_zeroconf):
    assert discovery.start_advertisement(8000, "0.1.0", "phi4-mini", tls=False, host=WIFI_HOST) is True
    info = fake_zeroconf.instances[0].registered
    assert info is not None
    assert b"tls" not in info.properties
    assert info.properties[b"version"] == b"0.1.0"
    assert info.properties[b"model"] == b"phi4-mini"


def test_discovery_advertisement_with_tls(fake_zeroconf):
    assert discovery.start_advertisement(8000, "0.1.0", "phi4-mini", tls=True, host=WIFI_HOST) is True
    info = fake_zeroconf.instances[0].registered
    assert info.properties[b"tls"] == b"1"


def test_only_the_bind_address_is_announced_on_one_interface(fake_zeroconf, monkeypatch):
    """Today every IPv4 address was announced on every interface. The other
    adapters (GhostNet, link-local, Hyper-V, WSL, IPv6) must never appear."""
    from zeroconf import IPVersion

    others = ["192.168.50.1", "169.254.99.42", "172.27.0.1", "172.28.32.1"]

    def fake_getaddrinfo(*_a, **_k):
        rows = [(socket.AF_INET, socket.SOCK_STREAM, 0, "", (ip, 0)) for ip in [WIFI_HOST, *others]]
        rows.append((socket.AF_INET6, socket.SOCK_STREAM, 0, "", ("2001:db8::1", 0, 0, 0)))
        return rows

    monkeypatch.setattr(socket, "getaddrinfo", fake_getaddrinfo)
    assert discovery.start_advertisement(8000, "0.1.0", "m", host=WIFI_HOST) is True
    zc = fake_zeroconf.instances[0]
    assert zc.kwargs == {"interfaces": [WIFI_HOST], "ip_version": IPVersion.V4Only}
    assert zc.registered.parsed_addresses() == [WIFI_HOST]


@pytest.mark.parametrize("host", ["127.0.0.1", "0.0.0.0", "169.254.99.42", "::", "2001:db8::1", "hub.local", ""])
def test_quiet_binds_build_no_zeroconf(fake_zeroconf, host):
    assert discovery.start_advertisement(8000, "0.1.0", "m", host=host) is False
    assert fake_zeroconf.instances == []
    assert discovery._advertiser is None


def test_registration_failure_closes_socket_and_allows_retry(fake_zeroconf):
    fake_zeroconf.fail = True
    assert discovery.start_advertisement(8000, "0.1.0", "SAMPLE MODEL", host=WIFI_HOST) is False
    assert fake_zeroconf.instances[0].closed is True
    assert discovery._advertiser is None

    fake_zeroconf.fail = False
    assert discovery.start_advertisement(8000, "0.1.0", "SAMPLE MODEL", host=WIFI_HOST) is True
    assert fake_zeroconf.instances[1].closed is False
    discovery.stop_advertisement()
    assert fake_zeroconf.instances[1].closed is True
    assert discovery._advertiser is None
