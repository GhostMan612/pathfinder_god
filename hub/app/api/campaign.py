# ============================================================
# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.
# ============================================================

"""
Campaign API â€” REST endpoints for campaign state, notes, and continuity.
"""
import asyncio
import json
import logging
from datetime import UTC, datetime
from typing import Any, Literal

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    HTTPException,
    Query,
    Request,
    Response,
    UploadFile,
)
from fastapi import Path as FastApiPath
from pydantic import BaseModel, Field

from app.agents.continuity import ContinuityAgent, ContinuityKeeper
from app.agents.encounter_state import EncounterStateError
from app.api.deps import get_repo
from app.api.security import (
    AuditLogger,
    get_client_ip,
    require_auth,
)
from app.api.uploads import read_upload_capped, request_content_length
from app.config import get_settings
from app.db.portability import (
    PortabilityError,
    _remap_id_list,
    _remap_json_text,
    export_campaign_db,
    export_character_db,
    import_campaign_db,
    import_character_db,
)
from app.db.repository import (
    NPC,
    CampaignNotFoundError,
    CampaignRepository,
    RevisionConflictError,
)
from app.llm.ollama_client import OllamaClient
from app.llm.orchestrator import LLMOrchestrator

logger = logging.getLogger(__name__)

audit_logger = AuditLogger()

router = APIRouter(prefix="/campaign", tags=["campaign"])


# ── Allow-listed read shapes (M6-API) ──────────────────────────────────
# GET /party used to return `repo.get_party()` dicts verbatim — a SELECT *
# row dump including the internal sync tokens idempotency_key /
# idempotency_hash — and GET /npcs dumped every dataclass field via
# `dict(npc.__dict__)`, including the internal location_id FK. These models
# are the only fields that reach the wire. `stats_json` is parsed to `stats`
# (the shape PartySyncRequest already sends); the raw JSON string and the
# sync tokens never leave the hub.


class PartyMemberResponse(BaseModel):
    """One party member as the spoke (and any client) is allowed to see."""

    id: int
    campaign_id: int
    uuid: str | None = None
    name: str
    player_name: str | None = None
    class_: str | None = Field(None, alias="class")
    level: int
    ancestry: str | None = None
    background: str | None = None
    stats: dict[str, Any] | None = None
    revision: int
    created_at: str
    updated_at: str
    model_config = {"populate_by_name": True}


def _party_member_response(row: dict) -> PartyMemberResponse:
    stats = row.get("stats_json")
    if isinstance(stats, str):
        try:
            stats = json.loads(stats)
        except (TypeError, ValueError):
            stats = None
    if not isinstance(stats, dict):
        stats = None
    return PartyMemberResponse(
        id=row["id"],
        campaign_id=row["campaign_id"],
        uuid=row.get("uuid"),
        name=row["name"],
        player_name=row.get("player_name"),
        class_=row.get("class"),
        level=row["level"] if row.get("level") is not None else 1,
        ancestry=row.get("ancestry"),
        background=row.get("background"),
        stats=stats,
        revision=row.get("revision") or 1,
        created_at=row.get("created_at") or "",
        updated_at=row.get("updated_at") or "",
    )


class NPCResponse(BaseModel):
    """One NPC as clients are allowed to see it.

    `location_id` is an internal FK and is deliberately absent; the old
    `dict(npc.__dict__)` dump exposed it (and emitted the dataclass field
    name `class_` instead of `class`).
    """

    id: int
    campaign_id: int
    name: str
    alias: str | None = None
    role: str
    level: int | None = None
    ancestry: str | None = None
    class_: str | None = Field(None, alias="class")
    disposition: str
    notes: str | None = None
    first_seen_session: int | None = None
    last_seen_session: int | None = None
    model_config = {"populate_by_name": True}


def _npc_response(npc: NPC) -> NPCResponse:
    return NPCResponse(
        id=npc.id,
        campaign_id=npc.campaign_id,
        name=npc.name,
        alias=npc.alias,
        role=npc.role,
        level=npc.level,
        ancestry=npc.ancestry,
        class_=npc.class_,
        disposition=npc.disposition,
        notes=npc.notes,
        first_seen_session=npc.first_seen_session,
        last_seen_session=npc.last_seen_session,
    )


class IdNameResponse(BaseModel):
    """Shared `{"id", "name"}` shape for POST /party and POST /npcs."""

    id: int
    name: str


class CampaignImportResponse(BaseModel):
    campaign_id: int
    name: str
    replaced: bool
    source_campaign_id: int


class CharacterImportResponse(BaseModel):
    campaign_id: int
    name: str
    party_member_id: int
    combatant_id: int | None = None
    npc_id: int | None = None
    source_campaign: str | None = None


class CampaignNote(BaseModel):
    # Bounded: both fields are appended verbatim into sessions.raw_log and then
    # re-spliced into the GM system prompt, so an unbounded string grew the
    # database and the prompt without limit.
    prompt: str = Field(..., min_length=1, max_length=4000)
    response: str = Field(..., min_length=1, max_length=4000)


class CampaignStateResponse(BaseModel):
    # party is allow-listed (M6-API): the repo's raw get_party() dicts used
    # to flow straight through here, sync tokens included.
    party: list[PartyMemberResponse]
    notes: list[dict]


def _campaign_state_response(state: dict) -> CampaignStateResponse:
    """Map a `get_campaign_state()` dict onto the allow-listed shape."""
    return CampaignStateResponse(
        party=[
            _party_member_response(row) for row in state.get("party") or []
        ],
        notes=state.get("notes") or [],
    )


# Every party_members column except the sync tokens (WO-11).
_EXPORT_PARTY_MEMBER_COLUMNS = (
    "id, campaign_id, uuid, name, player_name, class, level, ancestry,"
    " background, stats_json, revision, created_at, updated_at"
)


class CampaignExport(BaseModel):
    """Complete campaign export for backup/transfer."""
    campaign: dict
    party: list[dict]
    npcs: list[dict]
    locations: list[dict]
    items: list[dict]
    quests: list[dict]
    sessions: list[dict]
    party_members: list[dict]
    notes: list[dict]
    decisions: list[dict]
    # Solo-play state (OD-A): the JSON export used to drop these six
    # tables, so a JSON restore lost the encounter, its events and edges,
    # the combatants, the turn history, and the solo loop state. They are
    # exported verbatim (source ids intact) and remapped on import.
    encounters: list[dict]
    campaign_events: list[dict]
    location_edges: list[dict]
    combatants: list[dict]
    campaign_turns: list[dict]
    solo_state: list[dict]
    exported_at: str
    version: str


class CampaignImport(BaseModel):
    # Every list is capped. These were `list[dict] | None` with no bound, and
    # the import handler iterates them one row at a time, each opening its own
    # sqlite connection and INSERT, so a single request could drive hundreds of
    # thousands of round-trips against the campaign DB.
    campaign: dict | None = None
    party: list[dict] | None = Field(default=None, max_length=500)
    npcs: list[dict] | None = Field(default=None, max_length=500)
    locations: list[dict] | None = Field(default=None, max_length=500)
    items: list[dict] | None = Field(default=None, max_length=500)
    quests: list[dict] | None = Field(default=None, max_length=500)
    party_members: list[dict] | None = Field(default=None, max_length=500)
    sessions: list[dict] | None = Field(default=None, max_length=500)
    notes: list[dict] | None = Field(default=None, max_length=500)
    decisions: list[dict] | None = Field(default=None, max_length=500)
    # Solo-play state (OD-A). None = absent from the payload (old exports);
    # present-but-empty = the source had no rows. Same 500-row cap as the
    # other tables; campaigns past it should use the .db export instead.
    encounters: list[dict] | None = Field(default=None, max_length=500)
    campaign_events: list[dict] | None = Field(default=None, max_length=500)
    location_edges: list[dict] | None = Field(default=None, max_length=500)
    combatants: list[dict] | None = Field(default=None, max_length=500)
    campaign_turns: list[dict] | None = Field(default=None, max_length=500)
    solo_state: list[dict] | None = Field(default=None, max_length=500)
    replace_existing: bool = True


