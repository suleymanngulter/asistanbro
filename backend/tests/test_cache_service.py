"""Tests for CacheService (basic + scoped hardening C1–C6)."""

from __future__ import annotations

import pytest
import tempfile
import shutil

from app.services.cache_service import CacheService, normalize_prompt


SCOPE = dict(
    api_key_id="default",
    provider="groq",
    model="llama-3.3-70b",
    temperature=0.7,
    agent_name="default",
)


class TestCacheService:
    """Basic CacheService behaviour with required scope kwargs."""

    @pytest.fixture
    def temp_cache_dir(self):
        temp_dir = tempfile.mkdtemp()
        yield temp_dir
        shutil.rmtree(temp_dir, ignore_errors=True)

    @pytest.fixture
    def cache_service(self, temp_cache_dir):
        return CacheService(collection_name="test_cache", path=temp_cache_dir)

    def test_add_and_query(self, cache_service):
        query = "What is Python?"
        response = "Python is a programming language."
        entry_id = cache_service.add(query, response, **SCOPE)
        assert entry_id is not None
        result = cache_service.query(query, threshold=0.5, **SCOPE)
        assert result is not None
        assert result[0] == response

    def test_query_not_found(self, cache_service):
        result = cache_service.query(
            "Non-existent query", threshold=0.3, **SCOPE
        )
        assert result is None

    def test_get_stats(self, cache_service):
        stats = cache_service.get_stats()
        assert "total_entries" in stats
        assert stats["collection_name"] == "test_cache"

    def test_clear_cache(self, cache_service):
        cache_service.add("Query 1", "Response 1", **SCOPE)
        cache_service.add("Query 2", "Response 2", **SCOPE)
        deleted_count = cache_service.clear()
        assert deleted_count >= 2
        assert cache_service.get_stats()["total_entries"] == 0

    def test_delete_entry(self, cache_service):
        query = "Test query"
        entry_id = cache_service.add(query, "Test response", **SCOPE)
        assert cache_service.delete(entry_id) is True
        assert cache_service.query(query, **SCOPE) is None

    def test_get_entries(self, cache_service):
        cache_service.add("Query 1", "Response 1", **SCOPE)
        cache_service.add("Query 2", "Response 2", **SCOPE)
        entries_data = cache_service.get_entries(limit=10, offset=0)
        assert len(entries_data["entries"]) >= 2


class TestCacheHardening:
    """ADR-001 scoped cache: C1–C6."""

    @pytest.fixture
    def temp_cache_dir(self):
        temp_dir = tempfile.mkdtemp()
        yield temp_dir
        shutil.rmtree(temp_dir, ignore_errors=True)

    @pytest.fixture
    def cache(self, temp_cache_dir):
        return CacheService(collection_name="harden_cache", path=temp_cache_dir)

    def test_c1_miss_then_write(self, cache):
        """C1: miss on empty, write, then present in collection."""
        prompt = "Explain asyncio briefly"
        assert cache.query(prompt, threshold=0.3, **SCOPE) is None
        entry_id = cache.add(prompt, "asyncio is concurrent IO", **SCOPE)
        assert entry_id
        assert cache.count() == 1

    def test_c2_hit_same_scope(self, cache):
        """C2: exact/near prompt in same scope is a hit."""
        prompt = "What is a Python list?"
        cache.add(prompt, "An ordered mutable sequence", **SCOPE)
        hit = cache.query(prompt, threshold=0.3, **SCOPE)
        assert hit is not None
        assert hit[0] == "An ordered mutable sequence"
        assert hit[1] < 0.3

    def test_c3_tenant_isolation(self, cache):
        """C3: different api_key_id must not share cache hits."""
        prompt = "shared tenant prompt about sorting"
        cache.add(
            prompt,
            "tenant-a answer",
            api_key_id="tenant-a",
            provider="groq",
            model="llama-3.3-70b",
            temperature=0.7,
            agent_name="default",
        )
        miss = cache.query(
            prompt,
            threshold=0.3,
            api_key_id="tenant-b",
            provider="groq",
            model="llama-3.3-70b",
            temperature=0.7,
            agent_name="default",
        )
        assert miss is None
        hit = cache.query(
            prompt,
            threshold=0.3,
            api_key_id="tenant-a",
            provider="groq",
            model="llama-3.3-70b",
            temperature=0.7,
            agent_name="default",
        )
        assert hit is not None
        assert hit[0] == "tenant-a answer"

    def test_c4_model_and_temperature_isolation(self, cache):
        """C4: different model or temperature is a miss."""
        prompt = "Explain binary search complexity"
        cache.add(prompt, "O(log n)", **SCOPE)

        miss_model = cache.query(
            prompt,
            threshold=0.3,
            api_key_id="default",
            provider="groq",
            model="other-model",
            temperature=0.7,
            agent_name="default",
        )
        assert miss_model is None

        miss_temp = cache.query(
            prompt,
            threshold=0.3,
            api_key_id="default",
            provider="groq",
            model="llama-3.3-70b",
            temperature=0.9,
            agent_name="default",
        )
        assert miss_temp is None

    def test_c5_agent_isolation(self, cache):
        """C5: different agent_name is a miss."""
        prompt = "Review this function for bugs"
        cache.add(
            prompt,
            "code-reviewer answer",
            api_key_id="default",
            provider="groq",
            model="llama-3.3-70b",
            temperature=0.7,
            agent_name="code_reviewer",
        )
        miss = cache.query(
            prompt,
            threshold=0.3,
            api_key_id="default",
            provider="groq",
            model="llama-3.3-70b",
            temperature=0.7,
            agent_name="architect",
        )
        assert miss is None

    def test_c6_dedup_upsert(self, cache):
        """C6: same scoped prompt upserts — count stays 1, response updates."""
        prompt = "What is idempotency?"
        id1 = cache.add(prompt, "first answer", **SCOPE)
        id2 = cache.add(prompt, "second answer", **SCOPE)
        assert id1 == id2
        assert cache.count() == 1
        hit = cache.query(prompt, threshold=0.3, **SCOPE)
        assert hit is not None
        assert hit[0] == "second answer"

    def test_normalize_prompt_collapses_whitespace(self):
        assert normalize_prompt("  Hello   World  ") == "hello world"
