import os
os.environ.setdefault("OPENAI_API_KEY", "sk-test")
os.environ.setdefault("API_KEY", "test-api-key")

import uuid
import datetime
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from app.schemas.claims import Claim
from app.retrieval.protocol import SearchResult
from app.pipeline.retrieve import retrieve_evidence


# ── Helpers ──────────────────────────────────────────────────────────────────

def make_claim(text: str = "The unemployment rate is 3.5%.", type_: str = "statistical") -> Claim:
    return Claim(
        id=str(uuid.uuid4()),
        text=text,
        original_text=text,
        segment_id="",
        type=type_,
        temporal_scope="historical",  # historical has slow decay — stays above threshold
        check_worthy=True,
        rank=0,
        context=text,
        char_offset=0,
        char_length=len(text),
    )


# Use a recent date so temporal_weight stays above threshold
_RECENT_DATE = (datetime.date.today() - datetime.timedelta(days=30)).isoformat()


def make_search_result(url: str, title: str = "Test Article") -> SearchResult:
    return SearchResult(
        title=title,
        url=url,
        snippet="Some relevant snippet about the topic.",
        date=_RECENT_DATE,
        source=url.split("/")[2] if "/" in url else url,
    )


def make_mock_search_provider(results: list[SearchResult]):
    mock_provider = MagicMock()
    mock_provider.search = AsyncMock(return_value=results)
    return mock_provider


def make_mock_router():
    from pydantic import BaseModel
    class QueryResult(BaseModel):
        queries: list[str]
    mock_router = MagicMock()
    mock_router.complete_json = AsyncMock(return_value=QueryResult(queries=["query1", "query2"]))
    return mock_router


# ── Tests ─────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_retrieve_returns_evidence_items():
    results = [
        make_search_result("https://reuters.com/article/1"),
        make_search_result("https://apnews.com/article/2"),
        make_search_result("https://bbc.com/news/3"),
    ]
    mock_provider = make_mock_search_provider(results)
    mock_router = make_mock_router()
    claim = make_claim()

    with patch("app.pipeline.retrieve.fetch_source_text", AsyncMock(return_value="Full text here.")):
        evidence = await retrieve_evidence(claim, mock_provider, mock_router)

    # Should get at least 1 evidence item (diversity may reduce to ≤ MAX_SOURCES)
    assert len(evidence) >= 1


@pytest.mark.asyncio
async def test_evidence_has_nonzero_scores():
    results = [
        make_search_result("https://reuters.com/article/1"),
        make_search_result("https://apnews.com/article/2"),
    ]
    mock_provider = make_mock_search_provider(results)
    mock_router = make_mock_router()
    claim = make_claim()

    with patch("app.pipeline.retrieve.fetch_source_text", AsyncMock(return_value="Some article text.")):
        evidence = await retrieve_evidence(claim, mock_provider, mock_router)

    for e in evidence:
        assert e.relevance_score > 0
        assert e.trust_score > 0


@pytest.mark.asyncio
async def test_domain_diversity_respected():
    # 3 results from same domain — diversity guard should keep at most 1
    results = [
        make_search_result("https://samesite.com/article/1"),
        make_search_result("https://samesite.com/article/2"),
        make_search_result("https://samesite.com/article/3"),
    ]
    mock_provider = make_mock_search_provider(results)
    mock_router = make_mock_router()
    claim = make_claim()

    with patch("app.pipeline.retrieve.fetch_source_text", AsyncMock(return_value="Article text.")):
        evidence = await retrieve_evidence(claim, mock_provider, mock_router)

    # At most 1 result from the same domain
    same_domain_count = sum(1 for e in evidence if "samesite.com" in e.url)
    assert same_domain_count <= 1


@pytest.mark.asyncio
async def test_url_dedup():
    # Same URL returned by multiple queries — should appear once in evidence
    url = "https://reuters.com/unique-article"
    results = [
        make_search_result(url),
        make_search_result(url),  # duplicate
    ]
    mock_provider = make_mock_search_provider(results)
    mock_router = make_mock_router()
    claim = make_claim()

    with patch("app.pipeline.retrieve.fetch_source_text", AsyncMock(return_value="Article text.")):
        evidence = await retrieve_evidence(claim, mock_provider, mock_router)

    urls = [e.url for e in evidence]
    assert urls.count(url) <= 1
