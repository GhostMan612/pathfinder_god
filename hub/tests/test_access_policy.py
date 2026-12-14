# ============================================================
# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.
# ============================================================
"""WO-01: one access policy for every route (H1, H2 write path, H6, M1).

Rule under test:
- No key configured -> only the hub's own loopback (and the emulator, which
  arrives as loopback) gets in; any other peer gets 403.
- Key configured -> every route outside PUBLIC needs a valid key.
"""
from __future__ import annotations

import sqlite3

import pytest
from fastapi.routing import APIWebSocketRoute
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app import main
from app.config import get_settings
from tests.conftest import TEST_API_KEY, _create_test_client

# Routes anyone may call. Everything else needs the key (or, keyless, the
# hub's own loopback). /docs, /redoc and /openapi.json only describe the
# API shape, which is already public in the repository, and carry no data.
PUBLIC: set[tuple[str, str]] = {
    ("GET", "/health"),
    ("GET", "/version"),
    ("GET", "/play/login"),
    ("POST", "/play/login"),
    ("GET", "/play/static/htmx.min.js"),
    ("GET", "/play/static/face.js"),
    ("GET", "/play/static/face.css"),
    ("GET", "/"),
    ("GET", "/docs"),
    ("GET", "/docs/oauth2-redirect"),
    ("GET", "/redoc"),
    ("GET", "/openapi.json"),
}


def _iter_routes():
    """(kind, method, path) for every route the app serves."""
    for route in main.app.routes:
        if type(route).__name__ == "_IncludedRouter":
            for ctx in route.effective_route_contexts():
                original = ctx.original_route
                path = ctx.path or (ctx.frontend_prefix + getattr(original, "path", ""))
                if isinstance(original, APIWebSocketRoute):
                    yield "WS", "WS", path
                    continue
                for method in sorted(getattr(original, "methods", None) or []):
                    yield "HTTP", method, path
        else:
            for method in sorted(getattr(route, "methods", None) or []):
                if method == "HEAD":
                    continue
                yield "HTTP", method, route.path


def _concrete(path: str) -> str:
    out = []
    for part in path.split("/"):
        if part.startswith("{") and part.endswith("}"):
            name = part[1:-1]
            out.append("character" if name == "kind" else "1")
        else:
            out.append(part)
    return "/".join(out)


def _campaign_ids() -> set[int]:
    db = get_settings().data_dir / "campaign.db"
    if not db.exists():
        return set()
    with sqlite3.connect(db) as conn:
        try:
            return {row[0] for row in conn.execute("SELECT id FROM campaigns")}
        except sqlite3.OperationalError:
            return set()


def _count(table: str) -> int:
    db = get_settings().data_dir / "campaign.db"
    if not db.exists():
        return 0
    with sqlite3.connect(db) as conn:
        try:
            return conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        except sqlite3.OperationalError:
            return 0


def _raw_log_total() -> int:
    db = get_settings().data_dir / "campaign.db"
    if not db.exists():
        return 0
    with sqlite3.connect(db) as conn:
        try:
            row = conn.execute(
                "SELECT COALESCE(SUM(LENGTH(raw_log)), 0) FROM sessions"
            ).fetchone()
            return row[0]
        except sqlite3.OperationalError:
            return 0


def _ws_refused(client: TestClient, path: str, frame: dict | None = None) -> bool:
    """True when the handshake is closed with 1008 before any work runs."""
    try:
        # TestClient's websocket Host defaults to "testserver", which the
        # DNS-rebinding gate refuses on its own; name the hub so only the
        # access policy can be what closes the socket.
        with client.websocket_connect(path, headers={"Host": "127.0.0.1:8000"}) as ws:
            if frame is not None:
                ws.send_json(frame)
            ws.receive_json()
    except WebSocketDisconnect as exc:
        return exc.code == 1008 and exc.reason != "Origin or Host not allowed"
    return False


_POLICY_401 = {"Invalid authentication credentials", "Unauthorized"}


def _policy_refused(response) -> bool:
    """A 401 from the access policy (not, say, the login form's own 401)."""
    if response.status_code != 401:
        return False
    try:
        return response.json().get("detail") in _POLICY_401
    except ValueError:
        return False


# ── keyless: loopback works, LAN peers are refused ─────────────────────


