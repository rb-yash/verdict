import os
os.environ.setdefault("OPENAI_API_KEY", "sk-test")
os.environ.setdefault("API_KEY", "test-api-key")

import uuid
import datetime
import pytest
from unittest.mock import AsyncMock, MagicMock
from pydantic import BaseModel, RootModel

from app.schemas.content import NormalizedContent, PageMetadata, ExtractionMethod
from app.schemas.api import AnalysisRequest, AnalysisOptions
from app.schemas.claims import Claim, VerdictLabel
from app.schemas.evidence import EvidenceStrength, EvidenceStance, SourceEvidence
from app.pipeline.runner import run_analysis, SSEEvent
from app.pipeline.verify import VerificationResponse
from app.pipeline.aggregate import SummaryResponse
from app.pipeline.rank_claims import ResultList, CheckworthinessResult


# ── Helpers ──────────────────────────────────────────────────────────────────

def make_content() -> NormalizedContent:
    return NormalizedContent(
        id=str(uuid.uuid4()),
        metadata=PageMetadata(url="https://example.com/article", title="Test Article"),
        raw_text="The unemployment rate fell to 3.5%. GDP grew by 3% last quarter.",
        content_hash="abc123",
        word_count=12,
        extraction_method=ExtractionMethod.READABILITY,
        extracted_at="2024-01-01T00:00:00Z",
    )


def make_request(content: NormalizedContent) -> AnalysisRequest:
    return AnalysisRequest(
        url="https://example.com/article",
        content=content,
        options=AnalysisOptions(max_claims=5),
    )


def make_claim_obj(text: str = "The unemployment rate fell to 3.5%.") -> Claim:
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


def make_evidence_obj() -> SourceEvidence:
    return SourceEvidence(
        id=str(uuid.uuid4()),
        url="https://reuters.com/article",
        title="Report",
        site_name="reuters.com",
        snippet="Unemployment rate data.",
        relevance_score=0.8,
        trust_score=0.9,
        strength=EvidenceStrength.STRONG,
        stance=EvidenceStance.SUPPORTS,
        accessed_at=datetime.datetime.now(datetime.timezone.utc).isoformat().replace("+00:00", "Z"),
    )


def _make_extraction_result(claims: list[Claim]):
    """Return a mock that produces an ExtractionResult from extract_claims."""
    class ClaimItem(BaseModel):
        text: str
        type: str = "statistical"
        temporal_scope: str = "current"
        char_offset: int = 0

    class ExtractionResult(BaseModel):
        claims: list[ClaimItem]

    items = [ClaimItem(text=c.text) for c in claims]
    return ExtractionResult(claims=items)


def make_mock_router(claims: list[Claim]):
    """Mock router that handles all task types used in the pipeline."""
    import json

    # Extraction result
    extraction_result = _make_extraction_result(claims)

    # Verification result
    verify_response = VerificationResponse(
        verdict="supported",
        evidence_strength="strong",
        explanation="Evidence supports the claim.",
        internal_confidence=0.95,
    )

    # Summary result
    summary_response = SummaryResponse(overview="Most claims were supported by evidence.")

    call_count = 0

    async def smart_side_effect(task_type, prompt, response_type, **kwargs):
        nonlocal call_count
        call_count += 1

        # First call is always extraction
        if call_count == 1:
            return extraction_result

        # Check if this is a checkworthiness (rank) call by inspecting prompt
        if "checkworthy" in prompt.lower() or "checkworthiness" in prompt.lower():
            # Parse claim IDs from the prompt JSON and mark all as worthy
            import re
            ids = re.findall(r'"claim_id":\s*"([^"]+)"', prompt)
            return ResultList(root=[
                CheckworthinessResult(claim_id=cid, checkworthy=True) for cid in ids
            ])

        # Verification calls
        if task_type.value in ("verification_triage", "verification_full"):
            return verify_response

        # Summary call
        if task_type.value == "summary":
            return summary_response

        # Fallback
        return verify_response

    mock_router = MagicMock()
    mock_router.complete_json = AsyncMock(side_effect=smart_side_effect)
    return mock_router


def make_mock_openai(claims: list[Claim]):
    """Mock openai client for dedup (returns all distinct vectors)."""
    import numpy as np
    dim = 1536
    n = max(len(claims), 1)
    # Orthogonal vectors — no dedup
    embeddings = []
    for i in range(n):
        v = [0.0] * dim
        v[i % dim] = 1.0
        embeddings.append(v)

    mock_response = MagicMock()
    mock_response.data = [MagicMock(embedding=e) for e in embeddings]
    mock_client = MagicMock()
    mock_client.embeddings = MagicMock()
    mock_client.embeddings.create = AsyncMock(return_value=mock_response)
    return mock_client


