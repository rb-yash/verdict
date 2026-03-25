export type SegmentType = "heading" | "paragraph" | "quote" | "list_item";

export interface ContentSegment {
  id: string;         // UUID
  index: number;      // Position in segment array (0-based)
  text: string;       // Segment text content
  type: SegmentType;  // Segment type for weighting
  charOffset: number; // Character offset from start of rawText
  charLength: number; // Length of this segment in rawText
}

export type ExtractionMethod = "readability" | "article_tag" | "paragraph_aggregation";

export interface PageMetadata {
  url: string;           // Canonical URL of the article
  title: string;         // Page/article title
  siteName?: string;     // e.g. "The New York Times"
  publishDate?: string;  // ISO 8601 date string
  author?: string;       // Author name(s)
  language?: string;     // BCP 47 language tag, e.g. "en"
  contentType?: string;  // "article" | "blog" | "press_release" | "unknown"
}

export interface NormalizedContent {
  id: string;                      // UUID, content fingerprint-derived
  metadata: PageMetadata;
  segments: ContentSegment[];
  rawText: string;                 // Full concatenated article text
  contentHash: string;             // SHA-256 of rawText
  wordCount: number;
  extractionMethod: ExtractionMethod; // Which tier of the fallback chain succeeded
  extractedAt: string;             // ISO 8601 timestamp
}
