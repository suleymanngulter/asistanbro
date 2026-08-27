"""Agent management endpoints."""

from fastapi import APIRouter, HTTPException, Request

from app.api.deps import agent_service
from app.api.schemas.request_models import AskRequest, AskResponse, AgentResponse
from app.utils.logger import logger

router = APIRouter(prefix="/agents", tags=["agents"])


@router.get("")
async def list_agents():
    """List all available agents."""
    try:
        agents = agent_service.get_all_agents()
        return {"agents": agents, "count": len(agents)}
    except Exception as e:
        logger.error(f"Error listing agents: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to list agents")


@router.get("/{agent_name}")
async def get_agent(agent_name: str):
    """Get configuration for a specific agent."""
    try:
        agent = agent_service.get_agent(agent_name)
        if not agent:
            raise HTTPException(
                status_code=404, detail=f"Agent '{agent_name}' not found"
            )
        return {"agent": agent}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting agent {agent_name}: {e}", exc_info=True)
        raise HTTPException(
            status_code=500, detail=f"Failed to get agent: {str(e)}"
        )


@router.post("/{agent_name}/execute")
async def execute_agent(
    agent_name: str,
    body: AskRequest,
    http_request: Request,
):
    """Execute a single agent (for testing)."""
    try:
        agent = agent_service.get_agent(agent_name)
        if not agent:
            raise HTTPException(
                status_code=404, detail=f"Agent '{agent_name}' not found"
            )

        api_key_id = getattr(http_request.state, "api_key_id", None) or "default"
        response, cached, provider, model = await agent_service.execute_agent(
            agent_name=agent_name,
            prompt=body.prompt,
            context=body.project_context,
            use_cache=True,
            api_key_id=api_key_id,
        )

        return AskResponse(
            answer=response,
            cached=cached,
            provider=provider,
            model=model,
            agents_used=[agent_name],
            agent_responses={
                agent_name: AgentResponse(
                    answer=response,
                    cached=cached,
                    provider=provider,
                    model=model,
                )
            },
        )

    except HTTPException:
        raise
    except ValueError as e:
        logger.error(f"Validation error: {e}")
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error executing agent {agent_name}: {e}", exc_info=True)
        raise HTTPException(
            status_code=500, detail=f"Failed to execute agent: {str(e)}"
        )
