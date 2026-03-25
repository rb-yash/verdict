import hashlib
import re
from openai import AsyncOpenAI
from redis.asyncio import Redis
from app.schemas.claims import ClaimVerificationResult

CLAIM_TTL = 86400  # 24 hours


async def get_claim_cache_key(text: str, openai_client: AsyncOpenAI) -> str:
    response = await openai_client.embeddings.create(
        input=[text], model="text-embedding-3-small"
    )
    embedding = response.data[0].embedding
    quantized = bytes(int((v + 1) * 127.5) for v in embedding[:64])
    return f"claim:{hashlib.sha256(quantized).hexdigest()[:20]}"


def normalize_claim_fallback(text: str) -> str:
    text = text.lower().strip()
    text = re.sub(r"[^\w\s]", "", text)
    text = re.sub(r"\s+", " ", text)
    return f"claim:{hashlib.sha256(text.encode()).hexdigest()[:20]}"


async def get_cached_claim(cache_key: str, redis: Redis) -> ClaimVerificationResult | None:
    raw = await redis.get(cache_key)
    if raw is None:
        return None
    return ClaimVerificationResult.model_validate_json(raw)


async def cache_claim(
    cache_key: str, result: ClaimVerificationResult, redis: Redis
) -> None:
    await redis.setex(cache_key, CLAIM_TTL, result.model_dump_json())
