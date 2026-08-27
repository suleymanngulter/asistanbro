"""Shared provider result types (ADR-002 / ADR-006 / ADR-009)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class TokenUsage:
    prompt_tokens: int
    completion_tokens: int

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens


@dataclass(frozen=True)
class GenerateResult:
    text: str
    usage: Optional[TokenUsage] = None
    estimated: bool = False
    provider: Optional[str] = None
    model_name: Optional[str] = None


def estimate_tokens(text: str, chars_per_token: int = 4) -> int:
    """Rough token estimate (~chars/4). Always at least 1 for non-empty text."""
    if not text:
        return 0
    return max(1, len(text) // max(1, chars_per_token))


def usage_from_texts(
    prompt_side: str,
    completion_side: str,
    chars_per_token: int = 4,
) -> TokenUsage:
    return TokenUsage(
        prompt_tokens=estimate_tokens(prompt_side, chars_per_token),
        completion_tokens=estimate_tokens(completion_side, chars_per_token),
    )
