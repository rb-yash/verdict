import asyncio
import datetime
import logging
import uuid
from dataclasses import dataclass, field
from typing import AsyncIterator, Any

from app.schemas.content import NormalizedContent, PageMetadata, ExtractionMethod
from app.schemas.api import AnalysisRequest, AnalysisSummary, AnalysisStatus
from app.schemas.claims import VerdictLabel
from app.llm.router import LLMRouter
from app.retrieval.protocol import SearchProvider
from app.pipeline.extract_claims import extract_claims
from app.pipeline.dedup_claims import deduplicate_claims
from app.pipeline.rank_claims import rank_claims
from app.pipeline.retrieve import retrieve_evidence
from app.pipeline.verify import verify_claims
from app.pipeline.aggregate import aggregate_summary
from openai import AsyncOpenAI

log = logging.getLogger(__name__)


@dataclass
class SSEEvent:
    id: int
    event: str
    data: dict[str, Any]


def _utcnow() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat().replace("+00:00", "Z")


async def run_analysis(
    request: AnalysisRequest,
    llm_router: LLMRouter,
    openai_client: AsyncOpenAI,
    search_provider: SearchProvider | None = None,
    event_store: list[SSEEvent] | None = None,
) -> AsyncIterator[SSEEvent]:
    analysis_id = str(uuid.uuid4())
    event_counter = 0
    store = event_store if event_store is not None else []

    def make_event(event_type: str, data: dict) -> SSEEvent:
        nonlocal event_counter
        event_counter += 1
        evt = SSEEvent(id=event_counter, event=event_type, data=data)
        store.append(evt)
        return evt

    # Event 1: analysis.started
    yield make_event("analysis.started", {
        "analysisId": analysis_id,
        "url": request.url,
        "startedAt": _utcnow(),
    })

    # Stage 1: Normalize — content already normalized in request
    content = request.content
    if content is None:
        yield make_event("analysis.failed", {
            "code": "MISSING_CONTENT",
            "message": "No content provided.",
            "retryable": False,
        })
        return

    # Stage 2: Extract + dedup claims
    try:
        claims = await extract_claims(content, llm_router)
        claims = await deduplicate_claims(claims, openai_client)
    except Exception as e:
        log.error("Claim extraction chunk failed: %s", e)
        claims = []

    # Stage 3: Rank
    try:
        claims = await rank_claims(claims, llm_router)
    except Exception as e:
        log.error("Claim ranking failed: %s", e)

    # Event 2: claims.extracted
    yield make_event("claims.extracted", {
        "analysisId": analysis_id,
        "claims": [c.model_dump() for c in claims],
    })

    # Stage 5+6: Retrieve evidence + verify (concurrent per claim)
    query_cache: dict = {}
    page_cache: dict = {}
    evidence_map: dict = {}

    async def fetch_and_store(claim):
        try:
            if search_provider:
                evidence = await retrieve_evidence(
                    claim, search_provider, llm_router,
                    query_cache=query_cache, page_cache=page_cache,
                )
            else:
                evidence = []
        except Exception as e:
            log.error("Evidence retrieval failed for claim %s: %s", claim.id, e)
            evidence = []
        evidence_map[claim.id] = evidence

    gather_results = await asyncio.gather(*[fetch_and_store(c) for c in claims], return_exceptions=True)
    for r in gather_results:
        if isinstance(r, Exception):
            log.error("Evidence fetch task failed: %s", r)

    # Emit verification_started events
    for claim in claims:
        yield make_event("claim.verification_started", {
            "analysisId": analysis_id,
            "claimId": claim.id,
        })

    # Verify all claims concurrently
    results = await verify_claims(claims, evidence_map, llm_router)

    for result in results:
        yield make_event("claim.verified", {
            "analysisId": analysis_id,
            "claimId": result.claim_id,
            "result": result.model_dump(),
        })

    # Stage 7: Aggregate
    try:
        summary = await aggregate_summary(results, llm_router)
    except Exception as e:
        log.error("Aggregation failed: %s", e)
        from app.schemas.claims import VerdictLabel
        summary = AnalysisSummary(
            overview="Analysis completed.",
            verdict_counts={},
            dominant_verdict=VerdictLabel.QUESTIONABLE,
        )

    # Event: analysis.completed
    yield make_event("analysis.completed", {
        "analysisId": analysis_id,
        "summary": summary.model_dump(),
        "completedAt": _utcnow(),
    })
