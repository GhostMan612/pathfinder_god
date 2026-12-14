# ============================================================
# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.
# ============================================================

"""Tests for ContinuityAgent session summarization."""

import asyncio
import json
import time

import pytest

from app.agents.continuity import ContinuityAgent, ContinuityKeeper
from app.db.repository import CampaignRepository

CANNED_SUMMARY = (
    "The mist parted over the ruined tavern as the party closed in. "
    "Steel rang against chitin while the pit trap claimed its due.\n\n"
    "When silence fell, the heroes counted their wounds and their spoils, "
    "unaware of the eyes watching from the cellar dark."
)


class _FakeLlm:
    def __init__(self, payload: str = CANNED_SUMMARY, fail: bool = False):
        self._payload = payload
        self._fail = fail
        self.calls: list[dict] = []

    async def generate(self, **kwargs):
        self.calls.append(kwargs)
        if self._fail:
            raise ConnectionError("ollama unreachable")
        return self._payload


EVENTS = [
    "Defeated 3 goblin warriors in the tavern common room",
    "Valeros dropped to 8 HP from a pit trap",
    "Found a hidden cache behind the cellar trapdoor",
]


class _HangingLlm:
    async def generate(self, *args, **kwargs):
        await asyncio.sleep(3600)
        return ""


class TestSummarizeSession:
    @pytest.mark.asyncio
    async def test_summary_generation_with_mocked_llm(self):
        agent = ContinuityAgent(_FakeLlm())
        journal = await agent.summarize_session(EVENTS, "Abomination Vaults")
        assert journal.summary == CANNED_SUMMARY
        assert journal.event_count == 3
        assert journal.campaign_name == "Abomination Vaults"

    @pytest.mark.asyncio
    async def test_hanging_llm_times_out_and_reports_unavailable(self):
        agent = ContinuityAgent(_HangingLlm())
        agent._settings = agent._settings.model_copy(
            update={"llm_continuity_budget_s": 0.5}
        )
        started = time.monotonic()
        with pytest.raises(RuntimeError, match="local LLM unavailable"):
            await agent.summarize_session(EVENTS, "Abomination Vaults")
        assert time.monotonic() - started < 2.5

    @pytest.mark.asyncio
    async def test_prompt_contains_chronicler_brief_and_events(self):
        llm = _FakeLlm()
        agent = ContinuityAgent(llm)
        await agent.summarize_session(EVENTS, "Abomination Vaults")
        prompt = llm.calls[0]["prompt"]
        assert "chronicler" in prompt.lower()
        assert "2-paragraph" in prompt
        assert "goblin warriors" in prompt
        assert "Abomination Vaults" in prompt

    @pytest.mark.asyncio
    async def test_empty_events_returns_empty_journal(self):
        agent = ContinuityAgent(_FakeLlm())
        journal = await agent.summarize_session(["  ", ""], "Abomination Vaults")
        assert journal.summary == ""
        assert journal.event_count == 0

    @pytest.mark.asyncio
    async def test_llm_failure_is_reported_not_silently_empty(self):
        # This used to assert summary == "" and pass. That encoded the bug: the
        # endpoint answered 200 with an empty summary and the Spoke wrote an
        # empty chronicle entry as if the session had been summarised. A failure
        # must surface so the caller can answer 503.
        agent = ContinuityAgent(_FakeLlm(fail=True))
        with pytest.raises(RuntimeError, match="local LLM unavailable"):
            await agent.summarize_session(EVENTS, "Abomination Vaults")


class _KeeperLlm:
    def __init__(self, payloads: list[str]):
        self._payloads = list(payloads)

    async def generate(self, prompt, system="", **kwargs):
            return self._payloads.pop(0)


class _StubOrchestrator:
    def __init__(self, llm):
        self.ollama = llm


class TestProcessSession:
    @pytest.mark.asyncio
    async def test_process_session_persists_entities_and_summary(self, tmp_path):
        repo = CampaignRepository(str(tmp_path / "campaign.db"))
        repo.get_or_create_campaign(1)
        llm = _KeeperLlm(
            [
                json.dumps(
                    {
                        "npcs": [{"name": "Mira", "role": "ally", "level": 2}],
                        "locations": [],
                        "items": [],
                        "quests": [],
                        "decisions": [],
                    }
                ),
                "The party met Mira at the rusted lantern.",
                json.dumps(
                    [{"fact": "Mira joined the party", "category": "npc", "confidence": 0.9}]
                ),
            ]
        )
        keeper = ContinuityKeeper(repo, _StubOrchestrator(llm))
        result = await keeper.process_session(1, 1, "The party met Mira.")
        assert result.summary == "The party met Mira at the rusted lantern."
        npcs = repo.get_npcs(1)
        assert [n.name for n in npcs] == ["Mira"]
        session = repo.get_latest_session(1)
        assert session is not None
        assert session.summary == "The party met Mira at the rusted lantern."
        assert session.facts[0]["fact"] == "Mira joined the party"

    @pytest.mark.asyncio
    async def test_hanging_llm_times_out_without_persisting_session(self, tmp_path):
        repo = CampaignRepository(str(tmp_path / "campaign.db"))
        # The provenance gate (H4) rejects an unknown campaign before any
        # LLM step, so the campaign must exist for the timeout to be reached.
        repo.get_or_create_campaign(1)
        keeper = ContinuityKeeper(repo, _StubOrchestrator(_HangingLlm()))
        keeper._settings = keeper._settings.model_copy(
            update={"llm_continuity_budget_s": 0.5}
        )
        started = time.monotonic()
        with pytest.raises(asyncio.TimeoutError):
            await keeper.process_session(1, 1, "The party met Mira.")
        assert time.monotonic() - started < 2.5
        assert repo.get_latest_session(1) is None
