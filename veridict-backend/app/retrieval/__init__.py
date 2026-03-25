from app.retrieval.protocol import SearchResult, SearchProvider
from app.retrieval.exceptions import SearchProviderError
from app.retrieval.serper import SerperProvider
from app.retrieval.brave import BraveSearchProvider
from app.retrieval.trust import (
    HIGH_TRUST_DOMAINS,
    MEDIUM_TRUST_DOMAINS,
    extract_domain,
    get_trust_score,
)
from app.retrieval.diversity import (
    MAX_PER_DOMAIN,
    MAX_PER_MEDIA_GROUP,
    MEDIA_GROUPS,
    diversify_results,
)
from app.retrieval.fetcher import fetch_source_text
from app.retrieval.temporal import temporal_weight

__all__ = [
    "SearchResult",
    "SearchProvider",
    "SearchProviderError",
    "SerperProvider",
    "BraveSearchProvider",
    "HIGH_TRUST_DOMAINS",
    "MEDIUM_TRUST_DOMAINS",
    "extract_domain",
    "get_trust_score",
    "MAX_PER_DOMAIN",
    "MAX_PER_MEDIA_GROUP",
    "MEDIA_GROUPS",
    "diversify_results",
    "fetch_source_text",
    "temporal_weight",
]
