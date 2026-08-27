"""Retry with exponential backoff + full jitter (ADR-003)."""

from __future__ import annotations

import asyncio
import logging
import random
from typing import Any, Awaitable, Callable, Dict

logger = logging.getLogger("resilience.retry")


class RetryPolicy:
    """retry-safe for UX; duplicate billing accepted (not 'idempotent')."""

    def __init__(
        self,
        max_attempts: int = 3,
        base_delay: float = 0.5,
        max_delay: float = 8.0,
        retry_on_rate_limit: bool = True,
        retry_after_5xx: bool = False,
    ):
        self.max_attempts = max_attempts
        self.base_delay = base_delay
        self.max_delay = max_delay
        self.retry_on_rate_limit = retry_on_rate_limit
        self.retry_after_5xx = retry_after_5xx


def _backoff(attempt: int, base: float, max_delay: float) -> float:
    """Exponential backoff + full jitter."""
    raw = min(base * (2**attempt), max_delay)
    return random.uniform(0, raw)


async def retry_async(
    coro_factory: Callable[[], Awaitable[Any]],
    policy: RetryPolicy,
    classify: Callable[[Exception], Dict[str, bool]],
):
    """
    Retry loop. Classification comes only from `classify` (single path).
    `coro_factory` must return a fresh coroutine each attempt.
    """
    last_exc: Exception | None = None
    for attempt in range(policy.max_attempts):
        try:
            return await coro_factory()
        except Exception as exc:
            last_exc = exc
            info = classify(exc)
            retryable = (
                (policy.retry_on_rate_limit and info["rate_limit"])
                or info["transient"]
                or (policy.retry_after_5xx and info["5xx"])
            )
            if not retryable or attempt == policy.max_attempts - 1:
                raise
            if info["5xx"] and policy.retry_after_5xx:
                logger.warning(
                    "retrying after 5xx (duplicate billing accepted): %s", exc
                )
            await asyncio.sleep(
                _backoff(attempt, policy.base_delay, policy.max_delay)
            )
    assert last_exc is not None
    raise last_exc
