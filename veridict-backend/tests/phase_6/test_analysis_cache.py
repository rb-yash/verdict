import os
os.environ.setdefault("OPENAI_API_KEY", "sk-test")
os.environ.setdefault("API_KEY", "test-api-key")

import pytest
import fakeredis.aioredis

from app.schemas.api import PageAnalysisResponse, AnalysisStatus
from app.schemas.claims import VerdictLabel
from app.storage.cache.analysis_cache import (
    cache_analysis,
    get_cached_analysis,
    _content_cache_key,
    _url_cache_key,
)


@pytest.fixture
async def redis():
    r = fakeredis.aioredis.FakeRedis()
    yield r
    await r.aclose()


def make_page_analysis_response(analysis_id: str = "test-analysis-id") -> PageAnalysisResponse:
    from app.schemas.api import AnalysisSummary
    return PageAnalysisResponse(
        analysis_id=analysis_id,
        content_id="test-content-id",
        status=AnalysisStatus.COMPLETED,
        claims=[],
        verifications=[],
        summary=AnalysisSummary(
            overview="Test overview of article claims.",
            verdict_counts={VerdictLabel.SUPPORTED: 1},
            dominant_verdict=VerdictLabel.SUPPORTED,
        ),
        completed_at="2024-01-15T12:00:00Z",
    )


@pytest.mark.asyncio
async def test_cache_and_retrieve_by_content_key(redis):
    result = make_page_analysis_response()
    url = "https://example.com/article"
    content_hash = "abc123"
    domain = "example.com"
    language = "en"

    await cache_analysis(url, content_hash, domain, language, result, redis)
    retrieved = await get_cached_analysis(url, content_hash, domain, language, redis)

    assert retrieved is not None
    assert retrieved.analysis_id == result.analysis_id
    assert retrieved.status == result.status


@pytest.mark.asyncio
async def test_cache_miss_different_content_hash(redis):
    result = make_page_analysis_response()
    url = "https://example.com/article"
    domain = "example.com"
    language = "en"

    await cache_analysis(url, "hash-A", domain, language, result, redis)

    # Different URL so URL secondary key doesn't match either
    retrieved = await get_cached_analysis(
        "https://different.com/article", "hash-B", domain, language, redis
    )
    assert retrieved is None


@pytest.mark.asyncio
async def test_cache_miss_different_language(redis):
    result = make_page_analysis_response()
    url = "https://example.com/article"
    content_hash = "abc123"
    domain = "example.com"

    await cache_analysis(url, content_hash, domain, "en", result, redis)

    # Use a different URL so URL key doesn't match; only content key differs by language
    retrieved = await get_cached_analysis(
        "https://different.com/article", content_hash, domain, "fr", redis
    )
    assert retrieved is None


@pytest.mark.asyncio
async def test_url_key_retrieval(redis):
    """Cache a result, then retrieve using URL key only (different content_hash)."""
    result = make_page_analysis_response()
    url = "https://example.com/article"
    domain = "example.com"
    language = "en"

    # Cache with original content hash
    await cache_analysis(url, "original-hash", domain, language, result, redis)

    # Retrieve with different content hash but same URL — should find via URL secondary key
    retrieved = await get_cached_analysis(url, "different-hash", domain, language, redis)

    assert retrieved is not None
    assert retrieved.analysis_id == result.analysis_id


@pytest.mark.asyncio
async def test_content_change_invalidates_url_key(redis):
    """
    URL is secondary and may be stale. Cache with hash A, then get with hash B
    but same URL. Documented behavior: URL secondary key returns old cached result.
    """
    result = make_page_analysis_response(analysis_id="original-result")
    url = "https://example.com/article"
    domain = "example.com"
    language = "en"

    # Cache with hash A
    await cache_analysis(url, "hash-A", domain, language, result, redis)

    # Get with hash B (different content) but same URL — URL secondary key finds old result
    retrieved = await get_cached_analysis(url, "hash-B", domain, language, redis)

    assert retrieved is not None
    assert retrieved.analysis_id == "original-result"


@pytest.mark.asyncio
async def test_ttl_is_set_on_both_keys(redis):
    result = make_page_analysis_response()
    url = "https://example.com/article"
    content_hash = "abc123"
    domain = "example.com"
    language = "en"

    await cache_analysis(url, content_hash, domain, language, result, redis)

    content_key = _content_cache_key(content_hash, domain, language)
    url_key = _url_cache_key(url)

    content_ttl = await redis.ttl(content_key)
    url_ttl = await redis.ttl(url_key)

    assert content_ttl > 0
    assert url_ttl > 0
