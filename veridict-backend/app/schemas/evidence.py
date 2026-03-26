from enum import StrEnum
from pydantic import Field

from app.schemas.base import CamelModel


class EvidenceStrength(StrEnum):
    STRONG = "strong"
    MIXED = "mixed"
    LIMITED = "limited"
    INSUFFICIENT = "insufficient"


class EvidenceStance(StrEnum):
    SUPPORTS = "supports"
    CONTRADICTS = "contradicts"
    NEUTRAL = "neutral"
    MIXED = "mixed"


class SourceEvidence(CamelModel):
    id: str = Field(description="UUID")
    url: str = Field(description="Source URL")
    title: str = Field(description="Page title of source")
    site_name: str | None = None
    snippet: str = Field(min_length=1, description="Relevant excerpt from source")
    relevance_score: float = Field(ge=0.0, le=1.0, description="Embedding cosine similarity to claim")
    trust_score: float = Field(ge=0.0, le=1.0, description="Domain-level heuristic trust signal")
    strength: EvidenceStrength
    stance: EvidenceStance
    publish_date: str | None = Field(default=None, description="ISO 8601 date")
    accessed_at: str = Field(description="ISO 8601 timestamp of retrieval")
