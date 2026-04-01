import hashlib
from app.schemas.claims import Claim
from app.llm.router import LLMRouter, TaskType

QUERY_TEMPLATES: dict[str, list[str]] = {
    "factual": ['"{claim}" fact check', "{claim} true or false"],
    "statistical": ['"{claim}" statistics data source', "{claim} study research"],
    "attribution": ['"{claim}" source verification', "{claim} quote origin"],
    "causal": ["{claim} evidence research", "{claim} cause effect study"],
    "predictive": ["{claim} prediction forecast evidence", "{claim} outcome data"],
}

QUERY_GEN_PROMPT = """Generate 2-3 specific web search queries to fact-check this claim.

CLAIM: {claim_text}
CONTEXT: {context}

Return JSON: {{"queries": ["query1", "query2"]}}"""

_query_cache: dict[str, list[str]] = {}


def _cache_key(claim_text: str) -> str:
    return hashlib.md5(claim_text.lower().encode()).hexdigest()


def generate_queries_from_template(claim: Claim) -> list[str]:
    templates = QUERY_TEMPLATES.get(claim.type, QUERY_TEMPLATES["factual"])
    return [t.format(claim=claim.text, person=claim.text.split()[0]) for t in templates[:2]]


async def generate_queries(
    claim: Claim,
    llm_router: LLMRouter,
    query_cache: dict[str, list[str]] | None = None,
) -> list[str]:
    cache = query_cache if query_cache is not None else _query_cache
    if len(cache) > 1000:
        cache.clear()
    key = _cache_key(claim.text)
    if key in cache:
        return cache[key]

    # Fast path: templates work for most claim types
    use_llm = (
        claim.type == "attribution" or
        len(claim.text) > 150
    )

    if not use_llm:
        queries = generate_queries_from_template(claim)
        cache[key] = queries
        return queries

    # LLM fallback for complex claims
    try:
        from pydantic import BaseModel

        class QueryResult(BaseModel):
            queries: list[str]

        result = await llm_router.complete_json(
            TaskType.QUERY_GEN,
            QUERY_GEN_PROMPT.format(claim_text=claim.text, context=claim.context),
            response_type=QueryResult,
        )
        queries = result.queries[:3]
    except Exception:
        queries = generate_queries_from_template(claim)

    cache[key] = queries
    return queries
