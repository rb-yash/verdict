import os
os.environ.setdefault("OPENAI_API_KEY", "sk-test")
os.environ.setdefault("API_KEY", "test-api-key")

import uuid
import datetime
import pytest
from unittest.mock import AsyncMock, MagicMock

from app.schemas.claims import Claim, ClaimVerificationResult
from app.schemas.evidence import SourceEvidence, EvidenceStrength, EvidenceStance
from app.pipeline.verify import verify_claim, verify_claims, VerificationResponse
from app.llm.router import TaskType


# ── Helpers ──────────────────────────────────────────────────────────────────

def make_claim(text: str = "GDP grew by 3% last quarter.") -> Claim:
    return Claim(
        id=str(uuid.uuid4()),
        text=text,
        original_text=text,
        segment_id="",
        type="statistical",
        temporal_scope="current",
        check_worthy=True,
        rank=0,
        context=text,
        char_offset=0,
        char_length=len(text),
    )


def make_evidence(relevance: float = 0.8) -> SourceEvidence:
    return SourceEvidence(
        id=str(uuid.uuid4()),
        url="https://reuters.com/article/test",
        title="GDP report",
        site_name="reuters.com",
        snippet="GDP grew by 3% according to official statistics.",
        relevance_score=relevance,
        trust_score=0.9,
        strength=EvidenceStrength.STRONG,
        stance=EvidenceStance.SUPPORTS,
        publish_date="2024-01-15",
        accessed_at=datetime.datetime.now(datetime.timezone.utc).isoformat().replace("+00:00", "Z"),
    )


def make_mock_router_with_confidence(confidence: float):
    response = VerificationResponse(
        verdict="supported",
        evidence_strength="strong",
        explanation="The claim is supported by the evidence.",
        internal_confidence=confidence,
    )
    mock_router = MagicMock()
    mock_router.complete_json = AsyncMock(return_value=response)
    return mock_router


# ── Tests ─────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_high_confidence_triage_skips_full_model():
    # Confidence >= 0.85 → only TRIAGE called
    mock_router = make_mock_router_with_confidence(0.95)
    claim = make_claim()
    evidence = [make_evidence()]

    result = await verify_claim(claim, evidence, mock_router)

    assert result.verification_status == "verified"
    assert result.verdict == "supported"
    # complete_json called exactly once (only TRIAGE)
    assert mock_router.complete_json.call_count == 1
    call_args = mock_router.complete_json.call_args_list[0]
    assert call_args[0][0] == TaskType.VERIFICATION_TRIAGE


@pytest.mark.asyncio
async def test_low_confidence_triggers_full_model():
    # Confidence < 0.85 → both TRIAGE and FULL called
    triage_response = VerificationResponse(
        verdict="questionable",
        evidence_strength="mixed",
        explanation="Triage uncertain.",
        internal_confidence=0.7,
    )
    full_response = VerificationResponse(
        verdict="supported",
        evidence_strength="strong",
        explanation="Full model confirms support.",
        internal_confidence=0.9,
    )
    mock_router = MagicMock()
    mock_router.complete_json = AsyncMock(side_effect=[triage_response, full_response])
    claim = make_claim()
    evidence = [make_evidence()]

    result = await verify_claim(claim, evidence, mock_router)

    assert mock_router.complete_json.call_count == 2
    calls = mock_router.complete_json.call_args_list
    assert calls[0][0][0] == TaskType.VERIFICATION_TRIAGE
    assert calls[1][0][0] == TaskType.VERIFICATION_FULL


@pytest.mark.asyncio
async def test_verify_concurrent_claims():
    # 5 claims — verify_claims should call verify_claim for each
    mock_router = make_mock_router_with_confidence(0.95)
    claims = [make_claim(f"Claim {i}") for i in range(5)]
    evidence_map = {c.id: [make_evidence()] for c in claims}

    results = await verify_claims(claims, evidence_map, mock_router)

    assert len(results) == 5
    assert mock_router.complete_json.call_count == 5


@pytest.mark.asyncio
async def test_no_evidence_returns_questionable():
    mock_router = MagicMock()
    mock_router.complete_json = AsyncMock()
    claim = make_claim()

    result = await verify_claim(claim, [], mock_router)

    assert result.claim_id == claim.id
    assert result.verdict == "questionable"
    assert result.evidence_strength == "insufficient"
    assert result.verification_status == "verified"
    # LLM should NOT be called since there's no evidence
    mock_router.complete_json.assert_not_called()


@pytest.mark.asyncio
async def test_verify_result_has_required_fields():
    mock_router = make_mock_router_with_confidence(0.9)
    claim = make_claim()
    evidence = [make_evidence()]

    result = await verify_claim(claim, evidence, mock_router)

    assert result.claim_id == claim.id
    assert result.verdict is not None
    assert result.explanation
    assert isinstance(result.evidence, list)


@pytest.mark.asyncio
async def test_llm_failure_returns_unavailable():
    mock_router = MagicMock()
    mock_router.complete_json = AsyncMock(side_effect=Exception("LLM down"))
    claim = make_claim()
    evidence = [make_evidence()]

    result = await verify_claim(claim, evidence, mock_router)

    assert result.verification_status == "verification_unavailable"
    assert result.verdict is None
