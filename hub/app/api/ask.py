# ============================================================
# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.
# ============================================================

"""
Ask/Stream endpoints — GM Q&A with WebSocket streaming.
"""


import asyncio
import logging
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field, ValidationError

from app.agents.processors import (
    RESUME_WAIT_SECONDS,
    ProcessorState,
    ResumeRequest,
    declare_processor,
    get_token_store,
    parse_resume_payload,
)
from app.agents.solo_loop import SoloLoop
from app.api.campaign import build_solo_loop
from app.api.deps import get_repo
from app.api.security import ws_access_ok
from app.config import get_settings
from app.db.repository import CampaignRepository
from app.llm.orchestrator import LLMOrchestrator

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/ask", tags=["gm"])


class AskRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=4000)
    # Literal rather than str: edition previously fell through to a silent
    # "search both editions" path for any unrecognised spelling. mode likewise.
    edition: Literal["1e", "2e", "both"] = "both"
    mode: Literal[
        "character", "npc", "monster", "boss", "map", "campaign", "encounter"
    ] | None = None
    history: list[list[str]] = Field(default_factory=list, max_length=20)
    # Bounded: this is a raw int, so a client could mint unbounded auto-fold
    # buckets in LLMOrchestrator._AUTO_COUNTS and cascade a negative or huge id
    # through the repository DELETEs.
    campaign_id: int = Field(1, ge=1, le=2147483647)


class AskResponse(BaseModel):
    answer: str
    backend: str  # "ollama" | "raw-excerpts"
    mode: str
    edition: str
    sources: list[dict]


# ──────────────────────────────────────────────────────────────
# Buffered /ask endpoint
# ──────────────────────────────────────────────────────────────

@router.post("", response_model=AskResponse)
async def ask_endpoint(
    request: AskRequest,
    repo: CampaignRepository = Depends(get_repo),
) -> AskResponse:
    orchestrator = LLMOrchestrator(repo)
    try:
        try:
            result = await asyncio.wait_for(
                orchestrator.generate(
                    prompt=request.query,
                    edition=request.edition,
                    mode=request.mode,
                    history=request.history,
                    campaign_id=request.campaign_id,
                ),
                timeout=get_settings().llm_ask_budget_s,
            )
        except asyncio.TimeoutError:
            logger.warning("POST /ask timed out after %.1fs", get_settings().llm_ask_budget_s)
            raise HTTPException(status_code=503, detail="Local LLM timed out.") from None
    finally:
        await orchestrator.close()
    return AskResponse(**result.__dict__)


# ──────────────────────────────────────────────────────────────
# WebSocket /stream endpoint
# ──────────────────────────────────────────────────────────────

class StreamEvent(BaseModel):
    type: str  # start | chunk | encounter_stage | scene.patch | end | error | processor_state | resume_error
    backend: str | None = None
    mode: str | None = None
    edition: str | None = None
    text: str | None = None
    message: str | None = None
    sources: list[dict] = []
    encounter_id: int | None = None
    kind: str | None = None
    scene: dict | None = None
    # scene.patch frames only: the changed keys (ScenePatch wire dicts);
    # the full scene is never repeated on a patch frame.
    patches: list[dict] | None = None
    schema_version: int | None = None
    resume_token: str | None = None
    resume_kind: str | None = None
    payload: dict[str, Any] | None = None
    code: str | None = None


def _stage_stream_event(stage: dict) -> StreamEvent:
    """Build the /stream frame for a stage event dict.

    A ``scene.patch`` frame (``app.agents.encounter_stage.stage_patch_event``)
    forwards its patches and never repeats the full scene; every other stage
    frame is the existing full ``encounter_stage`` snapshot, unchanged.
    Unknown stage types fall back to the snapshot shape so a future frame
    kind cannot silently drop the scene.
    """
    if stage.get("type") == "scene.patch":
        return StreamEvent(
            type="scene.patch",
            encounter_id=stage.get("encounter_id"),
            kind=stage.get("kind"),
            patches=stage.get("patches"),
        )
    return StreamEvent(
        type="encounter_stage",
        encounter_id=stage.get("encounter_id"),
        kind=stage.get("kind"),
        scene=stage.get("scene"),
    )


class SoloTurnStreamRequest(BaseModel):
    # Bounds match the REST turn (WO-07, audit L6): the socket used to store a
    # turn with any actor length and any campaign_id the REST route refused.
    campaign_id: int = Field(..., ge=1, le=2147483647)
    action: str = Field(..., min_length=1, max_length=1000)
    actor: str = Field(default="player", min_length=1, max_length=60)
    seed: int | None = None
    supports_processors: bool = False


class ProcessorResumeAborted(Exception):
    pass


stream_router = APIRouter(tags=["gm"])


