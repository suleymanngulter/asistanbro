"""Ask endpoint for AI queries."""

from __future__ import annotations

import time
from uuid import uuid4

from fastapi import APIRouter, Header, HTTPException, Request
from sentence_transformers import SentenceTransformer

from app.api.deps import agent_service, cache_service, usage_service
from app.api.schemas.request_models import AskRequest, AskResponse, AgentResponse
from app.config import config
from app.providers.types import GenerateResult, TokenUsage, usage_from_texts
from app.resilience import CircuitOpenError
from app.services.llm_router import call_with_failover
from app.services.pricing import cost_usd
from app.utils.logger import logger

router = APIRouter(prefix="/ask", tags=["ask"])

cache_config = config.get_cache_config()

embedding_config = config.get_embedding_config()
embedding_model_name = embedding_config.get("model", "all-MiniLM-L6-v2")
try:
    embedding_model = SentenceTransformer(embedding_model_name)
except Exception as e:
    logger.warning(f"Failed to load embedding model {embedding_model_name}: {e}")
    embedding_model = None


def _usage_from_cache_meta(
    meta: dict,
    prompt: str,
    answer: str,
) -> tuple[TokenUsage, bool]:
    """Build TokenUsage from cache metadata; fall back to estimate (U6)."""
    try:
        pt = int(meta.get("prompt_tokens"))
        ct = int(meta.get("completion_tokens"))
        estimated = bool(meta.get("estimated", False))
        return TokenUsage(prompt_tokens=pt, completion_tokens=ct), estimated
    except (TypeError, ValueError):
        return usage_from_texts(prompt, answer), True


def _record_hit(
    *,
    provider: str | None,
    model: str | None,
    usage: TokenUsage,
    estimated: bool,
    request_id: str,
) -> None:
    pricing = config.get_pricing_config()
    saved = cost_usd(provider or "unknown", model or "unknown", usage, pricing)
    usage_service.record(
        provider=provider,
        model=model,
        usage=usage,
        cost_usd=0.0,
        cached=True,
        saved_cost_usd=saved,
        estimated=estimated,
        latency_ms=0.0,
        request_id=request_id,
    )


def _serve_cache_hit(
    *,
    cache_result: tuple,
    query_text: str,
    fallback_provider: str,
    fallback_model: str,
    request_id: str,
) -> AskResponse:
    response_text, distance, meta = cache_result
    logger.info(f"Cache hit for query (distance: {distance:.3f})")
    provider = meta.get("provider") or fallback_provider
    model = meta.get("model") or fallback_model
    usage, estimated = _usage_from_cache_meta(meta, query_text, response_text)
    _record_hit(
        provider=provider,
        model=model,
        usage=usage,
        estimated=estimated,
        request_id=request_id,
    )
    return AskResponse(
        answer=response_text,
        cached=True,
        provider=provider,
        model=model,
    )


def _api_key_id(http_request: Request) -> str:
    return getattr(http_request.state, "api_key_id", None) or "default"


