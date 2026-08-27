"""Configuration management endpoints."""

from fastapi import APIRouter, HTTPException
from app.api.schemas.request_models import ConfigRequest, ConfigResponse
from app.config import config
from app.utils.logger import logger

router = APIRouter(prefix="/config", tags=["config"])


@router.get("", response_model=ConfigResponse)
async def get_config():
    """Get current configuration."""
    return ConfigResponse(config=config.to_dict())


@router.put("", response_model=ConfigResponse)
async def update_config(request: ConfigRequest):
    """Update configuration."""
    try:
        # Validate updates
        updates = {}
        
        if request.provider:
            # Validate provider config
            if "name" in request.provider:
                provider_name = request.provider["name"]
                if not isinstance(provider_name, str) or len(provider_name) > 50:
                    raise ValueError("Invalid provider name")
            updates["provider"] = request.provider
        
        if request.embedding:
            updates["embedding"] = request.embedding
        
        if request.cache:
            # Validate cache config
            if "threshold" in request.cache:
                threshold = request.cache["threshold"]
                if not isinstance(threshold, (int, float)) or not (0 <= threshold <= 1):
                    raise ValueError("Cache threshold must be between 0 and 1")
            updates["cache"] = request.cache
        
        if request.system_message:
            if len(request.system_message) > 10000:
                raise ValueError("System message is too long (max 10000 characters)")
            updates["system_message"] = request.system_message
        
        if request.server:
            # Validate server config
            if "port" in request.server:
                port = request.server["port"]
                if not isinstance(port, int) or not (1 <= port <= 65535):
                    raise ValueError("Port must be between 1 and 65535")
            updates["server"] = request.server
        
        if request.logging:
            updates["logging"] = request.logging
        
        config.update(updates)
        config.save()
        
        return ConfigResponse(config=config.to_dict())
    except ValueError as e:
        raise HTTPException(status_code=400, detail=f"Invalid configuration: {str(e)}")
    except Exception as e:
        logger.error(f"Config update error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to update config")
