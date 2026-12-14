# ============================================================
# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.
# ============================================================

"""WO-05: Docker and Ollama configuration contract (audit H5, L4, L8).

The compose file, Dockerfile and hub/.env.example are read as text with the
standard library, so no YAML package or Docker engine is needed. No test
contacts a live Ollama.
"""

from __future__ import annotations

import logging
import os
import re
from pathlib import Path

import httpx
import pytest

from app import config
from app.config import Settings

REPO_ROOT = Path(__file__).resolve().parents[2]
COMPOSE = REPO_ROOT / "docker-compose.yml"
DOCKERFILE = REPO_ROOT / "hub" / "Dockerfile"
ENV_EXAMPLE = REPO_ROOT / "hub" / ".env.example"


def _service_block(name: str) -> list[str]:
    """Lines of one top-level compose service, indentation kept."""
    lines = COMPOSE.read_text(encoding="utf-8").splitlines()
    out: list[str] = []
    inside = False
    for line in lines:
        if re.fullmatch(rf"  {re.escape(name)}:\s*", line):
            inside = True
            continue
        if inside:
            if line.strip() and not line.startswith("   ") and not line.lstrip().startswith("#"):
                break
            out.append(line)
    assert out, f"service {name!r} not found in docker-compose.yml"
    return out


def _section(block: list[str], key: str) -> list[str]:
    """Child lines of `key:` inside a service block (4-space keys)."""
    out: list[str] = []
    inside = False
    for line in block:
        if re.fullmatch(rf"    {re.escape(key)}:\s*", line):
            inside = True
            continue
        if inside:
            if line.strip() and not line.startswith("     ") and not line.lstrip().startswith("#"):
                break
            if line.strip() and not line.lstrip().startswith("#"):
                out.append(line.strip())
    return out


def _env_keys(block: list[str]) -> list[str]:
    keys = []
    for item in _section(block, "environment"):
        item = item.removeprefix("- ").strip().strip("'\"")
        keys.append(item.split("=", 1)[0])
    return keys


# ── compose ──────────────────────────────────────────────────────────────


def test_compose_never_uses_port_11434():
    assert "11434" not in COMPOSE.read_text(encoding="utf-8")


def test_compose_hub_env_keys_are_all_pfgod_prefixed():
    keys = _env_keys(_service_block("hub"))
    assert keys, "hub service has no environment"
    assert all(k.startswith("PFGOD_") for k in keys), keys
    for required in (
        "PFGOD_HOST",
        "PFGOD_OLLAMA_HOST",
        "PFGOD_DATA_DIR",
        "PFGOD_API_KEY_SHA256",
        "PFGOD_ALLOWED_CLIENT_CIDRS",
    ):
        assert required in keys, required


def test_compose_hub_reaches_ollama_by_service_name_on_the_configured_port():
    env = _section(_service_block("hub"), "environment")
    assert any(
        line.removeprefix("- ") == "PFGOD_OLLAMA_HOST=http://ollama:${PFGOD_OLLAMA_PORT:-11450}"
        for line in env
    ), env


def test_compose_requires_an_api_key_hash():
    env = _section(_service_block("hub"), "environment")
    line = next(x for x in env if "PFGOD_API_KEY_SHA256" in x)
    assert "${PFGOD_API_KEY_SHA256:?" in line


def test_compose_ollama_publishes_no_port():
    block = _service_block("ollama")
    assert not any(re.match(r"\s{4}ports:", line) for line in block)
    env = _section(block, "environment")
    assert "- OLLAMA_HOST=0.0.0.0:${PFGOD_OLLAMA_PORT:-11450}" in env


def test_compose_ollama_healthcheck_uses_the_configured_port():
    text = "\n".join(_service_block("ollama"))
    assert "localhost:${PFGOD_OLLAMA_PORT:-11450}" in text


def test_compose_hub_port_is_published_on_a_chosen_address():
    ports = _section(_service_block("hub"), "ports")
    assert ports, "hub publishes no port"
    for item in ports:
        value = item.removeprefix("- ").strip().strip("'\"")
        assert value.startswith("${PFGOD_PUBLISH_ADDR"), value
        assert value.startswith("${PFGOD_PUBLISH_ADDR:-127.0.0.1}:"), value


def test_compose_hub_runs_as_a_chosen_user_and_mounts_no_env_file():
    block = _service_block("hub")
    text = "\n".join(block)
    assert re.search(r'^\s{4}user:\s*"\$\{PFGOD_UID:-1000\}:\$\{PFGOD_GID:-1000\}"', text, re.MULTILINE)
    assert ".env:/app/.env" not in text


def test_compose_has_no_obsolete_version_key():
    assert not re.search(r"^version:", COMPOSE.read_text(encoding="utf-8"), re.MULTILINE)


