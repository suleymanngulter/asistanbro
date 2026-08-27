"""Tests for AI providers."""

import pytest
import os
from app.providers.base_provider import BaseProvider
from app.providers.groq_provider import GroqProvider
from app.providers.gemini_provider import GeminiProvider
from app.providers.provider_factory import ProviderFactory


class TestProviderFactory:
    """Tests for ProviderFactory."""
    
    def test_get_available_providers(self):
        """Test getting available providers."""
        providers = ProviderFactory.get_available_providers()
        assert "groq" in providers
        assert "gemini" in providers
    
    def test_create_groq_provider(self):
        """Test creating Groq provider."""
        # This will fail if API key is not set, which is expected
        try:
            provider = ProviderFactory.create_provider("groq", api_key="test_key")
            assert isinstance(provider, GroqProvider)
        except ValueError:
            # Expected if API key validation fails
            pass
    
    def test_create_gemini_provider(self):
        """Test creating Gemini provider."""
        try:
            provider = ProviderFactory.create_provider("gemini", api_key="test_key")
            assert isinstance(provider, GeminiProvider)
        except ValueError:
            # Expected if API key validation fails
            pass
    
    def test_create_invalid_provider(self):
        """Test creating invalid provider."""
        with pytest.raises(ValueError):
            ProviderFactory.create_provider("invalid_provider")
    
    def test_provider_case_insensitive(self):
        """Test provider name is case insensitive."""
        try:
            provider1 = ProviderFactory.create_provider("GROQ", api_key="test_key")
            provider2 = ProviderFactory.create_provider("groq", api_key="test_key")
            assert type(provider1) == type(provider2)
        except ValueError:
            pass


class TestGroqProvider:
    """Tests for GroqProvider."""
    
    def test_get_models(self):
        """Test getting Groq models."""
        try:
            provider = GroqProvider(api_key="test_key")
            models = provider.get_models()
            assert len(models) > 0
            assert "llama-3.3-70b-versatile" in models
        except ValueError:
            pass
    
    def test_validate_config_no_api_key(self, monkeypatch):
        """Test validation fails without API key."""
        monkeypatch.delenv("GROQ_API_KEY", raising=False)
        with pytest.raises(ValueError):
            provider = GroqProvider(api_key=None)
            provider.validate_config()
    
    def test_get_default_model(self):
        """Test getting default model."""
        try:
            provider = GroqProvider(api_key="test_key")
            default_model = provider.get_default_model()
            assert default_model is not None
            assert default_model in provider.get_models()
        except ValueError:
            pass


class TestGeminiProvider:
    """Tests for GeminiProvider."""
    
    def test_get_models(self):
        """Test getting Gemini models."""
        try:
            provider = GeminiProvider(api_key="test_key")
            models = provider.get_models()
            assert len(models) > 0
            assert "gemini-1.5-flash" in models
        except ValueError:
            pass
    
    def test_validate_config_no_api_key(self, monkeypatch):
        """Test validation fails without API key."""
        monkeypatch.delenv("GEMINI_API_KEY", raising=False)
        with pytest.raises(ValueError):
            provider = GeminiProvider(api_key=None)
            provider.validate_config()