class SummarizeSessionRequest(BaseModel):
    # Bounded: unbounded `events` was sent straight to Ollama, so one request
    # could occupy the CPU-only box with an arbitrarily large body.
    events: list[str] = Field(default_factory=list, max_length=500)
    campaign_name: str = Field(default="Untitled Campaign", max_length=200)


class SummarizeSessionResponse(BaseModel):
    summary: str
    event_count: int


class CampaignSummary(BaseModel):
    id: int
    name: str
    edition: str
    summary: str | None = None
    created_at: str
    updated_at: str


@router.get("/list", response_model=list[CampaignSummary])
async def list_campaigns(
    repo: CampaignRepository = Depends(get_repo),
    user: dict = Depends(require_auth),
) -> list[dict]:
    return repo.list_campaigns()


@router.get("", response_model=CampaignStateResponse)
async def get_campaign(
    campaign_id: int = Query(1, ge=1, le=2147483647),
    repo: CampaignRepository = Depends(get_repo),
    user: dict = Depends(require_auth),
    request: Request = None,
) -> CampaignStateResponse:
    """Get current campaign state (party + session notes)."""
    audit_logger.log_data_access(
        user_id=user.get("sub", "unknown"),
        resource="campaign",
        action="read",
        ip=get_client_ip(request) if request else "unknown"
    )
    state = repo.get_campaign_state(campaign_id)
    return _campaign_state_response(state)


@router.post("/note", response_model=CampaignStateResponse)
async def add_campaign_note(
    note: CampaignNote,
    background_tasks: BackgroundTasks,
    campaign_id: int = Query(1, ge=1, le=2147483647),
    repo: CampaignRepository = Depends(get_repo),
    user: dict = Depends(require_auth),
    request: Request = None,
) -> CampaignStateResponse:
    """
    Add a note to the campaign log.
    Triggers Continuity Keeper in background to extract entities and summarize.
    """
    audit_logger.log_data_access(
        user_id=user.get("sub", "unknown"),
        resource="campaign_note",
        action="create",
        ip=get_client_ip(request) if request else "unknown"
    )
    
    session_num = repo.get_latest_session_num(campaign_id) + 1

    repo.add_session_note(campaign_id, session_num, note.prompt, note.response)

    orchestrator = LLMOrchestrator(repo)
    continuity_keeper = ContinuityKeeper(repo, orchestrator)
    async def _safe_process():
        try:
            await continuity_keeper.process_session(campaign_id, session_num, note.prompt + "\n" + note.response)
        except Exception as e:
            logger.warning(f"Continuity processing failed: {e}")
        finally:
            await orchestrator.close()
    background_tasks.add_task(_safe_process)

    state = repo.get_campaign_state(campaign_id)
    return _campaign_state_response(state)


@router.post("/reset", response_model=CampaignStateResponse)
async def reset_campaign(
    campaign_id: int = Query(1, ge=1, le=2147483647),
    repo: CampaignRepository = Depends(get_repo),
    user: dict = Depends(require_auth),
    request: Request = None,
) -> CampaignStateResponse:
    """Reset campaign to empty state."""
    audit_logger.log_admin_action(
        admin_id=user.get("sub", "unknown"),
        action="reset_campaign",
        target=f"campaign_{campaign_id}",
        ip=get_client_ip(request)
    )
    repo.reset_campaign(campaign_id)
    repo.get_or_create_campaign(campaign_id)
    state = repo.get_campaign_state(campaign_id)
    return _campaign_state_response(state)


@router.post("/summarize-session", response_model=SummarizeSessionResponse)
async def summarize_session(
    request: SummarizeSessionRequest,
    repo: CampaignRepository = Depends(get_repo),
    user: dict = Depends(require_auth),
) -> SummarizeSessionResponse:
    """Turn raw session events into an atmospheric journal entry."""
    clean = [e.strip() for e in request.events if e and e.strip()]
    if not clean:
        raise HTTPException(status_code=400, detail="No events to summarize")
    settings = get_settings()
    llm = OllamaClient(settings.ollama_host)
    agent = ContinuityAgent(llm)
    try:
        journal = await agent.summarize_session(clean, request.campaign_name)
    except RuntimeError:
        # Logged, not returned: the RuntimeError text can name model internals.
        logger.exception("session summarization failed")
        raise HTTPException(status_code=503, detail="An internal error occurred.")
    finally:
        await llm.close()
    return SummarizeSessionResponse(summary=journal.summary, event_count=journal.event_count)


@router.get("/export", response_model=CampaignExport, tags=["campaign", "export"])
async def export_campaign(
    campaign_id: int = Query(1, ge=1, le=2147483647),
    repo: CampaignRepository = Depends(get_repo),
    user: dict = Depends(require_auth),
    request: Request = None,
) -> CampaignExport:
    """Export complete campaign data for backup or transfer."""
    audit_logger.log_data_access(
        user_id=user.get("sub", "unknown"),
        resource="campaign",
        action="export",
        ip=get_client_ip(request)
    )

    # OD-D: an export must not create the campaign it is asked for. The old
    # get_or_create_campaign call INSERTed an empty "Campaign {id}" row for
    # any unknown id and returned 200, so a typo silently created a campaign.
    # Unknown ids are 404 now, like /export-db (PortabilityError -> 404) and
    # the graph endpoints ("no campaign {id}").
    if not repo.campaign_exists(campaign_id):
        raise HTTPException(status_code=404, detail=f"no campaign {campaign_id}")

    campaign = repo.get_or_create_campaign(campaign_id)
    party = repo.get_party(campaign_id)
    npcs = repo.get_npcs(campaign_id)
    locations = repo.get_locations(campaign_id)
    
    with repo._conn() as conn:
        items = [dict(r) for r in conn.execute("SELECT * FROM items WHERE campaign_id = ?", (campaign_id,)).fetchall()]
        quests = [dict(r) for r in conn.execute("SELECT * FROM quests WHERE campaign_id = ?", (campaign_id,)).fetchall()]
        sessions = [dict(r) for r in conn.execute("SELECT * FROM sessions WHERE campaign_id = ? ORDER BY session_num", (campaign_id,)).fetchall()]
        # WO-11: allow-listed columns. SELECT * also dumped the internal
        # sync tokens idempotency_key / idempotency_hash. Import ignores
        # party_members, so older exports that carry them still import.
        party_members = [dict(r) for r in conn.execute(f"SELECT {_EXPORT_PARTY_MEMBER_COLUMNS} FROM party_members WHERE campaign_id = ?", (campaign_id,)).fetchall()]
        notes = [dict(r) for r in conn.execute("SELECT * FROM session_notes WHERE campaign_id = ? ORDER BY created_at DESC", (campaign_id,)).fetchall()]
        decisions = [dict(r) for r in conn.execute("SELECT * FROM player_decisions WHERE campaign_id = ? ORDER BY created_at DESC", (campaign_id,)).fetchall()]
        # Solo-play state (OD-A): the JSON export used to drop these six
        # tables, so a JSON restore lost the encounter, its events and
        # edges, the combatants, the turn history, and the solo loop state.
        encounters = [dict(r) for r in conn.execute("SELECT * FROM encounters WHERE campaign_id = ? ORDER BY id", (campaign_id,)).fetchall()]
        campaign_events = [dict(r) for r in conn.execute("SELECT * FROM campaign_events WHERE campaign_id = ? ORDER BY tick, id", (campaign_id,)).fetchall()]
        location_edges = [dict(r) for r in conn.execute("SELECT * FROM location_edges WHERE campaign_id = ? ORDER BY id", (campaign_id,)).fetchall()]
        combatants = [dict(r) for r in conn.execute("SELECT * FROM combatants WHERE campaign_id = ? ORDER BY id", (campaign_id,)).fetchall()]
        campaign_turns = [dict(r) for r in conn.execute("SELECT * FROM campaign_turns WHERE campaign_id = ? ORDER BY turn_num, id", (campaign_id,)).fetchall()]
        solo_state = [dict(r) for r in conn.execute("SELECT * FROM solo_state WHERE campaign_id = ?", (campaign_id,)).fetchall()]
    
    export = CampaignExport(
        campaign=dict(campaign.__dict__) if campaign else {},
        party=party,
        npcs=[dict(npc.__dict__) for npc in npcs],
        locations=[dict(loc.__dict__) for loc in locations],
        items=items,
        quests=quests,
        sessions=sessions,
        party_members=party_members,
        notes=notes,
        decisions=decisions,
        encounters=encounters,
        campaign_events=campaign_events,
        location_edges=location_edges,
        combatants=combatants,
        campaign_turns=campaign_turns,
        solo_state=solo_state,
        exported_at=datetime.now(UTC).isoformat(),
        version="1.0",
    )
    
    audit_logger.log_data_access(
        user_id=user.get("sub", "unknown"),
        resource="campaign",
        action="export",
        ip=get_client_ip(request)
    )
    
    return export


