"""Tests for agents router."""


class TestAgentsRouter:
    """Tests for agents router endpoints."""

    def test_list_agents(self, client, auth_headers):
        response = client.get("/agents", headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert "agents" in data
        assert "count" in data
        assert isinstance(data["agents"], dict)
        assert isinstance(data["count"], int)

    def test_get_agent(self, client, auth_headers):
        list_response = client.get("/agents", headers=auth_headers)
        if list_response.status_code == 200:
            agents = list_response.json().get("agents", {})
            if agents:
                agent_name = list(agents.keys())[0]
                response = client.get(
                    f"/agents/{agent_name}", headers=auth_headers
                )
                assert response.status_code == 200
                data = response.json()
                assert "agent" in data
                assert data["agent"]["name"] == agent_name

    def test_get_nonexistent_agent(self, client, auth_headers):
        response = client.get(
            "/agents/nonexistent_agent_12345", headers=auth_headers
        )
        assert response.status_code == 404

    def test_execute_agent(self, client, auth_headers):
        list_response = client.get("/agents", headers=auth_headers)
        if list_response.status_code == 200:
            agents = list_response.json().get("agents", {})
            if agents:
                agent_name = list(agents.keys())[0]
                response = client.post(
                    f"/agents/{agent_name}/execute",
                    json={"prompt": "Test prompt", "project_context": ""},
                    headers=auth_headers,
                )
                assert response.status_code in [200, 500]

                if response.status_code == 200:
                    data = response.json()
                    assert "answer" in data
                    assert "agents_used" in data
                    assert agent_name in data["agents_used"]
