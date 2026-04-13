import { Readability } from "@mozilla/readability";
import type { NormalizedContent, ContentSegment, ExtractionMethod } from "../types/index";

interface RawExtraction {
  rawText: string;
  title: string;
  siteName?: string;
  extractionMethod: ExtractionMethod;
}

// ======================== Public API ========================

export function wordCount(text: string): number {
  const trimmed = text.trim();
  if (!trimmed) return 0;
  return trimmed.split(/\s+/).length;
}

export async function extractArticle(doc: Document, url: string): Promise<NormalizedContent | null> {
  const raw =
    tryReadability(doc) ??
    tryArticleTag(doc) ??
    tryParagraphAggregation(doc);

  if (!raw || wordCount(raw.rawText) < 200) return null;

  return normalizeContent(raw, doc, url);
}

// ======================== Private helper methods ========================

function tryReadability(doc: Document): RawExtraction | null {
  try {
    const clone = doc.cloneNode(true) as Document;
    const reader = new Readability(clone);
    const article = reader.parse();
    if (!article || wordCount(article.textContent || "") < 100) return null;
    return {
      rawText: article.textContent || "",
      title: article.title,
      siteName: article.siteName || undefined,
      extractionMethod: "readability",
    };
  } catch {
    return null;
  }
}

function tryArticleTag(doc: Document): RawExtraction | null {
  const articles = Array.from(doc.querySelectorAll("article"));
  if (articles.length === 0) return null;

  const best = articles.reduce((longest, el) =>
    (el.textContent || "").length > (longest.textContent || "").length ? el : longest
  );

  const text = best.textContent || "";
  if (wordCount(text) < 100) return null;

  const titleEl = doc.querySelector("h1");
  return {
    rawText: text,
    title: titleEl?.textContent?.trim() || doc.title,
    extractionMethod: "article_tag",
  };
}

function tryParagraphAggregation(doc: Document): RawExtraction | null {
  const skipParents = new Set(["nav", "footer", "aside", "header"]);
  const paragraphs = Array.from(doc.querySelectorAll("p"));

  const chunks: string[] = [];
  for (const p of paragraphs) {
    // Check if any ancestor is a skipped element
    let ancestor: Element | null = p.parentElement;
    let skip = false;
    while (ancestor) {
      if (skipParents.has(ancestor.tagName.toLowerCase())) {
        skip = true;
        break;
      }
      ancestor = ancestor.parentElement;
    }
    if (skip) continue;

    const text = p.textContent?.trim() || "";
    if (text.length < 40) continue;
    chunks.push(text);
  }

  const rawText = chunks.join("\n\n");
  if (wordCount(rawText) < 200) return null;

  const titleEl = doc.querySelector("h1");
  return {
    rawText,
    title: titleEl?.textContent?.trim() || doc.title,
    extractionMethod: "paragraph_aggregation",
  };
}

async function normalizeContent(
  raw: RawExtraction,
  doc: Document,
  url: string
): Promise<NormalizedContent> {
  const contentHash = await computeSha256Hex(raw.rawText);
  const segments = buildSegments(raw.rawText);

  const publishDate =
    extractMetaTag(doc, "article:published_time") ??
    extractMetaTag(doc, "og:article:published_time");
  const author =
    extractMetaTag(doc, "article:author") ??
    extractMetaTag(doc, "og:article:author");
  const contentType = extractMetaTag(doc, "og:type");
  const language = doc.documentElement.lang || undefined;
  const siteName =
    raw.siteName ?? extractMetaTag(doc, "og:site_name");
  const title =
    raw.title ||
    extractMetaTag(doc, "og:title") ||
    doc.title ||
    "";

  return {
    id: crypto.randomUUID(),
    metadata: {
      url: extractCanonicalUrl(doc, url),
      title,
      siteName,
      publishDate,
      author,
      language,
      contentType,
    },
    segments,
    rawText: raw.rawText,
    contentHash,
    wordCount: wordCount(raw.rawText),
    extractionMethod: raw.extractionMethod,
    extractedAt: new Date().toISOString(),
  };
}

function buildSegments(rawText: string): ContentSegment[] {
  const chunks = rawText.split("\n\n");
  const segments: ContentSegment[] = [];
  let offset = 0;

  for (let i = 0; i < chunks.length; i++) {
    const chunk = chunks[i];
    if (chunk.trim().length === 0) {
      offset += chunk.length + 2; // +2 for the "\n\n" separator
      continue;
    }
    segments.push({
      id: crypto.randomUUID(),
      index: segments.length,
      text: chunk,
      type: "paragraph",
      charOffset: offset,
      charLength: chunk.length,
    });
    offset += chunk.length + 2; // +2 for the "\n\n" separator
  }

  return segments;
}

async function computeSha256Hex(text: string): Promise<string> {
  const encoder = new TextEncoder();
  const data = encoder.encode(text);
  // crypto.subtle requires secure context (HTTPS). Fallback for HTTP pages.
  if (typeof crypto !== "undefined" && crypto.subtle) {
    try {
      const hashBuffer = await crypto.subtle.digest("SHA-256", data);
      const hashArray = Array.from(new Uint8Array(hashBuffer));
      return hashArray.map((b) => b.toString(16).padStart(2, "0")).join("");
    } catch {
      // Fall through to fallback
    }
  }
  // DJB2 hash fallback
  let hash = 5381;
  for (let i = 0; i < text.length; i++) {
    hash = ((hash << 5) + hash + text.charCodeAt(i)) | 0;
  }
  return Math.abs(hash).toString(16).padStart(16, "0");
}

function extractMetaTag(doc: Document, property: string): string | undefined {
  const el =
    doc.querySelector(`meta[property="${property}"]`) ??
    doc.querySelector(`meta[name="${property}"]`);
  return el?.getAttribute("content") ?? undefined;
}

function extractCanonicalUrl(doc: Document, fallbackUrl: string): string {
  const canonical = doc.querySelector('link[rel="canonical"]');
  return canonical?.getAttribute("href") ?? fallbackUrl;
}
