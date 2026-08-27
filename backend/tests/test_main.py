"""Tests for main API endpoints."""

import pytest


class TestHealthEndpoint:
    """Tests for health endpoint."""

    def test_health_check(self, client):
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert "providers" in data
        assert isinstance(data["providers"], list)


class TestConfigEndpoint:
    """Tests for config endpoint."""

    def test_get_config(self, client, auth_headers):
        response = client.get("/config", headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert "config" in data
        assert "provider" in data["config"]
        assert "cache" in data["config"]


class TestAskEndpoint:
    """Tests for ask endpoint."""

    def test_ask_without_prompt(self, client, auth_headers):
        response = client.post("/ask", json={}, headers=auth_headers)
        assert response.status_code == 422

    def test_ask_with_empty_prompt(self, client, auth_headers):
        response = client.post(
            "/ask", json={"prompt": "   "}, headers=auth_headers
        )
        assert response.status_code == 422

    def test_ask_with_valid_prompt(self, client, auth_headers):
        response = client.post(
            "/ask",
            json={"prompt": "What is Python?", "project_context": ""},
            headers=auth_headers,
        )
        assert response.status_code in [200, 500, 503]

        if response.status_code == 200:
            data = response.json()
            assert "answer" in data
            assert "cached" in data
            assert isinstance(data["cached"], bool)


class TestCacheEndpoint:
    """Tests for cache endpoint."""

    def test_get_cache_stats(self, client, auth_headers):
        response = client.get("/cache/stats", headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert "total_entries" in data
        assert "collection_name" in data

    def test_get_cache_entries(self, client, auth_headers):
        response = client.get(
            "/cache/entries?limit=10&offset=0", headers=auth_headers
        )
        assert response.status_code == 200
        data = response.json()
        assert "entries" in data
        assert "total" in data
        assert isinstance(data["entries"], list)
