"""Async timeout wrapper (ADR-003)."""

import asyncio

from app.providers.errors import ProviderTimeoutError


async def with_timeout(coro, timeout_seconds: float):
    """Await coro with a deadline; raise ProviderTimeoutError on expiry."""
    try:
        return await asyncio.wait_for(coro, timeout=timeout_seconds)
    except asyncio.TimeoutError:
        raise ProviderTimeoutError(
            f"provider call exceeded {timeout_seconds}s"
        ) from None
