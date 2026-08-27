"""Request logging middleware for FastAPI."""

import time
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from app.utils.logger import logger


class LoggingMiddleware(BaseHTTPMiddleware):
    """Log HTTP requests with correlation id when present."""

    async def dispatch(self, request: Request, call_next):
        start_time = time.time()
        rid = getattr(request.state, "request_id", "-")
        logger.info(f"Request: {request.method} {request.url.path} rid={rid}")

        response = await call_next(request)

        duration = time.time() - start_time
        rid = getattr(request.state, "request_id", "-")
        logger.info(
            f"Response: {request.method} {request.url.path} - "
            f"Status: {response.status_code} - Duration: {duration:.3f}s rid={rid}"
        )
        return response
