"""Rate limit + request-id tests R1–R11 (ADR-005 / checklist #4)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture
def limited_app():
    return create_app(
        api_key="test-key-123",
        expose_docs=True,
        rate_limit={"requests_per_window": 3, "window_seconds": 60},
    )


@pytest.fixture
def limited_client(limited_app):
    return TestClient(limited_app)


@pytest.fixture
def auth_h():
    return {"X-API-Key": "test-key-123"}


def _ask(client, headers=None, **extra):
    h = dict(headers or {})
    return client.post(
        "/ask",
        json={"prompt": "hi", "project_context": ""},
        headers=h,
        **extra,
    )


def test_r1_valid_key_has_request_id(client, auth_headers):
    r = _ask(client, auth_headers)
    assert r.status_code != 401
    assert r.headers.get("x-request-id")


def test_r2_client_request_id_echoed(client, auth_headers):
    h = {**auth_headers, "X-Request-ID": "abc-correlation-1"}
    r = client.get("/health", headers={"X-Request-ID": "abc-correlation-1"})
    assert r.status_code == 200
    assert r.headers.get("x-request-id") == "abc-correlation-1"

    r2 = _ask(client, h)
    assert r2.headers.get("x-request-id") == "abc-correlation-1"


def test_r3_missing_request_id_generated(client, auth_headers):
    r = _ask(client, auth_headers)
    rid = r.headers.get("x-request-id")
    assert rid
    assert len(rid) >= 8


def test_r4_rate_limit_exceeded(limited_client, auth_h):
    # Exhaust window (limit=3). /ask may 200/422/500 — only care about 429 on 4th.
    statuses = []
    for _ in range(3):
        statuses.append(_ask(limited_client, auth_h).status_code)
    assert all(s != 429 for s in statuses)

    r = _ask(limited_client, auth_h)
    assert r.status_code == 429
    assert "rate limit" in r.json()["detail"]
    assert r.headers.get("retry-after")
    assert r.headers.get("x-ratelimit-limit") == "3"
    # 429 still correlated
    assert r.headers.get("x-request-id")


def test_r5_health_exempt_from_rate_limit(limited_client):
    for _ in range(10):
        assert limited_client.get("/health").status_code == 200


def test_r6_authenticated_routes_share_bucket(limited_client, auth_h):
    # Mix /usage/summary and /ask against same low limit
    assert limited_client.get("/usage/summary", headers=auth_h).status_code == 200
    assert limited_client.get("/agents", headers=auth_h).status_code == 200
    assert _ask(limited_client, auth_h).status_code != 429
    r = limited_client.get("/config", headers=auth_h)
    assert r.status_code == 429


def test_r7_wrong_key_is_401_not_429(limited_client):
    # Even after exhausting with good key...
    for _ in range(3):
        _ask(limited_client, {"X-API-Key": "test-key-123"})
    r = _ask(limited_client, {"X-API-Key": "wrong"})
    assert r.status_code == 401
    assert r.headers.get("x-request-id")


def test_r8_missing_key_is_401(limited_client):
    r = _ask(limited_client)
    assert r.status_code == 401
    assert r.headers.get("x-request-id")


def test_r9_window_reset(limited_client, auth_h, monkeypatch):
    clock = {"t": 1000.0}

    def fake_monotonic():
        return clock["t"]

    monkeypatch.setattr(
        "app.middleware.rate_limit.time.monotonic", fake_monotonic
    )

    for _ in range(3):
        assert _ask(limited_client, auth_h).status_code != 429
    assert _ask(limited_client, auth_h).status_code == 429

    clock["t"] += 61.0  # advance past window
    assert _ask(limited_client, auth_h).status_code != 429


def test_r10_auth_before_rate_limit_when_exhausted(limited_client, auth_h):
    """Limit full + wrong key → 401, never 429."""
    for _ in range(3):
        _ask(limited_client, auth_h)
    assert _ask(limited_client, auth_h).status_code == 429

    r = _ask(limited_client, {"X-API-Key": "totally-wrong"})
    assert r.status_code == 401
    assert r.headers.get("x-request-id")


def test_r11_cors_preflight_allows_request_id(client):
    r = client.options(
        "/ask",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "X-API-Key,X-Request-ID,Content-Type",
        },
    )
    assert r.status_code in (200, 204)
    allow = r.headers.get("access-control-allow-headers", "").lower()
    assert "x-request-id" in allow
