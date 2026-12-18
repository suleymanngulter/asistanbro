"""Tests for AgyProvider and its resilience integration."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from app.providers import errors as perr
from app.providers.agy_provider import AgyProvider
from app.providers.provider_factory import ProviderFactory
from app.providers.types import GenerateResult
from app.resilience import call_provider, reset_breakers

_FAKE_AGY_SCRIPT = """#!/usr/bin/env python3
import json
import os
import sys
import time

prompt = sys.argv[-1] if len(sys.argv) > 1 else ""
if "FAIL_QUOTA" in prompt:
    sys.stderr.write("Quota exhausted\\n")
    sys.exit(1)
if "FAIL_AUTH" in prompt:
    sys.stderr.write("Please login\\n")
    sys.exit(1)
if "FAIL_OTHER" in prompt:
    sys.stderr.write("boom\\n")
    sys.exit(2)
if "SLEEP" in prompt:
    time.sleep(5)

payload = {
    "argv": sys.argv[1:],
    "cwd": os.getcwd(),
    "stdin_tty": sys.stdin.isatty(),
}
sys.stdout.write(json.dumps(payload))
"""


@pytest.fixture(autouse=True)
def _clean_breakers():
    reset_breakers()
    yield
    reset_breakers()


@pytest.fixture
def fake_agy(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Create an executable fake agy script and configure env vars."""
    bin_path = tmp_path / "fake_agy.py"
    bin_path.write_text(_FAKE_AGY_SCRIPT, encoding="utf-8")
    bin_path.chmod(0o755)

    workspace = tmp_path / "ws"
    monkeypatch.setenv("AGY_BIN", str(bin_path))
    monkeypatch.setenv("AGY_WORKSPACE", str(workspace))
    monkeypatch.delenv("AGY_TIMEOUT_SECONDS", raising=False)
    return bin_path, workspace


def test_factory_registers_agy(fake_agy):
    assert "agy" in ProviderFactory.get_available_providers()
    provider = ProviderFactory.create_provider("agy")
    assert isinstance(provider, AgyProvider)


def test_missing_binary_raises_value_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    missing = tmp_path / "does-not-exist"
    monkeypatch.setenv("AGY_BIN", str(missing))
    with pytest.raises(ValueError, match="AGY_BIN"):
        AgyProvider()


def test_generate_response_success(fake_agy):
    _, workspace = fake_agy
    provider = AgyProvider()
    assert not workspace.exists()

    result = provider.generate_response("Hello world", temperature=0.2)

    assert workspace.is_dir()
    assert result.provider == "agy"
    assert result.model_name == AgyProvider.DEFAULT_MODEL
    assert result.estimated is True
    assert result.usage is not None

    payload = json.loads(result.text)
    assert payload["argv"] == [
        "--model",
        AgyProvider.DEFAULT_MODEL,
        "--mode",
        "plan",
        "--settings",
        json.dumps({"permissions": {"allow": []}}),
        "--print-timeout",
        "300s",
        "-p",
        "Question: Hello world",
    ]
    assert Path(payload["cwd"]).resolve() == workspace.resolve()
    assert payload["stdin_tty"] is False


def test_prompt_includes_system_message_and_context(fake_agy):
    provider = AgyProvider()
    result = provider.generate_response(
        "Explain this",
        system_message="Be concise.",
        context="x = 1",
    )
    payload = json.loads(result.text)
    assert payload["argv"][-1] == "Be concise.\n\nContext: x = 1\n\nQuestion: Explain this"


def test_invalid_model_raises_without_running_binary(fake_agy):
    _, workspace = fake_agy
    provider = AgyProvider()
    with pytest.raises(ValueError, match="Invalid agy model"):
        provider.generate_response("hello", model="x;rm")
    assert not workspace.exists()


@pytest.mark.parametrize(
    ("marker", "expected_exc"),
    [
        ("FAIL_QUOTA", perr.RateLimitError),
        ("FAIL_AUTH", perr.AuthError),
    ],
)
def test_nonzero_exit_classified_errors(fake_agy, marker, expected_exc):
    provider = AgyProvider()
    with pytest.raises(expected_exc):
        provider.generate_response(marker)


def test_nonzero_exit_other_error(fake_agy):
    provider = AgyProvider()
    with pytest.raises(perr.ProviderError) as exc_info:
        provider.generate_response("FAIL_OTHER")
    assert not isinstance(exc_info.value, (perr.RateLimitError, perr.AuthError))


def test_subprocess_timeout_raises_provider_timeout(
    fake_agy, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setenv("AGY_TIMEOUT_SECONDS", "1")
    provider = AgyProvider()

    def _raise_timeout(*args, **kwargs):
        raise subprocess.TimeoutExpired(cmd=args[0], timeout=16)

    monkeypatch.setattr("app.providers.agy_provider.subprocess.run", _raise_timeout)

    with pytest.raises(perr.ProviderTimeoutError):
        provider.generate_response("SLEEP")


@pytest.mark.asyncio
async def test_call_provider_does_not_retry_agy_but_retries_dummy(
    fake_agy, monkeypatch: pytest.MonkeyPatch
):
    settings = {
        "timeout_seconds": 5,
        "retry": {"max_attempts": 3, "base_delay": 0.0, "max_delay": 0.0},
        "breaker": {},
    }

    agy = AgyProvider()
    agy_calls = 0

    def _agy_fail(*args, **kwargs):
        nonlocal agy_calls
        agy_calls += 1
        raise perr.ProviderTimeoutError("timed out")

    monkeypatch.setattr(agy, "generate_response", _agy_fail)

    with pytest.raises(perr.ProviderTimeoutError):
        await call_provider(agy, settings, prompt="hi")
    assert agy_calls == 1

    class DummyProvider:
        name = "dummy"

        def __init__(self) -> None:
            self.calls = 0

        def generate_response(self, prompt: str, **kwargs) -> GenerateResult:
            self.calls += 1
            if self.calls == 1:
                raise perr.ProviderTimeoutError("transient")
            return GenerateResult(text="ok", estimated=True)

    dummy = DummyProvider()
    result = await call_provider(dummy, settings, prompt="hi")
    assert result.text == "ok"
    assert dummy.calls == 2


@pytest.mark.asyncio
async def test_call_provider_uses_provider_timeout_deadline(
    fake_agy, monkeypatch: pytest.MonkeyPatch
):
    captured: list[float] = []

    async def _capture_timeout(coro, timeout_seconds: float):
        captured.append(timeout_seconds)
        return await coro

    monkeypatch.setattr("app.resilience.provider_call.with_timeout", _capture_timeout)

    settings = {
        "timeout_seconds": 5,
        "retry": {"max_attempts": 1, "base_delay": 0.0, "max_delay": 0.0},
        "breaker": {},
    }

    agy = AgyProvider()
    monkeypatch.setattr(
        agy,
        "generate_response",
        lambda *a, **kw: GenerateResult(text="ok", estimated=True),
    )
    await call_provider(agy, settings, prompt="hi")

    class DummyProvider:
        name = "dummy"

        def generate_response(self, prompt: str, **kwargs) -> GenerateResult:
            return GenerateResult(text="ok", estimated=True)

    await call_provider(DummyProvider(), settings, prompt="hi")

    assert captured == [agy.timeout_seconds + 30, 5.0]
