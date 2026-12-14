# ============================================================
# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.
# ============================================================

"""Session provenance validation (audit H4).

`ContinuityKeeper.process_session` used to persist whatever session number
and session log the GM tool call carried, straight into the canonical
`sessions` row and, via the chronicle refresh, the evergreen campaign
summary. A model could invent a session log and have it written as the
campaign's real history.

This module is the gate in front of every persist. `process_session` calls
`validate_session_provenance` before any extraction, upsert, or save, and
the GM tool path additionally validates the raw tool arguments against the
Pydantic v2 `ProcessSessionArgs` schema before dispatch. A rejection raises
`SessionProvenanceError` and persists nothing.

Validation rules, in order:

1. Shape: `campaign_id` and `session_num` are integers >= 1, `session_log`
   is a non-blank string.
2. Campaign: the campaign row must already exist. A session cannot be
   recorded for a campaign that was never created, so a fabricated
   campaign id cannot conjure a phantom campaign through `_ensure_campaign`.
3. Session number: only the current session (`MAX(session_num)` for the
   campaign) or the next one (`MAX + 1`) is accepted. A brand-new campaign
   accepts only session 1. Anything else is a stale, skipped, or invented
   number, and re-recording an old session would overwrite its canonical
   record with new text.
4. Grounding: the log must be anchored in real recorded state. The anchor
   corpus is the campaign's NPC / location / item / quest / party names,
   campaign event summaries, and prior session summaries and raw logs. A
   log grounds when either it is substantively the target session's already
   recorded raw log (the `/note` and auto-fold paths, where the text was
   recorded first and the keeper runs second), or it names at least one
   known entity, or it shares at least two distinctive words with the
   recorded corpus. A log that does none of these on a campaign that has
   recorded state is rejected as fabricated.

   A campaign with no recorded state at all (first session, nothing played
   yet) has nothing to ground against, so grounding is vacuous there and
   the call is allowed; the session-number and campaign-existence rules
   still bound it to session 1 of a real campaign.

Known limits, stated plainly rather than papered over: grounding proves
the log shares content with real state, not that every mention in it is
real. A log that mixes a real anchor with invented material passes. Full
per-mention verification would need the payload to carry turn ids or event
ticks so each claim could be linked to a recorded event; that is an
API-contract change to the tool arguments and is deliberately left out of
this fix.

GBNF treatment: Ollama compiles each tool's parameter schema into the
grammar that constrains the model's tool-call arguments, so the schema
derived from `ProcessSessionArgs` (via `model_json_schema`) IS the GBNF
constraint on the GM tool-call path. A separate `format` / `response_format`
on the same `/api/chat` request is not used: combining `format` with `tools`
silently suppresses tool calls (the constraint wins, HTTP 200, no error),
so it would break the tool loop rather than constrain it. The internal
extraction calls already use `format="json"`. The direct `/note` and
auto-fold paths carry no LLM-generated payload, so server-side validation
is their only treatment, and it is the same gate.
"""

import logging
import re
from typing import TYPE_CHECKING, Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

if TYPE_CHECKING:
    from app.db.repository import CampaignRepository

logger = logging.getLogger(__name__)


class SessionProvenanceError(ValueError):
    """A process_session call failed provenance validation; persist nothing."""


class ProcessSessionArgs(BaseModel):
    """Pydantic v2 schema for the process_session GM tool arguments.

    Strict mode: no type coercion and no extra properties, so a malformed
    tool call is rejected at the boundary instead of being silently fixed
    up into a plausible-looking call. The JSON schema derived from this
    model is the tool parameter schema Ollama compiles to GBNF.
    """

    model_config = ConfigDict(extra="forbid", strict=True)

    campaign_id: int = Field(
        ge=1,
        description="ID of an existing campaign. Never invent a campaign.",
    )
    session_num: int = Field(
        ge=1,
        description=(
            "The session being recorded: the campaign's current session "
            "number, or the next one. Never invent a far-future or past "
            "session number."
        ),
    )
    session_log: str = Field(
        min_length=1,
        description=(
            "The log of events that actually happened during this session, "
            "in the players' and GM's own words. Only describe events that "
            "really occurred in play; never invent NPCs, locations, items, "
            "or events."
        ),
    )

    @field_validator("session_log")
    @classmethod
    def _log_must_not_be_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("session_log must not be blank")
        return value


PROCESS_SESSION_TOOL_DESCRIPTION = (
    "Record a session that actually happened in play (entity extraction, "
    "summary, facts). Only call with the current or next session number "
    "for an existing campaign, and only with a log of events that really "
    "occurred. A call with a wrong session number, an unknown campaign, or "
    "an invented log is rejected and persists nothing."
)


def process_session_tool_definition() -> dict[str, Any]:
    """Build the process_session tool definition from the Pydantic schema.

    The parameter schema is `ProcessSessionArgs.model_json_schema()` with
    the cosmetic `title` keys stripped, so the schema the model sees and
    the schema the server validates against cannot drift apart.
    """
    schema = ProcessSessionArgs.model_json_schema()
    schema.pop("title", None)
    for prop in schema.get("properties", {}).values():
        if isinstance(prop, dict):
            prop.pop("title", None)
    return {
        "type": "function",
        "function": {
            "name": "process_session",
            "description": PROCESS_SESSION_TOOL_DESCRIPTION,
            "parameters": schema,
        },
    }


