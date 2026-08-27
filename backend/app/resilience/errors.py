"""Resilience-layer errors (ADR-003)."""


class ResilienceError(Exception):
    """Base class for resilience-layer errors."""


class CircuitOpenError(ResilienceError):
    """Circuit is open or half-open probe is taken — no LLM call, cost = 0."""

    def __init__(
        self,
        provider: str,
        retry_after: float,
        reason: str = "circuit open",
    ):
        self.provider = provider
        self.retry_after = retry_after
        self.reason = reason
        super().__init__(
            f"{reason} for '{provider}'; retry in ~{retry_after:.1f}s"
        )
