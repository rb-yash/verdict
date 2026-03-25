import type { Claim, ClaimVerificationResult, VerdictLabel } from "./claims";
import type { NormalizedContent } from "./content";

export interface AnalysisOptions {
  maxClaims?: number;  // Default: 10
  skipCache?: boolean; // Default: false
}

export interface AnalysisRequest {
  url: string;
  content: NormalizedContent;
  options?: AnalysisOptions;
}

export interface AnalysisSummary {
  overview: string;                         // 3–4 sentence LLM-generated overview
  verdictCounts: Record<VerdictLabel, number>;
  dominantVerdict: VerdictLabel;            // Most common verdict
}

export type AnalysisStatus = "in_progress" | "completed" | "failed";

export interface PageAnalysisResponse {
  analysisId: string;
  contentId: string;
  status: AnalysisStatus;                        // Enables partial results for reconnect/state recovery
  claims: Claim[];                               // May be partial if status is "in_progress"
  verifications: ClaimVerificationResult[];      // May be partial if status is "in_progress"
  summary?: AnalysisSummary;                     // Present only when status is "completed"
  completedAt?: string;                          // ISO 8601; present only when status is "completed"
  failedAt?: string;                             // ISO 8601; present only when status is "failed"
  error?: { code: string; message: string };     // Present only when status is "failed"
}
