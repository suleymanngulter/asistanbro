"""Provider failover tests F1–F4 (ADR-009 / checklist #7)."""

from __future__ import annotations

import pytest

from app.providers import errors as perr
from app.providers.types import GenerateResult, TokenUsage
from app.resilience import CircuitOpenError
from app.services import llm_router


class _SeqProvider:
    """Factory stub: each create_provider call gets the next scripted behavior."""

    def __init__(self, name: str, behavior):
        self.name = name
        self._behavior = behavior

    def get_default_model(self):
        return f"{self.name}-default"


@pytest.fixture
def resilience_settings():
    return {
        "timeout_seconds": 5,
        "retry": {
            "max_attempts": 1,
            "base_delay": 0.01,
            "max_delay": 0.01,
            "retry_on_rate_limit": False,
            "retry_after_5xx": False,
        },
        "breaker": {"failure_threshold": 99, "cooldown_seconds": 30},
    }


@pytest.mark.asyncio
async def test_f1_primary_healthy_skips_fallback(monkeypatch, resilience_settings):
    calls: list[str] = []

    def fake_create(*, provider_name, api_key=None, config=None):
        calls.append(provider_name)

        class P:
            name = provider_name

            def get_default_model(self):
                return "m-primary"

            def generate_response(self, *a, **k):
                return GenerateResult(
                    text="from-primary",
                    usage=TokenUsage(1, 2),
                    estimated=False,
                    provider=provider_name,
                    model_name="m-primary",
                )

        return P()

    monkeypatch.setattr(llm_router.ProviderFactory, "create_provider", fake_create)

    result = await llm_router.call_with_failover(
        primary_provider="groq",
        primary_model="m-primary",
        prompt="hi",
        resilience_settings=resilience_settings,
        allow_failover=True,
        fallback_provider="gemini",
        fallback_model="m-fallback",
        request_id="rid-f1",
    )
    assert result.text == "from-primary"
    assert result.provider == "groq"
    assert calls == ["groq"]


@pytest.mark.asyncio
async def test_f2_circuit_open_fails_over(monkeypatch, resilience_settings):
    calls: list[str] = []

    async def fake_call_provider(provider, settings, **kwargs):
        calls.append(provider.name)
        if provider.name == "groq":
            raise CircuitOpenError("groq", retry_after=10.0, reason="open")
        return GenerateResult(
            text="from-fallback",
            usage=TokenUsage(3, 4),
            estimated=False,
            provider="gemini",
            model_name="m-fallback",
        )

    def fake_create(*, provider_name, api_key=None, config=None):
        class P:
            name = provider_name

            def get_default_model(self):
                return "default"

        return P()

    monkeypatch.setattr(llm_router, "call_provider", fake_call_provider)
    monkeypatch.setattr(llm_router.ProviderFactory, "create_provider", fake_create)

    result = await llm_router.call_with_failover(
        primary_provider="groq",
        primary_model="m-primary",
        prompt="hi",
        resilience_settings=resilience_settings,
        allow_failover=True,
        fallback_provider="gemini",
        fallback_model="m-fallback",
        request_id="rid-f2",
    )
    assert result.text == "from-fallback"
    assert result.provider == "gemini"
    assert result.model_name == "m-fallback"
    assert calls == ["groq", "gemini"]


@pytest.mark.asyncio
async def test_f3_timeout_fails_over(monkeypatch, resilience_settings):
    calls: list[str] = []

    async def fake_call_provider(provider, settings, **kwargs):
        calls.append(provider.name)
        if provider.name == "groq":
            raise perr.ProviderTimeoutError("timed out")
        return GenerateResult(
            text="fallback-ok",
            provider="gemini",
            model_name="m-fallback",
            estimated=True,
        )

    def fake_create(*, provider_name, api_key=None, config=None):
        class P:
            name = provider_name

            def get_default_model(self):
                return "default"

        return P()

    monkeypatch.setattr(llm_router, "call_provider", fake_call_provider)
    monkeypatch.setattr(llm_router.ProviderFactory, "create_provider", fake_create)

    result = await llm_router.call_with_failover(
        primary_provider="groq",
        primary_model="m-primary",
        prompt="hi",
        resilience_settings=resilience_settings,
        allow_failover=True,
        fallback_provider="gemini",
        fallback_model="m-fallback",
    )
    assert result.provider == "gemini"
    assert calls == ["groq", "gemini"]


