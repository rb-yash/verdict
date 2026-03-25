import os
os.environ.setdefault("OPENAI_API_KEY", "sk-test")
os.environ.setdefault("API_KEY", "test-api-key")

import uuid
import numpy as np
import pytest
from unittest.mock import AsyncMock, MagicMock
from pydantic import BaseModel

from app.schemas.content import NormalizedContent, PageMetadata, ExtractionMethod
from app.pipeline.extract_claims import extract_claims
from app.pipeline.dedup_claims import deduplicate_claims


# ── Helpers ──────────────────────────────────────────────────────────────────

def make_normalized_content(text: str) -> NormalizedContent:
    return NormalizedContent(
        id=str(uuid.uuid4()),
        metadata=PageMetadata(url="https://example.com", title="Test"),
        raw_text=text,
        content_hash="abc123",
        word_count=len(text.split()),
        extraction_method=ExtractionMethod.READABILITY,
        extracted_at="2024-01-01T00:00:00Z",
    )


def make_mock_openai(embeddings: list[list[float]]):
    mock_client = MagicMock()
    mock_response = MagicMock()
    mock_response.data = [MagicMock(embedding=e) for e in embeddings]
    mock_client.embeddings = MagicMock()
    mock_client.embeddings.create = AsyncMock(return_value=mock_response)
    return mock_client


def make_mock_router_with_claims(claim_texts: list[str]):
    class ClaimItem(BaseModel):
        text: str
        type: str = "factual"
        temporal_scope: str = "time_unspecified"
        char_offset: int = 0

    class ExtractionResult(BaseModel):
        claims: list[ClaimItem]

    result = ExtractionResult(claims=[ClaimItem(text=t) for t in claim_texts])
    mock_router = MagicMock()
    mock_router.complete_json = AsyncMock(return_value=result)
    return mock_router


# ── Tests for extract_claims ─────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_extract_claims_calls_llm():
    claim_texts = ["Claim one.", "Claim two.", "Claim three."]
    content = make_normalized_content(
        "Some long article text. " * 20
    )
    mock_router = make_mock_router_with_claims(claim_texts)

    claims = await extract_claims(content, mock_router)
    assert len(claims) == 3
    texts = [c.text for c in claims]
    for t in claim_texts:
        assert t in texts


@pytest.mark.asyncio
async def test_extracted_claims_have_nonempty_context():
    content = make_normalized_content(
        "First sentence. Second sentence. Third sentence claims something. Fourth sentence. Fifth sentence."
    )
    mock_router = make_mock_router_with_claims(["claims something"])

    claims = await extract_claims(content, mock_router)
    assert len(claims) >= 1
    for claim in claims:
        assert claim.context and len(claim.context.strip()) > 0


# ── Tests for deduplicate_claims ─────────────────────────────────────────────

def _make_claim(text: str, index: int = 0):
    from app.schemas.claims import Claim
    return Claim(
        id=str(uuid.uuid4()),
        text=text,
        original_text=text,
        segment_id="",
        type="factual",
        temporal_scope="time_unspecified",
        check_worthy=True,
        rank=index,
        context=text,
        char_offset=0,
        char_length=len(text),
    )


@pytest.mark.asyncio
async def test_dedup_removes_near_duplicate():
    # Two identical vectors (cosine = 1.0) — should keep only 1
    dim = 1536
    vec = [1.0] + [0.0] * (dim - 1)
    claims = [_make_claim("Claim A"), _make_claim("Claim A duplicate")]
    mock_openai = make_mock_openai([vec, vec])

    result = await deduplicate_claims(claims, mock_openai)
    assert len(result) == 1


@pytest.mark.asyncio
async def test_dedup_keeps_distinct_claims():
    # Three orthogonal vectors — all distinct
    dim = 1536
    v1 = [1.0] + [0.0] * (dim - 1)
    v2 = [0.0, 1.0] + [0.0] * (dim - 2)
    v3 = [0.0, 0.0, 1.0] + [0.0] * (dim - 3)
    claims = [
        _make_claim("Claim A"),
        _make_claim("Claim B"),
        _make_claim("Claim C"),
    ]
    mock_openai = make_mock_openai([v1, v2, v3])

    result = await deduplicate_claims(claims, mock_openai)
    assert len(result) == 3


@pytest.mark.asyncio
async def test_dedup_single_embedding_call():
    dim = 1536
    vec = [1.0] + [0.0] * (dim - 1)
    claims = [_make_claim("Claim A"), _make_claim("Claim B")]
    mock_openai = make_mock_openai([vec, [0.0, 1.0] + [0.0] * (dim - 2)])

    await deduplicate_claims(claims, mock_openai)
    mock_openai.embeddings.create.assert_called_once()


@pytest.mark.asyncio
async def test_dedup_returns_single_claim_unchanged():
    # Single element — must return it without calling embeddings
    mock_openai = MagicMock()
    mock_openai.embeddings = MagicMock()
    mock_openai.embeddings.create = AsyncMock()

    claims = [_make_claim("Only one claim")]
    result = await deduplicate_claims(claims, mock_openai)
    assert len(result) == 1
    assert result[0].text == "Only one claim"
    mock_openai.embeddings.create.assert_not_called()