@router.post("/import", response_model=CampaignStateResponse, tags=["campaign", "import"])
async def import_campaign(
    import_data: CampaignImport,
    campaign_id: int = Query(1, ge=1, le=2147483647),
    repo: CampaignRepository = Depends(get_repo),
    user: dict = Depends(require_auth),
    request: Request = None,
) -> CampaignStateResponse:
    """Import campaign data from backup. Use replace_existing=true to overwrite."""
    audit_logger.log_data_access(
        user_id=user.get("sub", "unknown"),
        resource="campaign",
        action="import",
        ip=get_client_ip(request)
    )
    
    if import_data.campaign:
        repo.get_or_create_campaign(campaign_id)
        if import_data.replace_existing:
            with repo._conn() as conn:
                # campaigns.name and .edition are NOT NULL, so a partial
                # campaign payload used to raise IntegrityError -> 500.
                conn.execute(
                    "UPDATE campaigns SET name=?, edition=? WHERE id=?",
                    (
                        import_data.campaign.get("name") or f"Campaign {campaign_id}",
                        import_data.campaign.get("edition") or "2e",
                        campaign_id,
                    ),
                )

    # Every block below used to splat the raw row with **row. export_campaign
    # emits SELECT *-shaped dicts carrying id, campaign_id, created_at,
    # updated_at and DB column names (class, type, stats_json, traits_json),
    # while the repository signatures want class_, type_, stats, traits. The
    # first campaign_id collision alone was
    #   TypeError: upsert_party_member() got multiple values for 'campaign_id'
    # so /campaign/import could not import its own export - backup/restore was
    # 100% broken. Fields are now whitelisted and renamed explicitly.
    def _json_list(value) -> list:
        if isinstance(value, str):
            try:
                return json.loads(value)
            except (TypeError, ValueError):
                return []
        return value or []

    def _safe_int(value, default, *, field: str = "value"):
        """int() that reports a 400 instead of raising an unhandled 500.

        Imported payloads are arbitrary nested JSON, so `int(x)` on a string
        like "high" or a dict used to raise ValueError/TypeError straight out
        of the handler and surface as a 500 with a traceback.
        """
        if value is None or value == "":
            return default
        try:
            return int(value)
        except (TypeError, ValueError):
            raise HTTPException(
                status_code=400,
                detail=f"Invalid integer for {field}: {value!r}",
            ) from None

    if import_data.party:
        if import_data.replace_existing:
            with repo._conn() as conn:
                conn.execute("DELETE FROM party_members WHERE campaign_id = ?", (campaign_id,))
        # One connection for the whole party (was one per member).
        repo.upsert_party_batch(
            campaign_id,
            [
                {
                    "name": member.get("name"),
                    "player_name": member.get("player_name"),
                    "class_": member.get("class_", member.get("class")),
                    "level": _safe_int(member.get("level"), 1, field="party.level"),
                    "ancestry": member.get("ancestry"),
                    "background": member.get("background"),
                    "stats": _json_list(member.get("stats", member.get("stats_json"))) or None,
                }
                for member in import_data.party
            ],
        )

    if import_data.npcs and import_data.replace_existing:
        with repo._conn() as conn:
            conn.execute("DELETE FROM npcs WHERE campaign_id = ?", (campaign_id,))

    if import_data.locations and import_data.replace_existing:
        with repo._conn() as conn:
            conn.execute("DELETE FROM locations WHERE campaign_id = ?", (campaign_id,))

    if import_data.items and import_data.replace_existing:
        with repo._conn() as conn:
            conn.execute("DELETE FROM items WHERE campaign_id = ?", (campaign_id,))

    if import_data.quests and import_data.replace_existing:
        with repo._conn() as conn:
            conn.execute("DELETE FROM quests WHERE campaign_id = ?", (campaign_id,))

    # One connection, one commit for the whole entity set (O2). Previously each
    # entity opened its own sqlite connection - roughly 50 for a typical
    # extraction - and each also ran its own _ensure_campaign INSERT.
    if import_data.npcs or import_data.locations or import_data.items or import_data.quests:
        repo.upsert_entities_batch(
            campaign_id,
            npcs=[
                {
                    "name": npc.get("name"),
                    "alias": npc.get("alias"),
                    "role": npc.get("role"),
                    "level": _safe_int(npc.get("level"), None, field="npcs.level"),
                    "ancestry": npc.get("ancestry"),
                    "class_": npc.get("class_", npc.get("class")),
                    "disposition": npc.get("disposition"),
                    "notes": npc.get("notes"),
                }
                for npc in (import_data.npcs or [])
            ],
            locations=[
                {
                    "name": loc.get("name"),
                    "type": loc.get("type") or loc.get("type_"),
                    "parent_name": loc.get("parent_name"),
                    "description": loc.get("description"),
                }
                for loc in (import_data.locations or [])
            ],
            items=[
                {
                    "name": item.get("name"),
                    "type": item.get("type") or item.get("type_"),
                    "level": _safe_int(item.get("level"), None, field="items.level"),
                    "traits": _json_list(item.get("traits", item.get("traits_json"))),
                    "holder_name": item.get("holder_name"),
                    "location_name": item.get("location_name"),
                    "notes": item.get("notes"),
                }
                for item in (import_data.items or [])
            ],
            quests=[
                {
                    "name": quest.get("name"),
                    "status": quest.get("status"),
                    "giver_name": quest.get("giver_name"),
                    "description": quest.get("description"),
                    "objectives": _json_list(
                        quest.get("objectives", quest.get("objectives_json"))
                    ),
                    "rewards": _json_list(quest.get("rewards", quest.get("rewards_json"))),
                }
                for quest in (import_data.quests or [])
            ],
        )

    # party_members is deliberately NOT handled here: it targets the same table as
    # `party` (get_party() and SELECT * FROM party_members are the same rows).
    # With replace_existing the second DELETE wiped what the first block had
    # just inserted, so a payload where the two differed lost the party silently.

    # Solo-play tables (OD-A): encounters, campaign_events, location_edges,
    # combatants, campaign_turns, solo_state. The JSON export used to drop
    # them, so a JSON restore lost the encounter, its events and edges, the
    # combatants, the turn history, and the solo loop state. Rows carry
    # source ids, so every cross-reference is remapped to fresh target ids
    # with the same helpers the .db import uses (portability._remap_*).
    # Combatants and encounters are inserted fresh and mapped by returned
    # id; the entity maps are built below by matching exported rows
    # (source id + name) against the target rows (name + new id).
    # In merge mode the unique-constrained tables use INSERT OR IGNORE and
    if (
        import_data.encounters is not None
        or import_data.campaign_events is not None
        or import_data.location_edges is not None
        or import_data.combatants is not None
        or import_data.campaign_turns is not None
        or import_data.solo_state is not None
    ):
        with repo._conn() as conn:
            if import_data.replace_existing:
                # Events first: they reference encounters (SET NULL) and
                # locations; edges cascade off locations.
                conn.execute("DELETE FROM campaign_events WHERE campaign_id = ?", (campaign_id,))
                conn.execute("DELETE FROM location_edges WHERE campaign_id = ?", (campaign_id,))
                conn.execute("DELETE FROM encounters WHERE campaign_id = ?", (campaign_id,))
                conn.execute("DELETE FROM combatants WHERE campaign_id = ?", (campaign_id,))
                conn.execute("DELETE FROM campaign_turns WHERE campaign_id = ?", (campaign_id,))
                conn.execute("DELETE FROM solo_state WHERE campaign_id = ?", (campaign_id,))

            def _choice(value: Any, allowed: tuple[str, ...], default: str, *, field: str) -> str:
                if value is None or value == "":
                    return default
                if value not in allowed:
                    raise HTTPException(status_code=400, detail=f"Invalid {field}: {value!r}")
                return str(value)

            def _json_text(value: Any, default: str) -> str:
                if value is None:
                    return default
                if isinstance(value, str):
                    return value
                return json.dumps(value)

            # Entities above were upserted by NAME (UNIQUE(campaign_id,
            # name)), so the old→new id map for each entity table is built
            # by matching the exported rows (source id + name) against the
            # target rows (name + new id). _remap_json_text expects
            # old-id keys, the same shape the .db import builds.
            def _old_to_new(
                rows: list[dict] | None, by_name: dict[str, int], *, field: str
            ) -> dict[int, int]:
                mapped: dict[int, int] = {}
                for row in rows or []:
                    old_id = row.get("id")
                    new_id = by_name.get(row.get("name"))
                    if old_id is not None and new_id is not None:
                        mapped[_safe_int(old_id, 0, field=field)] = new_id
                return mapped

            location_names = {
                row["name"]: row["id"]
                for row in conn.execute(
                    "SELECT id, name FROM locations WHERE campaign_id = ?",
                    (campaign_id,),
                ).fetchall()
            }
            npc_names = {
                row["name"]: row["id"]
                for row in conn.execute(
                    "SELECT id, name FROM npcs WHERE campaign_id = ?",
                    (campaign_id,),
                ).fetchall()
            }
            item_names = {
                row["name"]: row["id"]
                for row in conn.execute(
                    "SELECT id, name FROM items WHERE campaign_id = ?",
                    (campaign_id,),
                ).fetchall()
            }
            maps: dict[str, dict[int, int]] = {
                "locations": _old_to_new(import_data.locations, location_names, field="locations.id"),
                "npcs": _old_to_new(import_data.npcs, npc_names, field="npcs.id"),
                "items": _old_to_new(import_data.items, item_names, field="items.id"),
                "combatants": {},
                "encounters": {},
            }

            def _mapped(table: str, value: Any, *, field: str) -> int | None:
                if value is None:
                    return None
                return maps[table].get(_safe_int(value, 0, field=field))

            # Combatants first: encounters/events reference them inside
            # state_json/data_json.
            for combatant in import_data.combatants or []:
                cur = conn.execute(
                    """INSERT INTO combatants
                        (campaign_id, name, kind, hp, max_hp, temp_hp, ac,
                         initiative, conditions_json, is_active, turn_order)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        campaign_id,
                        str(combatant.get("name") or "Unknown"),
                        _choice(combatant.get("kind"), ("hero", "npc", "monster"), "monster", field="combatants.kind"),
                        _safe_int(combatant.get("hp"), 1, field="combatants.hp"),
                        _safe_int(combatant.get("max_hp"), 1, field="combatants.max_hp"),
                        _safe_int(combatant.get("temp_hp"), 0, field="combatants.temp_hp"),
                        _safe_int(combatant.get("ac"), 10, field="combatants.ac"),
                        _safe_int(combatant.get("initiative"), 0, field="combatants.initiative"),
                        json.dumps(_json_list(combatant.get("conditions", combatant.get("conditions_json")))),
                        1 if combatant.get("is_active", 1) else 0,
                        _safe_int(combatant.get("turn_order"), 0, field="combatants.turn_order"),
                    ),
                )
                old_id = combatant.get("id")
                if old_id is not None:
                    maps["combatants"][_safe_int(old_id, 0, field="combatants.id")] = cur.lastrowid

            for encounter in import_data.encounters or []:
                cur = conn.execute(
                    """INSERT OR IGNORE INTO encounters
                        (campaign_id, location_id, kind, status, summary,
                         state_json, seed, resolved_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        campaign_id,
                        _mapped("locations", encounter.get("location_id"), field="encounters.location_id"),
                        _choice(encounter.get("kind"), ("battle", "loot", "door", "trap", "npc"), "npc", field="encounters.kind"),
                        _choice(encounter.get("status"), ("pending", "active", "resolved", "failed", "abandoned"), "pending", field="encounters.status"),
                        str(encounter.get("summary") or ""),
                        _remap_json_text(encounter.get("state_json"), maps),
                        encounter.get("seed"),
                        encounter.get("resolved_at"),
                    ),
                )
                old_id = encounter.get("id")
                if old_id is not None and cur.rowcount == 1:
                    maps["encounters"][_safe_int(old_id, 0, field="encounters.id")] = cur.lastrowid

            for edge in import_data.location_edges or []:
                from_id = _mapped("locations", edge.get("from_location_id"), field="location_edges.from_location_id")
                to_id = _mapped("locations", edge.get("to_location_id"), field="location_edges.to_location_id")
                if from_id is None or to_id is None or from_id == to_id:
                    continue
                conn.execute(
                    """INSERT OR IGNORE INTO location_edges
                        (campaign_id, from_location_id, to_location_id, kind,
                         label, travel_ticks, description, state_json)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        campaign_id,
                        from_id,
                        to_id,
                        _choice(edge.get("kind"), ("road", "trail", "door", "stairs", "portal", "other"), "trail", field="location_edges.kind"),
                        str(edge.get("label") or ""),
                        max(1, _safe_int(edge.get("travel_ticks"), 1, field="location_edges.travel_ticks")),
                        str(edge.get("description") or ""),
                        _json_text(edge.get("state_json"), "{}"),
                    ),
                )

            for event in import_data.campaign_events or []:
                conn.execute(
                    """INSERT INTO campaign_events
                        (campaign_id, tick, kind, summary, location_id,
                         encounter_id, data_json)
                       VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    (
                        campaign_id,
                        max(0, _safe_int(event.get("tick"), 0, field="campaign_events.tick")),
                        str(event.get("kind") or "event"),
                        str(event.get("summary") or ""),
                        _mapped("locations", event.get("location_id"), field="campaign_events.location_id"),
                        _mapped("encounters", event.get("encounter_id"), field="campaign_events.encounter_id"),
                        _remap_json_text(event.get("data_json"), maps),
                    ),
                )

            for turn in import_data.campaign_turns or []:
                conn.execute(
                    """INSERT OR IGNORE INTO campaign_turns
                        (campaign_id, turn_num, actor, action, narration,
                         outcome_json, dice_json)
                       VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    (
                        campaign_id,
                        _safe_int(turn.get("turn_num"), 1, field="campaign_turns.turn_num"),
                        str(turn.get("actor") or "player"),
                        str(turn.get("action") or ""),
                        str(turn.get("narration") or ""),
                        _json_text(turn.get("outcome", turn.get("outcome_json")), "{}"),
                        _json_text(turn.get("dice", turn.get("dice_json")), "[]"),
                    ),
                )

            for state in import_data.solo_state or []:
                # One row per campaign; merge mode keeps the target's
                # existing state instead of clobbering it.
                if not import_data.replace_existing:
                    exists = conn.execute(
                        "SELECT 1 FROM solo_state WHERE campaign_id = ?",
                        (campaign_id,),
                    ).fetchone()
                    if exists:
                        continue
                conn.execute(
                    """INSERT INTO solo_state
                        (campaign_id, phase, round_num, current_location_id,
                         active_combatant_id, turn_order_json, next_turn_num,
                         world_tick)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        campaign_id,
                        _choice(state.get("phase"), ("exploration", "combat", "downtime"), "exploration", field="solo_state.phase"),
                        max(1, _safe_int(state.get("round_num"), 1, field="solo_state.round_num")),
                        _mapped("locations", state.get("current_location_id"), field="solo_state.current_location_id"),
                        _mapped("combatants", state.get("active_combatant_id"), field="solo_state.active_combatant_id"),
                        _remap_id_list(_json_text(state.get("turn_order", state.get("turn_order_json")), "[]"), maps["combatants"]),
                        max(1, _safe_int(state.get("next_turn_num"), 1, field="solo_state.next_turn_num")),
                        max(0, _safe_int(state.get("world_tick"), 0, field="solo_state.world_tick")),
                    ),
                )

    if import_data.sessions:
        if import_data.replace_existing:
            with repo._conn() as conn:
                conn.execute("DELETE FROM sessions WHERE campaign_id = ?", (campaign_id,))
        # One connection for the whole history. The sessions_fts triggers fire
        # per row inside the shared transaction, so imported sessions are
        # searchable immediately via search_sessions.
        repo.insert_sessions_batch(
            campaign_id,
            [
                {
                    "session_num": _safe_int(
                        session.get("session_num"), 1, field="sessions.session_num"
                    ),
                    "summary": session.get("summary", ""),
                    "facts": _json_list(session.get("facts", session.get("facts_json", []))),
                    "raw_log": session.get("raw_log", ""),
                }
                for session in import_data.sessions
            ],
        )

    if import_data.notes:
        if import_data.replace_existing:
            with repo._conn() as conn:
                conn.execute("DELETE FROM session_notes WHERE campaign_id = ?", (campaign_id,))
        # Bulk insert in one transaction. This loop previously opened a whole
        # sqlite connection - connect, PRAGMA, insert, commit, close - for every
        # single note, so restoring a large campaign cost one connection per row.
        note_rows = [
            (
                _safe_int(note.get("session_num"), 1, field="notes.session_num"),
                str(note.get("note_type") or "gm"),
                str(note.get("content") or ""),
            )
            for note in import_data.notes
        ]
        repo.insert_session_notes(campaign_id, note_rows)

    if import_data.decisions:
        if import_data.replace_existing:
            with repo._conn() as conn:
                conn.execute("DELETE FROM player_decisions WHERE campaign_id = ?", (campaign_id,))
        for decision in import_data.decisions:
            repo.add_decision(
                campaign_id=campaign_id,
                session_num=int(decision.get("session_num", 1)),
                decision=decision.get("decision", ""),
                context=decision.get("context"),
                consequences=decision.get("consequences"),
                made_by=decision.get("made_by", "party"),
            )

    audit_logger.log_data_access(
        user_id=user.get("sub", "unknown"),
        resource="campaign",
        action="import",
        ip=get_client_ip(request)
    )
    
    state = repo.get_campaign_state(campaign_id)
    return _campaign_state_response(state)


