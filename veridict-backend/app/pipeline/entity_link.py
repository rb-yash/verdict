import re
from dataclasses import dataclass
from app.schemas.claims import Claim


@dataclass
class KnowledgeBaseResult:
    source: str
    source_url: str
    value: str
    date: str
    description: str
    match_confidence: float


ENTITY_PATTERNS: dict[str, list[str]] = {
    "fred": [
        r"(?:US|U\.S\.)?\s*(?:inflation|CPI|consumer price)",
        r"(?:US|U\.S\.)?\s*(?:GDP|gross domestic product)",
        r"(?:US|U\.S\.)?\s*(?:unemployment|jobless)\s*rate",
        r"federal\s*(?:funds?)?\s*rate",
        r"(?:US|U\.S\.)?\s*(?:interest|prime)\s*rate",
    ],
}


async def query_knowledge_base(kb_name: str, claim_text: str) -> KnowledgeBaseResult | None:
    """Query a structured KB. MVP: returns None (FRED integration is post-MVP)."""
    return None


async def try_entity_link(claim: Claim) -> KnowledgeBaseResult | None:
    if claim.type not in ("statistical", "factual"):
        return None
    for kb_name, patterns in ENTITY_PATTERNS.items():
        for pattern in patterns:
            if re.search(pattern, claim.text, re.IGNORECASE):
                result = await query_knowledge_base(kb_name, claim.text)
                if result and result.match_confidence >= 0.7:
                    return result
    return None
