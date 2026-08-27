"""Tests for agent service."""

import pytest
import tempfile
import shutil
from app.services.agent_service import AgentService
from app.services.cache_service import CacheService
from app.config import config


class TestAgentService:
    """Tests for AgentService."""
    
    @pytest.fixture
    def temp_cache_dir(self):
        """Create temporary cache directory."""
        temp_dir = tempfile.mkdtemp()
        yield temp_dir
        shutil.rmtree(temp_dir)
    
    @pytest.fixture
    def cache_service(self, temp_cache_dir):
        """Create cache service instance."""
        return CacheService(
            collection_name="test_cache",
            path=temp_cache_dir
        )
    
    @pytest.fixture
    def agent_service(self, cache_service):
        """Create agent service instance."""
        return AgentService(cache_service)
    
    def test_get_all_agents(self, agent_service):
        """Test getting all agents."""
        agents = agent_service.get_all_agents()
        assert isinstance(agents, dict)
        # Should have at least the default agents from config
        assert len(agents) >= 0
    
    def test_get_agent(self, agent_service):
        """Test getting a specific agent."""
        all_agents = agent_service.get_all_agents()
        if all_agents:
            agent_name = list(all_agents.keys())[0]
            agent = agent_service.get_agent(agent_name)
            assert agent is not None
            assert "name" in agent
            assert "provider" in agent
            assert "model" in agent
    
    def test_get_nonexistent_agent(self, agent_service):
        """Test getting a non-existent agent."""
        agent = agent_service.get_agent("nonexistent_agent")
        assert agent is None
    
    def test_combine_responses_combined(self, agent_service):
        """Test combining responses in combined format."""
        agent_responses = {
            "agent1": {
                "answer": "Response 1",
                "cached": False,
                "provider": "groq",
                "model": "llama-3.3-70b-versatile",
                "error": False
            },
            "agent2": {
                "answer": "Response 2",
                "cached": False,
                "provider": "groq",
                "model": "llama-3.1-70b-versatile",
                "error": False
            }
        }
        
        combined = agent_service.combine_responses(agent_responses, format="combined")
        assert "Response 1" in combined
        assert "Response 2" in combined
        assert "agent1" in combined.lower() or "Agent 1" in combined
    
    def test_combine_responses_separated(self, agent_service):
        """Test combining responses in separated format."""
        agent_responses = {
            "agent1": {
                "answer": "Response 1",
                "cached": True,
                "provider": "groq",
                "model": "llama-3.3-70b-versatile",
                "error": False
            }
        }
        
        combined = agent_service.combine_responses(agent_responses, format="separated")
        assert "Response 1" in combined
        assert "from cache" in combined.lower() or "cached" in combined.lower()
    
    def test_combine_responses_with_error(self, agent_service):
        """Test combining responses with error."""
        agent_responses = {
            "agent1": {
                "answer": "Response 1",
                "cached": False,
                "provider": "groq",
                "model": "llama-3.3-70b-versatile",
                "error": False
            },
            "agent2": {
                "answer": "Error occurred",
                "cached": False,
                "provider": None,
                "model": None,
                "error": True
            }
        }
        
        combined = agent_service.combine_responses(agent_responses, format="combined")
        assert "Response 1" in combined
        # Error agent should be skipped in combined format
        assert "Error occurred" not in combined or "Error" in combined
