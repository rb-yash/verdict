import os
os.environ.setdefault("OPENAI_API_KEY", "sk-test-key")
os.environ.setdefault("API_KEY", "test-api-key")

import pytest
from httpx import AsyncClient, ASGITransport


@pytest.mark.asyncio
async def test_malformed_json_returns_422():
    """POST /api/v1/analyze with invalid JSON body should return 422."""
    from app.main import app
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
        response = await client.post(
            "/api/v1/analyze",
            content=b"not valid json {{{",
            headers={
                "Content-Type": "application/json",
                "x-api-key": "test-api-key",
            },
        )
        assert response.status_code == 422


@pytest.mark.asyncio
async def test_missing_required_field_returns_422():
    """POST /api/v1/analyze with empty JSON body should return 422."""
    from app.main import app
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
        response = await client.post(
            "/api/v1/analyze",
            json={},
            headers={"x-api-key": "test-api-key"},
        )
        assert response.status_code == 422


@pytest.mark.asyncio
async def test_health_never_429():
    """Health endpoint should work reliably for 10 requests (no rate-limit concern)."""
    from app.main import app
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
        for _ in range(10):
            response = await client.get("/health", headers={"x-api-key": "health-test-key-unique-99"})
            assert response.status_code == 200
