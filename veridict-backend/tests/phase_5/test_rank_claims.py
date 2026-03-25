import os
os.environ.setdefault("OPENAI_API_KEY", "sk-test")
os.environ.setdefault("API_KEY", "test-api-key")

import uuid
import pytest
from unittest.mock import AsyncMock, MagicMock
from pydantic import RootModel

from app.schemas.claims import Claim
from app.pipeline.rank_claims import rank_claims, CheckworthinessResult, ResultList


# ── Helpers ──────────────────────────────────────────────────────────────────

def make_claim(index: int = 0, type_: str = "factual", char_offset: int = 0) -> Claim:
    return Claim(
        id=str(uuid.uuid4()),
        text=f"Claim number {index} with some text.",
        original_text=f"Claim number {index} with some text.",
        segment_id="",
        type=type_,
        temporal_scope="time_unspecified",
        check_worthy=True,
        rank=index,
        context=f"Claim number {index} context.",
        char_offset=char_offset,
        char_length=20,
    )


def make_mock_router_all_worthy(claims: list[Claim]):
    results = [CheckworthinessResult(claim_id=c.id, checkworthy=True) for c in claims]
    mock_router = MagicMock()
    mock_router.complete_json = AsyncMock(return_value=ResultList(root=results))
    return mock_router


def make_mock_router_partial_worthy(claims: list[Claim], worthy_indices: list[int]):
    results = [
        CheckworthinessResult(claim_id=c.id, checkworthy=(i in worthy_indices))
        for i, c in enumerate(claims)
    ]
    mock_router = MagicMock()
    mock_router.complete_json = AsyncMock(return_value=ResultList(root=results))
    return mock_router


# ── Tests ─────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_rank_filters_to_max_claims():
    claims = [make_claim(i) for i in range(15)]
    mock_router = make_mock_router_all_worthy(claims)
    result = await rank_claims(claims, mock_router, max_claims=10)
    assert len(result) == 10


@pytest.mark.asyncio
async def test_rank_filters_opinions():
    claims = [make_claim(i) for i in range(10)]
    # Only first 5 are worthy
    mock_router = make_mock_router_partial_worthy(claims, worthy_indices=list(range(5)))
    result = await rank_claims(claims, mock_router, max_claims=10)
    assert len(result) == 5


@pytest.mark.asyncio
async def test_rank_respects_max_claims_param():
    claims = [make_claim(i) for i in range(10)]
    mock_router = make_mock_router_all_worthy(claims)
    result = await rank_claims(claims, mock_router, max_claims=3)
    assert len(result) == 3


@pytest.mark.asyncio
async def test_rank_earlier_claims_score_higher():
    # Same type, different char_offset — earlier (lower offset) should rank higher
    claim_early = make_claim(0, type_="factual", char_offset=0)
    claim_late = make_claim(1, type_="factual", char_offset=5000)
    claims = [claim_late, claim_early]  # intentionally reversed

    mock_router = make_mock_router_all_worthy(claims)
    result = await rank_claims(claims, mock_router, max_claims=10)

    # First result should be the earlier claim (lower char_offset)
    assert result[0].id == claim_early.id


@pytest.mark.asyncio
async def test_rank_empty_input():
    mock_router = MagicMock()
    result = await rank_claims([], mock_router, max_claims=10)
    assert result == []
