# ============================================================
# As Above, So Below. As Within, So Without.
# The Future Dictates the Past and the Past is Always Present.
# ============================================================

"""
Rules Search endpoint — Raw FTS5 lookup (no LLM).
"""

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from app.api.deps import get_repo
from app.db.repository import CampaignRepository
from app.rag import misslog
from app.rag.fetch_one import fetch_one
from app.rag.retriever import Retriever

router = APIRouter(prefix="/rules", tags=["rules"])


class RuleHit(BaseModel):
    name: str
    content: str
    system: str = ""
    category: str = ""
    source_book: str = ""


class RulesSearchResponse(BaseModel):
    query: str
    edition: str
    results: list[RuleHit]


# ──────────────────────────────────────────────────────────────
# Rules Search endpoint
# ──────────────────────────────────────────────────────────────

@router.get("/search", response_model=RulesSearchResponse)
async def search_rules(
    q: str = Query(..., min_length=1, max_length=200, description="Search query"),
    edition: Literal["1e", "2e", "both"] = Query("both", description="Edition: 1e, 2e, or both"),
    limit: int = Query(5, ge=1, le=20),
    repo: CampaignRepository = Depends(get_repo),
) -> RulesSearchResponse:
    retriever = Retriever(repo)
    results = await retriever.search(query=q, edition=edition, limit=limit)

    return RulesSearchResponse(
        query=q,
        edition=edition,
        results=[RuleHit(**r) for r in results],
    )


class FetchRequest(BaseModel):
    q: str = Field(..., min_length=1, max_length=200)
    edition: Literal["1e", "2e", "both"] = "both"


class MissedQuery(BaseModel):
    q: str = Field(..., min_length=1, max_length=200)
    edition: Literal["1e", "2e", "both"] = "both"


class MissedBatch(BaseModel):
    # Bounded: the batch was parsed whole before the [:200] slice, and each
    # entry costs a synchronous open/write/close on the event loop.
    # 50 per request (WO-08): with the size cap, a bigger batch only rotates
    # the log faster.
    queries: list[MissedQuery] = Field(..., max_length=50)


class MissedReportResponse(BaseModel):
    queued: int


class MissedEntry(BaseModel):
    """One queued miss as stored in data/misses.jsonl (allow-listed)."""

    ts: str = ""
    query: str = ""
    edition: str = "both"
    source: str = ""


class MissedListResponse(BaseModel):
    count: int
    misses: list[MissedEntry]


@router.post("/fetch", response_model=RuleHit)
async def fetch_missing_rule(
    body: FetchRequest,
) -> RuleHit:
    """On-demand scrape: fetch one missing term into the DB, permanently.

    1e terms are scraped live (AoN 1e search, PRD spell fallback). Anything
    else is queued to data/misses.jsonl for the chunked fleet backfill.

    Requires auth. This was the one endpoint that made an outbound HTTP request
    AND permanently wrote scraped third-party content into the shared
    pathfinder_rag.db - up to 8000 chars of remote HTML that /rules/search then
    returned and the orchestrator spliced straight into the LLM prompt. Unguarded,
    any LAN client could both grow the 58MB DB without bound and plant a durable
    prompt-injection payload.
    """
    hit = await fetch_one(body.q, body.edition)
    if hit is None:
        try:
            misslog.log_miss(body.q, body.edition, source="fetch")
        except misslog.MissLogError:
            pass  # already logged; the 404 below is still the right answer
        raise HTTPException(
            status_code=404,
            detail="Not found and not fetchable right now — queued for backfill.",
        )
    return RuleHit(
        name=hit["name"],
        content=hit["content"],
        system=hit.get("system", ""),
        category=hit.get("category", ""),
        source_book=hit.get("source_book", ""),
    )


@router.post("/missed", response_model=MissedReportResponse)
async def report_missed(body: MissedBatch) -> MissedReportResponse:
    """Drain a Spoke offline miss queue into data/misses.jsonl."""
    n = 0
    try:
        for item in body.queries:
            misslog.log_miss(item.q, item.edition, source="spoke-queue")
            n += 1
    except misslog.MissLogError:
        raise HTTPException(status_code=503, detail="miss log unavailable") from None
    return MissedReportResponse(queued=n)


@router.get("/missed", response_model=MissedListResponse)
async def list_missed(limit: int = Query(200, ge=1, le=1000)) -> MissedListResponse:
    """Queued misses, oldest first — feed for chunked backfill runs."""
    misses = misslog.read_misses(limit=limit)
    return MissedListResponse(
        count=len(misses),
        misses=[MissedEntry(**m) for m in misses],
    )