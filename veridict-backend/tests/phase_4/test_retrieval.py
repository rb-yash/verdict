import os
os.environ.setdefault("OPENAI_API_KEY", "sk-test")
os.environ.setdefault("API_KEY", "test-api-key")

import pytest
from datetime import datetime, timezone, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

from app.retrieval.trust import get_trust_score, extract_domain
from app.retrieval.diversity import diversify_results
from app.retrieval.protocol import SearchResult
from app.retrieval.temporal import temporal_weight
from app.retrieval.fetcher import fetch_source_text


# ── Trust scoring ─────────────────────────────────────────────────────────────

def test_reuters_is_high_trust():
    assert get_trust_score("reuters.com") >= 0.8


def test_wikipedia_is_medium_trust():
    assert get_trust_score("wikipedia.org") >= 0.5


def test_unknown_blog_is_low_trust():
    assert get_trust_score("unknown-blog.xyz") < 0.5


def test_gov_domain_is_high_trust():
    assert get_trust_score("nasa.gov") >= 0.8


def test_url_with_scheme_works():
    assert get_trust_score("https://www.reuters.com/article/some-news") == 1.0


# ── Diversity ─────────────────────────────────────────────────────────────────

def _make_result(domain: str, idx: int = 0) -> SearchResult:
    return SearchResult(
        title=f"Title {idx}",
        url=f"https://{domain}/article-{idx}",
        snippet="snippet",
        date=None,
        source=domain,
    )


def test_three_same_domain_returns_one():
    results = [_make_result("cnn.com", i) for i in range(3)]
    selected = diversify_results(results)
    assert len(selected) == 1


def test_five_different_domains_returns_one_per_domain():
    domains = ["reuters.com", "apnews.com", "bbc.com", "nytimes.com", "washingtonpost.com"]
    results = [_make_result(d, i) for i, d in enumerate(domains)]
    selected = diversify_results(results, max_total=10)
    # At most 1 per domain
    seen_domains = [extract_domain(r.url) for r in selected]
    assert len(seen_domains) == len(set(seen_domains))
    assert len(selected) == 5


def test_media_group_limit():
    # cnn.com and bleacherreport.com both map to "warner" group
    results = [
        _make_result("cnn.com", 0),
        _make_result("bleacherreport.com", 1),
        _make_result("cnn.com", 2),  # duplicate domain — filtered by MAX_PER_DOMAIN
    ]
    selected = diversify_results(results, max_total=10)
    # cnn.com is domain-limited to 1; bleacherreport.com is 1 — total 2 from warner group
    assert len(selected) <= 2


def test_max_total_respected():
    domains = [f"site{i}.com" for i in range(10)]
    results = [_make_result(d, i) for i, d in enumerate(domains)]
    selected = diversify_results(results, max_total=3)
    assert len(selected) == 3


# ── Temporal weighting ────────────────────────────────────────────────────────

def test_current_claim_recent_article_high_weight():
    yesterday = datetime.now(timezone.utc) - timedelta(days=1)
    assert temporal_weight(yesterday, "current") > 0.9


def test_current_claim_year_old_article_lower_weight():
    yesterday = datetime.now(timezone.utc) - timedelta(days=1)
    one_year_ago = datetime.now(timezone.utc) - timedelta(days=365)
    assert temporal_weight(one_year_ago, "current") < temporal_weight(yesterday, "current")


def test_historical_claim_less_sensitive_to_age():
    five_years_ago = datetime.now(timezone.utc) - timedelta(days=5 * 365)
    assert temporal_weight(five_years_ago, "historical") > temporal_weight(five_years_ago, "current")


def test_forecast_claim_weight_is_one():
    any_date = datetime.now(timezone.utc) - timedelta(days=100)
    assert temporal_weight(any_date, "forecast") == 1.0


def test_none_pub_date_returns_neutral():
    assert temporal_weight(None, "current") == 0.5


# ── Fetcher ───────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_fetch_returns_text():
    url = "https://example.com/article"
    mock_response = MagicMock()
    mock_response.text = (
        "<html><body><article><p>Some article text here.</p></article></body></html>"
    )
    mock_response.raise_for_status = MagicMock()

    mock_client = AsyncMock()
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)
    mock_client.get = AsyncMock(return_value=mock_response)

    with patch("app.retrieval.fetcher.httpx.AsyncClient", return_value=mock_client):
        result = await fetch_source_text(url, page_cache={})

    assert result is not None
    assert len(result) > 0


@pytest.mark.asyncio
async def test_fetch_cache_prevents_duplicate_http_calls():
    url = "https://example.com/cached-article"
    mock_response = MagicMock()
    mock_response.text = (
        "<html><body><article><p>Cached article text.</p></article></body></html>"
    )
    mock_response.raise_for_status = MagicMock()

    mock_client = AsyncMock()
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)
    mock_client.get = AsyncMock(return_value=mock_response)

    cache: dict = {}
    with patch("app.retrieval.fetcher.httpx.AsyncClient", return_value=mock_client):
        result1 = await fetch_source_text(url, page_cache=cache)
        result2 = await fetch_source_text(url, page_cache=cache)

    # HTTP client get should only have been called once
    assert mock_client.get.call_count == 1
    assert result1 == result2


@pytest.mark.asyncio
async def test_fetch_returns_none_on_http_error():
    import httpx

    url = "https://example.com/broken"
    mock_client = AsyncMock()
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)
    mock_client.get = AsyncMock(
        side_effect=httpx.HTTPStatusError(
            "Not Found",
            request=MagicMock(),
            response=MagicMock(status_code=404),
        )
    )

    with patch("app.retrieval.fetcher.httpx.AsyncClient", return_value=mock_client):
        result = await fetch_source_text(url, page_cache={})

    assert result is None
