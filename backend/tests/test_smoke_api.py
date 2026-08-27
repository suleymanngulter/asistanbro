"""Smoke tests for core API endpoints."""


def test_smoke_health(client):
    response = client.get("/health")
    assert response.status_code == 200


def test_smoke_config(client, auth_headers):
    response = client.get("/config", headers=auth_headers)
    assert response.status_code == 200


def test_smoke_agents(client, auth_headers):
    response = client.get("/agents", headers=auth_headers)
    assert response.status_code == 200


def test_smoke_ask_without_api_key_is_401(client):
    response = client.post(
        "/ask", json={"prompt": "Smoke prompt", "project_context": ""}
    )
    assert response.status_code == 401


def test_smoke_ask_with_api_key(client, auth_headers):
    response = client.post(
        "/ask",
        json={"prompt": "Smoke prompt", "project_context": ""},
        headers=auth_headers,
    )
    assert response.status_code in [200, 500, 503]
