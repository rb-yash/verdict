import { describe, it, expect, beforeEach } from "vitest";
import { useAnalysisStore } from "@/sidepanel/store";
import type { Claim } from "@/types";

const makeClaim = (id: string): Claim => ({
  id,
  text: "test claim",
  originalText: "test claim",
  segmentId: "seg-1",
  type: "factual",
  temporalScope: "current",
  checkWorthy: true,
  rank: 1,
  context: "test context",
  charOffset: 0,
  charLength: 10,
});

beforeEach(() => {
  useAnalysisStore.getState().reset();
});

describe("Navigation reset", () => {
  it("reset returns store to idle after active analysis", () => {
    const store = useAnalysisStore.getState();
    // Simulate an active analysis
    store.startAnalysis("https://example.com/article", "hash123", "en");
    store.handleSSEEvent("claims.extracted", { claims: [makeClaim("c1"), makeClaim("c2")] });

    expect(useAnalysisStore.getState().status).toBe("verifying");
    expect(useAnalysisStore.getState().claims.length).toBe(2);

    // Simulate TAB_CHANGED by calling reset (same as SidePanel does)
    useAnalysisStore.getState().reset();

    const state = useAnalysisStore.getState();
    expect(state.status).toBe("idle");
    expect(state.claims).toEqual([]);
    expect(state.currentUrl).toBeNull();
    expect(state.verifications.size).toBe(0);
    expect(state.summary).toBeNull();
    expect(state.error).toBeNull();
  });

  it("reset clears error state", () => {
    const store = useAnalysisStore.getState();
    store.startAnalysis("https://example.com", "hash", "en");
    store.handleSSEEvent("analysis.failed", { message: "Connection lost" });

    expect(useAnalysisStore.getState().status).toBe("error");
    expect(useAnalysisStore.getState().error).toBe("Connection lost");

    useAnalysisStore.getState().reset();

    expect(useAnalysisStore.getState().status).toBe("idle");
    expect(useAnalysisStore.getState().error).toBeNull();
  });

  it("reset clears completed analysis state", () => {
    const store = useAnalysisStore.getState();
    store.startAnalysis("https://example.com", "hash", "en");
    store.handleSSEEvent("claims.extracted", { claims: [makeClaim("c1")] });
    store.handleSSEEvent("analysis.completed", {
      summary: { overview: "All good", verdictCounts: { supported: 1 }, dominantVerdict: "supported" },
    });

    expect(useAnalysisStore.getState().status).toBe("complete");
    expect(useAnalysisStore.getState().summary).not.toBeNull();

    useAnalysisStore.getState().reset();

    expect(useAnalysisStore.getState().status).toBe("idle");
    expect(useAnalysisStore.getState().summary).toBeNull();
  });
});
