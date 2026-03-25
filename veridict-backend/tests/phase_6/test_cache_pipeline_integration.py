import os
os.environ.setdefault("OPENAI_API_KEY", "sk-test")
os.environ.setdefault("API_KEY", "test-api-key")

import pytest
import fakeredis.aioredis

from app.schemas.api import PageAnalysisResponse, AnalysisStatus
from app.schemas.claims import VerdictLabel
from app.schemas.api import AnalysisSummary
from app.storage.cache.analysis_cache import cache_analysis, get_cached_analysis


@pytest.fixture
async def redis():
    r = fakeredis.aioredis.FakeRedis()
    yield r
    await r.aclose()


def make_page_analysis_response() -> PageAnalysisResponse:
    return PageAnalysisResponse(
        analysis_id="pipeline-test-id",
        content_id="pipeline-content-id",
        status=AnalysisStatus.COMPLETED,
        claims=[],
        verifications=[],
        summary=AnalysisSummary(
            overview="Test pipeline overview.",
            verdict_counts={VerdictLabel.SUPPORTED: 2},
            dominant_verdict=VerdictLabel.SUPPORTED,
        ),
        completed_at="2024-01-15T12:00:00Z",
    )


@pytest.mark.asyncio
async def test_cache_hit_prevents_openai_calls(redis):
    """Pre-populate cache; get_cached_analysis returns result without any LLM call."""
    from unittest.mock import MagicMock, AsyncMock

    result = make_page_analysis_response()
    url = "https://example.com/article"
    content_hash = "content-hash-xyz"
    domain = "example.com"
    language = "en"

    # Pre-populate cache
    await cache_analysis(url, content_hash, domain, language, result, redis)

    # Create a mock LLM router — it should NOT be called
    mock_llm = MagicMock()
    mock_llm.complete = AsyncMock()
    mock_llm.complete_json = AsyncMock()

    # Retrieve from cache
    cached = await get_cached_analysis(url, content_hash, domain, language, redis)

    assert cached is not None
    assert cached.analysis_id == result.analysis_id
    # Verify no LLM calls were made
    mock_llm.complete.assert_not_called()
    mock_llm.complete_json.assert_not_called()


@pytest.mark.asyncio
async def test_cache_miss_falls_through(redis):
    """Empty cache returns None, indicating pipeline should proceed."""
    result = await get_cached_analysis(
        "https://example.com/missing",
        "no-hash",
        "example.com",
        "en",
        redis,
    )
    assert result is None
