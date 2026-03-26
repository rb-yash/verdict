import { describe, it, expect, beforeEach, vi } from "vitest";
import { render, screen, act } from "@testing-library/react";
import "@testing-library/jest-dom";
import { SidePanel } from "@/sidepanel/components/SidePanel";
import { useAnalysisStore } from "@/sidepanel/store";
import type { Claim, ClaimVerificationResult } from "@/types";

// Track port message listeners
let portListeners: Array<(message: { type: string; payload: unknown }) => void> = [];
const mockDisconnect = vi.fn();

vi.stubGlobal("chrome", {
  runtime: {
    connect: vi.fn(() => ({
      onMessage: {
        addListener: vi.fn((listener: (message: { type: string; payload: unknown }) => void) => {
          portListeners.push(listener);
        }),
      },
      disconnect: mockDisconnect,
    })),
    sendMessage: vi.fn(),
  },
});

function sendPortMessage(message: { type: string; payload: unknown }) {
  for (const listener of portListeners) {
    listener(message);
  }
}

const makeClaim = (id: string): Claim => ({
  id,
  text: `Claim text for ${id}`,
  originalText: `Claim text for ${id}`,
  segmentId: "seg-1",
  type: "factual",
  temporalScope: "current",
  checkWorthy: true,
  rank: 1,
  context: "some context",
  charOffset: 0,
  charLength: 20,
});

const makeVerification = (claimId: string): ClaimVerificationResult => ({
  claimId,
  verificationStatus: "verified",
  verdict: "supported",
  evidenceStrength: "strong",
  internalConfidence: 0.9,
  explanation: "Verified explanation",
  evidence: [],
  verifiedAt: "2024-01-01T00:00:00Z",
});

beforeEach(() => {
  portListeners = [];
  vi.clearAllMocks();
  vi.stubGlobal("chrome", {
    runtime: {
      connect: vi.fn(() => ({
        onMessage: {
          addListener: vi.fn((listener: (message: { type: string; payload: unknown }) => void) => {
            portListeners.push(listener);
          }),
        },
        disconnect: mockDisconnect,
      })),
      sendMessage: vi.fn(),
    },
  });
  useAnalysisStore.getState().reset();
});

describe("SidePanel", () => {
  it("shows idle placeholder when status is idle", () => {
    render(<SidePanel />);
    expect(screen.getByText(/open an article page/i)).toBeInTheDocument();
  });

  it("renders status bar and claim list after startAnalysis", () => {
    act(() => {
      useAnalysisStore.getState().startAnalysis("https://example.com/article", "hash123", "en");
    });
    render(<SidePanel />);
    expect(screen.getByText("https://example.com/article")).toBeInTheDocument();
  });

  it("shows extracting message when no claims yet", () => {
    act(() => {
      useAnalysisStore.getState().startAnalysis("https://example.com", "hash", "en");
    });
    render(<SidePanel />);
    expect(screen.getByText(/extracting claims from article/i)).toBeInTheDocument();
  });

  it("renders claim cards when claims are present", () => {
    act(() => {
      useAnalysisStore.getState().handleSSEEvent("claims.extracted", { claims: [makeClaim("c1"), makeClaim("c2")] });
    });
    render(<SidePanel />);
    expect(screen.getByText("Claim text for c1")).toBeInTheDocument();
    expect(screen.getByText("Claim text for c2")).toBeInTheDocument();
  });

  it("shows error message on analysis failure", () => {
    act(() => {
      useAnalysisStore.getState().startAnalysis("https://example.com", "hash", "en");
      useAnalysisStore.getState().handleSSEEvent("analysis.failed", { message: "LLM unavailable" });
    });
    render(<SidePanel />);
    expect(screen.getByText("LLM unavailable")).toBeInTheDocument();
  });

  it("shows summary when analysis is complete", () => {
    act(() => {
      useAnalysisStore.getState().startAnalysis("https://example.com", "hash", "en");
      useAnalysisStore.getState().handleSSEEvent("analysis.completed", {
        summary: {
          overview: "The article is mostly accurate.",
          verdictCounts: { supported: 3 },
          dominantVerdict: "supported",
        },
      });
    });
    render(<SidePanel />);
    expect(screen.getByText(/The article is mostly accurate./)).toBeInTheDocument();
  });

  it("processes ANALYSIS_EVENT messages via port", () => {
    act(() => {
      useAnalysisStore.getState().startAnalysis("https://example.com", "hash", "en");
    });
    render(<SidePanel />);

    act(() => {
      sendPortMessage({
        type: "ANALYSIS_EVENT",
        payload: { event: "claims.extracted", data: { claims: [makeClaim("c1")] } },
      });
    });

    expect(screen.getByText("Claim text for c1")).toBeInTheDocument();
  });

  it("processes TOGGLE_CHANGED messages via port", () => {
    render(<SidePanel />);

    act(() => {
      sendPortMessage({ type: "TOGGLE_CHANGED", payload: { enabled: true } });
    });

    expect(useAnalysisStore.getState().enabled).toBe(true);
  });

  it("renders verification verdict for a claim", () => {
    act(() => {
      useAnalysisStore.getState().handleSSEEvent("claims.extracted", { claims: [makeClaim("c1")] });
      useAnalysisStore.getState().handleSSEEvent("claim.verified", { result: makeVerification("c1") });
    });
    render(<SidePanel />);
    expect(screen.getByText("Supported")).toBeInTheDocument();
  });
});
