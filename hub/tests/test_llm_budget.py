# ============================================================
# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.
# ============================================================

"""Hermetic tests for the bounded LLM phase of a solo turn."""

from __future__ import annotations

import asyncio
import json
import time
from pathlib import Path
from typing import Any

import pytest

from app.agents.solo_loop import SoloLoop
from app.config import Settings
from app.db.repository import CampaignRepository
from app.llm.gateway import LlmGateway

ACTION = "I attempt a stealth check"
OUTCOME = {
    "kind": "skill",
    "target": None,
    "skill": "Stealth",
    "location": None,
    "quest_update": None,
    "narration_hint": "You move without a sound.",
    "choices": ["Look around", "Move on", "Rest a moment"],
}


class QuickLLM:
    async def generate(self, prompt: str = "", **kwargs: Any) -> str:
        if "SOLO TURN OUTCOME" in prompt:
            return json.dumps(OUTCOME)
        if "narrating one solo turn" in prompt:
            return "You slip past the guard. What do you do?"
        return ""

    async def close(self) -> None:
        return None


class HangingLLM:
    async def generate(self, prompt: str = "", **kwargs: Any) -> str:
        await asyncio.sleep(3600)
        return ""

    async def close(self) -> None:
        return None


class EmptyErrorLLM:
    async def generate(self, prompt: str = "", **kwargs: Any) -> str:
        raise RuntimeError("")

    async def close(self) -> None:
        return None


def _loop_with(db_path: Path, llm: Any, budget: float = 30.0) -> SoloLoop:
    loop = SoloLoop(CampaignRepository(str(db_path)), llm=llm)
    loop._settings = loop._settings.model_copy(update={"llm_turn_budget_s": budget})
    return loop


async def _campaign(loop: SoloLoop, name: str) -> int:
    created = await loop.create_campaign(name, premise="A quiet valley.")
    return created["campaign_id"]


def test_default_turn_budget_is_thirty_seconds() -> None:
    assert Settings().llm_turn_budget_s == 30.0


async def test_never_returning_llm_falls_back_within_budget_and_keeps_dice(tmp_path: Path) -> None:
    baseline = _loop_with(tmp_path / "baseline.db", QuickLLM())
    baseline_cid = await _campaign(baseline, "SAMPLE BASELINE")
    expected = await baseline.take_turn(baseline_cid, ACTION, seed=42)

    loop = _loop_with(tmp_path / "hanging.db", QuickLLM(), budget=0.5)
    cid = await _campaign(loop, "SAMPLE HANGING")
    loop._llm = HangingLLM()
    started = time.monotonic()
    result = await loop.take_turn(cid, ACTION, seed=42)
    elapsed = time.monotonic() - started

    assert elapsed < 2.5
    assert result.source == "fallback"
    assert result.dice_rolls == expected.dice_rolls
    assert result.hp_changes == expected.hp_changes
    assert result.seed == expected.seed
    assert result.narration


async def test_empty_error_llm_falls_back_and_logs_elapsed(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    loop = _loop_with(tmp_path / "empty_error.db", QuickLLM(), budget=1.0)
    cid = await _campaign(loop, "SAMPLE EMPTY ERROR")
    loop._llm = EmptyErrorLLM()

    with caplog.at_level("WARNING", logger="app.agents.solo_loop"):
        result = await loop.take_turn(cid, ACTION, seed=7)

    assert result.source == "fallback"
    assert result.narration
    assert any("timed out" in record.message or "failed" in record.message for record in caplog.records)
    assert any("attempt" in record.message for record in caplog.records)


async def test_healthy_llm_still_supplies_outcome_and_narration(tmp_path: Path) -> None:
    loop = _loop_with(tmp_path / "healthy.db", QuickLLM())
    cid = await _campaign(loop, "SAMPLE HEALTHY")
    result = await loop.take_turn(cid, ACTION, seed=42)

    assert result.source == "llm"
    assert "slip past the guard" in result.narration


async def test_cancelled_gateway_call_releases_its_permit(tmp_path: Path) -> None:
    settings = Settings(
        data_dir=tmp_path,
        campaign_state_path=tmp_path / "campaign_state.json",
    )
    gateway = LlmGateway(settings=settings)
    try:
        async def hang(_payload: dict[str, Any], _base_url: str | None = None) -> str:
            await asyncio.sleep(3600)
            return ""

        gateway._post_generate = hang  # type: ignore[method-assign]
        with pytest.raises(asyncio.TimeoutError):
            await asyncio.wait_for(gateway.generate("SAMPLE"), timeout=0.2)
        assert gateway._waiting == 0

        async def fast(_payload: dict[str, Any], _base_url: str | None = None) -> str:
            return "SAMPLE ANSWER"

        gateway._post_generate = fast  # type: ignore[method-assign]
        answer = await asyncio.wait_for(gateway.generate("SAMPLE"), timeout=2)
        assert answer == "SAMPLE ANSWER"
    finally:
        if gateway._dispatcher is not None:
            gateway._dispatcher.cancel()
