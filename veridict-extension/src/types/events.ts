import type { Claim, ClaimVerificationResult, VerdictLabel } from "./claims";
import type { AnalysisSummary } from "./api";

export interface SSEEvent {
  id: number;    // Monotonic event ID for replay cursor
  event: string;
  data: string;
}

export interface AnalysisStartedPayload {
  analysisId: string;
  contentId: string;
  estimatedClaims: number; // Estimated total claims (may change after extraction)
}

export interface ClaimsExtractedPayload {
  claims: Claim[];
  totalClaims: number;
}

export interface ClaimVerificationStartedPayload {
  claimId: string;
}

export interface ClaimVerifiedPayload {
  verification: ClaimVerificationResult;
}

export interface AnalysisCompletedPayload {
  analysisId: string;
  summary: AnalysisSummary;
  totalClaims: number;
  verdictCounts: Record<VerdictLabel, number>;
}

export interface AnalysisFailedPayload {
  code: string;      // e.g. "LLM_UNAVAILABLE", "RETRIEVAL_FAILED", "RATE_LIMITED"
  message: string;   // Human-readable description
  retryable: boolean;
}
