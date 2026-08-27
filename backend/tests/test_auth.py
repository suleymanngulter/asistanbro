"""Auth + CORS tests A1–A11 (ADR-004 / checklist #2)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.middleware.auth import _timing_safe


@pytest.fixture
def app_docs_off():
    return create_app(api_key="test-key-123", expose_docs=False)


def test_a1_ask_without_key_is_401(client):
    r = client.post("/ask", json={"prompt": "hi", "project_context": ""})
    assert r.status_code == 401
    assert r.headers.get("www-authenticate") == "ApiKey"
    assert "missing or invalid" in r.json()["detail"]


def test_a2_wrong_key_is_401(client):
    r = client.post(
        "/ask",
        json={"prompt": "hi", "project_context": ""},
        headers={"X-API-Key": "wrong"},
    )
    assert r.status_code == 401
    assert "missing or invalid" in r.json()["detail"]


def test_a3_valid_key_reaches_router(client, auth_headers):
    r = client.post(
        "/ask",
        json={"prompt": "hi", "project_context": ""},
        headers=auth_headers,
    )
    assert r.status_code != 401


def test_a4_bearer_accepted(client, api_key):
    r = client.post(
        "/ask",
        json={"prompt": "hi", "project_context": ""},
        headers={"Authorization": f"Bearer {api_key}"},
    )
    assert r.status_code != 401


def test_a5_health_exempt(client):
    r = client.get("/health")
    assert r.status_code == 200


def test_a6_docs_exempt_when_enabled(client):
    assert client.get("/docs").status_code == 200
    assert client.get("/redoc").status_code == 200


def test_a6_docs_protected_when_disabled(app_docs_off):
    c = TestClient(app_docs_off)
    assert c.get("/docs").status_code in (401, 404)
    # openapi disabled → 404 from FastAPI; if path existed would be 401
    r = c.get("/openapi.json")
    assert r.status_code in (401, 404)


def test_a7_non_ascii_compare_returns_false_not_raise():
    # httpx TestClient cannot send non-ASCII header values (ASCII encode).
    # Guard the middleware helper directly — must not raise.
    assert _timing_safe("tëst✓", "test-key-123") is False


def test_a7_short_and_long_wrong_key_401_not_500(client):
    for bad in ("x", "x" * 200):
        r = client.post(
            "/ask",
            json={"prompt": "hi", "project_context": ""},
            headers={"X-API-Key": bad},
        )
        assert r.status_code == 401, bad


def test_a8_bare_bearer_is_401(client):
    r = client.post(
        "/ask",
        json={"prompt": "hi", "project_context": ""},
        headers={"Authorization": "Bearer "},
    )
    assert r.status_code == 401


def test_a9_health_trailing_slash(client):
    r = client.get("/health/")
    # Starlette may 307 redirect; follow or accept 200 on normalized path
    if r.status_code in (307, 308):
        r = client.get(r.headers["location"])
    assert r.status_code == 200


def test_a10_cors_rejects_unknown_origin(client):
    r = client.options(
        "/ask",
        headers={
            "Origin": "http://evil.com",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "X-API-Key",
        },
    )
    # Disallowed origin: no ACAO header (or not evil.com)
    assert r.headers.get("access-control-allow-origin") not in (
        "http://evil.com",
        "*",
    )


def test_a11_cors_allows_localhost(client):
    r = client.options(
        "/ask",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "X-API-Key,Content-Type",
        },
    )
    assert r.status_code in (200, 204)
    assert r.headers.get("access-control-allow-origin") == "http://localhost:5173"
    allow_headers = r.headers.get("access-control-allow-headers", "").lower()
    assert "x-api-key" in allow_headers


def test_timing_safe_length_mismatch_false():
    assert _timing_safe("short", "test-key-123") is False
    assert _timing_safe("test-key-123", "test-key-123") is True
