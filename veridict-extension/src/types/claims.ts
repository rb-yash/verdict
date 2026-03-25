import type { EvidenceStrength, SourceEvidence } from "./evidence";

export type ClaimType =
  | "factual"       // Verifiable factual assertion
  | "statistical"   // Numerical claim or statistic
  | "causal"        // Cause-and-effect claim
  | "predictive"    // Future prediction or forecast
  | "attribution";  // Attributed quote or statement

export type ClaimTemporalScope =
  | "current"           // Refers to a present or recent state of affairs
  | "historical"        // Refers to a past event or historical fact
  | "time_unspecified"  // No explicit time reference in the claim
  | "forecast"          // Prediction about the future
  | "recurring";        // Describes a pattern or recurring phenomenon

export interface Claim {
  id: string;                       // UUID
  text: string;                     // Normalized/cleaned claim text
  originalText: string;             // Verbatim text from article
  segmentId: string;                // References ContentSegment.id
  charOffset: number;               // Offset within the segment
  charLength: number;               // Length of claim span in segment
  type: ClaimType;
  temporalScope: ClaimTemporalScope; // Affects retrieval date filtering
  checkWorthy: boolean;             // Whether claim is worth fact-checking
  rank: number;                     // Priority rank (lower = higher priority)
  context: string;                  // ±2 surrounding sentences for pronoun/reference resolution
}

export type VerdictLabel =
  | "supported"           // Evidence clearly supports the claim
  | "partially_supported" // Evidence partially supports with caveats
  | "questionable"        // Evidence is mixed or inconclusive
  | "likely_false"        // Evidence contradicts the claim
  | "not_fact_checkable"  // Claim is opinion, satire, or unverifiable
  | "outdated";           // Claim was true but is no longer current

export type VerificationStatus = "pending" | "verified" | "verification_unavailable";

export interface ClaimVerificationResult {
  claimId: string;
  verificationStatus: VerificationStatus;
  verdict: VerdictLabel | null;      // null when verificationStatus !== "verified"
  evidenceStrength: EvidenceStrength; // Qualitative label (PRD Section 6)
  internalConfidence: number;        // Internal only (0.0–1.0), NEVER exposed in UI
  explanation: string;               // Human-readable LLM explanation
  evidence: SourceEvidence[];
  verifiedAt: string;                // ISO 8601 timestamp
}
