"""Request ID / correlation middleware (ADR-005)."""

from __future__ import annotations

import uuid

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

HEADER = "X-Request-ID"


class RequestIDMiddleware(BaseHTTPMiddleware):
    """
    Ensure every request has a correlation id on state and response.

    Must sit outside Auth/RateLimit (after CORS) so 401/429 still carry the header.
    """

    async def dispatch(self, request: Request, call_next):
        rid = request.headers.get(HEADER) or str(uuid.uuid4())
        request.state.request_id = rid
        response = await call_next(request)
        response.headers[HEADER] = rid
        return response
