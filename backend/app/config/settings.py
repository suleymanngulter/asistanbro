"""Configuration management for AsistanBro."""

import os
import json
import logging
import secrets
from pathlib import Path
from typing import Dict, Any, Optional
from dotenv import load_dotenv

from app.paths import BACKEND_ROOT, DATA_DIR, DEFAULT_CONFIG_PATH

# Load environment variables from backend/.env
load_dotenv(BACKEND_ROOT / ".env")

_auth_logger = logging.getLogger("auth")
_KEY_FILE = DATA_DIR / ".api_key"


def load_or_create_api_key() -> str:
    """
    Resolve API key: env → backend/data/.api_key → generate + write.
    Path is absolute (not CWD-dependent). File must be gitignored.
    """
    key = os.environ.get("ASISTANBRO_API_KEY")
    if key:
        return key
    if _KEY_FILE.exists():
        return _KEY_FILE.read_text(encoding="utf-8").strip()
    key = secrets.token_urlsafe(32)
    _KEY_FILE.parent.mkdir(parents=True, exist_ok=True)
    _KEY_FILE.write_text(key, encoding="utf-8")
    _auth_logger.info(
        "[auth] generated new API key: %s (enter it in the extension)", _KEY_FILE
    )
    _auth_logger.debug("[auth] key=%s", key)
    return key


