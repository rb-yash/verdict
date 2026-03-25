import numpy as np
from openai import AsyncOpenAI
from app.schemas.claims import Claim

DEDUP_THRESHOLD = 0.85
EMBEDDING_MODEL = "text-embedding-3-small"


async def deduplicate_claims(claims: list[Claim], openai_client: AsyncOpenAI) -> list[Claim]:
    if len(claims) <= 1:
        return claims

    texts = [c.text for c in claims]
    response = await openai_client.embeddings.create(input=texts, model=EMBEDDING_MODEL)
    embeddings = np.array([e.embedding for e in response.data])
    norms = np.linalg.norm(embeddings, axis=1, keepdims=True)
    embeddings = embeddings / np.maximum(norms, 1e-8)

    keep: list[int] = []
    for i in range(len(claims)):
        is_dup = False
        for j in keep:
            if float(np.dot(embeddings[i], embeddings[j])) >= DEDUP_THRESHOLD:
                is_dup = True
                break
        if not is_dup:
            keep.append(i)

    return [claims[i] for i in keep]
