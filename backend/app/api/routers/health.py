"""Health check endpoint."""

from fastapi import APIRouter
from app.api.schemas.request_models import HealthResponse
from app.providers import provider_factory

router = APIRouter(prefix="/health", tags=["health"])


@router.get("", response_model=HealthResponse)
async def health_check():
    """Health check endpoint."""
    return HealthResponse(
        status="healthy",
        version="0.0.1",
        providers=provider_factory.ProviderFactory.get_available_providers()
    )