@router.websocket("/stream")
@stream_router.websocket("/stream")
async def stream_endpoint(
    websocket: WebSocket,
    repo: CampaignRepository = Depends(get_repo),
) -> None:
    await websocket.accept()
    orchestrator: LLMOrchestrator | None = None
    solo_loop: SoloLoop | None = None
    try:
        data = await websocket.receive_json()
        if not isinstance(data, dict):
            await websocket.send_json(
                StreamEvent(type="error", message="Expected JSON object.").model_dump()
            )
            return

        if "action" in data and ("campaign_id" in data or data.get("type") == "turn"):
            if not ws_access_ok(websocket):
                await websocket.send_json(
                    StreamEvent(type="error", message="Unauthorized.").model_dump()
                )
                return

            try:
                turn_req = SoloTurnStreamRequest(**data)
            except ValidationError as err:
                fields = sorted({str(e["loc"][0]) for e in err.errors() if e.get("loc")})
                await websocket.send_json(
                    StreamEvent(
                        type="error",
                        code="invalid_request",
                        message="Invalid turn request: " + ", ".join(fields),
                    ).model_dump()
                )
                return

            solo_loop = build_solo_loop(repo)

            async def _emit_turn_ws(event: dict) -> None:
                await websocket.send_json(event)

            async def _pause_turn(
                campaign_id: int, turn_num: int
            ) -> dict[str, Any] | None:
                declaration: ProcessorState | None = declare_processor(
                    campaign_id, turn_req.action, repo, turn_num=turn_num
                )
                if declaration is None:
                    return None
                await _emit_turn_ws(
                    StreamEvent(
                        type="processor_state",
                        schema_version=declaration.schema_version,
                        resume_token=declaration.resume_token,
                        resume_kind=declaration.resume_kind,
                        payload=declaration.payload,
                    ).model_dump()
                )
                try:
                    raw = await asyncio.wait_for(
                        websocket.receive_json(), timeout=RESUME_WAIT_SECONDS
                    )
                except (asyncio.TimeoutError, WebSocketDisconnect):
                    await _emit_turn_ws(
                        StreamEvent(
                            type="resume_error",
                            code="timeout",
                            message="Resume timed out.",
                        ).model_dump()
                    )
                    return None
                if not ws_access_ok(websocket):
                    await _emit_turn_ws(
                        StreamEvent(
                            type="resume_error",
                            code="invalid_resume",
                            message="Unauthorized.",
                        ).model_dump()
                    )
                    raise ProcessorResumeAborted()
                try:
                    request = ResumeRequest.model_validate(raw)
                    payload = parse_resume_payload(request.resume_kind, request.payload)
                except (ValidationError, ValueError):
                    await _emit_turn_ws(
                        StreamEvent(
                            type="resume_error",
                            code="invalid_resume",
                            message="Invalid resume payload.",
                        ).model_dump()
                    )
                    raise ProcessorResumeAborted()
                accepted = get_token_store().consume(
                    request.resume_token,
                    campaign_id,
                    turn_num,
                    request.resume_kind,
                )
                if not accepted:
                    await _emit_turn_ws(
                        StreamEvent(
                            type="resume_error",
                            code="invalid_resume",
                            message="Invalid resume token.",
                        ).model_dump()
                    )
                    raise ProcessorResumeAborted()
                return payload.model_dump(mode="python")

            try:
                await solo_loop.take_turn(
                    turn_req.campaign_id,
                    turn_req.action,
                    actor=turn_req.actor,
                    seed=turn_req.seed,
                    emit=_emit_turn_ws,
                    pause=_pause_turn if turn_req.supports_processors else None,
                )
            except ProcessorResumeAborted:
                return
            except ValueError as exc:
                await websocket.send_json(
                    StreamEvent(type="error", message=str(exc)).model_dump()
                )
            return

        request = AskRequest(**data)

        orchestrator = LLMOrchestrator(repo)
        # Send start event. backend is reported per frame from now on: the
        # orchestrator yields (backend, chunk), so an offline fallback is no
        # longer mislabelled as an Ollama answer.
        await websocket.send_json(StreamEvent(type="start", backend="ollama").model_dump())

        # Stream chunks, inside the same turn budget the solo loop uses
        # (WO-07, audit M5): this was the one generation path with no
        # wait_for at all, so a stalled model held the socket indefinitely.
        backend = "ollama"

        async def _stream_chunks() -> str:
            last_backend = "ollama"
            async for last_backend, chunk in orchestrator.stream(
                prompt=request.query,
                edition=request.edition,
                mode=request.mode,
                history=request.history,
                campaign_id=request.campaign_id,
            ):
                stage = orchestrator.take_stage_event()
                if stage is not None:
                    await websocket.send_json(_stage_stream_event(stage).model_dump())
                await websocket.send_json(
                    StreamEvent(type="chunk", text=chunk, backend=last_backend).model_dump()
                )
            return last_backend

        budget_s = get_settings().llm_turn_budget_s
        try:
            backend = await asyncio.wait_for(_stream_chunks(), timeout=budget_s)
        except (TimeoutError, asyncio.TimeoutError):
            logger.warning("ask stream exceeded its %.1fs budget", budget_s)
            await websocket.send_json(
                StreamEvent(
                    type="error", code="timeout", message="The answer took too long."
                ).model_dump()
            )
            return

        stage = orchestrator.take_stage_event()
        if stage is not None:
            await websocket.send_json(_stage_stream_event(stage).model_dump())

        # Citations come from the rows stream() already retrieved. This used to call
        # get_sources(), re-running the identical FTS5 query a second time per
        # stream connection.
        sources = orchestrator.retriever.extract_sources_from_context(
            orchestrator.last_context
        )
        await websocket.send_json(
            StreamEvent(
                type="end",
                backend=backend,
                mode=request.mode,
                edition=request.edition,
                sources=sources,
            ).model_dump()
        )

    except WebSocketDisconnect:
        pass
    except Exception:
        # Do not forward str(e) to the client: it leaks paths and internals.
        logger.exception("stream endpoint failed")
        await websocket.send_json(
            StreamEvent(type="error", message="An internal error occurred.").model_dump()
        )
    finally:
        # The orchestrator owns three httpx clients, each with its own socket
        # pool. stream_endpoint never closed them, so every stream connection
        # permanently leaked three connection pools plus their file handles.
        if orchestrator is not None:
            try:
                await orchestrator.close()
            except Exception:
                pass
        if solo_loop is not None:
            try:
                await solo_loop.close()
            except Exception:
                pass
        try:
            await websocket.close()
        except Exception:
            pass