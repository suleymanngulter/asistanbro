"""Usage / cost summary endpoints (ADR-006)."""

from typing import Optional

from fastapi import APIRouter, Query

from app.api.deps import usage_service

router = APIRouter(prefix="/usage", tags=["usage"])


@router.get("/summary")
async def usage_summary(since: Optional[str] = Query(default=None)):
    """
    Aggregate cost/savings since optional ISO timestamp.
    Requires API key (not in auth exempt list).
    """
    return usage_service.summarize(since_iso=since)
