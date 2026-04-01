import { describe, it, expect, beforeEach, vi } from "vitest";
import { useAnalysisStore } from "@/sidepanel/store";
import type { Claim, ClaimVerificationResult } from "@/types";

const makeClaim = (id: string): Claim => ({
  id,
  text: `claim ${id}`,
  originalText: `claim ${id}`,
  segmentId: "seg-1",
  type: "factual",
  temporalScope: "current",
  checkWorthy: true,
  rank: 1,
  context: "context",
  charOffset: 0,
  charLength: 10,
});

const makeVerification = (claimId: string): ClaimVerificationResult => ({
  claimId,
  verificationStatus: "verified",
  verdict: "supported",
  evidenceStrength: "strong",
  internalConfidence: 0.95,
  explanation: "Verified",
  evidence: [],
  verifiedAt: "2024-01-01T00:00:00Z",
});

beforeEach(() => {
  useAnalysisStore.getState().reset();
});

describe("Store robustness", () => {
  it("unknown event type logs warning", () => {
    const warnSpy = vi.spyOn(console, "warn").mockImplementation(() => {});

    useAnalysisStore.getState().handleSSEEvent("unknown.event", {});

    expect(warnSpy).toHaveBeenCalledWith(
      "[veridict:store] Unknown SSE event type:",
      "unknown.event",
    );
    warnSpy.mockRestore();
  });

  it("double claims.extracted preserves verified count from first batch", () => {
    const store = useAnalysisStore.getState();

    // First batch of claims
    store.handleSSEEvent("claims.extracted", {
      claims: [makeClaim("c1"), makeClaim("c2")],
    });

    // Verify a claim
    store.handleSSEEvent("claim.verified", { result: makeVerification("c1") });
    expect(useAnalysisStore.getState().verifications.size).toBe(1);
    expect(useAnalysisStore.getState().progress.verified).toBe(1);

    // Second claims.extracted should preserve verified count
    useAnalysisStore.getState().handleSSEEvent("claims.extracted", {
      claims: [makeClaim("c1"), makeClaim("c2"), makeClaim("c3")],
    });

    const state = useAnalysisStore.getState();
    expect(state.claims.length).toBe(3);
    expect(state.progress.extracted).toBe(3);
    expect(state.progress.verified).toBe(1); // preserved from verifications map
    expect(state.progress.total).toBe(3);
  });

  it("unknown event does not corrupt state", () => {
    const store = useAnalysisStore.getState();
    store.startAnalysis("https://example.com", "hash", "en");
    store.handleSSEEvent("claims.extracted", { claims: [makeClaim("c1")] });

    const stateBefore = useAnalysisStore.getState();
    const warnSpy = vi.spyOn(console, "warn").mockImplementation(() => {});

    useAnalysisStore.getState().handleSSEEvent("totally.bogus", { foo: "bar" });

    const stateAfter = useAnalysisStore.getState();
    expect(stateAfter.status).toBe(stateBefore.status);
    expect(stateAfter.claims.length).toBe(stateBefore.claims.length);
    expect(stateAfter.currentUrl).toBe(stateBefore.currentUrl);
    warnSpy.mockRestore();
  });
});
