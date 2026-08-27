"""Resilience tests T1–T14 (ADR-003 / checklist #1)."""

from __future__ import annotations

import asyncio
import time

import pytest

from app.providers.errors import AuthError, ProviderHTTPError, RateLimitError
from app.providers.types import GenerateResult
from app.resilience import (
    CircuitOpenError,
    call_provider,
    get_breaker,
    reset_breakers,
    retry_async,
)
from app.resilience.retry import RetryPolicy, _backoff


class FakeProvider:
    name = "fake"

    def __init__(self, script: list):
        self.script = script
        self.calls = 0

    def generate_response(
        self,
        prompt: str,
        system_message=None,
        context=None,
        model=None,
        **kwargs,
    ):
        self.calls += 1
        action = self.script[min(self.calls - 1, len(self.script) - 1)]
        if action == "fail":
            raise RateLimitError("429")
        if action == "auth_fail":
            raise AuthError("bad key")
        if action == "5xx":
            raise ProviderHTTPError("server error", status_code=500)
        if action == "slow":
            time.sleep(1.0)
            return GenerateResult(text=f"late-{self.calls}", estimated=True)
        if action == "slow_ok":
            time.sleep(0.05)
            return GenerateResult(text=f"reply-{self.calls}", estimated=True)
        return GenerateResult(text=f"reply-{self.calls}", estimated=True)


def _settings(**overrides):
    base = {
        "timeout_seconds": 30,
        "retry": {
            "max_attempts": 3,
            "base_delay": 0.5,
            "max_delay": 8.0,
            "retry_on_rate_limit": True,
            "retry_after_5xx": False,
        },
        "breaker": {
            "failure_threshold": 5,
            "cooldown_seconds": 30,
        },
    }
    for key, value in overrides.items():
        if isinstance(value, dict) and key in base and isinstance(base[key], dict):
            base[key] = {**base[key], **value}
        else:
            base[key] = value
    return base


@pytest.fixture(autouse=True)
def _clean_breakers():
    reset_breakers()
    yield
    reset_breakers()


@pytest.fixture
def zero_backoff(monkeypatch):
    monkeypatch.setattr("app.resilience.retry._backoff", lambda *a, **k: 0.0)


@pytest.mark.asyncio
async def test_t1_retry_backoff_on_429(zero_backoff):
    provider = FakeProvider(["fail", "fail", "ok"])
    result = await call_provider(provider, _settings(), prompt="hi")
    assert result.text == "reply-3"
    assert provider.calls == 3


@pytest.mark.asyncio
async def test_t2_retry_exhausted(zero_backoff):
    provider = FakeProvider(["fail"])
    with pytest.raises(RateLimitError):
        await call_provider(provider, _settings(), prompt="hi")
    assert provider.calls == 3


@pytest.mark.asyncio
async def test_t3_5xx_retry_default_off(zero_backoff, caplog):
    provider = FakeProvider(["5xx"])
    with caplog.at_level("WARNING", logger="resilience.retry"):
        with pytest.raises(ProviderHTTPError):
            await call_provider(provider, _settings(), prompt="hi")
    assert provider.calls == 1
    assert "duplicate billing accepted" not in caplog.text


@pytest.mark.asyncio
async def test_t4_5xx_retry_on_logs(zero_backoff, caplog):
    provider = FakeProvider(["5xx", "ok"])
    settings = _settings(retry={"retry_after_5xx": True, "max_attempts": 3})
    with caplog.at_level("WARNING", logger="resilience.retry"):
        result = await call_provider(provider, settings, prompt="hi")
    assert result.text == "reply-2"
    assert provider.calls == 2
    assert "duplicate billing accepted" in caplog.text


@pytest.mark.asyncio
async def test_t5_timeout_triggers_retry(zero_backoff):
    provider = FakeProvider(["slow"])
    settings = _settings(timeout_seconds=0.1, retry={"max_attempts": 2})
    from app.providers.errors import ProviderTimeoutError

    with pytest.raises(ProviderTimeoutError):
        await call_provider(provider, settings, prompt="hi")
    assert provider.calls == 2


@pytest.mark.asyncio
async def test_t6_breaker_closed_to_open(zero_backoff):
    settings = _settings(
        retry={"max_attempts": 1},
        breaker={"failure_threshold": 5, "cooldown_seconds": 30},
    )
    for _ in range(5):
        provider = FakeProvider(["fail"])
        with pytest.raises(RateLimitError):
            await call_provider(provider, settings, prompt="hi")

    breaker = get_breaker("fake", settings["breaker"])
    assert breaker.state == breaker.OPEN

    blocked = FakeProvider(["ok"])
    with pytest.raises(CircuitOpenError):
        await call_provider(blocked, settings, prompt="hi")
    assert blocked.calls == 0


@pytest.mark.asyncio
async def test_t7_open_half_open_closed(zero_backoff, monkeypatch):
    settings = _settings(
        retry={"max_attempts": 1},
        breaker={"failure_threshold": 2, "cooldown_seconds": 10},
    )
    for _ in range(2):
        with pytest.raises(RateLimitError):
            await call_provider(FakeProvider(["fail"]), settings, prompt="hi")

    breaker = get_breaker("fake", settings["breaker"])
    assert breaker.state == breaker.OPEN

    # Force cooldown elapsed
    breaker._opened_at = time.monotonic() - 11

    result = await call_provider(FakeProvider(["ok"]), settings, prompt="hi")
    assert result.text.startswith("reply-")
    assert breaker.state == breaker.CLOSED