class Config:
    """Configuration manager for AsistanBro."""
    
    _instance: Optional['Config'] = None
    _config: Dict[str, Any] = {}
    
    def __new__(cls):
        """Singleton pattern implementation."""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self):
        """Initialize configuration."""
        if not self._config:
            self._load_config()
    
    def _load_config(self):
        """Load configuration from config.json and environment variables."""
        # Get config file path
        config_path = DEFAULT_CONFIG_PATH
        
        # Load default config
        if config_path.exists():
            with open(config_path, 'r', encoding='utf-8') as f:
                self._config = json.load(f)
        else:
            # Use defaults if config.json doesn't exist
            self._config = self._get_default_config()
        
        # Override with environment variables
        self._override_with_env()
    
    def _get_default_config(self) -> Dict[str, Any]:
        """Get default configuration."""
        return {
            "provider": {
                "name": "groq",
                "model": "llama-3.3-70b-versatile",
                "api_key_env": "GROQ_API_KEY",
                "temperature": 0.7,
                "max_tokens": 2048
            },
            "embedding": {
                "model": "all-MiniLM-L6-v2"
            },
            "cache": {
                "threshold": 0.3,
                "collection_name": "asistan_bro_cache",
                "path": "./semantic_cache"
            },
            "system_message": "You are a skilled software assistant.",
            "agents": {},
            "server": {
                "host": "0.0.0.0",
                "port": 8000
            },
            "logging": {
                "level": "INFO",
                "format": "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
            },
            "resilience": {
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
            },
            "auth": {
                "expose_docs": True,
            },
            "rate_limit": {
                "requests_per_window": 60,
                "window_seconds": 60,
            },
            "pricing": {
                "default_per_million": {"prompt": 0.10, "completion": 0.10},
                "models": {},
            },
        }
    
    def _override_with_env(self):
        """Override config with environment variables."""
        # Provider settings
        if os.getenv("ASISTANBRO_PROVIDER"):
            self._config["provider"]["name"] = os.getenv("ASISTANBRO_PROVIDER")
        
        if os.getenv("ASISTANBRO_MODEL"):
            self._config["provider"]["model"] = os.getenv("ASISTANBRO_MODEL")
        
        if os.getenv("ASISTANBRO_TEMPERATURE"):
            self._config["provider"]["temperature"] = float(os.getenv("ASISTANBRO_TEMPERATURE"))
        
        if os.getenv("ASISTANBRO_MAX_TOKENS"):
            self._config["provider"]["max_tokens"] = int(os.getenv("ASISTANBRO_MAX_TOKENS"))
        
        # Embedding model
        if os.getenv("ASISTANBRO_EMBEDDING_MODEL"):
            self._config["embedding"]["model"] = os.getenv("ASISTANBRO_EMBEDDING_MODEL")
        
        # Cache settings
        if os.getenv("ASISTANBRO_CACHE_THRESHOLD"):
            self._config["cache"]["threshold"] = float(os.getenv("ASISTANBRO_CACHE_THRESHOLD"))
        
        if os.getenv("ASISTANBRO_CACHE_PATH"):
            self._config["cache"]["path"] = os.getenv("ASISTANBRO_CACHE_PATH")
        
        # System message
        if os.getenv("ASISTANBRO_SYSTEM_MESSAGE"):
            self._config["system_message"] = os.getenv("ASISTANBRO_SYSTEM_MESSAGE")
        
        # Server settings
        if os.getenv("ASISTANBRO_HOST"):
            self._config["server"]["host"] = os.getenv("ASISTANBRO_HOST")
        
        if os.getenv("ASISTANBRO_PORT"):
            self._config["server"]["port"] = int(os.getenv("ASISTANBRO_PORT"))
        
        # Logging
        if os.getenv("ASISTANBRO_LOG_LEVEL"):
            self._config["logging"]["level"] = os.getenv("ASISTANBRO_LOG_LEVEL")
    
    def get(self, key: str, default: Any = None) -> Any:
        """
        Get configuration value by key (supports dot notation).
        
        Args:
            key: Configuration key (e.g., "provider.name" or "cache.threshold")
            default: Default value if key not found
            
        Returns:
            Configuration value
        """
        keys = key.split('.')
        value = self._config
        
        for k in keys:
            if isinstance(value, dict) and k in value:
                value = value[k]
            else:
                return default
        
        return value
    
    def set(self, key: str, value: Any):
        """
        Set configuration value by key (supports dot notation).
        
        Args:
            key: Configuration key
            value: Value to set
        """
        keys = key.split('.')
        config = self._config
        
        for k in keys[:-1]:
            if k not in config:
                config[k] = {}
            config = config[k]
        
        config[keys[-1]] = value
    
    def get_provider_config(self) -> Dict[str, Any]:
        """Get provider configuration."""
        return self._config.get("provider", {})
    
    def get_cache_config(self) -> Dict[str, Any]:
        """Get cache configuration."""
        return self._config.get("cache", {})
    
    def get_embedding_config(self) -> Dict[str, Any]:
        """Get embedding configuration."""
        return self._config.get("embedding", {})
    
    def get_server_config(self) -> Dict[str, Any]:
        """Get server configuration."""
        return self._config.get("server", {})
    
    def get_logging_config(self) -> Dict[str, Any]:
        """Get logging configuration."""
        return self._config.get("logging", {})

    def get_resilience_config(self) -> Dict[str, Any]:
        """Get resilience (retry / timeout / breaker) configuration."""
        return self._config.get(
            "resilience",
            {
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
            },
        )

    def get_auth_config(self) -> Dict[str, Any]:
        """Get auth-related configuration (docs exposure, etc.)."""
        return self._config.get("auth", {"expose_docs": True})

    def get_rate_limit_config(self) -> Dict[str, Any]:
        """Get per-key rate limit configuration."""
        return self._config.get(
            "rate_limit",
            {"requests_per_window": 60, "window_seconds": 60},
        )

    def get_pricing_config(self) -> Dict[str, Any]:
        """Get token pricing table ($ per 1M tokens)."""
        return self._config.get(
            "pricing",
            {
                "default_per_million": {"prompt": 0.10, "completion": 0.10},
                "models": {},
            },
        )

    def get_routing_config(self) -> Dict[str, Any]:
        """
        Primary / fallback LLM routing (ADR-009).

        Falls back to ``provider.name`` / ``provider.model`` when routing is absent.
        """
        provider = self.get_provider_config()
        default_primary = {
            "provider": provider.get("name", "groq"),
            "model": provider.get("model") or "default",
        }
        routing = self._config.get("routing") or {}
        primary = {**default_primary, **(routing.get("primary") or {})}
        fallback = routing.get("fallback") or {}
        return {"primary": primary, "fallback": fallback}
    
    def get_system_message(self) -> str:
        """Get system message."""
        return self._config.get("system_message", "")
    
    def get_agent_config(self, agent_name: str) -> Optional[Dict[str, Any]]:
        """
        Get configuration for a specific agent.
        
        Args:
            agent_name: Name of the agent
            
        Returns:
            Agent configuration dictionary or None if not found
        """
        agents = self._config.get("agents", {})
        return agents.get(agent_name)
    
    def get_all_agents(self) -> Dict[str, Dict[str, Any]]:
        """
        Get all agent configurations.
        
        Returns:
            Dictionary of all agents
        """
        return self._config.get("agents", {}).copy()
    
    def validate_agent_config(self, agent_config: Dict[str, Any]) -> bool:
        """
        Validate agent configuration.
        
        Args:
            agent_config: Agent configuration dictionary
            
        Returns:
            True if valid
            
        Raises:
            ValueError: If configuration is invalid
        """
        required_fields = ["provider", "model", "system_message"]
        for field in required_fields:
            if field not in agent_config:
                raise ValueError(f"Agent config missing required field: {field}")
        
        # Validate provider
        provider = agent_config.get("provider")
        if not isinstance(provider, str) or len(provider) > 50:
            raise ValueError("Invalid provider name")
        
        # Validate model
        model = agent_config.get("model")
        if not isinstance(model, str) or len(model) > 100:
            raise ValueError("Invalid model name")
        
        # Validate system_message
        system_message = agent_config.get("system_message")
        if not isinstance(system_message, str) or len(system_message) > 10000:
            raise ValueError("System message must be a string with max 10000 characters")
        
        # Validate temperature if present
        if "temperature" in agent_config:
            temp = agent_config["temperature"]
            if not isinstance(temp, (int, float)) or not (0 <= temp <= 2):
                raise ValueError("Temperature must be between 0 and 2")
        
        # Validate max_tokens if present
        if "max_tokens" in agent_config:
            tokens = agent_config["max_tokens"]
            if not isinstance(tokens, int) or tokens < 1:
                raise ValueError("max_tokens must be a positive integer")
        
        return True
    
    def to_dict(self) -> Dict[str, Any]:
        """Get full configuration as dictionary."""
        return self._config.copy()
    
    def update(self, updates: Dict[str, Any]):
        """
        Update configuration with new values.
        
        Args:
            updates: Dictionary of updates (supports nested keys)
        """
        def _update_dict(base: dict, updates: dict):
            for key, value in updates.items():
                if isinstance(value, dict) and key in base and isinstance(base[key], dict):
                    _update_dict(base[key], value)
                else:
                    base[key] = value
        
        _update_dict(self._config, updates)
    
    def save(self, path: Optional[Path] = None):
        """
        Save configuration to JSON file.
        
        Args:
            path: Path to save config (defaults to config.json in backend directory)
        """
        if path is None:
            path = DEFAULT_CONFIG_PATH
        
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(self._config, f, indent=2, ensure_ascii=False)


# Global config instance
config = Config()