@pytest.mark.asyncio
async def test_f4_both_fail_raises(monkeypatch, resilience_settings):
    async def fake_call_provider(provider, settings, **kwargs):
        raise CircuitOpenError(provider.name, retry_after=5.0)

    def fake_create(*, provider_name, api_key=None, config=None):
        class P:
            name = provider_name

            def get_default_model(self):
                return "default"

        return P()

    monkeypatch.setattr(llm_router, "call_provider", fake_call_provider)
    monkeypatch.setattr(llm_router.ProviderFactory, "create_provider", fake_create)

    with pytest.raises(CircuitOpenError):
        await llm_router.call_with_failover(
            primary_provider="groq",
            primary_model="m-primary",
            prompt="hi",
            resilience_settings=resilience_settings,
            allow_failover=True,
            fallback_provider="gemini",
            fallback_model="m-fallback",
        )


@pytest.mark.asyncio
async def test_auth_error_fails_over(monkeypatch, resilience_settings):
    async def fake_call_provider(provider, settings, **kwargs):
        if provider.name == "groq":
            raise perr.AuthError("bad key")
        return GenerateResult(text="ok", provider="gemini", model_name="m-fb")

    def fake_create(*, provider_name, api_key=None, config=None):
        class P:
            name = provider_name

            def get_default_model(self):
                return "default"

        return P()

    monkeypatch.setattr(llm_router, "call_provider", fake_call_provider)
    monkeypatch.setattr(llm_router.ProviderFactory, "create_provider", fake_create)

    result = await llm_router.call_with_failover(
        primary_provider="groq",
        primary_model="m",
        prompt="hi",
        resilience_settings=resilience_settings,
        allow_failover=True,
        fallback_provider="gemini",
        fallback_model="m-fb",
    )
    assert result.provider == "gemini"


@pytest.mark.asyncio
async def test_value_error_does_not_failover(monkeypatch, resilience_settings):
    calls: list[str] = []

    async def fake_call_provider(provider, settings, **kwargs):
        calls.append(provider.name)
        raise ValueError("invalid config")

    def fake_create(*, provider_name, api_key=None, config=None):
        class P:
            name = provider_name

            def get_default_model(self):
                return "default"

        return P()

    monkeypatch.setattr(llm_router, "call_provider", fake_call_provider)
    monkeypatch.setattr(llm_router.ProviderFactory, "create_provider", fake_create)

    with pytest.raises(ValueError):
        await llm_router.call_with_failover(
            primary_provider="groq",
            primary_model="m",
            prompt="hi",
            resilience_settings=resilience_settings,
            allow_failover=True,
            fallback_provider="gemini",
            fallback_model="m-fb",
        )
    assert calls == ["groq"]


@pytest.mark.asyncio
async def test_explicit_provider_disables_failover(monkeypatch, resilience_settings):
    async def fake_call_provider(provider, settings, **kwargs):
        raise CircuitOpenError(provider.name, retry_after=1.0)

    def fake_create(*, provider_name, api_key=None, config=None):
        class P:
            name = provider_name

            def get_default_model(self):
                return "default"

        return P()

    monkeypatch.setattr(llm_router, "call_provider", fake_call_provider)
    monkeypatch.setattr(llm_router.ProviderFactory, "create_provider", fake_create)

    with pytest.raises(CircuitOpenError):
        await llm_router.call_with_failover(
            primary_provider="groq",
            primary_model="m",
            prompt="hi",
            resilience_settings=resilience_settings,
            allow_failover=False,
            fallback_provider="gemini",
            fallback_model="m-fb",
        )


def test_u10_ask_miss_uses_router(monkeypatch, client, auth_headers):
    """Smoke: /ask path goes through call_with_failover."""
    import app.api.routers.ask as ask_mod

    async def fake_router(**kwargs):
        return GenerateResult(
            text="generated-answer",
            usage=TokenUsage(5, 7),
            estimated=False,
            provider="stub",
            model_name="stub-model",
        )

    monkeypatch.setattr(ask_mod, "call_with_failover", fake_router)
    monkeypatch.setattr(ask_mod.cache_service, "query", lambda *a, **k: None)
    monkeypatch.setattr(ask_mod.cache_service, "add", lambda *a, **k: "id")

    r = client.post(
        "/ask",
        json={"prompt": "unique-failover-smoke-xyz", "project_context": ""},
        headers=auth_headers,
    )
    assert r.status_code == 200
    assert r.json()["answer"] == "generated-answer"
    assert r.json()["provider"] == "stub"
    assert r.json()["cached"] is False
