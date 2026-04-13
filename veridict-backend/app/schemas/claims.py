from enum import StrEnum
from pydantic import Field, model_validator

from app.schemas.base import CamelModel
from app.schemas.evidence import EvidenceStrength, SourceEvidence


class ClaimType(StrEnum):
    FACTUAL = "factual"
    STATISTICAL = "statistical"
    CAUSAL = "causal"
    PREDICTIVE = "predictive"
    ATTRIBUTION = "attribution"


class ClaimTemporalScope(StrEnum):
    CURRENT = "current"
    HISTORICAL = "historical"
    TIME_UNSPECIFIED = "time_unspecified"
    FORECAST = "forecast"
    RECURRING = "recurring"


class VerdictLabel(StrEnum):
    SUPPORTED = "supported"
    PARTIALLY_SUPPORTED = "partially_supported"
    QUESTIONABLE = "questionable"
    LIKELY_FALSE = "likely_false"
    NOT_FACT_CHECKABLE = "not_fact_checkable"
    OUTDATED = "outdated"


class VerificationStatus(StrEnum):
    PENDING = "pending"
    VERIFIED = "verified"
    VERIFICATION_UNAVAILABLE = "verification_unavailable"


class Claim(CamelModel):
    id: str = Field(description="UUID")
    text: str = Field(min_length=1, description="Normalized/cleaned claim text")
    original_text: str = Field(min_length=1, description="Verbatim text from article")
    segment_id: str = Field(description="References ContentSegment.id")
    char_offset: int = Field(ge=0, description="Offset within the segment")
    char_length: int = Field(ge=1, description="Length of claim span in segment")
    type: ClaimType
    temporal_scope: ClaimTemporalScope = ClaimTemporalScope.TIME_UNSPECIFIED
    check_worthy: bool
    rank: int = Field(ge=0, description="Priority rank — lower is higher priority")
    context: str = Field(min_length=1, description="±2 surrounding sentences for pronoun/reference resolution")


class ClaimVerificationResult(CamelModel):
    claim_id: str
    verification_status: VerificationStatus
    verdict: VerdictLabel | None = Field(
        default=None,
        description="null when verification_status != 'verified'",
    )
    evidence_strength: EvidenceStrength
    internal_confidence: float = Field(
        ge=0.0,
        le=1.0,
        description="Internal only — NEVER exposed in UI",
    )
    explanation: str = Field(min_length=1, description="Human-readable LLM explanation")
    evidence: list[SourceEvidence] = Field(default_factory=list)
    verified_at: str = Field(description="ISO 8601 timestamp")

    @model_validator(mode="after")
    def verdict_matches_status(self) -> "ClaimVerificationResult":
        if self.verification_status == VerificationStatus.VERIFIED and self.verdict is None:
            raise ValueError("verdict must be set when verification_status is 'verified'")
        if self.verification_status != VerificationStatus.VERIFIED and self.verdict is not None:
            raise ValueError("verdict must be None when verification_status is not 'verified'")
        return self
