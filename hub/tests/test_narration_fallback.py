# ============================================================
# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.
# ============================================================

"""WO-06: with Ollama down, the GM prompt is never shown or saved as story.

Audit M14: the orchestrator's rules-search fallback used the whole GM prompt
as its query, so a solo turn showed and stored "No rules found for 'You are
the Pathfinder GM narrating one solo turn...'". No test contacts a live
Ollama; every OllamaClient call raises ConnectionError.
"""

from __future__ import annotations

import logging
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.agents.solo_loop import SoloLoop
from app.api.deps import get_repo
from app.db.repository import CampaignRepository
from app.llm.ollama_client import OllamaClient
from app.llm.orchestrator import LLMOrchestrator

TEST_API_KEY = "pfg_test_key_12345"
GM_PROMPT_MARK = "You are the Pathfinder GM"
DETERMINISTIC_ENDINGS = ("What do you do?",)


@pytest.fixture
def ollama_down(monkeypatch: pytest.MonkeyPatch) -> None:
    async def refuse(self, *args, **kwargs):
        raise ConnectionError("SAMPLE: Ollama is not listening")

    async def refuse_stream(self, *args, **kwargs):
        raise ConnectionError("SAMPLE: Ollama is not listening")
        yield ""  # pragma: no cover - makes this an async generator

    monkeypatch.setattr(OllamaClient, "generate", refuse)
    monkeypatch.setattr(OllamaClient, "chat", refuse)
    monkeypatch.setattr(OllamaClient, "stream", refuse_stream)
    monkeypatch.setattr(OllamaClient, "chat_stream", refuse_stream)


@pytest.fixture
def repo(tmp_path: Path) -> CampaignRepository:
    return CampaignRepository(str(tmp_path / "campaign.db"))


@pytest.fixture
def client(repo: CampaignRepository, ollama_down: None):
    from app import main

    main.app.dependency_overrides[get_repo] = lambda: repo
    try:
        c = TestClient(main.app, base_url="http://127.0.0.1:8000")
        c.headers["X-API-Key"] = TEST_API_KEY
        yield c
    finally:
        main.app.dependency_overrides.pop(get_repo, None)


def _create_campaign(client: TestClient, name: str) -> int:
    res = client.post(
        "/campaign/create",
        json={"name": name, "premise": "A test valley.", "hero_prompt": "A fighter"},
    )
    assert res.status_code == 200, res.text
    return res.json()["campaign_id"]


def _raw_logs(repo: CampaignRepository, campaign_id: int) -> list[str | None]:
    with repo._conn() as conn:
        rows = conn.execute(
            "SELECT raw_log FROM sessions WHERE campaign_id = ? ORDER BY session_num",
            (campaign_id,),
        ).fetchall()
    return [r[0] for r in rows]


def _assert_offline_text(text: str) -> None:
    assert GM_PROMPT_MARK not in text
    assert "No rules found" not in text
    assert text.endswith(DETERMINISTIC_ENDINGS), text


async def test_solo_turn_with_ollama_down_stores_offline_narration(
    client: TestClient, repo: CampaignRepository, caplog: pytest.LogCaptureFixture
) -> None:
    cid = _create_campaign(client, "SAMPLE OFFLINE CAMPAIGN")
    opening = repo.get_recent_turns(cid, limit=10)
    assert all(GM_PROMPT_MARK not in (t.narration or "") for t in opening)
    logs_before = _raw_logs(repo, cid)

    caplog.clear()
    loop = SoloLoop(repo, llm=OllamaClient(), orchestrator=LLMOrchestrator(repo))
    try:
        with caplog.at_level(logging.WARNING):
            result = await loop.take_turn(cid, "I look around", seed=7)
    finally:
        await loop.close()

    _assert_offline_text(result.narration)
    assert result.to_dict()["backend"] == "offline"
    stored = repo.get_recent_turns(cid, limit=1)[0]
    _assert_offline_text(stored.narration)
    assert stored.narration == result.narration
    assert _raw_logs(repo, cid) == logs_before

    offline = [
        r.getMessage()
        for r in caplog.records
        if r.name == "app.agents.solo_loop" and "offline narration" in r.getMessage()
    ]
    assert len(offline) == 1
    assert "backend=raw-excerpts" in offline[0]
    assert f"campaign_id={cid}" in offline[0]


