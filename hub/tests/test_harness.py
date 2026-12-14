# ============================================================
# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.
# ============================================================
"""WO-00: the harness can run a test the way a fresh install runs.

Before this, conftest always installed an API key and TestClient always
reported its peer as "testclient", so the keyless default and the
"another device on the LAN" case were invisible to the whole suite.
"""
from __future__ import annotations

import os

import pytest
from fastapi import Request

from app import main
from app.config import get_settings


@pytest.mark.keyless
def test_keyless_marker_yields_empty_key():
    assert get_settings().api_key_sha256 == ""
    assert "PFGOD_API_KEY_SHA256" not in os.environ
    assert main.app is not None


def test_default_tests_still_carry_a_key():
    assert get_settings().api_key_sha256 != ""
    assert os.environ.get("PFGOD_API_KEY_SHA256")


@pytest.fixture
def peer_probe():
    """Mount a throwaway route that echoes the socket peer; remove it after.

    The route is taken out again so later tests that enumerate
    main.app.routes (the access-policy drift guard) never see it.
    """
    path = "/__test__/peer"

    @main.app.get(path, include_in_schema=False)
    def _peer(request: Request):
        return {"host": request.client.host if request.client else None}

    added = main.app.router.routes[-1]
    try:
        yield path
    finally:
        main.app.router.routes.remove(added)


def _peer_seen_by(client, path: str) -> str | None:
    response = client.get(path)
    # A refusal would prove nothing about the peer, so require 200.
    assert response.status_code == 200, response.text
    return response.json()["host"]


def test_loopback_client_peer_is_loopback(loopback_client, keyed_headers, peer_probe):
    loopback_client.headers.update(keyed_headers)
    assert _peer_seen_by(loopback_client, peer_probe) == "127.0.0.1"


def test_lan_client_peer_is_a_lan_address(lan_client, keyed_headers, peer_probe):
    lan_client.headers.update(keyed_headers)
    assert _peer_seen_by(lan_client, peer_probe) == "192.168.50.77"
