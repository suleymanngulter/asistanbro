"""Normalized provider error hierarchy (ADR-002)."""


class ProviderError(Exception):
    """Base class for all provider errors."""


class ProviderHTTPError(ProviderError):
    """Provider error that carries an HTTP status code."""

    def __init__(self, message: str, status_code: int):
        self.status_code = status_code
        super().__init__(message)


class RateLimitError(ProviderHTTPError):
    """HTTP 429 / quota exhausted."""

    def __init__(self, message: str = "rate limited"):
        super().__init__(message, status_code=429)


class AuthError(ProviderHTTPError):
    """HTTP 401 / invalid API key — does not open the circuit breaker."""

    def __init__(self, message: str = "unauthorized"):
        super().__init__(message, status_code=401)


class ProviderTimeoutError(ProviderError):
    """Provider call exceeded the configured timeout (raised by resilience)."""
