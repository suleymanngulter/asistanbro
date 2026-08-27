"""Pydantic models for API requests and responses."""

from pydantic import BaseModel, Field, validator
from typing import Optional, Dict, Any, List
import re


class AskRequest(BaseModel):
    """Request model for /ask endpoint."""
    
    prompt: str = Field(..., min_length=1, max_length=10000, description="User's question or prompt")
    project_context: Optional[str] = Field(default="", max_length=50000, description="Project context or selected code")
    model: Optional[str] = Field(default=None, max_length=100, description="Specific model to use (overrides default)")
    provider: Optional[str] = Field(default=None, max_length=50, description="Specific provider to use (overrides default)")
    agents: Optional[List[str]] = Field(default=None, description="List of agent names to use (if provided, uses agent mode)")
    
    @validator('prompt')
    def validate_prompt(cls, v):
        """Validate prompt is not empty after stripping."""
        if not v or not v.strip():
            raise ValueError("Prompt cannot be empty")
        # Basic sanitization - remove potential script tags
        v = v.strip()
        # Remove null bytes
        v = v.replace('\x00', '')
        return v
    
    @validator('project_context')
    def validate_project_context(cls, v):
        """Validate and sanitize project context."""
        if v:
            # Remove null bytes
            v = v.replace('\x00', '')
            # Limit size
            if len(v) > 50000:
                raise ValueError("Project context is too long (max 50000 characters)")
        return v
    
    @validator('provider')
    def validate_provider(cls, v):
        """Validate provider name."""
        if v:
            # Only allow alphanumeric and underscore
            if not re.match(r'^[a-zA-Z0-9_]+$', v):
                raise ValueError("Provider name contains invalid characters")
        return v.lower() if v else v
    
    @validator('model')
    def validate_model(cls, v):
        """Validate model name."""
        if v:
            # Basic validation - allow alphanumeric, dash, underscore, dot
            if not re.match(r'^[a-zA-Z0-9._-]+$', v):
                raise ValueError("Model name contains invalid characters")
        return v
    
    @validator('agents')
    def validate_agents(cls, v):
        """Validate agent names."""
        if v:
            if not isinstance(v, list):
                raise ValueError("Agents must be a list")
            if len(v) == 0:
                raise ValueError("Agents list cannot be empty")
            if len(v) > 10:
                raise ValueError("Maximum 10 agents allowed at once")
            # Validate each agent name
            for agent_name in v:
                if not isinstance(agent_name, str):
                    raise ValueError("Agent names must be strings")
                if not re.match(r'^[a-zA-Z0-9_]+$', agent_name):
                    raise ValueError(f"Invalid agent name: {agent_name}")
        return v


class AgentResponse(BaseModel):
    """Response model for a single agent."""
    
    answer: str = Field(..., description="Agent's response")
    cached: bool = Field(..., description="Whether response was from cache")
    provider: Optional[str] = Field(default=None, description="Provider used")
    model: Optional[str] = Field(default=None, description="Model used")
    error: bool = Field(default=False, description="Whether an error occurred")


class AskResponse(BaseModel):
    """Response model for /ask endpoint."""
    
    answer: str = Field(..., description="AI generated response (combined if multiple agents)")
    cached: bool = Field(..., description="Whether response was from cache")
    provider: Optional[str] = Field(default=None, description="Provider used (single mode)")
    model: Optional[str] = Field(default=None, description="Model used (single mode)")
    agents_used: Optional[List[str]] = Field(default=None, description="List of agents used (agent mode)")
    agent_responses: Optional[Dict[str, AgentResponse]] = Field(default=None, description="Individual agent responses (agent mode)")


class ConfigRequest(BaseModel):
    """Request model for config updates."""
    
    provider: Optional[Dict[str, Any]] = None
    embedding: Optional[Dict[str, Any]] = None
    cache: Optional[Dict[str, Any]] = None
    system_message: Optional[str] = None
    server: Optional[Dict[str, Any]] = None
    logging: Optional[Dict[str, Any]] = None


class ConfigResponse(BaseModel):
    """Response model for config."""
    
    config: Dict[str, Any] = Field(..., description="Current configuration")


class CacheStatsResponse(BaseModel):
    """Response model for cache statistics."""
    
    total_entries: int = Field(..., description="Total number of cache entries")
    collection_name: str = Field(..., description="Cache collection name")
    path: str = Field(..., description="Cache storage path")


class CacheEntriesResponse(BaseModel):
    """Response model for cache entries."""
    
    entries: list[Dict[str, Any]] = Field(..., description="Cache entries")
    total: int = Field(..., description="Total number of entries")
    limit: int = Field(..., description="Limit applied")
    offset: int = Field(..., description="Offset applied")


class HealthResponse(BaseModel):
    """Response model for health check."""
    
    status: str = Field(..., description="Service status")
    version: str = Field(default="0.0.1", description="Service version")
    providers: list[str] = Field(..., description="Available providers")
