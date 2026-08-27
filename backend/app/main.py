"""Main FastAPI application for AsistanBro."""

from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import config, load_or_create_api_key
from app.utils.logger import logger, setup_logger
from app.middleware.logging import LoggingMiddleware
from app.middleware.auth import APIKeyMiddleware
from app.middleware.request_id import RequestIDMiddleware
from app.middleware.rate_limit import RateLimitMiddleware
from app.api.routers import ask, cache, health, agents, usage
from app.api.routers import config as config_router

setup_logger("asistanbro")


def create_app(
    api_key: Optional[str] = None,
    expose_docs: Optional[bool] = None,
    rate_limit: Optional[Dict[str, Any]] = None,
) -> FastAPI:
    """
    Application factory (ADR-004 / ADR-005).

    Request path (outer → inner):
      CORS → RequestID → Logging → Auth → RateLimit → Router

    Registration is LIFO (last added runs first).
    """
    auth_cfg = config.get_auth_config()
    if expose_docs is None:
        expose_docs = bool(auth_cfg.get("expose_docs", True))
    if api_key is None:
        api_key = load_or_create_api_key()

    rl = rate_limit if rate_limit is not None else config.get_rate_limit_config()

    application = FastAPI(
        title="AsistanBro API",
        description="AI Assistant API with intelligent caching",
        version="0.0.1",
        docs_url="/docs" if expose_docs else None,
        redoc_url="/redoc" if expose_docs else None,
        openapi_url="/openapi.json" if expose_docs else None,
    )

    application.add_middleware(
        RateLimitMiddleware,
        requests_per_window=int(rl.get("requests_per_window", 60)),
        window_seconds=float(rl.get("window_seconds", 60)),
    )
    application.add_middleware(
        APIKeyMiddleware,
        api_key=api_key,
        expose_docs=expose_docs,
    )
    application.add_middleware(LoggingMiddleware)
    application.add_middleware(RequestIDMiddleware)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:5173",
            "http://127.0.0.1:5173",
        ],
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=[
            "X-API-Key",
            "Authorization",
            "Content-Type",
            "X-Request-ID",
        ],
        allow_credentials=False,
    )

    application.include_router(ask.router)
    application.include_router(config_router.router)
    application.include_router(cache.router)
    application.include_router(health.router)
    application.include_router(agents.router)
    application.include_router(usage.router)

    @application.on_event("startup")
    async def startup_event():
        from app.providers import provider_factory

        server_config = config.get_server_config()
        logger.info(
            "AsistanBro API starting on %s:%s",
            server_config.get("host"),
            server_config.get("port"),
        )
        logger.info(
            "Available providers: %s",
            ", ".join(provider_factory.ProviderFactory.get_available_providers()),
        )

    @application.on_event("shutdown")
    async def shutdown_event():
        logger.info("AsistanBro API shutting down")

    return application


app = create_app()


if __name__ == "__main__":
    import uvicorn

    server_config = config.get_server_config()
    uvicorn.run(
        "app.main:app",
        host=server_config.get("host", "0.0.0.0"),
        port=server_config.get("port", 8000),
        reload=True,
    )
