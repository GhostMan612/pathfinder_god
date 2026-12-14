# ============================================================
# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.
# ============================================================
"""WO-02: where the hub listens, who may reach it, and which names it answers.

Addresses here are the documented examples from .env.example (synthetic for
tests): the Wi-Fi address the phone dials, the phone itself, and the other
adapters the laptop has that must never carry the hub.
"""
from __future__ import annotations

import asyncio
import hashlib
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import main
from app.config import Settings
from tests.conftest import TEST_API_KEY

WIFI_HOST = "10.1.10.64"
PHONE = "10.1.10.240"
KEY_HASH = hashlib.sha256(TEST_API_KEY.encode()).hexdigest()
REPO_ROOT = Path(__file__).resolve().parents[2]


def _settings(tmp_path: Path, **overrides) -> Settings:
    base = {
        "data_dir": tmp_path,
        "campaign_state_path": tmp_path / "campaign_state.json",
        "api_key_sha256": KEY_HASH,
    }
    base.update(overrides)
    return Settings(**base)


def _run_lifespan(monkeypatch, settings: Settings, local: set[str]) -> None:
    import app.netguard

    monkeypatch.setattr(main, "settings", settings)
    monkeypatch.setattr(app.netguard, "host_is_local", lambda host: host in local)
    monkeypatch.setattr("app.discovery.start_advertisement", lambda *a, **k: False)

    async def go() -> None:
        async with main.lifespan(main.app):
            pass

    asyncio.run(go())


# ---- defaults and settings validation -------------------------------------


def test_default_host_is_loopback(monkeypatch):
    monkeypatch.delenv("PFGOD_HOST", raising=False)
    assert Settings(_env_file=None).host == "127.0.0.1"


@pytest.mark.parametrize("bad", ["::/0", "0.0.0.0/0", "not-a-cidr", "10.1.10.0/33"])
def test_bad_client_cidrs_are_refused_naming_the_setting(bad):
    with pytest.raises(ValueError, match="PFGOD_ALLOWED_CLIENT_CIDRS"):
        Settings(allowed_client_cidrs=[bad])


def test_comma_lists_load_from_env(monkeypatch):
    monkeypatch.setenv("PFGOD_ALLOWED_CLIENT_CIDRS", f"{PHONE}/32, 10.1.10.0/24")
    monkeypatch.setenv("PFGOD_ALLOWED_HOSTS", "PFGod-Hub.local., 100.100.1.2")
    s = Settings(_env_file=None)
    assert s.allowed_client_cidrs == [f"{PHONE}/32", "10.1.10.0/24"]
    assert s.allowed_hosts == ["pfgod-hub.local", "100.100.1.2"]


# ---- startup guard ---------------------------------------------------------


def test_lan_bind_without_key_refuses_to_start(tmp_path, monkeypatch):
    s = _settings(tmp_path, host=WIFI_HOST, api_key_sha256="")
    with pytest.raises(SystemExit, match="PFGOD_API_KEY_SHA256"):
        _run_lifespan(monkeypatch, s, {WIFI_HOST})


@pytest.mark.parametrize("host", ["::", "2001:db8::1", "pfgod-hub.example"])
def test_ipv6_or_hostname_bind_refused_unless_allowed(tmp_path, monkeypatch, host):
    s = _settings(tmp_path, host=host)
    with pytest.raises(SystemExit, match="PFGOD_ALLOW_IPV6"):
        _run_lifespan(monkeypatch, s, {host})


def test_link_local_bind_refused(tmp_path, monkeypatch):
    s = _settings(tmp_path, host="169.254.99.42")
    with pytest.raises(SystemExit, match="link-local"):
        _run_lifespan(monkeypatch, s, {"169.254.99.42"})


def test_address_not_on_this_machine_refused(tmp_path, monkeypatch):
    s = _settings(tmp_path, host="10.1.10.99")
    with pytest.raises(SystemExit, match="10.1.10.99"):
        _run_lifespan(monkeypatch, s, {WIFI_HOST, "192.168.50.1"})


def test_wifi_bind_with_key_starts(tmp_path, monkeypatch):
    s = _settings(tmp_path, host=WIFI_HOST, allowed_client_cidrs=[f"{PHONE}/32"])
    _run_lifespan(monkeypatch, s, {WIFI_HOST})


