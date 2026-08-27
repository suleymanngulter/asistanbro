"""Shared service singletons for routers (layout refactor / DI)."""

from __future__ import annotations

from app.config import config
from app.services.agent_service import AgentService
from app.services.cache_service import CacheService
from app.services.usage_service import UsageService

_cache_cfg = config.get_cache_config()

cache_service = CacheService(
    collection_name=_cache_cfg.get("collection_name", "asistan_bro_cache"),
    path=_cache_cfg.get("path", "./semantic_cache"),
)
usage_service = UsageService()
agent_service = AgentService(cache_service, usage_service=usage_service)
