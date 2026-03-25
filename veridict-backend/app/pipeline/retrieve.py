import uuid
from datetime import datetime, timezone
from app.schemas.claims import Claim
from app.schemas.evidence import SourceEvidence, EvidenceStrength, EvidenceStance
from app.retrieval.protocol import SearchProvider, SearchResult
from app.retrieval.fetcher import fetch_source_text
from app.retrieval.trust import get_trust_score, extract_domain
from app.retrieval.diversity import diversify_results
from app.retrieval.temporal import temporal_weight
from app.pipeline.query_gen import generate_queries
from app.pipeline.entity_link import try_entity_link
from app.llm.router import LLMRouter

MIN_RELEVANCE_THRESHOLD = 0.3
MAX_SOURCES = 5


async def retrieve_evidence(
    claim: Claim,
    search_provider: SearchProvider,
    llm_router: LLMRouter,
    query_cache: dict | None = None,
    page_cache: dict | None = None,
) -> list[SourceEvidence]:
    # Try entity linking first
    kb_result = await try_entity_link(claim)
    if kb_result:
        return [SourceEvidence(
            id=str(uuid.uuid4()),
            url=kb_result.source_url,
            title=kb_result.description,
            site_name=kb_result.source,
            snippet=f"{kb_result.description}: {kb_result.value} (as of {kb_result.date})",
            publish_date=kb_result.date,
            relevance_score=kb_result.match_confidence,
            trust_score=1.0,
            stance=EvidenceStance.SUPPORTS,
            strength=EvidenceStrength.STRONG,
            accessed_at=datetime.now(timezone.utc).isoformat(),
        )]

    # Generate search queries
    queries = await generate_queries(claim, llm_router, query_cache=query_cache)

    # Collect search results
    all_results: list[SearchResult] = []
    seen_urls: set[str] = set()

    for query in queries:
        try:
            results = await search_provider.search(query, num_results=5)
            for r in results:
                if r.url not in seen_urls:
                    seen_urls.add(r.url)
                    all_results.append(r)
        except Exception:
            continue

    if not all_results:
        return []

    # Diversity guard
    diverse = diversify_results(all_results, max_total=MAX_SOURCES)

    # Build evidence items
    evidence: list[SourceEvidence] = []
    for result in diverse:
        trust = get_trust_score(result.url)
        full_text = await fetch_source_text(result.url, page_cache=page_cache)
        snippet = (full_text[:600] if full_text else result.snippet) or result.snippet

        # Basic relevance: use trust as proxy since we don't have embeddings here
        relevance = min(1.0, trust * 0.8 + 0.2)

        pub_date_str = result.date
        try:
            pub_dt = datetime.fromisoformat(pub_date_str) if pub_date_str else None
        except ValueError:
            pub_dt = None

        tw = temporal_weight(pub_dt, claim.temporal_scope)
        combined = (0.7 * relevance + 0.3 * trust) * tw

        if combined < MIN_RELEVANCE_THRESHOLD:
            continue

        evidence.append(SourceEvidence(
            id=str(uuid.uuid4()),
            url=result.url,
            title=result.title,
            site_name=extract_domain(result.url),
            snippet=snippet,
            publish_date=pub_date_str,
            relevance_score=relevance,
            trust_score=trust,
            stance=EvidenceStance.NEUTRAL,
            strength=EvidenceStrength.LIMITED,
            accessed_at=datetime.now(timezone.utc).isoformat(),
        ))

    return evidence