def test_loopback_bind_needs_no_key_and_is_not_advertised(tmp_path, monkeypatch):
    calls = []
    s = _settings(tmp_path, api_key_sha256="")
    import app.netguard

    monkeypatch.setattr(main, "settings", s)
    monkeypatch.setattr(app.netguard, "host_is_local", lambda host: True)

    def fake_start(*args, **kwargs):
        calls.append(kwargs.get("host"))
        return False

    monkeypatch.setattr("app.discovery.start_advertisement", fake_start)

    async def go() -> None:
        async with main.lifespan(main.app):
            pass

    asyncio.run(go())
    # start_advertisement itself stays quiet for loopback (test_discovery.py).
    assert calls == ["127.0.0.1"]


def test_run_passes_the_configured_host_to_uvicorn(tmp_path, monkeypatch):
    import uvicorn

    import app.netguard

    monkeypatch.setenv("PFGOD_HOST", WIFI_HOST)
    monkeypatch.setenv("PFGOD_API_KEY_SHA256", KEY_HASH)
    monkeypatch.setattr(main, "settings", Settings(_env_file=None, data_dir=tmp_path))
    monkeypatch.setattr(app.netguard, "host_is_local", lambda host: host == WIFI_HOST)
    seen: dict = {}
    monkeypatch.setattr(uvicorn, "run", lambda app, **kw: seen.update(kw))
    main.run()
    assert seen["host"] == WIFI_HOST
    assert seen["port"] == 8000


# ---- client allow-list -----------------------------------------------------


def _client_with(monkeypatch, settings: Settings, peer: str) -> TestClient:
    import app.api.security

    monkeypatch.setattr(app.api.security, "get_settings", lambda: settings)
    return TestClient(main.app, base_url=f"http://{WIFI_HOST}:8000", client=(peer, 50000))


@pytest.mark.parametrize(
    ("peer", "expected"),
    [("10.1.10.77", 200), ("172.27.0.5", 403), ("172.28.32.5", 403), ("192.168.50.77", 403)],
)
def test_subnet_allow_list(tmp_path, monkeypatch, peer, expected):
    s = _settings(tmp_path, host=WIFI_HOST, allowed_client_cidrs=["10.1.10.0/24"])
    client = _client_with(monkeypatch, s, peer)
    r = client.get("/campaign/list", headers={"X-API-Key": TEST_API_KEY})
    assert r.status_code == expected, r.text


def test_phone_only_allow_list_never_replaces_the_key(tmp_path, monkeypatch):
    s = _settings(tmp_path, host=WIFI_HOST, allowed_client_cidrs=[f"{PHONE}/32"])
    phone = _client_with(monkeypatch, s, PHONE)
    assert phone.get("/campaign/list", headers={"X-API-Key": TEST_API_KEY}).status_code == 200
    assert phone.get("/campaign/list").status_code == 401
    neighbour = _client_with(monkeypatch, s, "10.1.10.241")
    assert neighbour.get("/campaign/list", headers={"X-API-Key": TEST_API_KEY}).status_code == 403


def test_allow_list_refuses_websocket_before_accept(tmp_path, monkeypatch):
    from starlette.websockets import WebSocketDisconnect

    s = _settings(tmp_path, host=WIFI_HOST, allowed_client_cidrs=[f"{PHONE}/32"])
    client = _client_with(monkeypatch, s, "10.1.10.241")
    with (
        pytest.raises(WebSocketDisconnect) as exc_info,
        client.websocket_connect("/stream", headers={"Host": f"{WIFI_HOST}:8000", "X-API-Key": TEST_API_KEY}),
    ):
        pass
    assert exc_info.value.code == 1008


def test_loopback_always_passes_the_allow_list(tmp_path, monkeypatch):
    s = _settings(tmp_path, host=WIFI_HOST, allowed_client_cidrs=[f"{PHONE}/32"])
    client = _client_with(monkeypatch, s, "127.0.0.1")
    assert client.get("/campaign/list", headers={"X-API-Key": TEST_API_KEY}).status_code == 200


