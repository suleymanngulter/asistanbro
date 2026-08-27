"""Config package — re-export singleton and helpers."""

from app.config.settings import Config, config, load_or_create_api_key

__all__ = ["Config", "config", "load_or_create_api_key"]