@pytest.mark.keyless
def test_keyless_loopback_lists_campaigns(loopback_client):
    response = loopback_client.get("/campaign/list")
    assert response.status_code == 200, response.text


@pytest.mark.keyless
def test_keyless_loopback_campaign_crud_and_homebrew(loopback_client):
    created = loopback_client.post("/campaign/create", json={"name": "SAMPLE CAMPAIGN A"})
    assert created.status_code < 300, created.text
    campaign_id = created.json()["campaign_id"]
    state = loopback_client.get(f"/campaign/{campaign_id}/state")
    assert state.status_code < 300, state.text
    homebrew = loopback_client.get("/api/homebrew/entities")
    assert homebrew.status_code < 300, homebrew.text


@pytest.mark.keyless
def test_keyless_lan_peer_cannot_write_combat_scene(lan_client):
    response = lan_client.post(
        "/combat/scene",
        json={"campaign_id": 2147483647, "scene": {"combatants": []}},
    )
    assert response.status_code == 403, response.text
    assert response.json()["detail"] == "LAN access needs PFGOD_API_KEY_SHA256"
    assert 2147483647 not in _campaign_ids()


@pytest.mark.keyless
def test_keyless_lan_peer_cannot_reach_ai_writes(lan_client):
    raw_before = _raw_log_total()
    turns_before = _count("turns")

    assert lan_client.post("/ask", json={"query": "flanking"}).status_code == 403
    assert (
        lan_client.post("/rules/missed", json={"queries": [{"q": "x", "edition": "2e"}]}).status_code
        == 403
    )
    assert _ws_refused(
        lan_client,
        "/stream",
        {"type": "turn", "campaign_id": 1, "action": "look around"},
    )
    face = lan_client.get(
        "/play/turn/stream",
        params={"campaign_id": 1, "action": "look around"},
        follow_redirects=False,
    )
    assert face.status_code in (401, 403), face.text

    assert _raw_log_total() == raw_before
    assert _count("turns") == turns_before


@pytest.mark.keyless
def test_keyless_lan_peer_face_redirects_to_login(lan_client):
    response = lan_client.get("/play", follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"] == "/play/login"


# ── keyed: every non-public route needs the key ────────────────────────


def _protected_routes():
    return sorted(
        {(m, p) for kind, m, p in _iter_routes() if (m, p) not in PUBLIC},
        key=lambda x: (x[1], x[0]),
    )


@pytest.mark.parametrize("method,path", _protected_routes())
def test_keyed_route_refuses_anonymous(rules_db_dir, method, path):
    client = _create_test_client(rules_db_dir, client_addr=("192.168.50.77", 50000))
    if method == "WS":
        assert _ws_refused(client, path, {"type": "turn", "campaign_id": 1, "action": "x"})
        return
    response = client.request(method, _concrete(path), json={}, follow_redirects=False)
    if path.startswith("/play"):
        # The face sends browsers to its login page instead of a bare 401.
        assert response.status_code in (401, 303), (path, response.status_code)
        if response.status_code == 303:
            assert response.headers["location"] == "/play/login"
        return
    assert response.status_code == 401, (method, path, response.status_code, response.text)


def test_bearer_garbage_is_401_not_500(client):
    response = client.get("/campaign/list", headers={"Authorization": "Bearer abc"})
    assert response.status_code == 401, response.text


def test_bearer_api_key_is_accepted(client):
    response = client.get(
        "/campaign/list", headers={"Authorization": f"Bearer {TEST_API_KEY}"}
    )
    assert response.status_code == 200, response.text


def test_public_routes_exact(rules_db_dir):
    """Drift guard: the routes that answer without credentials are exactly PUBLIC."""
    client = _create_test_client(rules_db_dir, client_addr=("192.168.50.77", 50000))
    open_routes = set()
    for kind, method, path in _iter_routes():
        if kind == "WS":
            if not _ws_refused(client, path, {"type": "turn", "campaign_id": 1, "action": "x"}):
                open_routes.add((method, path))
            continue
        response = client.request(method, _concrete(path), json={}, follow_redirects=False)
        refused = _policy_refused(response) or (
            response.status_code == 303 and response.headers.get("location") == "/play/login"
        )
        if not refused:
            open_routes.add((method, path))
    assert open_routes == PUBLIC
