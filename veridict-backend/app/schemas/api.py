from enum import StrEnum
from pydantic import Field

from app.schemas.base import CamelModel
from app.schemas.claims import Claim, ClaimVerificationResult, VerdictLabel
from app.schemas.content import NormalizedContent


class AnalysisStatus(StrEnum):
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"


class AnalysisOptions(CamelModel):
    max_claims: int = Field(default=10, ge=1, description="Maximum claims to verify")
    skip_cache: bool = Field(default=False, description="Force re-analysis even if cached")


class AnalysisRequest(CamelModel):
    url: str = Field(min_length=1, description="Canonical URL of the article")
    content: NormalizedContent
    options: AnalysisOptions = Field(default_factory=AnalysisOptions)


class AnalysisSummary(CamelModel):
    overview: str = Field(
        min_length=1,
        description="3–4 sentence LLM-generated overview of the article's main claims and what Veridict found",
    )
    verdict_counts: dict[VerdictLabel, int] = Field(
        description="Count of each verdict label across all verified claims",
    )
    dominant_verdict: VerdictLabel = Field(description="Most common verdict label")


class PageAnalysisResponse(CamelModel):
    analysis_id: str
    content_id: str
    status: AnalysisStatus
    claims: list[Claim] = Field(default_factory=list, description="May be partial if status is in_progress")
    verifications: list[ClaimVerificationResult] = Field(
        default_factory=list,
        description="May be partial if status is in_progress",
    )
    summary: AnalysisSummary | None = Field(default=None, description="Present only when status is completed")
    completed_at: str | None = Field(default=None, description="ISO 8601; present only when status is completed")
    failed_at: str | None = Field(default=None, description="ISO 8601; present only when status is failed")
    error: dict[str, str] | None = Field(
        default=None,
        description="{'code': str, 'message': str}; present only when status is failed",
    )
