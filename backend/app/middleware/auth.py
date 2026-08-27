"""API-key authentication middleware (ADR-004)."""

from __future__ import annotations

import hmac

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse


class APIKeyMiddleware(BaseHTTPMiddleware):
    """
    Primary gate = API key.

    Bytes compare_digest avoids non-ASCII TypeError on str compare.
    Different lengths raise ValueError in compare_digest — length guard
    returns False (401) instead of 500; dummy compare balances timing.
    """

    EXEMPT_PATHS = {"/health", "/docs", "/redoc", "/openapi.json"}

    def __init__(self, app, api_key: str, expose_docs: bool = True):
        super().__init__(app)
        self._api_key = api_key
        self._exempt = set(self.EXEMPT_PATHS)
        if not expose_docs:
            self._exempt -= {"/docs", "/redoc", "/openapi.json"}

    async def dispatch(self, request: Request, call_next):
        path = request.url.path.rstrip("/") or "/"
        if path in self._exempt:
            return await call_next(request)

        provided = _extract_key(request)
        if not provided or not _timing_safe(provided, self._api_key):
            return JSONResponse(
                {"detail": "missing or invalid API key"},
                status_code=401,
                headers={"WWW-Authenticate": "ApiKey"},
            )

        request.state.api_key_id = "default"
        return await call_next(request)


def _extract_key(request: Request) -> str | None:
    key = request.headers.get("X-API-Key")
    if key:
        return key
    auth = request.headers.get("Authorization", "")
    if auth.startswith("Bearer "):
        return auth[len("Bearer ") :] or None
    return None


def _timing_safe(provided: str, expected: str) -> bool:
    a, b = provided.encode("utf-8"), expected.encode("utf-8")
    if len(a) != len(b):
        hmac.compare_digest(b, b)
        return False
    return hmac.compare_digest(a, b)
