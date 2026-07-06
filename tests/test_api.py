"""API endpoint tests."""

import pytest
from httpx import AsyncClient, ASGITransport

from app.main import app


@pytest.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest.mark.asyncio
async def test_health_check(client):
    response = await client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"


@pytest.mark.asyncio
async def test_readiness_check(client):
    response = await client.get("/health/ready")
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_list_repos_empty(client):
    response = await client.get("/api/repos/")
    assert response.status_code == 200
    assert response.json() == []


@pytest.mark.asyncio
async def test_connect_repo_invalid_url(client):
    response = await client.post(
        "/api/repos/connect",
        json={"repo_url": "not-a-valid-url"},
    )
    assert response.status_code in (400, 422, 500)
