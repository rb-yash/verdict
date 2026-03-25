"""Retrieval eval runner. Measures search quality with MRR and NDCG."""
from evals.metrics import mrr, ndcg_at_k
from dataclasses import dataclass


@dataclass
class RetrievalMetrics:
    mrr: float
    ndcg_at_5: float
    total_queries: int


async def run_retrieval_eval(
    search_fn,  # async callable: (query) -> list[SearchResult]
    queries_with_relevance: list[tuple[str, set[str]]],  # (query, relevant_url_set)
) -> RetrievalMetrics:
    """Evaluate retrieval quality. relevant_url_set contains URLs considered relevant."""
    ranked_lists = []
    for query, relevant_urls in queries_with_relevance:
        results = await search_fn(query)
        ranked = [r.url in relevant_urls for r in results]
        ranked_lists.append(ranked)

    return RetrievalMetrics(
        mrr=mrr(ranked_lists),
        ndcg_at_5=ndcg_at_k(ranked_lists, k=5),
        total_queries=len(queries_with_relevance),
    )
