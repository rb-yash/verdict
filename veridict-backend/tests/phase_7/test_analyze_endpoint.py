import os
os.environ.setdefault("OPENAI_API_KEY", "sk-test")
os.environ.setdefault("API_KEY", "test-api-key")

import pytest
from httpx import AsyncClient, ASGITransport
from unittest.mock import patch, AsyncMock

from app.pipeline.runner import SSEEvent


VALID_HEADERS = {"X-API-Key": "test-api-key"}

MINIMAL_REQUEST_BODY = {
    "url": "https://example.com/article",
    "content": {
        "id": "00000000-0000-0000-0000-000000000001",
        "metadata": {
            "url": "https://example.com/article",
            "title": "Test Article",
        },
        "segments": [],
        "raw_text": "This is a test article with some content.",
        "content_hash": "a" * 64,
        "word_count": 9,
        "extraction_method": "readability",
        "extracted_at": "2024-01-01T00:00:00Z",
    },
    "options": {},
}


@pytest.fixture
async def client():
    from app.main import app
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as c:
        yield c


async def fake_run_analysis(*args, **kwargs):
    yield SSEEvent(
        id=1,
        event="analysis.started",
        data={"analysisId": "test-id", "url": "https://example.com", "startedAt": "2024-01-01T00:00:00Z"},
    )
    yield SSEEvent(
        id=2,
        event="analysis.completed",
        data={
            "analysisId": "test-id",
            "summary": {
                "overview": "ok",
                "verdict_counts": {},
                "dominant_verdict": "questionable",
            },
            "completedAt": "2024-01-01T00:00:01Z",
        },
    )


async def test_analyze_requires_api_key(client):
    response = await client.post("/api/v1/analyze", json=MINIMAL_REQUEST_BODY)
    assert response.status_code == 401


async def test_analyze_wrong_api_key(client):
    response = await client.post(
        "/api/v1/analyze",
        json=MINIMAL_REQUEST_BODY,
        headers={"X-API-Key": "wrong-key"},
    )
    assert response.status_code == 401


async def test_analyze_returns_event_stream(client):
    with patch("app.api.routes.analyze.run_analysis", side_effect=fake_run_analysis):
        response = await client.post(
            "/api/v1/analyze",
            json=MINIMAL_REQUEST_BODY,
            headers=VALID_HEADERS,
        )
    assert response.status_code == 200
    assert "text/event-stream" in response.headers["content-type"]


async def test_analyze_sse_format(client):
    with patch("app.api.routes.analyze.run_analysis", side_effect=fake_run_analysis):
        response = await client.post(
            "/api/v1/analyze",
            json=MINIMAL_REQUEST_BODY,
            headers=VALID_HEADERS,
        )
    body = response.text
    assert "id:" in body
    assert "event:" in body
    assert "data:" in body


async def test_analyze_invalid_request_body(client):
    # Missing required 'content' field
    response = await client.post(
        "/api/v1/analyze",
        json={"url": "https://example.com"},
        headers=VALID_HEADERS,
    )
    assert response.status_code == 422