def test_forwarded_for_header_is_ignored(tmp_path, monkeypatch):
    s = _settings(tmp_path, host=WIFI_HOST, allowed_client_cidrs=[f"{PHONE}/32"])
    client = _client_with(monkeypatch, s, "10.1.10.241")
    r = client.get("/campaign/list", headers={"X-API-Key": TEST_API_KEY, "X-Forwarded-For": PHONE})
    assert r.status_code == 403


# ---- Host / Origin gate (M4) -----------------------------------------------


def test_listed_names_pass_the_gate(tmp_path, monkeypatch):
    s = _settings(tmp_path, host=WIFI_HOST, allowed_hosts=["pfgod-hub.local", "100.100.1.2"])
    client = _client_with(monkeypatch, s, "127.0.0.1")
    assert client.get("/health", headers={"Host": "pfgod-hub.local:8000"}).status_code == 200
    assert client.get("/health", headers={"Host": "100.100.1.2:8000"}).status_code == 200
    assert client.get("/health", headers={"Host": f"{WIFI_HOST}:8000"}).status_code == 200


def test_unlisted_private_origin_is_refused(tmp_path, monkeypatch):
    s = _settings(tmp_path, host=WIFI_HOST)
    client = _client_with(monkeypatch, s, "127.0.0.1")
    assert client.get("/health", headers={"Origin": "http://192.168.1.77:3000"}).status_code == 403
    assert client.get("/health").status_code == 200


# ---- start scripts ---------------------------------------------------------


@pytest.mark.parametrize("name", ["Start_God.bat", "Start_PathfinderGod.bat", "Start_PathfinderGod.ps1"])
def test_start_scripts_do_not_force_every_interface(name):
    text = (REPO_ROOT / name).read_text(encoding="utf-8-sig")
    for banned in ("C:\\venv-hub", "--host 0.0.0.0", "'--host','0.0.0.0'", "OLLAMA_HOST=0.0.0.0", "OLLAMA_HOST=[::]"):
        assert banned not in text, f"{name} still contains {banned!r}"
    assert "uvicorn" not in text, f"{name} should start the hub with python -m app.main"


def test_start_scripts_run_the_hub_through_its_settings():
    for name in ("Start_God.bat", "Start_PathfinderGod.ps1"):
        text = (REPO_ROOT / name).read_text(encoding="utf-8-sig")
        assert "PFGOD_VENV" in text
        assert "app.main" in text
        assert "PFGOD_OLLAMA_BIND" in text


# ---- Ollama listen address check used by the start scripts -----------------


def _ollama_checker():
    import importlib.util

    spec = importlib.util.spec_from_file_location("check_ollama_bind", REPO_ROOT / "hub" / "scripts" / "check_ollama_bind.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_ollama_bind_defaults_to_loopback_11450():
    checker = _ollama_checker()
    assert checker.resolve_bind({}) == "127.0.0.1:11450"
    assert checker.resolve_bind({"PFGOD_OLLAMA_PORT": "11999"}) == "127.0.0.1:11999"
    assert checker.check_bind("127.0.0.1:11450", WIFI_HOST) == ("127.0.0.1:11450", None)
    # Option (a): the hand-set GhostNet address, never the default.
    assert checker.check_bind("192.168.50.1:11450", WIFI_HOST)[0] == "192.168.50.1:11450"


@pytest.mark.parametrize("bind", ["0.0.0.0:11450", "[::]:11450", "::1:11450", "localhost:11450", "127.0.0.1", f"{WIFI_HOST}:11450"])
def test_ollama_bind_refuses_wildcard_ipv6_names_and_the_wifi_address(bind):
    value, reason = _ollama_checker().check_bind(bind, WIFI_HOST)
    assert value is None
    assert "PFGOD_OLLAMA_BIND" in reason


def test_ollama_bind_warns_when_the_hub_looks_elsewhere():
    checker = _ollama_checker()
    assert checker.hub_points_at("127.0.0.1:11450", "http://127.0.0.1:11450")
    assert checker.hub_points_at("127.0.0.1:11450", "http://localhost:11450")
    assert not checker.hub_points_at("192.168.50.1:11450", "http://127.0.0.1:11450")
