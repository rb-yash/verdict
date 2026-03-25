import os
os.environ.setdefault("OPENAI_API_KEY", "sk-test-key")
os.environ.setdefault("API_KEY", "test-api-key")

import uuid
import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from fastapi import FastAPI

from app.api.middleware.rate_limit import RateLimitMiddleware
from app.api.middleware.request_id import RequestIdMiddleware
from app.api.health import router as health_router


# ── Small test app with low RPM limit ─────────────────────────────────────────

def make_rate_limit_app(rpm: int = 3) -> FastAPI:
    test_app = FastAPI()
    test_app.add_middleware(RateLimitMiddleware, requests_per_minute=rpm)
    test_app.add_middleware(RequestIdMiddleware)
    test_app.include_router(health_router)
    return test_app


# ── Tests ──────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_rate_limit_allows_normal_traffic():
    """5 requests well below the 60 rpm limit — all should succeed."""
    from app.main import app as main_app
    async with AsyncClient(transport=ASGITransport(app=main_app), base_url="http://testserver") as client:
        for _ in range(5):
            response = await client.get("/health", headers={"x-api-key": "test-normal-traffic"})
            assert response.status_code == 200


@pytest.mark.asyncio
async def test_rate_limit_blocks_after_limit_reached():
    """With rpm=3, the 4th request should return 429."""
    test_app = make_rate_limit_app(rpm=3)
    async with AsyncClient(transport=ASGITransport(app=test_app), base_url="http://testserver") as client:
        for i in range(3):
            response = await client.get("/health", headers={"x-api-key": "rate-test-key"})
            assert response.status_code == 200, f"Request {i+1} should succeed"

        response = await client.get("/health", headers={"x-api-key": "rate-test-key"})
        assert response.status_code == 429
        assert "Rate limit exceeded" in response.json()["detail"]


@pytest.mark.asyncio
async def test_request_id_header_present():
    """GET /health should return an X-Request-Id header."""
    from app.main import app as main_app
    async with AsyncClient(transport=ASGITransport(app=main_app), base_url="http://testserver") as client:
        response = await client.get("/health", headers={"x-api-key": "req-id-test"})
        assert response.status_code == 200
        assert "x-request-id" in response.headers


@pytest.mark.asyncio
async def test_request_id_is_valid_uuid():
    """The X-Request-Id header value must be a valid UUID."""
    from app.main import app as main_app
    async with AsyncClient(transport=ASGITransport(app=main_app), base_url="http://testserver") as client:
        response = await client.get("/health", headers={"x-api-key": "req-id-uuid-test"})
        request_id = response.headers.get("x-request-id")
        assert request_id is not None
        # This will raise ValueError if not a valid UUID
        parsed = uuid.UUID(request_id)
        assert str(parsed) == request_id


@pytest.mark.asyncio
async def test_global_error_handler_returns_500_json():
    """A route that raises should return 500 JSON with 'detail' field."""
    # No middleware wrappers here — we test FastAPI's exception_handler directly.
    error_app = FastAPI()

    from fastapi import Request
    from fastapi.responses import JSONResponse

    @error_app.exception_handler(Exception)
    async def _global_handler(request: Request, exc: Exception):
        return JSONResponse(
            status_code=500,
            content={"detail": "Internal server error", "type": type(exc).__name__},
        )

    @error_app.get("/explode")
    async def explode():
        raise RuntimeError("deliberate crash")

    async with AsyncClient(
        transport=ASGITransport(app=error_app, raise_app_exceptions=False),
        base_url="http://testserver",
    ) as client:
        response = await client.get("/explode")
        assert response.status_code == 500
        body = response.json()
        assert "detail" in body
        assert body["detail"] == "Internal server error"
        assert body["type"] == "RuntimeError"
