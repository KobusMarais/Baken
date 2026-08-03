import uuid

import httpx
import pytest

from app.main import app


@pytest.fixture
async def client():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


async def register(client: httpx.AsyncClient, display_name: str = "API Test") -> tuple[str, str]:
    email = f"apitest-{uuid.uuid4()}@example.com"
    resp = await client.post(
        "/api/v1/auth/register",
        json={"display_name": display_name, "email": email, "password": "correcthorse"},
    )
    assert resp.status_code == 201
    return resp.json()["access_token"], email
