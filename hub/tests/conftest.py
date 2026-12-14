# ============================================================
# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.
# ============================================================
"""Shared test fixtures — a tiny FTS5 rules DB standing in for the 500MB real one."""
from __future__ import annotations

import hashlib
import sqlite3
import sys
from pathlib import Path

from app.config import get_settings as _cached_get_settings

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest
from fastapi.testclient import TestClient

from app import main
from app.config import Settings
from app.service import GodService

TEST_API_KEY = "pfg_test_key_12345"

_SAMPLE_ROWS = [
    ("2E", "action", "Flanking",
     "Core Rulebook",
     "When you and an ally are on opposite sides of a foe, that foe is off-guard to melee attacks."),
    ("1E", "combat", "Flanking",
     "Core Rulebook 1e",
     "A creature threatened by two foes on opposite sides is flanked, granting +2 to attack."),
    ("2E", "monster", "Goblin Warrior",
     "Bestiary",
     "A small, quick goblin that fights with a dogslicer and shortbow; skittish but vicious in numbers."),
    ("1E", "spell", "Fireball",
     "Core Rulebook 1e",
     "A blast of fire deals 1d6 fire damage per caster level to all creatures in a 20-ft radius."),
    ("2E", "feat", "Power Attack",
     "Core Rulebook",
     "Make a melee Strike with a penalty to accuracy for extra damage on a hit."),
]


def _build_rules_db(path: Path) -> None:
    conn = sqlite3.connect(path)
    conn.execute(
        "CREATE VIRTUAL TABLE rules USING fts5(system, category, name, source_book, raw_content)"
    )
    conn.executemany(
        "INSERT INTO rules (system, category, name, source_book, raw_content) VALUES (?,?,?,?,?)",
        _SAMPLE_ROWS,
    )
    conn.commit()
    conn.close()


def _is_keyless(request) -> bool:
    """True when the test opted into a fresh-install config with no API key."""
    return request.node.get_closest_marker("keyless") is not None


def _api_key_hash(keyless: bool) -> str:
    return "" if keyless else hashlib.sha256(TEST_API_KEY.encode()).hexdigest()


@pytest.fixture(autouse=True)
def _hermetic_settings(rules_db_dir: Path, monkeypatch, request):
    """Point every bound get_settings reference at the temp rules DB.

    Modules that do `from app.config import get_settings` bind the real function
    into their own namespace at import time. Patching app.config alone therefore
    leaves them resolving REPO_ROOT/data, the gitignored 58MB laptop database.
    Three tests in test_api.py only passed on the laptop because that real DB
    happened to be present; they fail in CI, where data/ does not exist. Patch
    every already-imported reference so the suite cannot depend on it.
    """
    import app.config

    # `@pytest.mark.keyless` runs the test the way a fresh install runs: no
    # API key anywhere. Without it every test saw a configured key, so the
    # keyless default (the one users actually start with) was never exercised.
    keyless = _is_keyless(request)
    test_settings = Settings(
        data_dir=rules_db_dir,
        campaign_state_path=rules_db_dir / "campaign_state.json",
        # get_current_user verified only that a key started with "pfg_", so this
        # fixture's hard-coded header authenticated without any comparison at
        # all. api_key_sha256 is the value the real Spoke must present.
        api_key_sha256=_api_key_hash(keyless),
    )
    monkeypatch.setattr(app.config, "get_settings", lambda: test_settings)
    # `Depends(get_settings)` captured the function object when the routes were
    # declared, so rebinding the module attribute alone did not affect
    # get_current_user. Set the env var and clear the lru_cache so the real
    # dependency re-reads a Settings that carries api_key_sha256.
    if keyless:
        monkeypatch.delenv("PFGOD_API_KEY_SHA256", raising=False)
    else:
        monkeypatch.setenv("PFGOD_API_KEY_SHA256", _api_key_hash(False))
    _cached_get_settings.cache_clear()
    for module_name, module in list(sys.modules.items()):
        if not module_name.startswith("app."):
            continue
        if getattr(module, "get_settings", None) is not None:
            monkeypatch.setattr(module, "get_settings", lambda: test_settings)
        bound_settings = getattr(module, "settings", None)
        if isinstance(bound_settings, Settings):
            monkeypatch.setattr(module, "settings", test_settings)

    from app.api.security import (
        RateLimitMiddleware,
        _api_rate_limiter,
        _auth_rate_limiter,
        _ws_limiter,
    )

    _ws_limiter.clear()
    from app.api.monitoring import reset_probe_cache

    reset_probe_cache()
    # The LLM gateway is a process singleton whose dispatcher task belongs to
    # the event loop that first used it. Each TestClient runs its own loop,
    # so a gateway left over from an earlier test never dispatches and the
    # next turn waits out its whole LLM budget. Start every test fresh.
    from app.llm.gateway import get_gateway

    get_gateway.cache_clear()
    _api_rate_limiter._requests.clear()
    _auth_rate_limiter._requests.clear()
    node = getattr(main.app, "middleware_stack", None)
    while node is not None:
        if isinstance(node, RateLimitMiddleware):
            node.limiter._requests.clear()
        node = getattr(node, "app", None)


