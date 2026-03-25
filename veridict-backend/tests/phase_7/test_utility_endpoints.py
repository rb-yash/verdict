import os
os.environ.setdefault("OPENAI_API_KEY", "sk-test")
os.environ.setdefault("API_KEY", "test-api-key")

import pytest
import uuid
import datetime
from httpx import AsyncClient, ASGITransport
from unittest.mock import patch, AsyncMock

from app.schemas.claims import (
    Claim,
    ClaimType,
    ClaimTemporalScope,
    ClaimVerificationResult,
    VerdictLabel,
    VerificationStatus,
)
from app.schemas.evidence import EvidenceStrength
from app.schemas.api import AnalysisSummary


VALID_HEADERS = {"X-API-Key": "test-api-key"}

MINIMAL_CONTENT_BODY = {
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
}

MINIMAL_CLAIM_BODY = {
    "id": str(uuid.uuid4()),
    "text": "The sky is blue.",
    "original_text": "The sky is blue.",
    "segment_id": "seg-1",
    "char_offset": 0,
    "char_length": 16,
    "type": "factual",
    "temporal_scope": "current",
    "check_worthy": True,
    "rank": 0,
    "context": "The sky is blue. It has always been blue.",
}


def _make_claim() -> Claim:
    return Claim(
        id=str(uuid.uuid4()),
        text="The sky is blue.",
        original_text="The sky is blue.",
        segment_id="seg-1",
        char_offset=0,
        char_length=16,
        type=ClaimType.FACTUAL,
        temporal_scope=ClaimTemporalScope.CURRENT,
        check_worthy=True,
        rank=0,
        context="The sky is blue. It has always been blue.",
    )


def _make_verification_result(claim_id: str) -> ClaimVerificationResult:
    return ClaimVerificationResult(
        claim_id=claim_id,
        verification_status=VerificationStatus.VERIFIED,
        verdict=VerdictLabel.SUPPORTED,
        evidence_strength=EvidenceStrength.LIMITED,
        internal_confidence=0.8,
        explanation="The claim is supported by available evidence.",
        evidence=[],
        verified_at=datetime.datetime.now(datetime.timezone.utc).isoformat().replace("+00:00", "Z"),
    )


@pytest.fixture
async def client():
    from app.main import app
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as c:
        yield c


async def test_extract_requires_auth(client):
    response = await client.post(
        "/api/v1/claims/extract",
        json={"content": MINIMAL_CONTENT_BODY},
    )
    assert response.status_code == 401


async def test_verify_requires_auth(client):
    response = await client.post(
        "/api/v1/claims/verify",
        json={"claim": MINIMAL_CLAIM_BODY},
    )
    assert response.status_code == 401


async def test_summarize_requires_auth(client):
    response = await client.post(
        "/api/v1/summarize",
        json={"results": []},
    )
    assert response.status_code == 401


async def test_extract_returns_claims(client):
    claim = _make_claim()
    mock_claims = [claim]

    with patch("app.pipeline.extract_claims.extract_claims", new=AsyncMock(return_value=mock_claims)):
        with patch("app.pipeline.dedup_claims.deduplicate_claims", new=AsyncMock(return_value=mock_claims)):
            response = await client.post(
                "/api/v1/claims/extract",
                json={"content": MINIMAL_CONTENT_BODY},
                headers=VALID_HEADERS,
            )

    assert response.status_code == 200
    body = response.json()
    assert "claims" in body
    assert isinstance(body["claims"], list)
    assert len(body["claims"]) == 1
    assert body["claims"][0]["text"] == "The sky is blue."


async def test_verify_returns_result(client):
    claim_id = MINIMAL_CLAIM_BODY["id"]
    mock_result = _make_verification_result(claim_id)

    with patch("app.pipeline.verify.verify_claim", new=AsyncMock(return_value=mock_result)):
        response = await client.post(
            "/api/v1/claims/verify",
            json={"claim": MINIMAL_CLAIM_BODY},
            headers=VALID_HEADERS,
        )

    assert response.status_code == 200
    body = response.json()
    assert "verdict" in body
    assert body["verdict"] == "supported"


async def test_summarize_returns_summary(client):
    mock_summary = AnalysisSummary(
        overview="The article's claims are mostly supported.",
        verdict_counts={VerdictLabel.SUPPORTED: 2},
        dominant_verdict=VerdictLabel.SUPPORTED,
    )

    with patch("app.pipeline.aggregate.aggregate_summary", new=AsyncMock(return_value=mock_summary)):
        response = await client.post(
            "/api/v1/summarize",
            json={"results": []},
            headers=VALID_HEADERS,
        )

    assert response.status_code == 200
    body = response.json()
    assert "overview" in body
    assert body["overview"] == "The article's claims are mostly supported."
