"""Single entry point: breaker → retry → timeout → sync provider (ADR-003).

Supports per-provider ``timeout_seconds`` and ``retryable`` overrides.
"""

from __future__ import annotations

import asyncio
import functools
from typing import Any, Callable, Dict, Optional

from app.providers import errors as perr

from .breaker import CircuitBreaker
from .errors import CircuitOpenError
from .retry import RetryPolicy, retry_async
from .timeout import with_timeout

_breakers: Dict[str, CircuitBreaker] = {}


def get_breaker(provider_name: str, config: dict) -> CircuitBreaker:
    """Return module-scoped breaker; config locks on first access."""
    if provider_name not in _breakers:
        _breakers[provider_name] = CircuitBreaker(
            name=provider_name,
            failure_threshold=config.get("failure_threshold", 5),
            cooldown_seconds=config.get("cooldown_seconds", 30),
        )
    return _breakers[provider_name]


def reset_breakers() -> None:
    """Clear all breaker instances (tests / process restart simulation)."""
    _breakers.clear()


def classify(exc: Exception) -> dict:
    status = getattr(exc, "status_code", None)
    return {
        "rate_limit": isinstance(exc, perr.RateLimitError),
        "timeout": isinstance(exc, perr.ProviderTimeoutError),
        "5xx": (
            isinstance(status, int)
            and status >= 500
            and not isinstance(exc, perr.RateLimitError)
        ),
        "transient": isinstance(
            exc, (ConnectionError, perr.ProviderTimeoutError)
        ),
        "auth": isinstance(exc, perr.AuthError),
    }


async def call_provider(
    provider: Any,
    settings: dict,
    *,
    prompt: str,
    system_message: Optional[str] = None,
    context: Optional[str] = None,
    model: Optional[str] = None,
    **kwargs: Any,
):
    """
    Gate once → each attempt timeout-wrapped → retry repeats attempts.
    Breaker updates once per logical call (N retries = 1 failure).
    Sync providers run via asyncio.to_thread.
    """
    breaker = get_breaker(provider.name, settings.get("breaker", {}))
    retry_cfg = dict(settings.get("retry", {}))
    if not getattr(provider, "retryable", True):
        retry_cfg["max_attempts"] = 1
    policy = RetryPolicy(**retry_cfg)

    raw_timeout = getattr(provider, "timeout_seconds", None)
    if isinstance(raw_timeout, (int, float)) and not isinstance(raw_timeout, bool):
        timeout_seconds = float(raw_timeout) + 30.0
    else:
        timeout_seconds = float(settings.get("timeout_seconds", 30))

    call: Callable[..., Any] = functools.partial(
        provider.generate_response,
        prompt,
        system_message=system_message,
        context=context,
        model=model,
        **kwargs,
    )

    breaker.before_call()
    try:
        result = await retry_async(
            coro_factory=lambda: with_timeout(
                asyncio.to_thread(call),
                timeout_seconds=timeout_seconds,
            ),
            policy=policy,
            classify=classify,
        )
        breaker.record_success()
        return result
    except CircuitOpenError:
        raise
    except perr.AuthError:
        breaker.record_ignored()
        raise
    except Exception:
        breaker.record_failure()
        raise