# ── Tests ─────────────────────────────────────────────────────────────────────

async def collect_events(request, mock_router, mock_openai, search_provider=None) -> list[SSEEvent]:
    events = []
    async for evt in run_analysis(request, mock_router, mock_openai, search_provider=search_provider):
        events.append(evt)
    return events


@pytest.mark.asyncio
async def test_runner_yields_events_in_order():
    claims = [make_claim_obj()]
    content = make_content()
    request = make_request(content)
    mock_router = make_mock_router(claims)
    mock_openai = make_mock_openai(claims)

    events = await collect_events(request, mock_router, mock_openai)

    assert events[0].event == "analysis.started"
    assert events[-1].event == "analysis.completed"


@pytest.mark.asyncio
async def test_event_ids_are_monotonic():
    claims = [make_claim_obj()]
    content = make_content()
    request = make_request(content)
    mock_router = make_mock_router(claims)
    mock_openai = make_mock_openai(claims)

    events = await collect_events(request, mock_router, mock_openai)

    for i in range(1, len(events)):
        assert events[i].id > events[i - 1].id, (
            f"Event {i} id {events[i].id} not > previous {events[i-1].id}"
        )


@pytest.mark.asyncio
async def test_all_five_event_types_present():
    claims = [make_claim_obj()]
    content = make_content()
    request = make_request(content)
    mock_router = make_mock_router(claims)
    mock_openai = make_mock_openai(claims)

    events = await collect_events(request, mock_router, mock_openai)
    event_types = {e.event for e in events}

    required = {
        "analysis.started",
        "claims.extracted",
        "claim.verification_started",
        "claim.verified",
        "analysis.completed",
    }
    assert required.issubset(event_types), f"Missing event types: {required - event_types}"


@pytest.mark.asyncio
async def test_no_search_provider_produces_empty_evidence():
    """With no search_provider, claims should still be verified (with empty evidence)."""
    claims = [make_claim_obj()]
    content = make_content()
    request = make_request(content)
    mock_router = make_mock_router(claims)
    mock_openai = make_mock_openai(claims)

    events = await collect_events(request, mock_router, mock_openai, search_provider=None)
    event_types = {e.event for e in events}

    # Should complete successfully
    assert "analysis.completed" in event_types
    # Should have verified events
    verified_events = [e for e in events if e.event == "claim.verified"]
    # If claims were extracted, they should be verified
    extracted_events = [e for e in events if e.event == "claims.extracted"]
    if extracted_events:
        n_claims = len(extracted_events[0].data.get("claims", []))
        assert len(verified_events) == n_claims


@pytest.mark.asyncio
async def test_graceful_degradation_on_claim_failure():
    """One verify call failing should not prevent others from completing."""
    import re

    claims = [make_claim_obj(f"Claim {i}") for i in range(3)]
    content = make_content()
    request = make_request(content)

    extraction_result = _make_extraction_result(claims)

    verify_response_ok = VerificationResponse(
        verdict="supported",
        evidence_strength="strong",
        explanation="Evidence supports the claim.",
        internal_confidence=0.95,
    )
    summary_response = SummaryResponse(overview="Analysis complete.")

    extract_done = False
    rank_done = False
    verify_call_count = 0

    async def smart_side_effect(task_type, prompt, response_type, **kwargs):
        nonlocal extract_done, rank_done, verify_call_count

        if not extract_done:
            extract_done = True
            return extraction_result

        if "checkworthy" in prompt.lower() or "checkworthiness" in prompt.lower():
            rank_done = True
            ids = re.findall(r'"claim_id":\s*"([^"]+)"', prompt)
            return ResultList(root=[
                CheckworthinessResult(claim_id=cid, checkworthy=True) for cid in ids
            ])

        if task_type.value in ("verification_triage", "verification_full"):
            verify_call_count += 1
            if verify_call_count == 1:
                raise Exception("LLM error for first claim")
            return verify_response_ok

        if task_type.value == "summary":
            return summary_response

        return verify_response_ok

    mock_router = MagicMock()
    mock_router.complete_json = AsyncMock(side_effect=smart_side_effect)
    mock_openai = make_mock_openai(claims)

    events = await collect_events(request, mock_router, mock_openai)
    event_types = {e.event for e in events}

    # Should still complete
    assert "analysis.completed" in event_types
    # Some claims should still be verified
    verified_events = [e for e in events if e.event == "claim.verified"]
    assert len(verified_events) > 0
