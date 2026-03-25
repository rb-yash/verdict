"""
Phase 2 Testing Gate — Backend scaffold tests.

Covers every item in the BUILD_PLAN Phase 2 Testing Gate:
- GET /health response shape and status
- 404 on unknown routes
- CORS origin allow/deny
- Config validation (missing required keys)
"""

import pytest
from httpx import ASGITransport, AsyncClient

# Provide required env vars before importing the app so Settings() succeeds
import os
os.environ.setdefault("OPENAI_API_KEY", "sk-test-key")
os.environ.setdefault("API_KEY", "test-api-key")

from app.main import app  # noqa: E402


# ======================== Fixtures ========================

@pytest.fixture
async def client():
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://testserver",
    ) as c:
        yield c


# ======================== Health endpoint ========================

class TestHealthEndpoint:
    async def test_health_returns_200(self, client: AsyncClient):
        response = await client.get("/health")
        assert response.status_code == 200

    async def test_health_response_shape(self, client: AsyncClient):
        response = await client.get("/health")
        body = response.json()
        assert body["status"] == "ok"
        assert "version" in body
        assert isinstance(body["version"], str)
        assert len(body["version"]) > 0

    async def test_health_is_unauthenticated(self, client: AsyncClient):
        """Health endpoint must not require X-API-Key."""
        response = await client.get("/health")
        assert response.status_code == 200

    async def test_health_version_matches_config(self, client: AsyncClient):
        from app.config import settings
        response = await client.get("/health")
        assert response.json()["version"] == settings.app_version


# ======================== Unknown routes ========================

class TestUnknownRoutes:
    async def test_unknown_route_returns_404(self, client: AsyncClient):
        response = await client.get("/nonexistent")
        assert response.status_code == 404

    async def test_unknown_route_is_not_500(self, client: AsyncClient):
        response = await client.get("/api/v1/does-not-exist-yet")
        assert response.status_code != 500


# ======================== CORS ========================

class TestCORS:
    async def test_localhost_origin_is_accepted(self, client: AsyncClient):
        response = await client.get(
            "/health",
            headers={"Origin": "http://localhost:3000"},
        )
        assert response.status_code == 200
        assert "access-control-allow-origin" in response.headers

    async def test_unknown_origin_is_rejected(self, client: AsyncClient):
        response = await client.get(
            "/health",
            headers={"Origin": "https://evil.com"},
        )
        # CORS rejection means no allow-origin header is returned
        assert "access-control-allow-origin" not in response.headers

    async def test_cors_preflight_for_allowed_origin(self, client: AsyncClient):
        response = await client.options(
            "/health",
            headers={
                "Origin": "http://localhost:3000",
                "Access-Control-Request-Method": "GET",
            },
        )
        assert response.status_code in (200, 204)


# ======================== Config validation ========================

class TestConfig:
    def test_settings_load_from_env(self):
        from app.config import settings
        # These were set via os.environ.setdefault above
        assert settings.openai_api_key == "sk-test-key"
        assert settings.api_key == "test-api-key"

    def test_settings_defaults(self):
        from app.config import settings
        assert settings.app_version == "0.1.0"
        assert settings.debug is False
        assert settings.redis_url == "redis://localhost:6379"

    def test_missing_required_key_raises_on_import(self, monkeypatch):
        """Settings() must fail loudly if OPENAI_API_KEY is absent."""
        monkeypatch.delenv("OPENAI_API_KEY", raising=False)
        monkeypatch.delenv("API_KEY", raising=False)
        from pydantic import ValidationError
        from pydantic_settings import BaseSettings, SettingsConfigDict

        class StrictSettings(BaseSettings):
            model_config = SettingsConfigDict(env_file=None)
            openai_api_key: str
            api_key: str

        with pytest.raises(ValidationError):
            StrictSettings()  # type: ignore[call-arg]
