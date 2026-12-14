# ============================================================
# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.
# ============================================================
"""Pack 9 403 tests for the Origin/Host DNS-rebinding gate (MB-A, audit #22).

MB1-M1: no Origin/Host validation middleware existed anywhere in the hub,
so a malicious page could DNS-rebind to 127.0.0.1:8000 and POST to the
unauthenticated surface (CORS does not stop it — simple POSTs execute).
The gate lives in app/api/security.py (OriginHostValidationMiddleware) and
is mounted outermost in app/main.py so a foreign origin is rejected before
rate limiting, logging, or any tool/LLM work runs.
"""
from __future__ import annotations

import pytest
from fastapi import WebSocketDisconnect

from app.api.security import (
    _hostname_from_host_header,
    _hostname_from_origin,
    allowed_local_hosts,
)
from app.config import Settings


def test_missing_origin_allowed(client):
    """Native clients send no Origin (spoke OkHttp, Command Center, curl)."""
    r = client.get("/health")
    assert r.status_code == 200


def test_localhost_origin_allowed(client):
    r = client.get("/health", headers={"Origin": "http://localhost:8000"})
    assert r.status_code == 200


def test_loopback_origins_allowed(client):
    for origin in ("http://127.0.0.1:8000", "http://[::1]:8000"):
        r = client.get("/health", headers={"Origin": origin})
        assert r.status_code == 200, origin


def test_emulator_origin_allowed(client):
    r = client.get("/health", headers={"Origin": "http://10.0.2.2:8000"})
    assert r.status_code == 200


def test_evil_origin_rejected(client):
    r = client.get("/health", headers={"Origin": "http://evil.example"})
    assert r.status_code == 403
    assert r.json()["detail"] == "Origin or Host not allowed"


def test_evil_origin_with_port_rejected(client):
    r = client.get("/health", headers={"Origin": "http://evil.example:8000"})
    assert r.status_code == 403


def test_evil_origin_post_rejected_before_llm_work(client):
    """The rebinding shape itself: a cross-origin POST to /ask gets 403,
    never reaching the orchestrator (the FakeLLM would answer otherwise)."""
    r = client.post(
        "/ask",
        json={"query": "hi", "campaign_id": 1},
        headers={"Origin": "http://evil.example"},
    )
    assert r.status_code == 403


def test_mismatched_host_rejected(client):
    r = client.get("/health", headers={"Host": "evil.example"})
    assert r.status_code == 403


def test_null_origin_rejected(client):
    """Sandboxed iframes / file:// pages send Origin: null — not a client
    of this hub, and the value carries no hostname to allow."""
    r = client.get("/health", headers={"Origin": "null"})
    assert r.status_code == 403


def test_unlisted_lan_ip_origin_and_host_rejected(client):
    """WO-02 (audit M4): a private IP literal no longer passes as a group.
    The /play face is opened via PFGOD_HOST, which the gate lists; any other
    private address is a page the hub has no reason to trust."""
    r = client.get("/health", headers={"Origin": "http://192.168.4.144:8000"})
    assert r.status_code == 403
    r = client.get("/health", headers={"Host": "192.168.4.144:8000"})
    assert r.status_code == 403


def test_public_ip_origin_rejected(client):
    """A page served from a public IP is not a local client."""
    r = client.get("/health", headers={"Origin": "http://93.184.216.34:8000"})
    assert r.status_code == 403


def test_websocket_missing_origin_allowed(authenticated_client):
    """Browsers and native clients without an Origin still connect."""
    # Starlette's TestClient hardcodes ws://testserver for WS connects, so
    # the loopback Host must be sent explicitly (see the harness note above).
    # /stream needs the key since WO-01, so the keyed client is used here.
    with authenticated_client.websocket_connect("/stream", headers={"Host": "127.0.0.1:8000"}):
        pass


def test_websocket_evil_origin_closed_1008(client):
    """A rebinding WebSocket handshake is closed before accept() runs."""
    with (
        pytest.raises(WebSocketDisconnect) as exc_info,
        client.websocket_connect(
            "/stream",
            headers={"Origin": "http://evil.example", "Host": "127.0.0.1:8000"},
        ),
    ):
        pass
    assert exc_info.value.code == 1008


def test_hostname_parsing_ipv6():
    """The book's snippet breaks "[::1]:8000" into "[" (audit #22 C5).
    urlparse must return the bare ::1 for both Origin and Host forms."""
    assert _hostname_from_origin("http://[::1]:8000") == "::1"
    assert _hostname_from_host_header("[::1]:8000") == "::1"
    assert _hostname_from_host_header("evil.example:8000") == "evil.example"
    assert _hostname_from_origin("http://evil.example") == "evil.example"
    assert _hostname_from_origin("null") is None


def test_allowed_local_hosts_lists_bind_host_and_extra_names():
    s = Settings(host="192.168.4.144", allowed_hosts=["PFGod-Hub.local."])
    hosts = allowed_local_hosts(s)
    assert {"localhost", "127.0.0.1", "::1", "10.0.2.2", "192.168.4.144", "pfgod-hub.local"} <= hosts
    assert "0.0.0.0" not in allowed_local_hosts(Settings(host="0.0.0.0"))
