# ============================================================
# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.
# ============================================================

"""WO-07: realtime and compute budgets (audit M5, L5, L6).

Websockets skipped the HTTP rate limiter, some AI routes had no time budget,
the voice model could load twice, and a failing Whisper pass came back as an
empty transcript. All data here is synthetic; no test contacts a live Ollama
or loads a real Whisper model.
"""

from __future__ import annotations

import asyncio
import base64
import io
import threading
import time
import wave
from contextlib import ExitStack
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

import app.config
from app.api import voice
from app.api.deps import get_repo
from app.db.repository import CampaignRepository

TEST_API_KEY = "pfg_test_key_12345"
WS_HEADERS = {"Host": "127.0.0.1:8000", "X-API-Key": TEST_API_KEY}


def _settings():
    return app.config.get_settings()


def _assert_refused_1013(client: TestClient, headers: dict[str, str]) -> None:
    ctx = client.websocket_connect("/voice/asr-stream", headers=headers)
    with pytest.raises(WebSocketDisconnect) as refused:
        ctx.__enter__()
    assert refused.value.code == 1013


# ---------------------------------------------------------------- WS limits


def test_fifth_concurrent_socket_from_one_address_is_refused(
    loopback_client: TestClient,
) -> None:
    assert _settings().ws_max_per_ip == 4
    with ExitStack() as stack:
        for _ in range(4):
            stack.enter_context(
                loopback_client.websocket_connect("/voice/asr-stream", headers=WS_HEADERS)
            )
        _assert_refused_1013(loopback_client, WS_HEADERS)

    # The slots come back once the sockets close.
    with loopback_client.websocket_connect("/voice/asr-stream", headers=WS_HEADERS) as ws:
        ws.send_json({"type": "ping"})
        assert ws.receive_json() == {"type": "pong"}


def test_forwarded_headers_do_not_pick_a_new_bucket(loopback_client: TestClient) -> None:
    with ExitStack() as stack:
        for n in range(4):
            headers = {**WS_HEADERS, "X-Forwarded-For": f"203.0.113.{n}"}
            stack.enter_context(
                loopback_client.websocket_connect("/voice/asr-stream", headers=headers)
            )
        _assert_refused_1013(loopback_client, {**WS_HEADERS, "X-Forwarded-For": "203.0.113.99"})


def test_connect_rate_is_capped_per_address(loopback_client: TestClient) -> None:
    _settings().ws_connects_per_min = 3
    for _ in range(3):
        with loopback_client.websocket_connect("/voice/asr-stream", headers=WS_HEADERS) as ws:
            ws.send_json({"type": "ping"})
            ws.receive_json()
    _assert_refused_1013(loopback_client, WS_HEADERS)


def test_http_rate_limiter_is_still_installed() -> None:
    from app import main
    from app.api.security import RateLimitMiddleware

    assert any(m.cls is RateLimitMiddleware for m in main.app.user_middleware)


# ---------------------------------------------------------------- budgets


