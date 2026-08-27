"""Shared pytest fixtures. API key must be set before main imports in other modules."""

from __future__ import annotations

import os

# Before any test module imports main:app
os.environ.setdefault("ASISTANBRO_API_KEY", "test-key-123")

import pytest
from fastapi.testclient import TestClient
from httpx import ASGITransport, AsyncClient

from app.main import create_app
from app.resilience import reset_breakers

TEST_API_KEY = "test-key-123"


@pytest.fixture(autouse=True)
def _reset_resilience_state():
    """Circuit breakers are process-global; clear between tests."""
    reset_breakers()
    yield
    reset_breakers()


@pytest.fixture
def api_key() -> str:
    return TEST_API_KEY


@pytest.fixture
def auth_headers(api_key: str) -> dict:
    return {"X-API-Key": api_key}


@pytest.fixture
def app():
    return create_app(api_key=TEST_API_KEY, expose_docs=True)


@pytest.fixture
def client(app):
    return TestClient(app)


@pytest.fixture
async def async_client(app):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
