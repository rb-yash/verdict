import os
os.environ.setdefault("OPENAI_API_KEY", "sk-test")
os.environ.setdefault("API_KEY", "test-api-key")

import uuid
import pytest
from unittest.mock import AsyncMock, MagicMock
from pydantic import BaseModel

from app.schemas.claims import Claim
from app.pipeline.query_gen import generate_queries, generate_queries_from_template
from app.pipeline.entity_link import try_entity_link


# ── Helpers ──────────────────────────────────────────────────────────────────

def make_claim(text: str, type_: str = "factual") -> Claim:
    return Claim(
        id=str(uuid.uuid4()),
        text=text,
        original_text=text,
        segment_id="",
        type=type_,
        temporal_scope="time_unspecified",
        check_worthy=True,
        rank=0,
        context=text,
        char_offset=0,
        char_length=len(text),
    )


class QueryResult(BaseModel):
    queries: list[str]


# ── Tests ─────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_template_queries_for_statistical_claim():
    claim = make_claim("The unemployment rate fell to 3.5% in 2023.", type_="statistical")
    mock_router = MagicMock()
    mock_router.complete_json = AsyncMock()

    cache: dict = {}
    queries = await generate_queries(claim, mock_router, query_cache=cache)

    assert len(queries) >= 1
    # LLM should NOT be called for statistical claims under 150 chars
    mock_router.complete_json.assert_not_called()


@pytest.mark.asyncio
async def test_llm_fallback_for_long_claim():
    # Claim > 150 chars triggers LLM
    long_text = "A" * 160
    claim = make_claim(long_text, type_="factual")

    expected_queries = ["query 1", "query 2"]
    result_obj = QueryResult(queries=expected_queries)
    mock_router = MagicMock()
    mock_router.complete_json = AsyncMock(return_value=result_obj)

    cache: dict = {}
    queries = await generate_queries(claim, mock_router, query_cache=cache)

    mock_router.complete_json.assert_called_once()
    assert queries == expected_queries


@pytest.mark.asyncio
async def test_query_cache_prevents_duplicate_calls():
    claim = make_claim("Senator Smith said the bill would cost $5 billion.", type_="attribution")

    expected_queries = ["search query 1", "search query 2"]
    result_obj = QueryResult(queries=expected_queries)
    mock_router = MagicMock()
    mock_router.complete_json = AsyncMock(return_value=result_obj)

    # Use a shared cache
    cache: dict = {}
    await generate_queries(claim, mock_router, query_cache=cache)
    await generate_queries(claim, mock_router, query_cache=cache)

    # LLM should only be called once despite two calls
    assert mock_router.complete_json.call_count == 1


@pytest.mark.asyncio
async def test_entity_link_returns_none_for_non_statistical():
    claim = make_claim("The economy will improve next year.", type_="predictive")
    result = await try_entity_link(claim)
    assert result is None


@pytest.mark.asyncio
async def test_entity_link_matches_cpi_pattern():
    # The claim matches a FRED pattern but query_knowledge_base returns None (post-MVP)
    # So result is None, but we verify the pattern matching logic doesn't crash
    claim = make_claim("US CPI rose 3.2% in January 2024.", type_="statistical")
    # query_knowledge_base returns None, so result is None
    result = await try_entity_link(claim)
    # MVP returns None (FRED integration is post-MVP)
    assert result is None
