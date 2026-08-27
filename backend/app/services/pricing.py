"""Pricing helpers for usage cost (ADR-006)."""

from __future__ import annotations

from typing import Any, Dict

from app.providers.types import TokenUsage


def pricing_key(provider: str, model: str) -> str:
    return f"{(provider or '').lower()}/{(model or '').lower()}"


def resolve_rates(provider: str, model: str, pricing: Dict[str, Any]) -> Dict[str, float]:
    models = pricing.get("models") or {}
    rates = models.get(pricing_key(provider, model))
    if rates:
        return {
            "prompt": float(rates.get("prompt", 0)),
            "completion": float(rates.get("completion", 0)),
        }
    default = pricing.get("default_per_million") or {"prompt": 0.10, "completion": 0.10}
    return {
        "prompt": float(default.get("prompt", 0.10)),
        "completion": float(default.get("completion", 0.10)),
    }


def cost_usd(
    provider: str,
    model: str,
    usage: TokenUsage,
    pricing: Dict[str, Any],
) -> float:
    rates = resolve_rates(provider, model, pricing)
    return (
        usage.prompt_tokens * rates["prompt"]
        + usage.completion_tokens * rates["completion"]
    ) / 1_000_000.0