@router.post("", response_model=AskResponse)
async def ask(
    body: AskRequest,
    http_request: Request,
    x_request_id: str | None = Header(default=None, alias="X-Request-ID"),
):
    """Ask the AI assistant (single or multi-agent mode)."""
    query_text = body.prompt.strip()
    request_id = x_request_id or str(uuid4())
    api_key_id = _api_key_id(http_request)

    if body.agents and len(body.agents) > 0:
        try:
            logger.info(f"Agent mode: executing {len(body.agents)} agents")
            agent_responses = await agent_service.execute_multiple_agents(
                agent_names=body.agents,
                prompt=query_text,
                context=body.project_context,
                use_cache=True,
                request_id=request_id,
                api_key_id=api_key_id,
            )
            combined_answer = agent_service.combine_responses(
                agent_responses, format="combined"
            )
            agent_response_models = {
                agent_name: AgentResponse(
                    answer=resp.get("answer", ""),
                    cached=resp.get("cached", False),
                    provider=resp.get("provider"),
                    model=resp.get("model"),
                    error=resp.get("error", False),
                )
                for agent_name, resp in agent_responses.items()
            }
            all_cached = all(
                resp.get("cached", False)
                for resp in agent_responses.values()
                if not resp.get("error", False)
            )
            return AskResponse(
                answer=combined_answer,
                cached=all_cached,
                provider=None,
                model=None,
                agents_used=body.agents,
                agent_responses=agent_response_models,
            )
        except ValueError as e:
            logger.error(f"Agent validation error: {e}")
            raise HTTPException(status_code=400, detail=f"Validation error: {str(e)}")
        except Exception as e:
            logger.error(f"Agent execution error: {e}", exc_info=True)
            raise HTTPException(
                status_code=500, detail=f"Failed to execute agents: {str(e)}"
            )

    routing = config.get_routing_config()
    primary_cfg = routing.get("primary") or {}
    fallback_cfg = routing.get("fallback") or {}

    # Explicit body.provider → deterministic single-provider path (no failover).
    allow_failover = body.provider is None
    if body.provider:
        provider_name = body.provider
        model_name = body.model or primary_cfg.get("model") or config.get(
            "provider.model", "default"
        )
    else:
        provider_name = primary_cfg.get("provider") or config.get(
            "provider.name", "groq"
        )
        model_name = body.model or primary_cfg.get("model") or config.get(
            "provider.model", "default"
        )

    fallback_provider = fallback_cfg.get("provider")
    fallback_model = fallback_cfg.get("model")
    if allow_failover and (not fallback_provider or not fallback_model):
        allow_failover = False

    provider_config = config.get_provider_config()
    temperature = float(provider_config.get("temperature", 0.7))
    max_tokens = int(provider_config.get("max_tokens", 2048))
    cache_threshold = cache_config.get("threshold", 0.3)

    # Double cache lookup: primary scope → (if failover) fallback scope.
    cache_result = cache_service.query(
        query_text,
        threshold=cache_threshold,
        api_key_id=api_key_id,
        provider=provider_name,
        model=model_name,
        temperature=temperature,
        agent_name="default",
    )
    if cache_result:
        return _serve_cache_hit(
            cache_result=cache_result,
            query_text=query_text,
            fallback_provider=provider_name,
            fallback_model=model_name,
            request_id=request_id,
        )

    if allow_failover and fallback_provider and fallback_model:
        fb_hit = cache_service.query(
            query_text,
            threshold=cache_threshold,
            api_key_id=api_key_id,
            provider=fallback_provider,
            model=fallback_model,
            temperature=temperature,
            agent_name="default",
        )
        if fb_hit:
            return _serve_cache_hit(
                cache_result=fb_hit,
                query_text=query_text,
                fallback_provider=fallback_provider,
                fallback_model=fallback_model,
                request_id=request_id,
            )

    try:
        system_message = config.get_system_message()
        resilience_settings = config.get_resilience_config()
        pricing = config.get_pricing_config()

        logger.info(
            "Generating response using %s (%s)%s",
            provider_name,
            model_name,
            " [failover enabled]" if allow_failover else "",
        )
        t0 = time.perf_counter()
        result: GenerateResult = await call_with_failover(
            primary_provider=provider_name,
            primary_model=model_name,
            prompt=query_text,
            system_message=system_message,
            context=body.project_context,
            temperature=temperature,
            max_tokens=max_tokens,
            resilience_settings=resilience_settings,
            request_id=request_id,
            allow_failover=allow_failover,
            fallback_provider=fallback_provider,
            fallback_model=fallback_model,
        )
        latency_ms = (time.perf_counter() - t0) * 1000.0

        resolved_provider = result.provider or provider_name
        resolved_model = result.model_name or model_name or "default"
        usage = result.usage or usage_from_texts(query_text, result.text)
        estimated = result.estimated if result.usage else True
        spent = cost_usd(resolved_provider, resolved_model, usage, pricing)

        usage_service.record(
            provider=resolved_provider,
            model=resolved_model,
            usage=usage,
            cost_usd=spent,
            cached=False,
            saved_cost_usd=0.0,
            estimated=estimated,
            latency_ms=latency_ms,
            request_id=request_id,
        )

        cache_service.add(
            query_text=query_text,
            response=result.text,
            metadata={
                "prompt_tokens": usage.prompt_tokens,
                "completion_tokens": usage.completion_tokens,
                "estimated": estimated,
            },
            api_key_id=api_key_id,
            provider=resolved_provider,
            model=resolved_model,
            temperature=temperature,
            agent_name="default",
        )

        return AskResponse(
            answer=result.text,
            cached=False,
            provider=resolved_provider,
            model=resolved_model,
        )

    except CircuitOpenError as e:
        logger.warning(f"Circuit open for {e.provider}: {e.reason}")
        headers = {}
        if e.retry_after > 0:
            headers["Retry-After"] = str(int(e.retry_after) + 1)
        raise HTTPException(
            status_code=503,
            detail=f"{e.provider} is currently unavailable: {e.reason}",
            headers=headers or None,
        )
    except ValueError as e:
        logger.error(f"Validation error: {e}")
        raise HTTPException(status_code=400, detail=f"Validation error: {str(e)}")
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"AI generation error: {e}", exc_info=True)
        raise HTTPException(
            status_code=503,
            detail="Failed to generate response. Primary and fallback providers unavailable.",
        )
