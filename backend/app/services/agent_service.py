"""Agent service for managing and executing AI agents."""

from __future__ import annotations

import asyncio
import time
from typing import Dict, List, Optional, Any, Tuple

from app.providers.provider_factory import ProviderFactory
from app.providers.types import TokenUsage, usage_from_texts
from app.services.cache_service import CacheService
from app.services.usage_service import UsageService
from app.services.pricing import cost_usd
from app.config import config
from app.utils.logger import logger
from app.resilience import call_provider


class AgentService:
    """Service for managing and executing AI agents."""

    def __init__(
        self,
        cache_service: CacheService,
        usage_service: Optional[UsageService] = None,
    ):
        self.cache_service = cache_service
        self.usage_service = usage_service
        self._agent_cache = {}

    def get_agent(self, agent_name: str) -> Optional[Dict[str, Any]]:
        agent_config = config.get_agent_config(agent_name)
        if agent_config:
            return {"name": agent_name, **agent_config}
        return None

    def get_all_agents(self) -> Dict[str, Dict[str, Any]]:
        agents = config.get_all_agents()
        return {name: {"name": name, **cfg} for name, cfg in agents.items()}

    def _usage_from_meta(
        self, meta: dict, prompt: str, answer: str
    ) -> tuple[TokenUsage, bool]:
        try:
            pt = int(meta.get("prompt_tokens"))
            ct = int(meta.get("completion_tokens"))
            return (
                TokenUsage(prompt_tokens=pt, completion_tokens=ct),
                bool(meta.get("estimated", False)),
            )
        except (TypeError, ValueError):
            return usage_from_texts(prompt, answer), True

    def _record(
        self,
        *,
        provider: Optional[str],
        model: Optional[str],
        usage: TokenUsage,
        cached: bool,
        estimated: bool,
        latency_ms: float,
        request_id: Optional[str],
        saved_cost_usd: float = 0.0,
        cost: float = 0.0,
    ) -> None:
        if not self.usage_service:
            return
        self.usage_service.record(
            provider=provider,
            model=model,
            usage=usage,
            cost_usd=cost,
            cached=cached,
            saved_cost_usd=saved_cost_usd,
            estimated=estimated,
            latency_ms=latency_ms,
            request_id=request_id,
        )

    async def execute_agent(
        self,
        agent_name: str,
        prompt: str,
        context: Optional[str] = None,
        use_cache: bool = True,
        request_id: Optional[str] = None,
        api_key_id: str = "default",
    ) -> Tuple[str, bool, Optional[str], Optional[str]]:
        agent_config = self.get_agent(agent_name)
        if not agent_config:
            raise ValueError(f"Agent '{agent_name}' not found")

        provider_name = agent_config.get("provider") or "unknown"
        model_name = agent_config.get("model") or "default"
        temperature = float(agent_config.get("temperature", 0.7))
        pricing = config.get_pricing_config()
        threshold = config.get_cache_config().get("threshold", 0.3)

        if use_cache:
            cache_result = self.cache_service.query(
                prompt,
                threshold=threshold,
                api_key_id=api_key_id,
                provider=provider_name,
                model=model_name,
                temperature=temperature,
                agent_name=agent_name,
            )
            if cache_result:
                response_text, _, meta = cache_result
                logger.info(f"Cache hit for agent {agent_name}")
                usage, estimated = self._usage_from_meta(
                    meta, prompt, response_text
                )
                saved = cost_usd(
                    provider_name,
                    model_name,
                    usage,
                    pricing,
                )
                self._record(
                    provider=provider_name,
                    model=model_name,
                    usage=usage,
                    cached=True,
                    estimated=estimated,
                    latency_ms=0.0,
                    request_id=request_id,
                    saved_cost_usd=saved,
                    cost=0.0,
                )
                return (response_text, True, provider_name, model_name)

        system_message = agent_config.get("system_message", "")
        provider = ProviderFactory.create_provider(
            provider_name=provider_name,
            api_key=None,
            config={
                "model": model_name,
                "temperature": temperature,
                "max_tokens": agent_config.get("max_tokens", 2048),
            },
        )

        logger.info(
            f"Executing agent {agent_name} with {provider_name}/{model_name}"
        )
        t0 = time.perf_counter()
        result = await call_provider(
            provider,
            config.get_resilience_config(),
            prompt=prompt,
            system_message=system_message,
            context=context,
            model=model_name,
        )
        latency_ms = (time.perf_counter() - t0) * 1000.0

        usage = result.usage or usage_from_texts(prompt, result.text)
        estimated = result.estimated if result.usage else True
        spent = cost_usd(
            provider_name,
            model_name,
            usage,
            pricing,
        )
        self._record(
            provider=provider_name,
            model=model_name,
            usage=usage,
            cached=False,
            estimated=estimated,
            latency_ms=latency_ms,
            request_id=request_id,
            cost=spent,
            saved_cost_usd=0.0,
        )

        if use_cache:
            self.cache_service.add(
                query_text=prompt,
                response=result.text,
                metadata={
                    "prompt_tokens": usage.prompt_tokens,
                    "completion_tokens": usage.completion_tokens,
                    "estimated": estimated,
                },
                api_key_id=api_key_id,
                provider=provider_name,
                model=model_name,
                temperature=temperature,
                agent_name=agent_name,
            )

        return (result.text, False, provider_name, model_name)

    async def execute_multiple_agents(
        self,
        agent_names: List[str],
        prompt: str,
        context: Optional[str] = None,
        use_cache: bool = True,
        request_id: Optional[str] = None,
        api_key_id: str = "default",
    ) -> Dict[str, Dict[str, Any]]:
        if not agent_names:
            return {}

        all_agents = self.get_all_agents()
        for agent_name in agent_names:
            if agent_name not in all_agents:
                raise ValueError(f"Agent '{agent_name}' not found")

        tasks = [
            self._execute_agent_safe(
                agent_name,
                prompt,
                context,
                use_cache,
                request_id,
                api_key_id,
            )
            for agent_name in agent_names
        ]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        agent_responses: Dict[str, Dict[str, Any]] = {}
        for i, result in enumerate(results):
            agent_name = agent_names[i]
            if isinstance(result, Exception):
                logger.error(f"Error executing agent {agent_name}: {result}")
                agent_responses[agent_name] = {
                    "answer": f"Error: {str(result)}",
                    "cached": False,
                    "provider": None,
                    "model": None,
                    "error": True,
                }
            else:
                response, cached, provider, model = result
                agent_responses[agent_name] = {
                    "answer": response,
                    "cached": cached,
                    "provider": provider,
                    "model": model,
                    "error": False,
                }
        return agent_responses

    async def _execute_agent_safe(
        self,
        agent_name: str,
        prompt: str,
        context: Optional[str],
        use_cache: bool,
        request_id: Optional[str],
        api_key_id: str = "default",
    ) -> Tuple[str, bool, Optional[str], Optional[str]]:
        try:
            return await self.execute_agent(
                agent_name,
                prompt,
                context,
                use_cache,
                request_id,
                api_key_id,
            )
        except Exception as e:
            logger.error(f"Error in agent {agent_name}: {e}")
            raise

    def combine_responses(
        self,
        agent_responses: Dict[str, Dict[str, Any]],
        format: str = "combined",
    ) -> str:
        if not agent_responses:
            return ""

        if format == "combined":
            parts = []
            for agent_name, response_data in agent_responses.items():
                if response_data.get("error"):
                    continue
                answer = response_data.get("answer", "")
                if answer:
                    parts.append(
                        f"## {agent_name.replace('_', ' ').title()}\n\n{answer}\n"
                    )
            return "\n---\n\n".join(parts)

        if format == "separated":
            parts = []
            for agent_name, response_data in agent_responses.items():
                if response_data.get("error"):
                    parts.append(
                        f"### {agent_name.replace('_', ' ').title()}\n\n*Error occurred*\n"
                    )
                    continue
                answer = response_data.get("answer", "")
                cached = response_data.get("cached", False)
                cache_indicator = " (from cache)" if cached else ""
                parts.append(
                    f"### {agent_name.replace('_', ' ').title()}{cache_indicator}\n\n{answer}\n"
                )
            return "\n\n".join(parts)

        if format == "summary":
            summary_parts = [f"**{len(agent_responses)} agent(s) responded:**\n"]
            for agent_name, response_data in agent_responses.items():
                if response_data.get("error"):
                    summary_parts.append(f"- {agent_name}: Error occurred")
                else:
                    answer = response_data.get("answer", "")
                    summary = (
                        answer[:200] + "..." if len(answer) > 200 else answer
                    )
                    summary_parts.append(f"- {agent_name}: {summary}")
            return "\n".join(summary_parts)

        return "\n\n".join(
            [
                response_data.get("answer", "")
                for response_data in agent_responses.values()
                if not response_data.get("error")
            ]
        )
