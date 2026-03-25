import hashlib
from redis.asyncio import Redis
from app.schemas.api import PageAnalysisResponse

ANALYSIS_TTL = 3600  # 1 hour


def _content_cache_key(content_hash: str, domain: str, language: str) -> str:
    raw = f"{content_hash}:{domain}:{language}"
    return f"analysis:content:{hashlib.sha256(raw.encode()).hexdigest()[:16]}"


def _url_cache_key(url: str) -> str:
    return f"analysis:url:{hashlib.sha256(url.encode()).hexdigest()[:16]}"


async def get_cached_analysis(
    url: str, content_hash: str, domain: str, language: str, redis: Redis
) -> PageAnalysisResponse | None:
    # Primary: content + domain + language
    key = _content_cache_key(content_hash, domain, language)
    raw = await redis.get(key)
    if raw is not None:
        return PageAnalysisResponse.model_validate_json(raw)

    # Secondary: URL
    url_key = _url_cache_key(url)
    raw = await redis.get(url_key)
    if raw is not None:
        return PageAnalysisResponse.model_validate_json(raw)

    return None


async def cache_analysis(
    url: str, content_hash: str, domain: str, language: str,
    result: PageAnalysisResponse, redis: Redis
) -> None:
    content_key = _content_cache_key(content_hash, domain, language)
    url_key = _url_cache_key(url)
    pipe = redis.pipeline()
    pipe.setex(content_key, ANALYSIS_TTL, result.model_dump_json())
    pipe.setex(url_key, ANALYSIS_TTL, result.model_dump_json())
    await pipe.execute()
