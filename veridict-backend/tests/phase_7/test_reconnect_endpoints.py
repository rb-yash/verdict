import os
os.environ.setdefault("OPENAI_API_KEY", "sk-test")
os.environ.setdefault("API_KEY", "test-api-key")

import pytest
from httpx import AsyncClient, ASGITransport


VALID_HEADERS = {"X-API-Key": "test-api-key"}


@pytest.fixture
async def client():
    from app.main import app
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as c:
        yield c


@pytest.fixture(autouse=True)
def clear_stores():
    """Clear in-memory stores before each test to avoid state leakage."""
    from app.api.routes.analyze import _event_store, _analysis_results
    _event_store.clear()
    _analysis_results.clear()
    yield
    _event_store.clear()
    _analysis_results.clear()


async def test_replay_stream_404_unknown_analysis(client):
    response = await client.get("/api/v1/analysis/unknown-id/stream", headers=VALID_HEADERS)
    assert response.status_code == 404


async def test_replay_stream_requires_auth(client):
    response = await client.get("/api/v1/analysis/some-id/stream")
    assert response.status_code == 401


async def test_replay_stream_replays_events_after_last_id(client):
    from app.api.routes.analyze import _event_store

    import time
    _event_store["test-id"] = ([
        {"id": 1, "event": "analysis.started", "data": {"analysisId": "test-id"}},
        {"id": 2, "event": "claims.extracted", "data": {"analysisId": "test-id", "claims": []}},
        {"id": 3, "event": "analysis.completed", "data": {"analysisId": "test-id"}},
    ], time.time())

    response = await client.get(
        "/api/v1/analysis/test-id/stream?last_event_id=1",
        headers=VALID_HEADERS,
    )
    assert response.status_code == 200
    body = response.text
    # Events 2 and 3 should appear; event 1 should not
    assert "claims.extracted" in body
    assert "analysis.completed" in body
    # Event id 1 (analysis.started) should NOT appear
    assert "analysis.started" not in body


async def test_get_analysis_404_unknown(client):
    response = await client.get("/api/v1/analysis/unknown-id", headers=VALID_HEADERS)
    assert response.status_code == 404


async def test_get_analysis_requires_auth(client):
    response = await client.get("/api/v1/analysis/some-id")
    assert response.status_code == 401


async def test_get_analysis_returns_result(client):
    from app.api.routes.analyze import _analysis_results

    import time
    _analysis_results["test-id"] = ({"status": "completed", "data": {"analysisId": "test-id"}}, time.time())

    response = await client.get("/api/v1/analysis/test-id", headers=VALID_HEADERS)
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "completed"
    assert body["data"]["analysisId"] == "test-id"