def test_ask_stream_stops_at_the_turn_budget(
    authenticated_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.llm.orchestrator import LLMOrchestrator

    async def slow_stream(self, *args, **kwargs):
        await asyncio.sleep(3)
        yield ("ollama", "SAMPLE late chunk")

    monkeypatch.setattr(LLMOrchestrator, "stream", slow_stream)
    _settings().llm_turn_budget_s = 0.2

    frames: list[dict] = []
    started = time.monotonic()
    with authenticated_client.websocket_connect("/stream", headers=WS_HEADERS) as ws:
        ws.send_json({"query": "SAMPLE flanking"})
        while True:
            msg = ws.receive_json()
            frames.append(msg)
            if msg["type"] in ("end", "error"):
                break
    elapsed = time.monotonic() - started

    assert frames[-1]["type"] == "error"
    assert frames[-1]["code"] == "timeout"
    assert elapsed < 1.0
    assert not any(f.get("text") == "SAMPLE late chunk" for f in frames)


def _slow_build(monkeypatch: pytest.MonkeyPatch, target: str) -> None:
    module_name, cls_name = target.rsplit(".", 1)
    module = __import__(module_name, fromlist=[cls_name])

    async def slow(self, *args, **kwargs):
        await asyncio.sleep(3)
        raise AssertionError("budget did not stop the build")

    monkeypatch.setattr(getattr(module, cls_name), "build", slow)


@pytest.mark.parametrize(
    ("path", "body", "agent"),
    [
        (
            "/generate/character",
            {"prompt": "SAMPLE elf ranger"},
            "app.agents.character_builder.CharacterBuilderAgent",
        ),
        (
            "/generate/loot",
            {"prompt": "SAMPLE rusty dagger"},
            "app.agents.loot_generator.LootGeneratorAgent",
        ),
        (
            "/map/generate",
            {"prompt": "SAMPLE small cave"},
            "app.agents.map_maker.MapMakerAgent",
        ),
    ],
)
def test_generators_return_504_at_the_turn_budget(
    authenticated_client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    path: str,
    body: dict,
    agent: str,
) -> None:
    _slow_build(monkeypatch, agent)
    _settings().llm_turn_budget_s = 0.2
    started = time.monotonic()
    res = authenticated_client.post(path, json=body)
    assert res.status_code == 504, res.text
    assert time.monotonic() - started < 1.0


# ---------------------------------------------------------------- WS turn validation


@pytest.fixture
def repo(tmp_path: Path) -> CampaignRepository:
    return CampaignRepository(str(tmp_path / "campaign.db"))


@pytest.fixture
def repo_client(authenticated_client: TestClient, repo: CampaignRepository):
    from app import main

    main.app.dependency_overrides[get_repo] = lambda: repo
    try:
        yield authenticated_client
    finally:
        main.app.dependency_overrides.pop(get_repo, None)


@pytest.mark.parametrize(
    "bad",
    [
        {"actor": "A" * 61},
        {"actor": ""},
        {"campaign_id": 0},
        {"campaign_id": 2147483648},
    ],
)
def test_ws_turn_is_validated_like_rest(
    repo_client: TestClient, repo: CampaignRepository, bad: dict
) -> None:
    campaign = repo.create_campaign("SAMPLE WS VALIDATION")
    turn = {"campaign_id": campaign.id, "action": "I look around", "seed": 1, **bad}
    with repo_client.websocket_connect("/stream", headers=WS_HEADERS) as ws:
        ws.send_json(turn)
        frame = ws.receive_json()
    assert frame["type"] == "error"
    assert frame["code"] == "invalid_request"
    assert repo.get_recent_turns(campaign.id, limit=10) == []


# ---------------------------------------------------------------- voice


def test_whisper_model_loads_once_under_a_race(monkeypatch: pytest.MonkeyPatch) -> None:
    loads: list[int] = []

    class FakeModel:
        def __init__(self, *args, **kwargs):
            loads.append(1)
            time.sleep(0.2)

    monkeypatch.setattr(voice, "WhisperModel", FakeModel, raising=False)
    monkeypatch.setattr(voice, "_ASR_MODEL", None)
    barrier = threading.Barrier(2)
    got: list[object] = []

    def worker() -> None:
        barrier.wait()
        got.append(voice._get_model())

    threads = [threading.Thread(target=worker) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert len(loads) == 1
    assert got[0] is got[1]


class _BrokenModel:
    def transcribe(self, *args, **kwargs):
        raise RuntimeError("SAMPLE decoder failure")


@pytest.fixture
def broken_whisper(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(voice, "_FASTER", True)
    monkeypatch.setattr(voice, "_get_model", lambda: _BrokenModel())


def test_transcribe_pcm_raises_instead_of_returning_empty(broken_whisper: None) -> None:
    with pytest.raises(RuntimeError):
        voice._transcribe_pcm(b"\x00\x00" * 16000)


def _silent_wav() -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes(b"\x00\x00" * 16000)
    return buf.getvalue()


def test_transcribe_endpoint_reports_503(
    authenticated_client: TestClient, broken_whisper: None
) -> None:
    res = authenticated_client.post(
        "/voice/transcribe", files={"file": ("sample.wav", _silent_wav(), "audio/wav")}
    )
    assert res.status_code == 503
    assert res.json() == {"detail": "transcription unavailable"}


def test_asr_stream_sends_an_error_frame(
    loopback_client: TestClient, broken_whisper: None
) -> None:
    pcm = base64.b64encode(b"\x00\x00" * 24000).decode()
    with loopback_client.websocket_connect("/voice/asr-stream", headers=WS_HEADERS) as ws:
        ws.send_json({"type": "pcm", "data": pcm})
        frame = ws.receive_json()
    assert frame["type"] == "error"
    assert frame["code"] == "transcription_unavailable"


def test_speech_engine_runs_on_one_worker(
    authenticated_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    threads: list[str] = []

    def fake_synth(text: str, voice_name: str) -> bytes:
        threads.append(threading.current_thread().name)
        return b"RIFF"

    monkeypatch.setattr(voice, "_TTS", True)
    monkeypatch.setattr(voice, "_synthesize", fake_synth)
    for _ in range(2):
        res = authenticated_client.post("/voice/speak", json={"text": "SAMPLE line"})
        assert res.status_code == 200
    assert len(set(threads)) == 1
    assert threads[0].startswith("pfgod-tts")
