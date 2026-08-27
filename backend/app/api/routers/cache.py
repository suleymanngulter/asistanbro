"""Cache management endpoints."""

from fastapi import APIRouter, HTTPException, Query

from app.api.deps import cache_service
from app.api.schemas.request_models import CacheStatsResponse, CacheEntriesResponse

router = APIRouter(prefix="/cache", tags=["cache"])


@router.get("/stats", response_model=CacheStatsResponse)
async def get_cache_stats():
    """Get cache statistics."""
    try:
        stats = cache_service.get_stats()
        return CacheStatsResponse(**stats)
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Failed to get cache stats: {str(e)}"
        )


@router.get("/entries", response_model=CacheEntriesResponse)
async def get_cache_entries(
    limit: int = Query(default=100, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
):
    """Get cache entries."""
    try:
        entries_data = cache_service.get_entries(limit=limit, offset=offset)
        return CacheEntriesResponse(**entries_data)
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Failed to get cache entries: {str(e)}"
        )


@router.delete("")
async def clear_cache():
    """Clear all cache entries."""
    try:
        count = cache_service.clear()
        return {
            "message": f"Cache cleared. {count} entries deleted.",
            "deleted": count,
        }
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Failed to clear cache: {str(e)}"
        )


@router.delete("/{entry_id}")
async def delete_cache_entry(entry_id: str):
    """Delete a specific cache entry."""
    try:
        success = cache_service.delete(entry_id)
        if success:
            return {"message": f"Entry {entry_id} deleted.", "deleted": True}
        raise HTTPException(
            status_code=404, detail=f"Entry {entry_id} not found"
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Failed to delete entry: {str(e)}"
        )
