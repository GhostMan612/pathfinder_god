# ============================================================
# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.
# ============================================================

"""Loot Generator API — LLM concept + Rules Lawyer crafting validation."""

import asyncio
import logging

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.agents.loot_generator import LootBuildResult, LootGeneratorAgent
from app.agents.rules_lawyer import RulesLawyerAgent
from app.api.deps import get_repo
from app.config import get_settings
from app.db.repository import CampaignRepository
from app.llm.ollama_client import OllamaClient

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/generate", tags=["gm"])


class LootRequest(BaseModel):
    prompt: str = Field(..., min_length=1, max_length=2000)


class LootResponse(BaseModel):
    valid: bool
    item: dict | None = None
    craft_dc: int | None = None
    errors: list[str] = []
    attempts: int = 1


@router.post("/loot", response_model=LootResponse)
async def generate_loot(
    request: LootRequest,
    repo: CampaignRepository = Depends(get_repo),
) -> LootResponse:
    settings = get_settings()
    llm = OllamaClient(settings.ollama_host)
    lawyer = RulesLawyerAgent(repo)
    agent = LootGeneratorAgent(llm, lawyer)
    try:
        # WO-07: one turn budget for the whole build, retries included.
        result: LootBuildResult = await asyncio.wait_for(
            agent.build(request.prompt), timeout=settings.llm_turn_budget_s
        )
    except (TimeoutError, asyncio.TimeoutError):
        logger.warning("loot build exceeded its %.1fs budget", settings.llm_turn_budget_s)
        raise HTTPException(status_code=504, detail="Generation timed out") from None
    finally:
        # try/finally, not a bare close: LootGeneratorAgent.build awaits
        # calculate_dc outside any internal try, so an exception there used to
        # propagate and leak the httpx client and its socket pool.
        await llm.close()
    return LootResponse(
        valid=result.valid,
        item=result.item.model_dump(mode="python") if result.item else None,
        craft_dc=result.craft_dc,
        errors=result.errors,
        attempts=result.attempts,
    )
