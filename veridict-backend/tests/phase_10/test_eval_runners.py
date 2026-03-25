import pytest
from unittest.mock import AsyncMock
from dataclasses import dataclass

from evals.metrics import VerificationMetrics
from evals.runners.verification_eval import run_verification_eval, load_verification_dataset
from evals.runners.retrieval_eval import run_retrieval_eval
from evals.runners.end_to_end_eval import load_e2e_dataset


# ======================== Verification runner tests ========================

@pytest.mark.asyncio
async def test_verification_runner_collects_results():
    """Mock verify_fn returns the correct verdict for the first row; runner returns VerificationMetrics with accuracy > 0."""
    dataset = [
        {"claim": "The Eiffel Tower is in Paris", "expected_verdict": "supported"},
        {"claim": "The Earth is flat", "expected_verdict": "likely_false"},
    ]

    async def verify_fn(claim_text: str) -> str:
        if "Eiffel" in claim_text:
            return "supported"
        return "questionable"

    result = await run_verification_eval(verify_fn, dataset=dataset)
    assert isinstance(result, VerificationMetrics)
    assert result.total == 2
    assert result.accuracy > 0.0


@pytest.mark.asyncio
async def test_verification_runner_perfect_predictions():
    """Mock always returns correct label — accuracy should be 1.0."""
    dataset = [
        {"claim": "Claim A", "expected_verdict": "supported"},
        {"claim": "Claim B", "expected_verdict": "likely_false"},
        {"claim": "Claim C", "expected_verdict": "questionable"},
    ]

    async def verify_fn(claim_text: str) -> str:
        mapping = {
            "Claim A": "supported",
            "Claim B": "likely_false",
            "Claim C": "questionable",
        }
        return mapping[claim_text]

    result = await run_verification_eval(verify_fn, dataset=dataset)
    assert result.accuracy == 1.0
    assert result.correct == 3


# ======================== Retrieval runner tests ========================

@pytest.mark.asyncio
async def test_retrieval_runner_computes_mrr():
    """Mock search_fn returns results with relevant URL first — mrr should be 1.0."""
    @dataclass
    class FakeResult:
        url: str

    async def search_fn(query: str):
        return [
            FakeResult(url="https://relevant.example.com/article"),
            FakeResult(url="https://irrelevant.example.com/page"),
        ]

    queries_with_relevance = [
        ("some query", {"https://relevant.example.com/article"}),
    ]

    from evals.runners.retrieval_eval import run_retrieval_eval, RetrievalMetrics
    result = await run_retrieval_eval(search_fn, queries_with_relevance)
    assert isinstance(result, RetrievalMetrics)
    assert result.mrr == 1.0
    assert result.total_queries == 1


# ======================== Dataset loading tests ========================

def test_load_verification_dataset_returns_list():
    rows = load_verification_dataset()
    assert isinstance(rows, list)
    assert len(rows) > 0
    for row in rows:
        assert "claim" in row
        assert "expected_verdict" in row


def test_load_e2e_dataset_returns_list():
    rows = load_e2e_dataset()
    assert isinstance(rows, list)
    assert len(rows) > 0
    for row in rows:
        assert "url" in row
        assert "claims" in row