_TOKEN_RE = re.compile(r"[a-z]{4,}")

_STOPWORDS = frozenset(
    {
        "that", "this", "with", "from", "into", "over", "under", "when",
        "what", "were", "been", "have", "being", "would", "could",
        "should", "then", "than", "them", "they", "their", "there",
        "these", "those", "which", "while", "after", "before", "during",
        "through", "around", "against", "within", "without", "between",
        "where", "about", "above", "below", "again", "further", "once",
        "here", "party", "session", "campaign", "heroes", "hero",
        "adventure", "story", "battle", "group", "found", "fought",
        "quest", "quests", "player", "players", "table",
    }
)

_MIN_TOKEN_OVERLAP = 2
_MIN_NAME_LEN = 3


def _significant_tokens(text: str) -> set[str]:
    """Distinctive words of a text: lowercase words of 4+ letters, minus stopwords."""
    return {token for token in _TOKEN_RE.findall(text.lower()) if token not in _STOPWORDS}


def _collect_anchors(
    repo: "CampaignRepository", campaign_id: int, session_num: int
) -> tuple[set[str], set[str], set[str] | None, bool]:
    """Gather the real campaign state a session log can ground against.

    Returns (names, corpus tokens, target-session stored tokens or None,
    has_any_state). Names are NPC / location / item / quest / party-member
    names. Corpus tokens come from campaign event summaries and prior
    session summaries and raw logs. The target session's stored tokens
    cover the session row itself when it already exists (the /note path
    records the note before the keeper runs; the auto-fold path reads the
    row the turns were appended to).
    """
    names: set[str] = set()

    def _add_name(value: Any) -> None:
        if isinstance(value, str):
            name = value.strip().lower()
            if len(name) >= _MIN_NAME_LEN:
                names.add(name)

    for npc in repo.get_npcs(campaign_id):
        _add_name(npc.name)
    for location in repo.get_locations(campaign_id):
        _add_name(location.name)
    for item in repo.get_items(campaign_id):
        _add_name(item.get("name"))
    for quest in repo.get_quests(campaign_id):
        _add_name(quest.name)
    for member in repo.get_party(campaign_id):
        _add_name(member.get("name"))

    texts: list[str] = []
    for event in repo.list_events(campaign_id, limit=50):
        texts.append(event.summary or "")
    latest = repo.get_latest_session(campaign_id)
    if latest is not None:
        texts.append(latest.summary or "")
        texts.append(latest.raw_log or "")

    stored_tokens: set[str] | None = None
    target = repo.get_session(campaign_id, session_num)
    if target is not None:
        stored_text = "\n".join([target.summary or "", target.raw_log or ""])
        stored_tokens = _significant_tokens(stored_text)
        texts.append(stored_text)

    corpus: set[str] = set()
    for text in texts:
        corpus |= _significant_tokens(text)

    has_any_state = bool(names or corpus)
    return names, corpus, stored_tokens, has_any_state


def validate_session_provenance(
    repo: "CampaignRepository",
    campaign_id: int,
    session_num: int,
    session_log: str,
) -> None:
    """Reject a process_session call whose provenance does not check out.

    Raises SessionProvenanceError on the first failing rule. Returns None
    when the call may proceed. Performs no writes of any kind.
    """
    if isinstance(campaign_id, bool) or not isinstance(campaign_id, int) or campaign_id < 1:
        raise SessionProvenanceError("campaign_id must be an integer >= 1")
    if isinstance(session_num, bool) or not isinstance(session_num, int) or session_num < 1:
        raise SessionProvenanceError("session_num must be an integer >= 1")
    if not isinstance(session_log, str) or not session_log.strip():
        raise SessionProvenanceError("session_log must be a non-empty string")

    if not repo.campaign_exists(campaign_id):
        raise SessionProvenanceError(
            f"unknown campaign {campaign_id}: no such campaign exists"
        )

    latest = repo.get_latest_session_num(campaign_id)
    allowed = {latest, latest + 1} if latest >= 1 else {1}
    if session_num not in allowed:
        raise SessionProvenanceError(
            f"session_num {session_num} is not the current ({latest}) or next "
            f"({latest + 1}) session for campaign {campaign_id}"
        )

    names, corpus, stored_tokens, has_any_state = _collect_anchors(
        repo, campaign_id, session_num
    )
    if not has_any_state:
        logger.warning(
            "process_session for campaign %s session %s has no recorded state "
            "to ground against; allowing first-session log",
            campaign_id,
            session_num,
        )
        return

    log_lower = session_log.lower()
    log_tokens = _significant_tokens(session_log)

    if stored_tokens is not None and log_tokens and log_tokens <= stored_tokens:
        return

    if any(name in log_lower for name in names):
        return

    if len(log_tokens & corpus) >= _MIN_TOKEN_OVERLAP:
        return

    raise SessionProvenanceError(
        "session_log does not match any recorded campaign state: it names no "
        "known NPC, location, item, quest, or party member and shares no "
        "distinctive wording with recorded events or session notes"
    )
