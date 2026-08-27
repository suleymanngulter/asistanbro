"""Per-API-key fixed-window rate limiter (ADR-005)."""

from __future__ import annotations

import threading
import time
from typing import Dict, Optional, Set, Tuple

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse


class RateLimitMiddleware(BaseHTTPMiddleware):
    """
    In-process fixed window limiter keyed by request.state.api_key_id.

    Must run *after* Auth in the request path so api_key_id is set.
    Must sit *inside* RequestID + Logging so 429 is still correlated/logged.
    Single-worker assumption (same as circuit breaker).
    """

    EXEMPT_PATHS = {"/health", "/docs", "/redoc", "/openapi.json"}

    def __init__(
        self,
        app,
        requests_per_window: int = 60,
        window_seconds: float = 60.0,
        exempt_paths: Optional[Set[str]] = None,
    ):
        super().__init__(app)
        self.limit = max(1, int(requests_per_window))
        self.window = float(window_seconds)
        self._exempt = set(exempt_paths) if exempt_paths is not None else set(
            self.EXEMPT_PATHS
        )
        self._lock = threading.Lock()
        # key_id -> (window_start_monotonic, count)
        self._buckets: Dict[str, Tuple[float, int]] = {}

    def reset(self) -> None:
        """Clear all buckets (tests)."""
        with self._lock:
            self._buckets.clear()

    def _retry_after_seconds(self, window_start: float) -> int:
        remaining = self.window - (time.monotonic() - window_start)
        return max(1, int(remaining) + 1)

    def _allow(self, key_id: str) -> Tuple[bool, int]:
        """
        Returns (allowed, retry_after_seconds).
        retry_after is meaningful only when not allowed.
        """
        now = time.monotonic()
        with self._lock:
            start, count = self._buckets.get(key_id, (now, 0))
            if now - start >= self.window:
                start, count = now, 0
            if count >= self.limit:
                self._buckets[key_id] = (start, count)
                return False, self._retry_after_seconds(start)
            self._buckets[key_id] = (start, count + 1)
            return True, 0

    async def dispatch(self, request: Request, call_next):
        path = request.url.path.rstrip("/") or "/"
        if path in self._exempt:
            return await call_next(request)

        key_id = getattr(request.state, "api_key_id", None)
        if not key_id:
            # Auth should have 401'd already for protected paths; skip safely.
            return await call_next(request)

        allowed, retry_after = self._allow(key_id)
        if not allowed:
            return JSONResponse(
                {"detail": "rate limit exceeded"},
                status_code=429,
                headers={
                    "Retry-After": str(retry_after),
                    "X-RateLimit-Limit": str(self.limit),
                },
            )
        return await call_next(request)