@pytest.fixture(autouse=True)
def _no_live_ollama(monkeypatch):
    """Refuse the semantic spine's HTTP egress instead of reaching a real daemon.

    semantic_recall_enabled defaults to True, so CampaignRepository.search_sessions()
    otherwise issues a genuine request to OLLAMA_HOST: HTTP 404 on a laptop without
    the embedding model, a multi-second stall where Ollama is wedged, and a hard
    dependency on a daemon that CI does not have. A refused connection is the
    documented "Ollama is down" path, so these tests exercise the lexical fallback
    that must always work. Tests that inject an embedder -- or patch OllamaEmbedder
    to prove the recall no longer blocks the event loop -- never reach this seam.
    """
    import app.rag.semantic_spine.ollama as spine_ollama

    def refuse(*_args, **_kwargs):
        raise ConnectionRefusedError("hermetic test: no live Ollama")

    monkeypatch.setattr(spine_ollama, "urlopen", refuse)


def _create_test_client(
    rules_db_dir: Path,
    *,
    keyless: bool = False,
    client_addr: tuple[str, int] | None = None,
) -> TestClient:
    """Create a test client with a fake LLM that bypasses auth.

    Gemini §15.10: FakeLLM overrides orchestrator._agentic_chat + generate to avoid
    waiting for real Ollama (phi4-mini/qwen2.5 5-11 tok/s). Tests hit G1-9 gates in ms.
    """
    test_settings = Settings(
        data_dir=rules_db_dir,
        campaign_state_path=rules_db_dir / "campaign_state.json",
        api_key_sha256=_api_key_hash(keyless),
    )
    svc = GodService(test_settings)

    class FakeLLM:
        async def complete(self, prompt: str, *, system: str = "", hits=None):
            from app.llm.backends import LLMResult
            return LLMResult(text="FAKE ANSWER for: " + prompt[:40], backend="ollama")

        async def stream(self, prompt: str, *, system: str = "", hits=None):
            for word in ["The ", "God ", "speaks."]:
                yield ("ollama", word)

    from unittest.mock import AsyncMock

    async def fake_agentic_chat(prompt, system, original_prompt, edition, tools):
        return "FAKE AGENTIC ANSWER with tool loop (level dc cited)"

    svc._orchestrator = getattr(svc, "_orchestrator", None) or getattr(svc, "orchestrator", None)
    try:
        if hasattr(svc, "orchestrator"):
            svc.orchestrator._agentic_chat = fake_agentic_chat
        if hasattr(svc, "_orchestrator") and svc._orchestrator is not None:
            svc._orchestrator._agentic_chat = fake_agentic_chat
    except Exception:
        pass

    try:
        from app.llm.ollama_client import OllamaClient
        svc._llm = FakeLLM()
        OllamaClient.chat = AsyncMock(return_value={"role": "assistant", "content": "FAKE CHAT", "tool_calls": []})
    except Exception:
        pass

    if not hasattr(svc, "_llm") or svc._llm is None:
        svc._llm = FakeLLM()
    else:
        svc._llm = FakeLLM()

    main.settings = test_settings
    main.service = svc
    # Do NOT assign main.campaign here: main.py imports the campaign *router*
    # module under that name, and rebinding it to a CampaignStore made every
    # later create_app() fail with "'CampaignStore' object has no attribute
    # 'router'". Nothing reads main.campaign; the store is test-local.

    if client_addr is not None:
        return TestClient(main.app, base_url="http://127.0.0.1:8000", client=client_addr)
    return TestClient(main.app, base_url="http://127.0.0.1:8000")


@pytest.fixture
def rules_db_dir(tmp_path: Path) -> Path:
    """A temp data dir containing a `pathfinder_rag.db` with sample rules."""
    _build_rules_db(tmp_path / "pathfinder_rag.db")
    return tmp_path


@pytest.fixture
def settings(rules_db_dir: Path):
    from app.config import Settings

    return Settings(data_dir=rules_db_dir, campaign_state_path=rules_db_dir / "campaign_state.json")


@pytest.fixture
def client(rules_db_dir: Path):
    return _create_test_client(rules_db_dir)


@pytest.fixture
def authenticated_client(rules_db_dir: Path) -> TestClient:
    """Client with a valid API key for authenticated endpoints."""
    client = _create_test_client(rules_db_dir)
    client.headers["X-API-Key"] = TEST_API_KEY
    return client


# Starlette's TestClient reports its peer as "testclient", which is neither
# loopback nor a LAN address, so no existing test could tell the hub's own
# machine apart from another device. These two clients name the socket peer
# explicitly. 192.168.50.77 is a documented example address on a /24 the hub
# never binds; it stands for "some other device on a private network".
LOOPBACK_PEER = ("127.0.0.1", 50000)
LAN_PEER = ("192.168.50.77", 50000)


@pytest.fixture
def loopback_client(rules_db_dir: Path, request) -> TestClient:
    """A client whose socket peer is the hub's own loopback (or the emulator)."""
    return _create_test_client(
        rules_db_dir, keyless=_is_keyless(request), client_addr=LOOPBACK_PEER
    )


@pytest.fixture
def lan_client(rules_db_dir: Path, request) -> TestClient:
    """A client whose socket peer is another device on a private network."""
    return _create_test_client(
        rules_db_dir, keyless=_is_keyless(request), client_addr=LAN_PEER
    )


@pytest.fixture
def keyed_headers() -> dict[str, str]:
    return {"X-API-Key": TEST_API_KEY}
