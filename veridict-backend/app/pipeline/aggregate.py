import json
from pydantic import BaseModel
from app.schemas.claims import ClaimVerificationResult, VerdictLabel
from app.schemas.api import AnalysisSummary
from app.llm.router import LLMRouter, TaskType

SUMMARY_PROMPT = """Summarize the fact-checking results for this article.

RESULTS:
{results_json}

Write a 2-3 sentence plain-English summary of the overall findings.
Focus on: what proportion of claims checked out, what the main issues were (if any).
Be neutral and factual. No jargon.

Respond as JSON: {{"overview": "..."}}"""


class SummaryResponse(BaseModel):
    overview: str


async def aggregate_summary(
    results: list[ClaimVerificationResult],
    llm_router: LLMRouter,
) -> AnalysisSummary:
    # Count verdicts
    verdict_counts: dict[VerdictLabel, int] = {}
    for r in results:
        if r.verdict:
            verdict_counts[r.verdict] = verdict_counts.get(r.verdict, 0) + 1

    dominant = max(verdict_counts, key=verdict_counts.get) if verdict_counts else VerdictLabel.QUESTIONABLE

    if not results:
        overview = "No claims were verified for this article."
    else:
        results_data = [
            {"verdict": r.verdict, "explanation": (r.explanation or "")[:100]}
            for r in results if r.verdict
        ]
        results_json = json.dumps(results_data)
        try:
            resp = await llm_router.complete_json(
                TaskType.SUMMARY,
                SUMMARY_PROMPT.format(results_json=results_json),
                response_type=SummaryResponse,
            )
            overview = resp.overview
        except Exception:
            overview = "Analysis partially completed. Summary generation unavailable."

    return AnalysisSummary(
        overview=overview,
        verdict_counts=verdict_counts,
        dominant_verdict=dominant,
    )
