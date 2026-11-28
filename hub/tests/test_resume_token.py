# ============================================================
# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.
# ============================================================

"""Hermetic tests for typed processor declarations and resume tokens."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest
from pydantic import ValidationError

from app.agents import processors
from app.agents.processors import (
    SCHEMA_VERSION,
    InventoryPickPayload,
    ProcessorState,
    ResumeError,
    ResumeRequest,
    SkillCheckPayload,
    SpellSlotPayload,
    TokenStore,
    declare_processor,
    parse_resume_payload,
    valid_kind,
)
from app.agents.solo_loop import SKILL_CHECK_DC
from app.db.repository import CampaignRepository


class FakeRepo:
    def __init__(
        self,
        items: list[dict[str, Any]] | None = None,
        party: list[dict[str, Any]] | None = None,
        next_turn: int = 7,
    ) -> None:
        self.items = items or []
        self.party = party or []
        self.next_turn = next_turn

    def get_items(self, campaign_id: int) -> list[dict[str, Any]]:
        return self.items

    def get_party(self, campaign_id: int) -> list[dict[str, Any]]:
        return self.party

    def ensure_solo_state(self, campaign_id: int) -> SimpleNamespace:
        return SimpleNamespace(next_turn_num=self.next_turn)


@pytest.fixture
def repo(tmp_path) -> CampaignRepository:
    return CampaignRepository(str(tmp_path / "processors.db"))


def test_payload_schemas_accept_typed_values() -> None:
    assert parse_resume_payload("skill_check", {"skill": "Stealth", "dc": 15}) == SkillCheckPayload(
        skill="Stealth", dc=15
    )
    assert parse_resume_payload("spell_slot", {"slot_rank": 2, "slot_index": 1}) == SpellSlotPayload(
        slot_rank=2, slot_index=1
    )
    assert parse_resume_payload("inventory_pick", {"item_id": "12"}) == InventoryPickPayload(
        item_id="12"
    )


@pytest.mark.parametrize(
    "kind,payload",
    [
        ("skill_check", {"skill": "", "dc": 15}),
        ("skill_check", {"skill": "Stealth", "dc": 0}),
        ("spell_slot", {"slot_rank": 10, "slot_index": 1}),
        ("inventory_pick", {"item_id": ""}),
    ],
)
def test_payload_schemas_reject_invalid_values(kind: str, payload: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        parse_resume_payload(kind, payload)


def test_unknown_resume_kind_is_rejected_before_a_frame_exists() -> None:
    assert not valid_kind("other")
    with pytest.raises(ValidationError):
        ProcessorState(resume_token="token", resume_kind="other", payload={})
    with pytest.raises(ValueError):
        parse_resume_payload("other", {})


def test_frames_carry_schema_version_one() -> None:
    state = ProcessorState(resume_token="token", resume_kind="skill_check", payload={})
    request = ResumeRequest(resume_token="token", resume_kind="skill_check", payload={})
    error = ResumeError(code="invalid_resume", message="rejected")
    assert state.schema_version == SCHEMA_VERSION == 1
    assert request.schema_version == 1
    assert error.schema_version == 1
    assert error.code == "invalid_resume"


def test_token_is_single_use() -> None:
    store = TokenStore()
    token = store.issue(campaign_id=3, turn_num=9, resume_kind="skill_check")
    assert store.consume(token, 3, 9, "skill_check") is True
    assert store.consume(token, 3, 9, "skill_check") is False


def test_expired_token_is_rejected() -> None:
    store = TokenStore(ttl_seconds=0.0)
    token = store.issue(campaign_id=3, turn_num=9, resume_kind="skill_check")
    assert store.consume(token, 3, 9, "skill_check") is False
    assert store.sweep() == 0


def test_token_binding_mismatch_does_not_burn_a_valid_token() -> None:
    store = TokenStore()
    token = store.issue(campaign_id=3, turn_num=9, resume_kind="skill_check")
    assert store.consume(token, 4, 9, "skill_check") is False
    assert store.consume(token, 3, 10, "skill_check") is False
    assert store.consume(token, 3, 9, "spell_slot") is False
    assert store.consume(token, 3, 9, "skill_check") is True


def test_inventory_declaration_uses_items_table(repo: CampaignRepository) -> None:
    repo.upsert_item(1, "SAMPLE POTION", type_="consumable")
    state = declare_processor(1, "I use the potion", repo, turn_num=4)
    assert state is not None
    assert state.resume_kind == "inventory_pick"
    names = [option["name"] for option in state.payload["options"]]
    assert "SAMPLE POTION" in names


def test_inventory_declaration_uses_sheet_equipment_second() -> None:
    fake = FakeRepo(
        party=[{"name": "SAMPLE HERO", "stats": {"equipment": [{"name": "SAMPLE ROPE"}]}}]
    )
    state = declare_processor(1, "I equip the rope", fake)
    assert state is not None
    assert state.resume_kind == "inventory_pick"
    assert state.payload["options"] == [{"item_id": "sheet:1", "name": "SAMPLE ROPE"}]


def test_inventory_declaration_without_real_items_does_not_invent_options() -> None:
    fake = FakeRepo()
    assert declare_processor(1, "I use an item", fake) is None


def test_skill_declaration_uses_documented_constants() -> None:
    fake = FakeRepo()
    state = declare_processor(1, "I attempt a stealth check", fake)
    assert state is not None
    assert state.resume_kind == "skill_check"
    options = state.payload["options"]
    assert options[0] == {"skill": "Athletics", "dc": SKILL_CHECK_DC}
    assert len(options) == 3


def test_skill_declaration_prefers_sheet_skills() -> None:
    fake = FakeRepo(party=[{"stats": {"skills": [{"name": "Arcana"}]}}])
    state = declare_processor(1, "I search for clues", fake)
    assert state is not None
    assert state.payload["options"] == [{"skill": "Arcana", "dc": SKILL_CHECK_DC}]


def test_spell_declaration_uses_documented_slot_ranks() -> None:
    fake = FakeRepo()
    state = declare_processor(1, "I cast a spell", fake)
    assert state is not None
    assert state.resume_kind == "spell_slot"
    assert state.payload["options"] == [
        {"slot_rank": 1, "slot_index": 1},
        {"slot_rank": 2, "slot_index": 1},
        {"slot_rank": 3, "slot_index": 1},
    ]


def test_plain_action_does_not_declare_a_processor() -> None:
    assert declare_processor(1, "I look around carefully", FakeRepo()) is None


def test_declared_token_is_bound_to_the_supplied_turn_number() -> None:
    fake = FakeRepo(next_turn=7)
    state = declare_processor(1, "I attempt a check", fake, turn_num=42)
    assert state is not None
    assert processors.get_token_store().consume(state.resume_token, 1, 42, "skill_check") is True