# ── Dockerfile ───────────────────────────────────────────────────────────


def test_dockerfile_does_not_bake_env_example():
    text = DOCKERFILE.read_text(encoding="utf-8")
    assert "COPY .env.example .env" not in text
    assert not re.search(r"^COPY\s+\S*\.env", text, re.MULTILINE)


def test_dockerfile_runs_as_non_root_and_chowns_no_mount():
    text = DOCKERFILE.read_text(encoding="utf-8")
    assert re.search(r"^USER\s+\S+", text, re.MULTILINE)
    assert "chown -R pathfinder:pathfinder /data" not in text


# ── .env.example ─────────────────────────────────────────────────────────


def _env_example_keys() -> list[str]:
    keys = []
    for line in ENV_EXAMPLE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        keys.append(line.split("=", 1)[0].strip())
    return keys


def test_env_example_keys_all_map_to_settings_fields():
    fields = set(Settings.model_fields)
    keys = _env_example_keys()
    assert keys
    bad = [k for k in keys if not k.startswith("PFGOD_") or k[len("PFGOD_"):].lower() not in fields]
    assert not bad, f"hub/.env.example keys the hub ignores: {bad}"


def test_env_example_points_the_laptop_hub_at_loopback_11450():
    text = ENV_EXAMPLE.read_text(encoding="utf-8")
    assert re.search(r"^PFGOD_OLLAMA_HOST=http://127\.0\.0\.1:11450$", text, re.MULTILINE)
    assert "11434" not in text


# ── unprefixed names warn ────────────────────────────────────────────────


def _clear(monkeypatch: pytest.MonkeyPatch) -> None:
    for key in list(os.environ):
        if key.startswith(("PFGOD_", "RAG_")) or key in config.UNPREFIXED_NAMES:
            monkeypatch.delenv(key, raising=False)


def test_unprefixed_env_warns(tmp_path, monkeypatch, caplog):
    _clear(monkeypatch)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("OLLAMA_HOST", "http://127.0.0.1:11450")
    with caplog.at_level(logging.WARNING, logger="app.config"):
        config.warn_unprefixed_env()
    messages = [r.getMessage() for r in caplog.records if r.levelno == logging.WARNING]
    assert messages == [
        "OLLAMA_HOST is ignored by the hub; use PFGOD_OLLAMA_HOST (fine if it is meant for ollama serve)"
    ]


def test_unprefixed_dotenv_names_warn_once_each(tmp_path, monkeypatch, caplog):
    _clear(monkeypatch)
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".env").write_text(
        "HOST=0.0.0.0\nRAG_LIMIT=4\nLOG_LEVEL=INFO\nPFGOD_PORT=8000\n# OLLAMA_MODEL=x\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("HOST", "0.0.0.0")
    with caplog.at_level(logging.WARNING, logger="app.config"):
        config.warn_unprefixed_env()
    messages = sorted(r.getMessage() for r in caplog.records if r.levelno == logging.WARNING)
    assert messages == [
        "HOST is ignored by the hub; use PFGOD_HOST",
        "LOG_LEVEL is ignored by the hub",
        "RAG_LIMIT is ignored by the hub; use PFGOD_RAG_LIMIT",
    ]


def test_prefixed_env_stays_quiet(tmp_path, monkeypatch, caplog):
    _clear(monkeypatch)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("PFGOD_OLLAMA_HOST", "http://127.0.0.1:11450")
    with caplog.at_level(logging.WARNING, logger="app.config"):
        config.warn_unprefixed_env()
    assert not [r for r in caplog.records if r.levelno >= logging.WARNING]


def test_unknown_keys_still_load():
    """extra="ignore" stays so an old laptop .env keeps loading."""
    assert Settings.model_config.get("extra") == "ignore"


# ── OllamaClient(host) ───────────────────────────────────────────────────


async def test_ollama_client_host(monkeypatch):
    from app.llm import gateway as gateway_mod
    from app.llm import ollama_client as client_mod

    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(str(request.url))
        return httpx.Response(200, json={"response": "ok"})

    gw = gateway_mod.LlmGateway(
        Settings(ollama_host="http://settings-host:2"),
        client_factory=lambda: httpx.AsyncClient(transport=httpx.MockTransport(handler)),
    )
    monkeypatch.setattr(client_mod, "get_gateway", lambda: gw)
    try:
        explicit = client_mod.OllamaClient("http://x:1/")
        assert explicit.host == "http://x:1"
        assert await explicit.generate("hi") == "ok"
        default = client_mod.OllamaClient()
        assert default.host == "http://settings-host:2"
        assert await default.generate("hi") == "ok"
    finally:
        await gw.close()
    assert seen == ["http://x:1/api/generate", "http://settings-host:2/api/generate"]
