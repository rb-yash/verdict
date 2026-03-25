import type { PageAnalysisResponse } from "@/types";
import { RECENT_RESULTS_KEY } from "@/shared/constants";

const MAX_CACHED = 50;
const CACHE_TTL_MS = 60 * 60 * 1000; // 1 hour

export interface CachedResult {
  url: string;
  contentHash: string;
  domain: string;
  language: string;
  analysis: PageAnalysisResponse;
  cachedAt: number;
}

async function getRecentResults(): Promise<CachedResult[]> {
  const result = await chrome.storage.local.get(RECENT_RESULTS_KEY);
  return result[RECENT_RESULTS_KEY] ?? [];
}

export async function cacheResultLocally(
  url: string,
  contentHash: string,
  domain: string,
  language: string,
  analysis: PageAnalysisResponse,
): Promise<void> {
  const existing = await getRecentResults();
  const now = Date.now();
  const updated = [
    { url, contentHash, domain, language, analysis, cachedAt: now },
    ...existing.filter(
      (r) =>
        !(
          r.contentHash === contentHash &&
          r.domain === domain &&
          r.language === language
        ),
    ),
  ]
    .filter((r) => now - r.cachedAt < CACHE_TTL_MS) // evict expired
    .slice(0, MAX_CACHED);
  await chrome.storage.local.set({ [RECENT_RESULTS_KEY]: updated });
}

export async function getCachedResult(
  url: string,
  contentHash: string,
  domain: string,
  language: string,
): Promise<CachedResult | null> {
  const results = await getRecentResults();
  const now = Date.now();
  const fresh = results.filter((r) => now - r.cachedAt < CACHE_TTL_MS);

  // Primary: content hash + domain + language
  const byContent = fresh.find(
    (r) =>
      r.contentHash === contentHash &&
      r.domain === domain &&
      r.language === language,
  );
  if (byContent) return byContent;

  // Secondary: URL
  return fresh.find((r) => r.url === url) ?? null;
}
