import { describe, it, expect, vi, beforeEach } from "vitest";
import { cacheResultLocally, getCachedResult } from "@/shared/utils/cache";
import type { CachedResult } from "@/shared/utils/cache";
import type { PageAnalysisResponse } from "@/types";

// ── Chrome storage mock ───────────────────────────────────────────────────────

const mockStorage: Record<string, unknown> = {};

function stubChrome() {
  vi.stubGlobal("chrome", {
    storage: {
      local: {
        get: vi.fn(async (key: string | string[]) => {
          const keys = typeof key === "string" ? [key] : key;
          return Object.fromEntries(keys.map((k) => [k, mockStorage[k]]));
        }),
        set: vi.fn(async (items: Record<string, unknown>) => {
          Object.assign(mockStorage, items);
        }),
      },
    },
  });
}

beforeEach(() => {
  for (const key of Object.keys(mockStorage)) {
    delete mockStorage[key];
  }
  vi.clearAllMocks();
  stubChrome();
});

// ── Helpers ───────────────────────────────────────────────────────────────────

function makeAnalysis(overrides: Partial<PageAnalysisResponse> = {}): PageAnalysisResponse {
  return {
    analysisId: "analysis-1",
    contentId: "content-1",
    status: "completed",
    claims: [],
    verifications: [],
    summary: {
      overview: "Test overview.",
      verdictCounts: {
        supported: 1,
        partially_supported: 0,
        questionable: 0,
        likely_false: 0,
        not_fact_checkable: 0,
        outdated: 0,
      },
      dominantVerdict: "supported",
    },
    completedAt: "2024-01-01T00:00:00Z",
    ...overrides,
  };
}

const BASE_URL = "https://example.com/article";
const BASE_HASH = "abc123";
const BASE_DOMAIN = "example.com";
const BASE_LANG = "en";

// ── Tests ─────────────────────────────────────────────────────────────────────

describe("cacheResultLocally + getCachedResult", () => {
  it("stores a result and retrieves it by content key (hash + domain + language)", async () => {
    const analysis = makeAnalysis();
    await cacheResultLocally(BASE_URL, BASE_HASH, BASE_DOMAIN, BASE_LANG, analysis);

    const result = await getCachedResult(BASE_URL, BASE_HASH, BASE_DOMAIN, BASE_LANG);
    expect(result).not.toBeNull();
    expect(result!.contentHash).toBe(BASE_HASH);
    expect(result!.domain).toBe(BASE_DOMAIN);
    expect(result!.language).toBe(BASE_LANG);
    expect(result!.analysis.analysisId).toBe("analysis-1");
  });

  it("returns null on cache miss", async () => {
    const result = await getCachedResult("https://missing.com", "nohash", "missing.com", "en");
    expect(result).toBeNull();
  });

  it("retrieves by URL as secondary key when content hash does not match", async () => {
    const analysis = makeAnalysis({ analysisId: "url-fallback" });
    await cacheResultLocally(BASE_URL, BASE_HASH, BASE_DOMAIN, BASE_LANG, analysis);

    // Look up with a different hash — should fall back to URL match
    const result = await getCachedResult(BASE_URL, "different-hash", "different-domain", "fr");
    expect(result).not.toBeNull();
    expect(result!.analysis.analysisId).toBe("url-fallback");
  });

  it("respects MAX_CACHED limit of 50 entries", async () => {
    // Store 55 entries with distinct hashes
    for (let i = 0; i < 55; i++) {
      await cacheResultLocally(
        `https://example.com/${i}`,
        `hash-${i}`,
        "example.com",
        "en",
        makeAnalysis({ analysisId: `analysis-${i}` }),
      );
    }

    // The stored list should be capped at 50
    const stored = (mockStorage["veridict_recent_results"] as CachedResult[]) ?? [];
    expect(stored.length).toBeLessThanOrEqual(50);
  });

  it("evicts expired entries (TTL 1 hour)", async () => {
    const now = Date.now();
    const twoHoursAgo = now - 2 * 60 * 60 * 1000;

    // Manually inject an expired entry into storage
    mockStorage["veridict_recent_results"] = [
      {
        url: "https://old.com",
        contentHash: "old-hash",
        domain: "old.com",
        language: "en",
        analysis: makeAnalysis({ analysisId: "old-analysis" }),
        cachedAt: twoHoursAgo,
      } satisfies CachedResult,
    ];

    // Store a fresh entry — this triggers eviction of expired entries
    await cacheResultLocally(BASE_URL, BASE_HASH, BASE_DOMAIN, BASE_LANG, makeAnalysis());

    const stored = (mockStorage["veridict_recent_results"] as CachedResult[]) ?? [];
    const hasExpired = stored.some((r) => r.contentHash === "old-hash");
    expect(hasExpired).toBe(false);
    expect(stored.length).toBe(1);
  });

  it("storing the same content hash twice keeps only one entry (upsert)", async () => {
    const first = makeAnalysis({ analysisId: "first-version" });
    const second = makeAnalysis({ analysisId: "second-version" });

    await cacheResultLocally(BASE_URL, BASE_HASH, BASE_DOMAIN, BASE_LANG, first);
    await cacheResultLocally(BASE_URL, BASE_HASH, BASE_DOMAIN, BASE_LANG, second);

    const stored = (mockStorage["veridict_recent_results"] as CachedResult[]) ?? [];
    const matches = stored.filter(
      (r) => r.contentHash === BASE_HASH && r.domain === BASE_DOMAIN && r.language === BASE_LANG,
    );
    expect(matches.length).toBe(1);
    // The newer entry should win
    expect(matches[0].analysis.analysisId).toBe("second-version");
  });
});
