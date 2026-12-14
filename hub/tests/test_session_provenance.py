# ============================================================
# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.
# ============================================================

"""Tests for session provenance validation (audit H4).

A fabricated session must be rejected with nothing persisted: no new
session row, no new entities, no chronicle change. A legitimate session
(current/next number, log grounded in recorded events) must still persist.
"""

import json

import pytest
from pydantic import ValidationError

from app.agents.continuity import ContinuityKeeper
from app.agents.session_provenance import (
    ProcessSessionArgs,
    SessionProvenanceError,
    process_session_tool_definition,
    validate_session_provenance,
)
from app.db.repository import CampaignRepository

FABRICATED_LOG = (
    "Zorblax the Destroyer conquered the Crystal Caverns and claimed "
    "the dragon hoard beneath the Obsidian Throne."
)

GROUNDED_LOG = (
    "The party returned to the tavern, where the goblin warriors had been "
    "defeated, and Valeros tended his wounds from the pit trap."
)

SESSION_1_SUMMARY = "The party defeated the goblin warriors in the tavern common room."
SESSION_1_RAW_LOG = (
    "USER: We fight the goblin warriors in the tavern.\n"
    "GM: The goblin warriors fall; the tavern common room is quiet."
)


class _KeeperLlm:
    def __init__(self, payloads: list[str]):
        self._payloads = list(payloads)
        self.calls: list[dict] = []

    async def generate(self, prompt, system="", **kwargs):
        self.calls.append({"prompt": prompt, "system": system, **kwargs})
        return self._payloads.pop(0)


class _StubOrchestrator:
    def __init__(self, llm):
        self.ollama = llm


def _seeded_repo(tmp_path):
    """Campaign 1 with one real session and one real event on the books."""
    repo = CampaignRepository(str(tmp_path / "campaign.db"))
    repo.get_or_create_campaign(1)
    repo.save_session(
        campaign_id=1,
        session_num=1,
        summary=SESSION_1_SUMMARY,
        facts=[],
        raw_log=SESSION_1_RAW_LOG,
    )
    repo.append_event(
        1, "combat", tick=1, summary="Valeros dropped to 8 HP from a pit trap"
    )
    repo.upsert_npc(1, "Mira", role="ally", level=2, session_num=1)
    return repo


def _keeper(repo, payloads=None):
    llm = _KeeperLlm(
        payloads
        if payloads is not None
        else [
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
            "The party met Mira; the tavern stands quiet.",
        ]
    )
    return ContinuityKeeper(repo, _StubOrchestrator(llm)), llm


class TestSessionNumberValidation:
    @pytest.mark.asyncio
    async def test_wrong_session_number_rejected_and_nothing_persisted(self, tmp_path):
        repo = _seeded_repo(tmp_path)
        keeper, llm = _keeper(repo)
        with pytest.raises(SessionProvenanceError, match="not the current"):
            await keeper.process_session(1, 99, GROUNDED_LOG)
        assert repo.get_session(1, 99) is None
        assert repo.get_latest_session(1).summary == SESSION_1_SUMMARY
        assert repo.get_campaign_summary(1) == ""
        assert llm.calls == []

    @pytest.mark.asyncio
    async def test_unknown_campaign_rejected(self, tmp_path):
        repo = _seeded_repo(tmp_path)
        keeper, _ = _keeper(repo)
        with pytest.raises(SessionProvenanceError, match="unknown campaign 999"):
            await keeper.process_session(999, 1, GROUNDED_LOG)
        assert repo.get_latest_session_num(999) == 0

    @pytest.mark.asyncio
    async def test_non_integer_and_bool_session_numbers_rejected(self, tmp_path):
        repo = _seeded_repo(tmp_path)
        with pytest.raises(SessionProvenanceError):
            validate_session_provenance(repo, 1, True, GROUNDED_LOG)
        with pytest.raises(SessionProvenanceError):
            validate_session_provenance(repo, 1, 0, GROUNDED_LOG)
        with pytest.raises(SessionProvenanceError):
            validate_session_provenance(repo, 1, "2", GROUNDED_LOG)


