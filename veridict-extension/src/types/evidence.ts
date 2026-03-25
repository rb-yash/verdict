export type EvidenceStrength = "strong" | "mixed" | "limited" | "insufficient";

export type EvidenceStance = "supports" | "contradicts" | "neutral" | "mixed";

export interface SourceEvidence {
  id: string;             // UUID
  url: string;            // Source URL
  title: string;          // Page title of source
  siteName?: string;      // Source site name
  snippet: string;        // Relevant excerpt from source
  relevanceScore: number; // 0.0–1.0, embedding cosine similarity to claim
  trustScore: number;     // 0.0–1.0, domain-level heuristic trust signal
  strength: EvidenceStrength;
  stance: EvidenceStance; // How this source relates to the claim
  publishDate?: string;   // ISO 8601 date
  accessedAt: string;     // ISO 8601 timestamp of retrieval
}