@router.get("/backup", response_class=Response, tags=["campaign", "export"])
async def download_backup(
    campaign_id: int = Query(1, ge=1, le=2147483647),
    repo: CampaignRepository = Depends(get_repo),
    user: dict = Depends(require_auth),
    request: Request = None,
):
    """Download campaign backup as JSON file."""
    audit_logger.log_data_access(
        user_id=user.get("sub", "unknown"),
        resource="campaign",
        action="backup_download",
        ip=get_client_ip(request)
    )
    
    export = await export_campaign(campaign_id, repo, user, request)

    filename = f"pathfinder_campaign_{campaign_id}_{datetime.now(UTC).strftime('%Y%m%d_%H%M%S')}.json"

    # OD-D: a corrupt row (e.g. a BLOB where TEXT belongs) used to raise
    # TypeError out of json.dumps and surface as a 500 with a traceback.
    # The 404 above already covers the missing campaign; a payload that
    # cannot be serialized at all is a 503 with a clean detail.
    try:
        content = json.dumps(export.model_dump(), indent=2, ensure_ascii=False)
    except (TypeError, ValueError):
        logger.exception("campaign backup serialization failed")
        raise HTTPException(
            status_code=503, detail="Campaign export could not be serialized."
        ) from None

    return Response(
        content=content,
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'}
    )


