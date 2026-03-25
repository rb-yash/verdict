from pydantic import BaseModel, Field

from app.schemas.claims import Claim, ClaimVerificationResult, VerdictLabel
from app.schemas.api import AnalysisSummary


class AnalysisStartedPayload(BaseModel):
    analysis_id: str
    content_id: str
    estimated_claims: int = Field(ge=0, description="Estimated total claims; may change after extraction")


class ClaimsExtractedPayload(BaseModel):
    claims: list[Claim]
    total_claims: int = Field(ge=0)


class ClaimVerificationStartedPayload(BaseModel):
    claim_id: str


class ClaimVerifiedPayload(BaseModel):
    verification: ClaimVerificationResult


class AnalysisCompletedPayload(BaseModel):
    analysis_id: str
    summary: AnalysisSummary
    total_claims: int = Field(ge=0)
    verdict_counts: dict[VerdictLabel, int]


class AnalysisFailedPayload(BaseModel):
    code: str = Field(min_length=1, description="e.g. 'LLM_UNAVAILABLE', 'RETRIEVAL_FAILED', 'RATE_LIMITED'")
    message: str = Field(min_length=1, description="Human-readable description")
    retryable: bool
