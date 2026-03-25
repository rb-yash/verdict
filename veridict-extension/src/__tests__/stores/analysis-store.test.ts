import { describe, it, expect, beforeEach } from "vitest";
import { useAnalysisStore } from "@/sidepanel/store";
import type { Claim, ClaimVerificationResult } from "@/types";

const makeClaim = (id: string): Claim => ({
  id,
  text: "test claim",
  originalText: "test claim",
  segmentId: "seg-1",
  type: "factual",
  temporalScope: "time_unspecified",
  checkWorthy: true,
  rank: 1,
  context: "test context",
  charOffset: 0,
  charLength: 10,
});

const makeResult = (claimId: string): ClaimVerificationResult => ({
  claimId,
  verificationStatus: "verified",
  verdict: "supported",
  evidenceStrength: "strong",
  internalConfidence: 0.9,
  explanation: "test",
  evidence: [],
  verifiedAt: "2024-01-01T00:00:00Z",
});

beforeEach(() => {
  useAnalysisStore.getState().reset();
});

describe("analysis store", () => {
  it("initial state is idle", () => {
    const state = useAnalysisStore.getState();
    expect(state.status).toBe("idle");
    expect(state.claims).toEqual([]);
    expect(state.verifications.size).toBe(0);
  });

  it("setEnabled updates enabled state", () => {
    useAnalysisStore.getState().setEnabled(true);
    expect(useAnalysisStore.getState().enabled).toBe(true);
    useAnalysisStore.getState().setEnabled(false);
    expect(useAnalysisStore.getState().enabled).toBe(false);
  });

  it("startAnalysis sets status to extracting and stores url/hash/language", () => {
    useAnalysisStore.getState().startAnalysis("https://example.com", "abc123", "en");
    const state = useAnalysisStore.getState();
    expect(state.status).toBe("extracting");
    expect(state.currentUrl).toBe("https://example.com");
    expect(state.contentHash).toBe("abc123");
    expect(state.language).toBe("en");
  });

  it("handleSSEEvent analysis.started sets status to extracting", () => {
    useAnalysisStore.getState().handleSSEEvent("analysis.started", {});
    expect(useAnalysisStore.getState().status).toBe("extracting");
  });

  it("handleSSEEvent claims.extracted populates claims and sets total", () => {
    const claims = [makeClaim("c1")];
    useAnalysisStore.getState().handleSSEEvent("claims.extracted", { claims });
    const state = useAnalysisStore.getState();
    expect(state.claims.length).toBe(1);
    expect(state.progress.total).toBe(1);
    expect(state.status).toBe("verifying");
  });

  it("handleSSEEvent claim.verified upserts by claimId", () => {
    const result = makeResult("c1");
    useAnalysisStore.getState().handleSSEEvent("claim.verified", { result });
    useAnalysisStore.getState().handleSSEEvent("claim.verified", { result });
    expect(useAnalysisStore.getState().verifications.size).toBe(1);
  });

  it("handleSSEEvent claim.verified updates progress.verified", () => {
    // First set up total via claims.extracted
    useAnalysisStore.getState().handleSSEEvent("claims.extracted", { claims: [makeClaim("c1"), makeClaim("c2")] });
    useAnalysisStore.getState().handleSSEEvent("claim.verified", { result: makeResult("c1") });
    expect(useAnalysisStore.getState().progress.verified).toBe(1);
    useAnalysisStore.getState().handleSSEEvent("claim.verified", { result: makeResult("c2") });
    expect(useAnalysisStore.getState().progress.verified).toBe(2);
  });

  it("handleSSEEvent analysis.completed sets status to complete and stores summary", () => {
    const summary = {
      overview: "Overall looks accurate",
      verdictCounts: {
        supported: 2,
        partially_supported: 0,
        questionable: 0,
        likely_false: 0,
        not_fact_checkable: 0,
        outdated: 0,
      },
      dominantVerdict: "supported" as const,
    };
    useAnalysisStore.getState().handleSSEEvent("analysis.completed", { summary });
    const state = useAnalysisStore.getState();
    expect(state.status).toBe("complete");
    expect(state.summary).toEqual(summary);
  });

  it("handleSSEEvent analysis.failed sets status to error with message", () => {
    useAnalysisStore.getState().handleSSEEvent("analysis.failed", { message: "Something went wrong" });
    const state = useAnalysisStore.getState();
    expect(state.status).toBe("error");
    expect(state.error).toBe("Something went wrong");
  });

  it("reset returns to initial state", () => {
    useAnalysisStore.getState().startAnalysis("https://example.com", "abc", "en");
    useAnalysisStore.getState().handleSSEEvent("claims.extracted", { claims: [makeClaim("c1")] });
    useAnalysisStore.getState().reset();
    const state = useAnalysisStore.getState();
    expect(state.status).toBe("idle");
    expect(state.claims).toEqual([]);
    expect(state.currentUrl).toBeNull();
    expect(state.verifications.size).toBe(0);
  });

  it("verified events are idempotent — replay doesnt duplicate", () => {
    const result = makeResult("c1");
    useAnalysisStore.getState().handleSSEEvent("claim.verified", { result });
    useAnalysisStore.getState().handleSSEEvent("claim.verified", { result });
    useAnalysisStore.getState().handleSSEEvent("claim.verified", { result });
    expect(useAnalysisStore.getState().verifications.size).toBe(1);
  });
});
