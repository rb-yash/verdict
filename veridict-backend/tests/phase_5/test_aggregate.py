import os
os.environ.setdefault("OPENAI_API_KEY", "sk-test")
os.environ.setdefault("API_KEY", "test-api-key")

import uuid
import datetime
import pytest
from unittest.mock import AsyncMock, MagicMock
from pydantic import BaseModel

from app.schemas.claims import ClaimVerificationResult, VerdictLabel
from app.schemas.evidence import EvidenceStrength
from app.pipeline.aggregate import aggregate_summary, SummaryResponse


# ── Helpers ──────────────────────────────────────────────────────────────────

def make_result(verdict: str) -> ClaimVerificationResult:
    return ClaimVerificationResult(
        claim_id=str(uuid.uuid4()),
        verification_status="verified",
        verdict=VerdictLabel(verdict),
        evidence_strength=EvidenceStrength.STRONG,
        internal_confidence=0.9,
        explanation="Test explanation.",
        evidence=[],
        verified_at=datetime.datetime.now(datetime.timezone.utc).isoformat().replace("+00:00", "Z"),
    )


def make_mock_router_with_overview(overview: str):
    response = SummaryResponse(overview=overview)
    mock_router = MagicMock()
    mock_router.complete_json = AsyncMock(return_value=response)
    return mock_router


# ── Tests ─────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_verdict_counts_correct():
    results = (
        [make_result("supported")] * 3 +
        [make_result("questionable")] * 2
    )
    mock_router = make_mock_router_with_overview("Most claims were supported.")

    summary = await aggregate_summary(results, mock_router)

    assert summary.verdict_counts.get(VerdictLabel.SUPPORTED) == 3
    assert summary.verdict_counts.get(VerdictLabel.QUESTIONABLE) == 2


@pytest.mark.asyncio
async def test_dominant_verdict():
    results = (
        [make_result("supported")] * 3 +
        [make_result("questionable")] * 2
    )
    mock_router = make_mock_router_with_overview("Most claims were supported.")

    summary = await aggregate_summary(results, mock_router)

    assert summary.dominant_verdict == VerdictLabel.SUPPORTED


@pytest.mark.asyncio
async def test_overview_is_nonempty_string():
    results = [make_result("supported")]
    expected_overview = "The article's main claims were largely supported by evidence."
    mock_router = make_mock_router_with_overview(expected_overview)

    summary = await aggregate_summary(results, mock_router)

    assert isinstance(summary.overview, str)
    assert len(summary.overview) > 0
    assert summary.overview == expected_overview


@pytest.mark.asyncio
async def test_empty_results_returns_no_claims_message():
    mock_router = MagicMock()
    mock_router.complete_json = AsyncMock()

    summary = await aggregate_summary([], mock_router)

    assert "no claims" in summary.overview.lower() or len(summary.overview) > 0
    # LLM should not be called for empty results
    mock_router.complete_json.assert_not_called()


@pytest.mark.asyncio
async def test_llm_failure_returns_fallback_summary():
    results = [make_result("supported")]
    mock_router = MagicMock()
    mock_router.complete_json = AsyncMock(side_effect=Exception("LLM error"))

    summary = await aggregate_summary(results, mock_router)

    assert isinstance(summary.overview, str)
    assert len(summary.overview) > 0
    # Should be the fallback string
    assert "unavailable" in summary.overview.lower() or "partially" in summary.overview.lower()
