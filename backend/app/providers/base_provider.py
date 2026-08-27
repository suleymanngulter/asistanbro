"""Base provider abstract class for AI providers."""

from abc import ABC, abstractmethod
from typing import Dict, List, Optional, Any


class BaseProvider(ABC):
    """Abstract base class for AI providers."""

    # Stable provider id for circuit breaker / usage (ADR-002 / ADR-003).
    name: str = "base"
    supports_usage: bool = False

    def __init__(self, api_key: Optional[str] = None, config: Optional[Dict[str, Any]] = None):
        """
        Initialize the provider.
        
        Args:
            api_key: API key for the provider
            config: Additional configuration dictionary
        """
        self.api_key = api_key
        self.config = config or {}
        # Child classes implement `validate_config()`. The underscore-prefixed
        # version breaks provider initialization.
        self.validate_config()
    
    @abstractmethod
    def generate_response(
        self,
        prompt: str,
        system_message: Optional[str] = None,
        context: Optional[str] = None,
        model: Optional[str] = None,
        **kwargs
    ):
        """
        Generate a response from the AI provider.

        Returns:
            GenerateResult (text + optional usage)
        """
        pass
    
    @abstractmethod
    def get_models(self) -> List[str]:
        """
        Get list of available models for this provider.
        
        Returns:
            List of model names
        """
        pass
    
    @abstractmethod
    def validate_config(self) -> bool:
        """
        Validate provider configuration.
        
        Returns:
            True if configuration is valid
            
        Raises:
            ValueError: If configuration is invalid
        """
        pass
    
    def get_default_model(self) -> Optional[str]:
        """
        Get the default model for this provider.
        
        Returns:
            Default model name or None
        """
        models = self.get_models()
        return models[0] if models else None