def test_rest_turn_reports_the_offline_backend(client: TestClient) -> None:
    cid = _create_campaign(client, "SAMPLE REST OFFLINE")
    res = client.post(f"/campaign/{cid}/turn", json={"action": "I look around", "seed": 3})
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["backend"] == "offline"
    _assert_offline_text(body["narration"])


def test_ws_turn_with_ollama_down_never_streams_the_gm_prompt(client: TestClient) -> None:
    cid = _create_campaign(client, "SAMPLE WS OFFLINE")
    events: list[dict] = []
    with client.websocket_connect(
        "/stream", headers={"X-API-Key": TEST_API_KEY, "Host": "127.0.0.1:8000"}
    ) as ws:
        ws.send_json({"campaign_id": cid, "action": "I look around", "seed": 7})
        while True:
            msg = ws.receive_json()
            events.append(msg)
            if msg.get("type") in ("end", "error"):
                break

    assert events[-1]["type"] == "end"
    for event in events:
        assert GM_PROMPT_MARK not in str(event)
        assert "No rules found" not in str(event)
    narration = [e for e in events if e["type"] == "narration"]
    assert narration
    assert all(e["backend"] == "offline" for e in narration)
    assert events[-1]["result"]["backend"] == "offline"


async def test_orchestrator_stream_fallback_searches_the_player_text(
    repo: CampaignRepository, ollama_down: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    orch = LLMOrchestrator(repo)

    async def no_context(*args, **kwargs):
        return []

    monkeypatch.setattr(orch.retriever, "query", no_context)
    monkeypatch.setattr(orch, "_build_rag_prompt", lambda *a, **k: "SYSTEM-SENTINEL internal prompt")
    monkeypatch.setattr(orch, "_needs_tools", lambda *_a: False)
    monkeypatch.setattr(orch, "_is_build_request", lambda *_a: False)
    notes: list[tuple] = []
    monkeypatch.setattr(orch, "_record_live_note", lambda *a: notes.append(a))
    try:
        frames = [frame async for frame in orch.stream("flanking", edition="2e")]
    finally:
        await orch.close()

    assert frames, "stream yielded nothing"
    text = "".join(chunk for _backend, chunk in frames)
    assert all(backend == "raw-excerpts" for backend, _ in frames)
    assert "flanking" in text
    assert "SYSTEM-SENTINEL" not in text
    assert notes == []


async def test_orchestrator_generate_fallback_records_no_live_note(
    repo: CampaignRepository, ollama_down: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    orch = LLMOrchestrator(repo)
    notes: list[tuple] = []
    monkeypatch.setattr(orch, "_record_live_note", lambda *a: notes.append(a))
    try:
        result = await orch.generate("flanking", edition="2e")
    finally:
        await orch.close()
    assert result.backend == "raw-excerpts"
    assert notes == []


class _StubResult:
    def __init__(self, answer: str, backend: str) -> None:
        self.answer = answer
        self.backend = backend


class _StubOrchestrator:
    def __init__(self, backend: str) -> None:
        self.backend = backend

    async def generate(self, **kwargs):
        return _StubResult("The torchlight flickers. What do you do next?", self.backend)

    async def close(self) -> None:
        return None


@pytest.mark.parametrize(
    ("backend", "expected"),
    [("ollama", "ollama"), ("raw-excerpts", "offline"), ("abstention", "offline")],
)
async def test_narrate_turn_reports_its_backend_truthfully(
    repo: CampaignRepository, backend: str, expected: str
) -> None:
    from types import SimpleNamespace

    loop = SoloLoop(repo, orchestrator=_StubOrchestrator(backend))
    try:
        text, got = await loop._narrate_turn(
            1, "I look around", "other", None, [], [], [],
            SimpleNamespace(phase="exploration", round_num=0),
        )
    finally:
        await loop.close()
    assert got == expected
    if expected == "ollama":
        assert text == "The torchlight flickers. What do you do next?"
    else:
        _assert_offline_text(text)
