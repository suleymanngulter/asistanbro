"""Usage / GenerateResult / pricing tests U1–U10 (ADR-006)."""

from __future__ import annotations

import tempfile
from pathlib import Path

import pytest

from app.providers.types import GenerateResult, TokenUsage, estimate_tokens, usage_from_texts
from app.services.pricing import cost_usd, pricing_key
from app.services.usage_service import UsageService


@pytest.fixture
def pricing():
    return {
        "default_per_million": {"prompt": 1.0, "completion": 2.0},
        "models": {
            "groq/llama-3.3-70b-versatile": {"prompt": 0.59, "completion": 0.79},
        },
    }


@pytest.fixture
def usage_db(tmp_path):
    svc = UsageService(db_path=tmp_path / "usage.sqlite")
    yield svc
    svc.close()


def test_u1_generate_result_with_real_usage():
    usage = TokenUsage(prompt_tokens=10, completion_tokens=20)
    result = GenerateResult(text="hello", usage=usage, estimated=False)
    assert result.estimated is False
    assert result.usage.total_tokens == 30


def test_u2_estimate_when_no_usage():
    usage = usage_from_texts("abcd" * 10, "efgh" * 5)
    result = GenerateResult(text="x", usage=usage, estimated=True)
    assert result.estimated is True
    assert usage.prompt_tokens == estimate_tokens("abcd" * 10)
    assert usage.completion_tokens == estimate_tokens("efgh" * 5)


def test_u3_cost_from_pricing_table(pricing):
    usage = TokenUsage(prompt_tokens=1_000_000, completion_tokens=1_000_000)
    c = cost_usd("groq", "llama-3.3-70b-versatile", usage, pricing)
    assert c == pytest.approx(0.59 + 0.79)
    # unknown model → default
    c2 = cost_usd("other", "m", usage, pricing)
    assert c2 == pytest.approx(1.0 + 2.0)
    assert pricing_key("Groq", "Llama") == "groq/llama"


def test_u4_miss_record(usage_db, pricing):
    usage = TokenUsage(100, 200)
    spent = cost_usd("groq", "llama-3.3-70b-versatile", usage, pricing)
    usage_db.record(
        provider="groq",
        model="llama-3.3-70b-versatile",
        usage=usage,
        cost_usd=spent,
        cached=False,
        saved_cost_usd=0.0,
        estimated=False,
        latency_ms=12.5,
        request_id="r1",
    )
    s = usage_db.summarize()
    assert s["calls"] == 1
    assert s["cache_hits"] == 0
    assert s["total_cost_usd"] == pytest.approx(spent)
    assert s["total_saved_usd"] == 0.0


def test_u5_hit_record(usage_db, pricing):
    usage = TokenUsage(100, 200)
    saved = cost_usd("groq", "llama-3.3-70b-versatile", usage, pricing)
    usage_db.record(
        provider="groq",
        model="llama-3.3-70b-versatile",
        usage=usage,
        cost_usd=0.0,
        cached=True,
        saved_cost_usd=saved,
        estimated=False,
        request_id="r2",
    )
    s = usage_db.summarize()
    assert s["cache_hits"] == 1
    assert s["total_cost_usd"] == 0.0
    assert s["total_saved_usd"] == pytest.approx(saved)


def test_u6_legacy_cache_hit_estimate(usage_db, pricing):
    # Simulate metadata-less hit: estimate then record
    usage = usage_from_texts("prompt text here", "answer text here")
    saved = cost_usd("unknown", "unknown", usage, pricing)
    usage_db.record(
        provider="unknown",
        model="unknown",
        usage=usage,
        cost_usd=0.0,
        cached=True,
        saved_cost_usd=saved,
        estimated=True,
    )
    s = usage_db.summarize()
    assert s["estimated_calls"] == 1
    assert s["total_saved_usd"] > 0


def test_u7_summarize_combines(usage_db, pricing):
    u = TokenUsage(1000, 1000)
    spent = cost_usd("groq", "llama-3.3-70b-versatile", u, pricing)
    usage_db.record(
        provider="groq",
        model="llama-3.3-70b-versatile",
        usage=u,
        cost_usd=spent,
        cached=False,
        saved_cost_usd=0,
    )
    usage_db.record(
        provider="groq",
        model="llama-3.3-70b-versatile",
        usage=u,
        cost_usd=0,
        cached=True,
        saved_cost_usd=spent,
    )
    s = usage_db.summarize()
    assert s["calls"] == 2
    assert s["cache_hits"] == 1
    assert s["total_cost_usd"] == pytest.approx(spent)
    assert s["total_saved_usd"] == pytest.approx(spent)


def test_u8_usage_summary_requires_auth(client):
    r = client.get("/usage/summary")
    assert r.status_code == 401


def test_u8b_usage_summary_with_auth(client, auth_headers):
    r = client.get("/usage/summary", headers=auth_headers)
    assert r.status_code == 200
    data = r.json()
    assert "total_cost_usd" in data
    assert "total_saved_usd" in data
    assert "calls" in data


def test_u9_resilience_fake_returns_generate_result():
    from tests.resilience.test_resilience import FakeProvider

    p = FakeProvider(["ok"])
    out = p.generate_response("hi")
    assert isinstance(out, GenerateResult)
    assert out.text == "reply-1"


@pytest.mark.asyncio
async def test_u10_ask_miss_returns_result_text(monkeypatch, client, auth_headers):
    from app.providers.types import GenerateResult, TokenUsage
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
        json={"prompt": "unique-u10-prompt-xyz", "project_context": ""},
        headers=auth_headers,
    )
    assert r.status_code == 200
    assert r.json()["answer"] == "generated-answer"
    assert r.json()["cached"] is False