@pytest.mark.asyncio
async def test_t8_half_open_single_probe(zero_backoff):
    settings = _settings(
        retry={"max_attempts": 1},
        timeout_seconds=5,
        breaker={"failure_threshold": 1, "cooldown_seconds": 10},
    )
    with pytest.raises(RateLimitError):
        await call_provider(FakeProvider(["fail"]), settings, prompt="hi")

    breaker = get_breaker("fake", settings["breaker"])
    breaker._opened_at = time.monotonic() - 11

    slow = FakeProvider(["slow_ok"])
    fail_fast = FakeProvider(["ok"])

    async def first():
        return await call_provider(slow, settings, prompt="a")

    async def second():
        await asyncio.sleep(0.01)
        with pytest.raises(CircuitOpenError) as exc:
            await call_provider(fail_fast, settings, prompt="b")
        assert "probe in progress" in exc.value.reason

    results = await asyncio.gather(first(), second())
    assert results[0].text.startswith("reply-")
    assert fail_fast.calls == 0


@pytest.mark.asyncio
async def test_t9_half_open_failure_reopens(zero_backoff):
    settings = _settings(
        retry={"max_attempts": 1},
        breaker={"failure_threshold": 1, "cooldown_seconds": 10},
    )
    with pytest.raises(RateLimitError):
        await call_provider(FakeProvider(["fail"]), settings, prompt="hi")

    breaker = get_breaker("fake", settings["breaker"])
    breaker._opened_at = time.monotonic() - 11

    with pytest.raises(RateLimitError):
        await call_provider(FakeProvider(["fail"]), settings, prompt="hi")
    assert breaker.state == breaker.OPEN


@pytest.mark.asyncio
async def test_t10_auth_does_not_reset_counter(zero_backoff):
    settings = _settings(
        retry={"max_attempts": 1},
        breaker={"failure_threshold": 5, "cooldown_seconds": 30},
    )
    for _ in range(4):
        with pytest.raises(RateLimitError):
            await call_provider(FakeProvider(["fail"]), settings, prompt="hi")

    breaker = get_breaker("fake", settings["breaker"])
    assert breaker.consecutive_failures == 4
    assert breaker.state == breaker.CLOSED

    with pytest.raises(AuthError):
        await call_provider(FakeProvider(["auth_fail"]), settings, prompt="hi")
    assert breaker.consecutive_failures == 4

    with pytest.raises(RateLimitError):
        await call_provider(FakeProvider(["fail"]), settings, prompt="hi")
    assert breaker.state == breaker.OPEN


@pytest.mark.asyncio
async def test_t11_success_resets_streak(zero_backoff):
    settings = _settings(
        retry={"max_attempts": 1},
        breaker={"failure_threshold": 5},
    )
    for _ in range(4):
        with pytest.raises(RateLimitError):
            await call_provider(FakeProvider(["fail"]), settings, prompt="hi")

    await call_provider(FakeProvider(["ok"]), settings, prompt="hi")

    for _ in range(4):
        with pytest.raises(RateLimitError):
            await call_provider(FakeProvider(["fail"]), settings, prompt="hi")

    breaker = get_breaker("fake", settings["breaker"])
    assert breaker.state == breaker.CLOSED
    assert breaker.consecutive_failures == 4


@pytest.mark.asyncio
async def test_t12_concurrency_when_open(zero_backoff):
    settings = _settings(
        retry={"max_attempts": 1},
        breaker={"failure_threshold": 1},
    )
    with pytest.raises(RateLimitError):
        await call_provider(FakeProvider(["fail"]), settings, prompt="hi")

    async def attempt():
        with pytest.raises(CircuitOpenError):
            await call_provider(FakeProvider(["ok"]), settings, prompt="x")

    await asyncio.gather(*[attempt() for _ in range(50)])


@pytest.mark.asyncio
async def test_t13_sync_provider_contract(zero_backoff):
    provider = FakeProvider(["ok"])
    result = await call_provider(provider, _settings(), prompt="hi")
    assert result.text == "reply-1"
    assert provider.calls == 1


@pytest.mark.asyncio
async def test_t14_retries_count_as_one_failure(zero_backoff):
    settings = _settings(
        retry={"max_attempts": 3},
        breaker={"failure_threshold": 5},
    )
    provider = FakeProvider(["fail"])
    with pytest.raises(RateLimitError):
        await call_provider(provider, settings, prompt="hi")
    assert provider.calls == 3

    breaker = get_breaker("fake", settings["breaker"])
    assert breaker.consecutive_failures == 1

    for _ in range(4):
        with pytest.raises(RateLimitError):
            await call_provider(FakeProvider(["fail"]), settings, prompt="hi")
    assert breaker.state == breaker.OPEN


def test_backoff_bounded():
    for attempt in range(5):
        delay = _backoff(attempt, base=0.5, max_delay=8.0)
        assert 0 <= delay <= 8.0


@pytest.mark.asyncio
async def test_retry_async_fresh_coro(zero_backoff):
    calls = {"n": 0}

    async def factory():
        calls["n"] += 1
        if calls["n"] < 2:
            raise RateLimitError("429")
        return "ok"

    policy = RetryPolicy(max_attempts=3, retry_on_rate_limit=True)
    from app.resilience.provider_call import classify

    result = await retry_async(factory, policy, classify)
    assert result == "ok"
    assert calls["n"] == 2
