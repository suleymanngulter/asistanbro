"""Factory for creating AI providers."""

from typing import Dict, Optional, Any, Type
from .base_provider import BaseProvider
from .agy_provider import AgyProvider
from .groq_provider import GroqProvider
from .gemini_provider import GeminiProvider
from .openrouter_provider import OpenRouterProvider


class ProviderFactory:
    """Factory class for creating AI providers."""
    
    _providers: Dict[str, Type[BaseProvider]] = {
        "agy": AgyProvider,
        "groq": GroqProvider,
        "gemini": GeminiProvider,
        "openrouter": OpenRouterProvider,
    }
    
    @classmethod
    def create_provider(
        cls,
        provider_name: str,
        api_key: Optional[str] = None,
        config: Optional[Dict[str, Any]] = None
    ) -> BaseProvider:
        """
        Create a provider instance.
        
        Args:
            provider_name: Name of the provider (e.g., "groq", "gemini")
            api_key: API key for the provider
            config: Additional configuration
            
        Returns:
            Provider instance
            
        Raises:
            ValueError: If provider is not supported
        """
        provider_name = provider_name.lower()
        
        if provider_name not in cls._providers:
            available = ", ".join(cls._providers.keys())
            raise ValueError(
                f"Provider '{provider_name}' is not supported. "
                f"Available providers: {available}"
            )
        
        provider_class = cls._providers[provider_name]
        return provider_class(api_key=api_key, config=config or {})
    
    @classmethod
    def get_available_providers(cls) -> list[str]:
        """
        Get list of available provider names.
        
        Returns:
            List of provider names
        """
        return list(cls._providers.keys())
    
    @classmethod
    def register_provider(cls, name: str, provider_class: Type[BaseProvider]):
        """
        Register a new provider.
        
        Args:
            name: Provider name
            provider_class: Provider class (must inherit from BaseProvider)
        """
        if not issubclass(provider_class, BaseProvider):
            raise ValueError("Provider class must inherit from BaseProvider")
        
        cls._providers[name.lower()] = provider_class
