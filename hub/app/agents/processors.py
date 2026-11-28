# ============================================================
# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.
# ============================================================

"""Typed processor declarations and single-use resume tokens for solo turns."""

from __future__ import annotations

import json
import re
import secrets
import threading
import time
from dataclasses import dataclass
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.agents.solo_loop import SKILL_CHECK_DC

ResumeKind = Literal["skill_check", "spell_slot", "inventory_pick"]
ResumeErrorCode = Literal["timeout", "invalid_resume"]

SCHEMA_VERSION = 1
TOKEN_TTL_SECONDS = 300.0
RESUME_WAIT_SECONDS = 290.0

_KINDS: tuple[str, ...] = ("skill_check", "spell_slot", "inventory_pick")
_DOCUMENTED_SKILLS: tuple[str, ...] = ("Athletics", "Stealth", "Perception")
_DOCUMENTED_SLOT_RANKS: tuple[int, ...] = (1, 2, 3)

_SPELL_RE = re.compile(r"\b(cast|casting|spell|slot)\b", re.IGNORECASE)
_INVENTORY_RE = re.compile(
    r"\b(use|using|equip|equipping|wield|wielding|item|potion|gear)\b",
    re.IGNORECASE,
)
_SKILL_RE = re.compile(
    r"\b(stealth|perception|search|investigate|climb|swim|jump|sneak|hide|listen|"
    r"diplomacy|intimidate|deception|survival|nature|arcana|religion|medicine|"
    r"craft|thievery|acrobatics|athletics|check)\b",
    re.IGNORECASE,
)


class SkillCheckPayload(BaseModel):
    skill: str = Field(..., min_length=1, max_length=60)
    dc: int = Field(..., ge=1, le=99)


class SpellSlotPayload(BaseModel):
    slot_rank: int = Field(..., ge=1, le=9)
    slot_index: int = Field(..., ge=1, le=9)


class InventoryPickPayload(BaseModel):
    item_id: str = Field(..., min_length=1, max_length=120)


ResumePayload = SkillCheckPayload | SpellSlotPayload | InventoryPickPayload


class ProcessorState(BaseModel):
    schema_version: int = SCHEMA_VERSION
    resume_token: str
    resume_kind: ResumeKind
    payload: dict[str, Any]


class ResumeRequest(BaseModel):
    schema_version: int = SCHEMA_VERSION
    resume_token: str = Field(..., min_length=1, max_length=200)
    resume_kind: ResumeKind
    payload: dict[str, Any]


class ResumeError(BaseModel):
    schema_version: int = SCHEMA_VERSION
    code: ResumeErrorCode
    message: str


@dataclass(frozen=True)
class _TokenRecord:
    campaign_id: int
    turn_num: int
    resume_kind: str
    expires_at: float


class TokenStore:
    def __init__(self, ttl_seconds: float = TOKEN_TTL_SECONDS) -> None:
        self._ttl = float(ttl_seconds)
        self._tokens: dict[str, _TokenRecord] = {}
        self._lock = threading.Lock()

    def issue(self, campaign_id: int, turn_num: int, resume_kind: str) -> str:
        token = secrets.token_urlsafe(24)
        with self._lock:
            self._sweep_locked()
            self._tokens[token] = _TokenRecord(
                campaign_id=campaign_id,
                turn_num=turn_num,
                resume_kind=resume_kind,
                expires_at=time.monotonic() + self._ttl,
            )
        return token

    def consume(
        self,
        token: str,
        campaign_id: int,
        turn_num: int,
        resume_kind: str,
    ) -> bool:
        with self._lock:
            self._sweep_locked()
            record = self._tokens.get(token)
            if record is None:
                return False
            if (
                record.campaign_id != campaign_id
                or record.turn_num != turn_num
                or record.resume_kind != resume_kind
            ):
                return False
            del self._tokens[token]
            return True

    def sweep(self) -> int:
        with self._lock:
            return self._sweep_locked()

    def _sweep_locked(self) -> int:
        now = time.monotonic()
        stale = [token for token, record in self._tokens.items() if record.expires_at <= now]
        for token in stale:
            del self._tokens[token]
        return len(stale)


def valid_kind(value: str) -> bool:
    return value in _KINDS


def parse_resume_payload(kind: ResumeKind, payload: dict[str, Any]) -> ResumePayload:
    parsers: dict[str, type[BaseModel]] = {
        "skill_check": SkillCheckPayload,
        "spell_slot": SpellSlotPayload,
        "inventory_pick": InventoryPickPayload,
    }
    if kind not in parsers:
        raise ValueError(f"unknown resume kind: {kind}")
    return parsers[kind].model_validate(payload)


def _sheet_stats(member: dict[str, Any]) -> dict[str, Any]:
    stats = member.get("stats")
    if isinstance(stats, str):
        try:
            stats = json.loads(stats)
        except (ValueError, TypeError):
            return {}
    return stats if isinstance(stats, dict) else {}


def _skill_options(party: list[dict[str, Any]]) -> list[dict[str, Any]]:
    names: list[str] = []
    for member in party:
        for entry in _sheet_stats(member).get("skills") or []:
            name = entry.get("name") if isinstance(entry, dict) else entry
            if isinstance(name, str) and name.strip() and name not in names:
                names.append(name.strip())
    if not names:
        names = list(_DOCUMENTED_SKILLS)
    return [{"skill": name, "dc": SKILL_CHECK_DC} for name in names[:6]]


def _slot_options() -> list[dict[str, Any]]:
    return [
        {"slot_rank": rank, "slot_index": 1}
        for rank in _DOCUMENTED_SLOT_RANKS
    ]


def _item_options(
    campaign_id: int,
    party: list[dict[str, Any]],
    repo: Any,
) -> list[dict[str, Any]]:
    options: list[dict[str, Any]] = []
    for row in repo.get_items(campaign_id):
        name = str(row.get("name") or "").strip()
        if not name:
            continue
        options.append({"item_id": str(row.get("id") or name), "name": name})
    if options:
        return options[:8]
    for member in party:
        for index, entry in enumerate(_sheet_stats(member).get("equipment") or [], start=1):
            name = entry.get("name") if isinstance(entry, dict) else entry
            if isinstance(name, str) and name.strip():
                options.append({"item_id": f"sheet:{index}", "name": name.strip()})
    return options[:8]


def declare_processor(
    campaign_id: int,
    action: str,
    repo: Any,
    turn_num: int | None = None,
) -> ProcessorState | None:
    text = action or ""
    party = repo.get_party(campaign_id)
    token_store = get_token_store()
    if turn_num is None:
        turn_num = repo.ensure_solo_state(campaign_id).next_turn_num

    if _SPELL_RE.search(text):
        payload = {"prompt": "Choose a spell slot.", "options": _slot_options()}
        kind = "spell_slot"
    elif _INVENTORY_RE.search(text):
        options = _item_options(campaign_id, party, repo)
        if not options:
            return None
        payload = {"prompt": "Choose an item.", "options": options}
        kind = "inventory_pick"
    elif _SKILL_RE.search(text):
        payload = {"prompt": "Choose a skill and DC.", "options": _skill_options(party)}
        kind = "skill_check"
    else:
        return None

    return ProcessorState(
        resume_token=token_store.issue(campaign_id, turn_num, kind),
        resume_kind=kind,
        payload=payload,
    )


_token_store = TokenStore()


def get_token_store() -> TokenStore:
    return _token_store