@router.get("/export-db", response_class=Response, tags=["campaign", "export"])
async def export_campaign_database(
    campaign_id: int = Query(1, ge=1, le=2147483647),
    repo: CampaignRepository = Depends(get_repo),
    user: dict = Depends(require_auth),
    request: Request = None,
):
    """Download one campaign as a standalone SQLite file."""
    audit_logger.log_data_access(
        user_id=user.get("sub", "unknown"),
        resource="campaign_db",
        action="export",
        ip=get_client_ip(request) if request else "unknown",
    )
    try:
        payload = export_campaign_db(repo, campaign_id)
    except PortabilityError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    filename = (
        f"pathfinder_campaign_{campaign_id}_"
        f"{datetime.now(UTC).strftime('%Y%m%d_%H%M%S')}.db"
    )
    return Response(
        content=payload,
        media_type="application/x-sqlite3",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/import-db", tags=["campaign", "import"], response_model=CampaignImportResponse)
async def import_campaign_database(
    file: UploadFile = File(...),
    campaign_id: int = Query(1, ge=1, le=2147483647),
    replace_existing: bool = Query(False),
    repo: CampaignRepository = Depends(get_repo),
    user: dict = Depends(require_auth),
    request: Request = None,
) -> CampaignImportResponse:
    """Import a standalone campaign file as a new campaign or replacement."""
    audit_logger.log_data_access(
        user_id=user.get("sub", "unknown"),
        resource="campaign_db",
        action="import",
        ip=get_client_ip(request) if request else "unknown",
    )
    # WO-08 (audit M7): stream to $PFGOD_DATA_DIR/tmp with a cap instead of
    # reading the whole body into memory, and run the SQLite work (integrity
    # check + import) in a worker thread, off the event loop.
    temp_path = await read_upload_capped(
        file,
        get_settings().import_max_bytes,
        content_length=request_content_length(request),
    )
    try:
        result = await asyncio.to_thread(
            import_campaign_db,
            repo,
            str(temp_path),
            campaign_id=campaign_id,
            replace_existing=replace_existing,
        )
    except PortabilityError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        temp_path.unlink(missing_ok=True)
    return CampaignImportResponse(**result)


@router.get(
    "/{campaign_id}/characters/{name}/export-db",
    response_class=Response,
    tags=["campaign", "export"],
)
async def export_character_database(
    campaign_id: int,
    name: str,
    repo: CampaignRepository = Depends(get_repo),
    user: dict = Depends(require_auth),
    request: Request = None,
):
    """Download one hero as a standalone SQLite file."""
    audit_logger.log_data_access(
        user_id=user.get("sub", "unknown"),
        resource="character_db",
        action="export",
        ip=get_client_ip(request) if request else "unknown",
    )
    try:
        payload = export_character_db(repo, campaign_id, name)
    except PortabilityError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    safe = "".join(
        character if character.isalnum() or character in "-_" else "_"
        for character in name
    )
    return Response(
        content=payload,
        media_type="application/x-sqlite3",
        headers={
            "Content-Disposition": f'attachment; filename="character_{safe}.db"'
        },
    )


@router.post("/{campaign_id}/characters/import-db", tags=["campaign", "import"], response_model=CharacterImportResponse)
async def import_character_database(
    campaign_id: int,
    file: UploadFile = File(...),
    repo: CampaignRepository = Depends(get_repo),
    user: dict = Depends(require_auth),
    request: Request = None,
) -> CharacterImportResponse:
    """Add a hero from a character file; existing names are rejected."""
    audit_logger.log_data_access(
        user_id=user.get("sub", "unknown"),
        resource="character_db",
        action="import",
        ip=get_client_ip(request) if request else "unknown",
    )
    # Same cap and off-loop import as the campaign file (WO-08); this route
    # used to have no size limit at all.
    temp_path = await read_upload_capped(
        file,
        get_settings().import_max_bytes,
        content_length=request_content_length(request),
    )
    try:
        result = await asyncio.to_thread(
            import_character_db, repo, campaign_id, str(temp_path)
        )
    except PortabilityError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        temp_path.unlink(missing_ok=True)
    return CharacterImportResponse(**result)


class NPCRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    alias: str | None = Field(None, max_length=120)
    # schema.sql CHECKs restrict these to a fixed set. As free strings any other
    # value raised an unhandled sqlite3.IntegrityError -> 500, so
    # {"name":"X","role":"silly"} returned a server error instead of a 422.
    role: Literal["ally", "enemy", "neutral", "unknown"] = "unknown"
    level: int | None = Field(None, ge=0, le=30)
    ancestry: str | None = Field(None, max_length=60)
    class_: str | None = Field(None, alias="class", max_length=60)
    disposition: Literal["friendly", "hostile", "wary", "unknown"] = "unknown"
    notes: str | None = Field(None, max_length=4000)


@router.get("/npcs", response_model=list[NPCResponse])
async def list_npcs(
    campaign_id: int = Query(1, ge=1, le=2147483647),
    repo: CampaignRepository = Depends(get_repo),
    user: dict = Depends(require_auth),
) -> list[NPCResponse]:
    npcs = repo.get_npcs(campaign_id)
    return [_npc_response(npc) for npc in npcs]


@router.post("/npcs", response_model=IdNameResponse)
async def create_npc(
    npc: NPCRequest,
    campaign_id: int = Query(1, ge=1, le=2147483647),
    repo: CampaignRepository = Depends(get_repo),
    user: dict = Depends(require_auth),
) -> IdNameResponse:
    npc_id = repo.upsert_npc(
        campaign_id=campaign_id,
        name=npc.name,
        alias=npc.alias,
        role=npc.role,
        level=npc.level,
        ancestry=npc.ancestry,
        class_=npc.class_,
        disposition=npc.disposition,
        notes=npc.notes,
    )
    return IdNameResponse(id=npc_id, name=npc.name)


class PartyMemberRequest(BaseModel):
    # Mirrors NPCRequest. Previously every field here was a bare str/int, so a
    # 10MB "name" or a negative "level" went straight into party_members.
    name: str = Field(..., min_length=1, max_length=120)
    player_name: str | None = Field(None, max_length=120)
    class_: str | None = Field(None, alias="class", max_length=60)
    level: int = Field(1, ge=0, le=30)
    ancestry: str | None = Field(None, max_length=60)
    background: str | None = Field(None, max_length=120)
    stats: dict | None = None


class PartySyncRequest(BaseModel):
    uuid: str = Field(..., min_length=1, max_length=64)
    name: str = Field(..., min_length=1, max_length=120)
    player_name: str | None = Field(None, max_length=120)
    class_: str | None = Field(None, alias="class", max_length=60)
    level: int = Field(1, ge=1, le=20)
    ancestry: str | None = Field(None, max_length=60)
    background: str | None = Field(None, max_length=120)
    stats: dict | None = None
    expected_revision: int | None = Field(None, ge=0)
    idempotency_key: str | None = Field(None, max_length=64)
    model_config = {"populate_by_name": True}


class PartySyncResponse(BaseModel):
    id: int
    uuid: str
    name: str
    revision: int
    updated_at: str
    status: str = "synced"


def _handle_party_sync(
    campaign_id: int,
    member: PartySyncRequest,
    repo: CampaignRepository,
) -> PartySyncResponse:
    try:
        result = repo.sync_party_member(
            campaign_id=campaign_id,
            uuid=member.uuid,
            name=member.name,
            player_name=member.player_name,
            class_=member.class_,
            level=member.level,
            ancestry=member.ancestry,
            background=member.background,
            stats=member.stats,
            expected_revision=member.expected_revision,
            idempotency_key=member.idempotency_key,
        )
        return PartySyncResponse(**result)
    except CampaignNotFoundError as exc:
        raise HTTPException(
            status_code=404,
            detail={
                "error": "campaign_not_found",
                "message": str(exc),
                "campaign_id": exc.campaign_id,
            },
        )
    except RevisionConflictError as exc:
        raise HTTPException(
            status_code=409,
            detail={
                "error": exc.error_code,
                "message": str(exc),
                "current_revision": exc.current_revision,
                "expected_revision": exc.expected_revision,
                "server_character": exc.server_character,
            },
        )


@router.get("/party", response_model=list[PartyMemberResponse])
async def list_party(
    campaign_id: int = Query(1, ge=1, le=2147483647),
    repo: CampaignRepository = Depends(get_repo),
    user: dict = Depends(require_auth),
) -> list[PartyMemberResponse]:
    return [_party_member_response(row) for row in repo.get_party(campaign_id)]


@router.get("/{campaign_id}/party", response_model=list[PartyMemberResponse])
async def list_campaign_party(
    campaign_id: int = FastApiPath(..., ge=1, le=2147483647),
    repo: CampaignRepository = Depends(get_repo),
    user: dict = Depends(require_auth),
) -> list[PartyMemberResponse]:
    return [_party_member_response(row) for row in repo.get_party(campaign_id)]


@router.post("/party", response_model=IdNameResponse)
async def add_party_member(
    member: PartyMemberRequest,
    campaign_id: int = Query(1, ge=1, le=2147483647),
    repo: CampaignRepository = Depends(get_repo),
    user: dict = Depends(require_auth),
) -> IdNameResponse:
    member_id = repo.upsert_party_member(
        campaign_id=campaign_id,
        name=member.name,
        player_name=member.player_name,
        class_=member.class_,
        level=member.level,
        ancestry=member.ancestry,
        background=member.background,
        stats=member.stats,
    )
    return IdNameResponse(id=member_id, name=member.name)


@router.post("/{campaign_id}/party/sync", response_model=PartySyncResponse)
async def sync_campaign_party_member(
    member: PartySyncRequest,
    campaign_id: int = FastApiPath(..., ge=1, le=2147483647),
    repo: CampaignRepository = Depends(get_repo),
    user: dict = Depends(require_auth),
) -> PartySyncResponse:
    # WO-09: the repo work blocks on SQLite locks; keep it off the loop.
    return await asyncio.to_thread(_handle_party_sync, campaign_id, member, repo)


@router.post("/party/sync", response_model=PartySyncResponse)
async def sync_party_member_legacy(
    member: PartySyncRequest,
    campaign_id: int = Query(1, ge=1, le=2147483647),
    repo: CampaignRepository = Depends(get_repo),
    user: dict = Depends(require_auth),
) -> PartySyncResponse:
    # WO-09: the repo work blocks on SQLite locks; keep it off the loop.
    return await asyncio.to_thread(_handle_party_sync, campaign_id, member, repo)


# ──────────────────────────────────────────────────────────────
# Solo campaign loop — typed endpoints (all require_auth)
#
# These are the solo-play surface: create a campaign, take turns
# against the server-owned state machine, and open/close combat.
# The legacy routes above (GET /campaign, /note, /reset, /npcs, /party)
# are untouched and keep working.
# ──────────────────────────────────────────────────────────────

from app.agents.solo_loop import SoloLoop


class CreateCampaignRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    edition: Literal["1e", "2e"] = "2e"
    premise: str = Field(default="", max_length=4000)
    hero_prompt: str | None = Field(default=None, max_length=2000)


class CreateCampaignResponse(BaseModel):
    campaign_id: int
    name: str
    edition: str
    location: str | None = None
    quest: str | None = None
    hero: str | None = None
    opening_narration: str
    source: str = "fallback"


class TurnRequest(BaseModel):
    action: str = Field(..., min_length=1, max_length=4000)
    actor: str = Field(default="player", max_length=60)
    # Optional explicit seed: replaying a turn with the same seed
    # reproduces its dice exactly. Without it the seed is derived from
    # campaign:turn, which is equally reproducible.
    seed: int | None = Field(default=None, ge=0, le=2147483647)


class TurnResponse(BaseModel):
    campaign_id: int
    turn_num: int
    narration: str
    dice_rolls: list[dict] = []
    hp_changes: list[dict] = []
    conditions: list[dict] = []
    quest_updates: list[dict] = []
    location: str | None = None
    phase: str
    round: int
    active_combatant: str | None = None
    choices: list[str] = []
    encounter: dict | None = None
    seed: int
    source: str = "fallback"
    kind: str = "other"
    # "ollama" when the model narrated; "offline" means built-in text, so a
    # client can show that the GM is offline (WO-06).
    backend: str = "offline"


class CampaignEncounterResponse(BaseModel):
    id: int
    campaign_id: int
    kind: str
    status: str
    summary: str = ""
    state: dict = {}
    location_id: int | None = None
    seed: int | None = None
    resolved_at: str | None = None


class CampaignEncounterListResponse(BaseModel):
    campaign_id: int
    encounters: list[CampaignEncounterResponse] = []


class CampaignEncounterCreateRequest(BaseModel):
    kind: Literal["battle", "loot", "door", "trap", "npc"]
    status: Literal["pending", "active"] = "pending"
    summary: str = Field(default="", max_length=1000)
    state: dict = {}
    seed: int | None = Field(default=None, ge=0, le=2147483647)
    location_id: int | None = Field(default=None, ge=1)


class CampaignEncounterTransitionRequest(BaseModel):
    status: Literal["pending", "active", "resolved", "failed", "abandoned"]
    summary: str | None = Field(default=None, max_length=1000)
    state: dict | None = None
    # Trap-only carve-out: pending -> resolved/failed in one roll without
    # taking the campaign's active-encounter slot.
    instant: bool = False


class CampaignGraphNode(BaseModel):
    id: int
    name: str
    type: str
    parent_id: int | None = None
    description: str | None = None


class CampaignGraphEdge(BaseModel):
    id: int
    campaign_id: int
    from_location_id: int
    to_location_id: int
    kind: str
    label: str = ""
    travel_ticks: int = 1
    description: str | None = None
    state: dict = {}


class CampaignGraphResponse(BaseModel):
    campaign_id: int
    world_tick: int = 0
    current_location_id: int | None = None
    nodes: list[CampaignGraphNode] = []
    edges: list[CampaignGraphEdge] = []
    event_count: int = 0


class CampaignEdgeCreateRequest(BaseModel):
    from_location_id: int = Field(..., ge=1)
    to_location_id: int = Field(..., ge=1)
    kind: Literal["road", "trail", "door", "stairs", "portal", "other"] = "trail"
    label: str = Field(default="", max_length=200)
    travel_ticks: int = Field(default=1, ge=1, le=10_000)
    description: str | None = Field(default=None, max_length=1000)
    state: dict = {}
    bidirectional: bool = False


class CampaignEventResponse(BaseModel):
    id: int
    campaign_id: int
    tick: int
    kind: str
    summary: str = ""
    location_id: int | None = None
    encounter_id: int | None = None
    data: dict = {}
    created_at: str = ""


class CampaignEventListResponse(BaseModel):
    campaign_id: int
    world_tick: int = 0
    events: list[CampaignEventResponse] = []


class CampaignMoveRequest(BaseModel):
    location_id: int = Field(..., ge=1)
    summary: str = Field(default="", max_length=500)


class CampaignMoveResponse(BaseModel):
    campaign_id: int
    location: str
    location_id: int
    from_location_id: int | None = None
    tick: int
    edge: CampaignGraphEdge | None = None
    event: CampaignEventResponse


class SoloStateResponse(BaseModel):
    campaign_id: int
    name: str
    edition: str
    phase: str
    round: int
    world_tick: int = 0
    location: str | None = None
    location_id: int | None = None
    active_combatant_id: int | None = None
    active_encounter: CampaignEncounterResponse | None = None
    combatants: list[dict] = []
    quests: list[dict] = []
    recent_turns: list[dict] = []
    chronicle: str = ""


class CombatStartRequest(BaseModel):
    monster_names: list[str] | None = Field(default=None, max_length=20)
    theme: str | None = Field(default=None, max_length=200)
    threat: Literal["trivial", "low", "moderate", "severe", "extreme"] = "moderate"
    party_level: int = Field(default=1, ge=1, le=20)
    seed: int | None = Field(default=None, ge=0, le=2147483647)


class CombatStartResponse(BaseModel):
    campaign_id: int
    phase: str
    round: int
    combatants: list[dict] = []
    active_combatant: str | None = None
    encounter_id: int | None = None


class CombatEndTurnResponse(BaseModel):
    phase: str
    round: int
    active_combatant: str | None = None


def build_solo_loop(repo: CampaignRepository) -> SoloLoop:
    """Build a SoloLoop with its own LLM + orchestrator clients.

    Callers must `await loop.close()` in a finally block: the loop owns
    the httpx clients it creates.
    """
    settings = get_settings()
    llm = OllamaClient(settings.ollama_host)
    orchestrator = LLMOrchestrator(repo)
    return SoloLoop(repo, llm=llm, orchestrator=orchestrator)


@router.post("/create", response_model=CreateCampaignResponse)
async def create_solo_campaign(
    request: CreateCampaignRequest,
    repo: CampaignRepository = Depends(get_repo),
    user: dict = Depends(require_auth),
) -> CreateCampaignResponse:
    audit_logger.log_data_access(
        user_id=user.get("sub", "unknown"),
        resource="campaign",
        action="create",
        ip="unknown",
    )
    loop = build_solo_loop(repo)
    try:
        result = await loop.create_campaign(
            name=request.name,
            edition=request.edition,
            premise=request.premise,
            hero_prompt=request.hero_prompt,
        )
    finally:
        await loop.close()
    return CreateCampaignResponse(**result)


@router.post("/{campaign_id}/turn", response_model=TurnResponse)
async def solo_turn(
    campaign_id: int,
    request: TurnRequest,
    repo: CampaignRepository = Depends(get_repo),
    user: dict = Depends(require_auth),
) -> TurnResponse:
    loop = build_solo_loop(repo)
    try:
        result = await loop.take_turn(
            campaign_id, request.action, actor=request.actor, seed=request.seed
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    finally:
        await loop.close()
    return TurnResponse(**result.to_dict())


@router.get("/{campaign_id}/state", response_model=SoloStateResponse)
async def solo_state(
    campaign_id: int,
    repo: CampaignRepository = Depends(get_repo),
    user: dict = Depends(require_auth),
) -> SoloStateResponse:
    loop = SoloLoop(repo)
    try:
        return SoloStateResponse(**loop.get_state(campaign_id))
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/{campaign_id}/graph", response_model=CampaignGraphResponse)
async def campaign_graph(
    campaign_id: int,
    repo: CampaignRepository = Depends(get_repo),
    user: dict = Depends(require_auth),
) -> CampaignGraphResponse:
    """Return the breadcrumb graph: location nodes, travel edges, and clock."""
    if not repo.campaign_exists(campaign_id):
        raise HTTPException(status_code=404, detail=f"no campaign {campaign_id}")
    state = repo.ensure_solo_state(campaign_id)
    return CampaignGraphResponse(
        campaign_id=campaign_id,
        world_tick=state.world_tick,
        current_location_id=state.current_location_id,
        nodes=[
            CampaignGraphNode(
                id=location.id,
                name=location.name,
                type=location.type,
                parent_id=location.parent_id,
                description=location.description,
            )
            for location in repo.get_locations(campaign_id)
        ],
        edges=[
            CampaignGraphEdge(**edge.to_dict())
            for edge in repo.get_location_edges(campaign_id)
        ],
        event_count=repo.count_events(campaign_id),
    )


@router.post("/{campaign_id}/graph/edges", response_model=CampaignGraphEdge)
async def campaign_graph_edge(
    campaign_id: int,
    request: CampaignEdgeCreateRequest,
    repo: CampaignRepository = Depends(get_repo),
    user: dict = Depends(require_auth),
) -> CampaignGraphEdge:
    """Create or update a travel edge between two known locations."""
    if not repo.campaign_exists(campaign_id):
        raise HTTPException(status_code=404, detail=f"no campaign {campaign_id}")
    for location_id in (request.from_location_id, request.to_location_id):
        if repo.get_location(campaign_id, location_id) is None:
            raise HTTPException(
                status_code=404,
                detail=f"no location {location_id} in campaign {campaign_id}",
            )
    try:
        edge = repo.upsert_location_edge(
            campaign_id,
            request.from_location_id,
            request.to_location_id,
            kind=request.kind,
            label=request.label,
            travel_ticks=request.travel_ticks,
            description=request.description,
            state=request.state,
            bidirectional=request.bidirectional,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return CampaignGraphEdge(**edge.to_dict())


@router.post("/{campaign_id}/move", response_model=CampaignMoveResponse)
async def campaign_move(
    campaign_id: int,
    request: CampaignMoveRequest,
    repo: CampaignRepository = Depends(get_repo),
    user: dict = Depends(require_auth),
) -> CampaignMoveResponse:
    """Move the party to a location, advancing the world clock and event log."""
    if not repo.campaign_exists(campaign_id):
        raise HTTPException(status_code=404, detail=f"no campaign {campaign_id}")
    if repo.get_location(campaign_id, request.location_id) is None:
        raise HTTPException(
            status_code=404,
            detail=f"no location {request.location_id} in campaign {campaign_id}",
        )
    try:
        movement = repo.move_to_location(
            campaign_id, request.location_id, summary=request.summary
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    edge = movement["edge"]
    return CampaignMoveResponse(
        campaign_id=campaign_id,
        location=movement["location"],
        location_id=movement["location_id"],
        from_location_id=movement["from_location_id"],
        tick=movement["tick"],
        edge=CampaignGraphEdge(**edge.to_dict()) if edge is not None else None,
        event=CampaignEventResponse(**movement["event"].to_dict()),
    )


@router.get("/{campaign_id}/events", response_model=CampaignEventListResponse)
async def campaign_events(
    campaign_id: int,
    limit: int = Query(50, ge=1, le=200),
    since_tick: int | None = Query(default=None, ge=0),
    location_id: int | None = Query(default=None, ge=1),
    encounter_id: int | None = Query(default=None, ge=1),
    kind: str | None = Query(default=None, max_length=80),
    repo: CampaignRepository = Depends(get_repo),
    user: dict = Depends(require_auth),
) -> CampaignEventListResponse:
    """Return the campaign's breadcrumb trail, oldest event first."""
    if not repo.campaign_exists(campaign_id):
        raise HTTPException(status_code=404, detail=f"no campaign {campaign_id}")
    state = repo.ensure_solo_state(campaign_id)
    return CampaignEventListResponse(
        campaign_id=campaign_id,
        world_tick=state.world_tick,
        events=[
            CampaignEventResponse(**event.to_dict())
            for event in repo.list_events(
                campaign_id,
                limit=limit,
                since_tick=since_tick,
                location_id=location_id,
                encounter_id=encounter_id,
                kind=kind,
            )
        ],
    )


@router.post("/{campaign_id}/encounters", response_model=CampaignEncounterResponse)
async def create_campaign_encounter(
    campaign_id: int,
    request: CampaignEncounterCreateRequest,
    repo: CampaignRepository = Depends(get_repo),
    user: dict = Depends(require_auth),
) -> CampaignEncounterResponse:
    """Create any encounter kind (battle, loot, door, trap, npc)."""
    if not repo.campaign_exists(campaign_id):
        raise HTTPException(status_code=404, detail=f"no campaign {campaign_id}")
    if request.location_id is not None and repo.get_location(
        campaign_id, request.location_id
    ) is None:
        raise HTTPException(
            status_code=404,
            detail=f"no location {request.location_id} in campaign {campaign_id}",
        )
    try:
        encounter = repo.create_encounter(
            campaign_id,
            request.kind,
            summary=request.summary,
            state=request.state,
            seed=request.seed,
            status=request.status,
            location_id=request.location_id,
        )
    except EncounterStateError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except ValueError as exc:
        if "already has an active encounter" in str(exc):
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return CampaignEncounterResponse(**encounter.to_dict())


@router.post(
    "/{campaign_id}/encounters/{encounter_id}/transition",
    response_model=CampaignEncounterResponse,
)
async def transition_campaign_encounter(
    campaign_id: int,
    encounter_id: int,
    request: CampaignEncounterTransitionRequest,
    repo: CampaignRepository = Depends(get_repo),
    user: dict = Depends(require_auth),
) -> CampaignEncounterResponse:
    """Apply one validated lifecycle transition to any encounter kind."""
    if not repo.campaign_exists(campaign_id):
        raise HTTPException(status_code=404, detail=f"no campaign {campaign_id}")
    try:
        encounter = repo.transition_encounter(
            campaign_id,
            encounter_id,
            request.status,
            summary=request.summary,
            state=request.state,
            instant=request.instant,
        )
    except EncounterStateError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except ValueError as exc:
        if "already has an active encounter" in str(exc):
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        if "no encounter" in str(exc):
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return CampaignEncounterResponse(**encounter.to_dict())


@router.get("/{campaign_id}/encounters", response_model=CampaignEncounterListResponse)
async def solo_encounters(
    campaign_id: int,
    repo: CampaignRepository = Depends(get_repo),
    user: dict = Depends(require_auth),
) -> CampaignEncounterListResponse:
    if not repo.campaign_exists(campaign_id):
        raise HTTPException(status_code=404, detail=f"no campaign {campaign_id}")
    return CampaignEncounterListResponse(
        campaign_id=campaign_id,
        encounters=[
            CampaignEncounterResponse(**encounter.to_dict())
            for encounter in repo.list_encounters(campaign_id)
        ],
    )


@router.get(
    "/{campaign_id}/encounters/{encounter_id}",
    response_model=CampaignEncounterResponse,
)
async def solo_encounter(
    campaign_id: int,
    encounter_id: int,
    repo: CampaignRepository = Depends(get_repo),
    user: dict = Depends(require_auth),
) -> CampaignEncounterResponse:
    if not repo.campaign_exists(campaign_id):
        raise HTTPException(status_code=404, detail=f"no campaign {campaign_id}")
    encounter = repo.get_encounter(campaign_id, encounter_id)
    if encounter is None:
        raise HTTPException(
            status_code=404,
            detail=f"no encounter {encounter_id} in campaign {campaign_id}",
        )
    return CampaignEncounterResponse(**encounter.to_dict())


@router.post("/{campaign_id}/combat/start", response_model=CombatStartResponse)
async def solo_combat_start(
    campaign_id: int,
    request: CombatStartRequest,
    repo: CampaignRepository = Depends(get_repo),
    user: dict = Depends(require_auth),
) -> CombatStartResponse:
    loop = build_solo_loop(repo)
    try:
        result = await loop.start_combat(
            campaign_id,
            monster_names=request.monster_names,
            theme=request.theme,
            threat=request.threat,
            party_level=request.party_level,
            seed=request.seed,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    finally:
        await loop.close()
    return CombatStartResponse(**result.to_dict())


@router.post("/{campaign_id}/combat/end-turn", response_model=CombatEndTurnResponse)
async def solo_combat_end_turn(
    campaign_id: int,
    repo: CampaignRepository = Depends(get_repo),
    user: dict = Depends(require_auth),
) -> CombatEndTurnResponse:
    loop = SoloLoop(repo)
    try:
        return CombatEndTurnResponse(**await loop.end_turn(campaign_id))
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/{campaign_id}/combat/end", response_model=CombatEndTurnResponse)
async def solo_combat_end(
    campaign_id: int,
    repo: CampaignRepository = Depends(get_repo),
    user: dict = Depends(require_auth),
) -> CombatEndTurnResponse:
    loop = SoloLoop(repo)
    try:
        return CombatEndTurnResponse(**await loop.end_combat(campaign_id))
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
