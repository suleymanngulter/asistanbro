"""LLM routing with optional primary → fallback failover (ADR-009 / checklist #7)."""

from __future__ import annotations

from dataclasses import replace
from typing import Optional

from app.providers import errors as perr
from app.providers.provider_factory import ProviderFactory
from app.providers.types import GenerateResult
from app.resilience import CircuitOpenError, call_provider
from app.utils.logger import logger

# Failover triggers (Rev. 2). ValueError / validation must NOT failover.
_FAILOVER_EXCEPTIONS = (
    CircuitOpenError,
    perr.ProviderTimeoutError,
    perr.RateLimitError,
    perr.AuthError,
)


def _stamp(
    result: GenerateResult,
    *,
    provider_name: str,
    model_name: str,
) -> GenerateResult:
    return replace(
        result,
        provider=result.provider or provider_name,
        model_name=result.model_name or model_name,
    )


async def _call_one(
    *,
    provider_name: str,
    model_name: str,
    prompt: str,
    system_message: Optional[str],
    context: Optional[str],
    temperature: float,
    max_tokens: int,
    resilience_settings: dict,
) -> GenerateResult:
    provider = ProviderFactory.create_provider(
        provider_name=provider_name,
        api_key=None,
        config={
            "model": model_name,
            "temperature": temperature,
            "max_tokens": max_tokens,
        },
    )
    result = await call_provider(
        provider,
        resilience_settings,
        prompt=prompt,
        system_message=system_message,
        context=context,
        model=model_name,
    )
    resolved = model_name or provider.get_default_model() or "default"
    return _stamp(result, provider_name=provider_name, model_name=resolved)


async def call_with_failover(
    *,
    primary_provider: str,
    primary_model: str,
    prompt: str,
    system_message: Optional[str] = None,
    context: Optional[str] = None,
    temperature: float = 0.7,
    max_tokens: int = 2048,
    resilience_settings: Optional[dict] = None,
    request_id: str = "",
    allow_failover: bool = True,
    fallback_provider: Optional[str] = None,
    fallback_model: Optional[str] = None,
) -> GenerateResult:
    """
    Call primary via ``call_provider``; on failover-eligible errors, try fallback.

    Does not modify ADR-003 ``call_provider`` — each leg gets its own breaker/retry.
    """
    settings = resilience_settings or {}

    try:
        return await _call_one(
            provider_name=primary_provider,
            model_name=primary_model,
            prompt=prompt,
            system_message=system_message,
            context=context,
            temperature=temperature,
            max_tokens=max_tokens,
            resilience_settings=settings,
        )
    except _FAILOVER_EXCEPTIONS as primary_exc:
        if (
            not allow_failover
            or not fallback_provider
            or not fallback_model
        ):
            raise

        logger.warning(
            "Primary provider (%s) failed: %s. Failing over to (%s). rid=%s",
            primary_provider,
            primary_exc,
            fallback_provider,
            request_id,
        )
        try:
            return await _call_one(
                provider_name=fallback_provider,
                model_name=fallback_model,
                prompt=prompt,
                system_message=system_message,
                context=context,
                temperature=temperature,
                max_tokens=max_tokens,
                resilience_settings=settings,
            )
        except Exception as fallback_exc:
            logger.error(
                "Fallback provider (%s) also failed: %s. rid=%s",
                fallback_provider,
                fallback_exc,
                request_id,
            )
            raise