class TestSessionLogGrounding:
    @pytest.mark.asyncio
    async def test_fabricated_log_rejected_and_nothing_persisted(self, tmp_path):
        repo = _seeded_repo(tmp_path)
        keeper, llm = _keeper(repo)
        with pytest.raises(SessionProvenanceError, match="does not match any recorded"):
            await keeper.process_session(1, 2, FABRICATED_LOG)
        assert repo.get_session(1, 2) is None
        assert repo.get_latest_session(1).summary == SESSION_1_SUMMARY
        assert repo.get_campaign_summary(1) == ""
        assert [npc.name for npc in repo.get_npcs(1)] == ["Mira"]
        assert llm.calls == []

    @pytest.mark.asyncio
    async def test_empty_log_rejected(self, tmp_path):
        repo = _seeded_repo(tmp_path)
        keeper, _ = _keeper(repo)
        for blank in ("", "   ", "\n\t"):
            with pytest.raises(SessionProvenanceError, match="non-empty"):
                await keeper.process_session(1, 2, blank)
        assert repo.get_session(1, 2) is None

    @pytest.mark.asyncio
    async def test_legitimate_next_session_persists(self, tmp_path):
        repo = _seeded_repo(tmp_path)
        keeper, _ = _keeper(repo)
        result = await keeper.process_session(1, 2, GROUNDED_LOG)
        assert result.summary == "The party met Mira at the rusted lantern."
        session = repo.get_session(1, 2)
        assert session is not None
        assert session.summary == "The party met Mira at the rusted lantern."
        assert repo.get_campaign_summary(1) == "The party met Mira; the tavern stands quiet."

    @pytest.mark.asyncio
    async def test_current_session_refold_allowed(self, tmp_path):
        repo = _seeded_repo(tmp_path)
        keeper, _ = _keeper(repo)
        result = await keeper.process_session(1, 1, GROUNDED_LOG)
        assert result.summary == "The party met Mira at the rusted lantern."
        assert repo.get_session(1, 1).summary == "The party met Mira at the rusted lantern."

    @pytest.mark.asyncio
    async def test_note_path_log_grounds_via_stored_raw_log(self, tmp_path):
        repo = _seeded_repo(tmp_path)
        keeper, _ = _keeper(repo)
        prompt = "We found a secret door behind the cellar shelves."
        response = "The secret door opened onto a dusty cellar stair."
        repo.add_session_note(1, 2, prompt, response)
        result = await keeper.process_session(1, 2, prompt + "\n" + response)
        assert result.summary == "The party met Mira at the rusted lantern."
        assert repo.get_session(1, 2) is not None

    @pytest.mark.asyncio
    async def test_first_session_on_empty_campaign_allowed(self, tmp_path):
        repo = CampaignRepository(str(tmp_path / "campaign.db"))
        repo.get_or_create_campaign(1)
        keeper, _ = _keeper(repo)
        result = await keeper.process_session(1, 1, "The party met Mira.")
        assert result.summary == "The party met Mira at the rusted lantern."
        assert repo.get_session(1, 1) is not None

    @pytest.mark.asyncio
    async def test_log_naming_a_real_npc_grounds(self, tmp_path):
        repo = _seeded_repo(tmp_path)
        keeper, _ = _keeper(repo)
        result = await keeper.process_session(1, 2, "Mira scouted ahead alone.")
        assert repo.get_session(1, 2) is not None
        assert result.summary == "The party met Mira at the rusted lantern."


class TestProcessSessionArgsSchema:
    def test_valid_arguments_accepted(self):
        args = ProcessSessionArgs.model_validate(
            {"campaign_id": 1, "session_num": 2, "session_log": "The party rested."}
        )
        assert args.campaign_id == 1
        assert args.session_num == 2

    def test_rejects_bad_numbers_blank_log_extra_fields_and_coercion(self):
        base = {"campaign_id": 1, "session_num": 2, "session_log": "The party rested."}
        with pytest.raises(ValidationError):
            ProcessSessionArgs.model_validate({**base, "session_num": 0})
        with pytest.raises(ValidationError):
            ProcessSessionArgs.model_validate({**base, "campaign_id": 0})
        with pytest.raises(ValidationError):
            ProcessSessionArgs.model_validate({**base, "session_log": "   "})
        with pytest.raises(ValidationError):
            ProcessSessionArgs.model_validate({**base, "session_log": ""})
        with pytest.raises(ValidationError):
            ProcessSessionArgs.model_validate({**base, "surprise_field": 1})
        with pytest.raises(ValidationError):
            ProcessSessionArgs.model_validate({**base, "session_num": "2"})
        with pytest.raises(ValidationError):
            ProcessSessionArgs.model_validate(
                {"campaign_id": 1, "session_num": 2}
            )

    def test_tool_definition_derives_from_the_schema(self):
        tool = process_session_tool_definition()
        assert tool["type"] == "function"
        assert tool["function"]["name"] == "process_session"
        params = tool["function"]["parameters"]
        assert params["type"] == "object"
        assert params["additionalProperties"] is False
        assert params["required"] == ["campaign_id", "session_num", "session_log"]
        assert params["properties"]["session_num"]["minimum"] == 1
        assert params["properties"]["campaign_id"]["minimum"] == 1
        assert params["properties"]["session_log"]["minLength"] == 1
