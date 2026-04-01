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
    openOptionsPage: vi.fn(),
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
      openOptionsPage: vi.fn(),
    },
  });
  useAnalysisStore.getState().reset();
});

describe("SidePanel", () => {
  it("shows idle placeholder when status is idle and enabled", () => {
    act(() => {
      useAnalysisStore.getState().setEnabled(true);
    });
    render(<SidePanel />);
    expect(screen.getByText(/ready to fact-check/i)).toBeInTheDocument();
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
    expect(screen.getByText(/analyzing article content/i)).toBeInTheDocument();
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

  it("processes TAB_CHANGED message and resets to idle", () => {
    act(() => {
      useAnalysisStore.getState().setEnabled(true);
      useAnalysisStore.getState().startAnalysis("https://example.com", "hash", "en");
    });
    render(<SidePanel />);

    act(() => {
      sendPortMessage({ type: "TAB_CHANGED", payload: { url: "https://other.com" } });
    });

    // After reset with enabled=true, should show idle with analyze button
    // But reset sets enabled back to false (initial state)
    expect(useAnalysisStore.getState().status).toBe("idle");
  });

  it("processes CACHE_HIT message with claims and summary", () => {
    act(() => {
      useAnalysisStore.getState().startAnalysis("https://example.com", "hash", "en");
    });
    render(<SidePanel />);

    act(() => {
      sendPortMessage({
        type: "CACHE_HIT",
        payload: {
          claims: [makeClaim("c1")],
          summary: {
            overview: "Cached analysis result",
            verdictCounts: { supported: 1 },
            dominantVerdict: "supported",
          },
        },
      });
    });

    expect(screen.getByText("Claim text for c1")).toBeInTheDocument();
    expect(screen.getByText(/Cached analysis result/)).toBeInTheDocument();
  });

  it("processes CACHE_HIT with only summary (no claims)", () => {
    act(() => {
      useAnalysisStore.getState().startAnalysis("https://example.com", "hash", "en");
    });
    render(<SidePanel />);

    act(() => {
      sendPortMessage({
        type: "CACHE_HIT",
        payload: {
          summary: {
            overview: "Summary only",
            verdictCounts: { supported: 1 },
            dominantVerdict: "supported",
          },
        },
      });
    });

    expect(screen.getByText(/Summary only/)).toBeInTheDocument();
  });

  it("error retry button resets and sends RETRY_ANALYSIS", () => {
    act(() => {
      useAnalysisStore.getState().startAnalysis("https://example.com", "hash", "en");
      useAnalysisStore.getState().handleSSEEvent("analysis.failed", { message: "Server down" });
    });
    render(<SidePanel />);

    const retryButton = screen.getByRole("button", { name: /try again/i });
    act(() => {
      retryButton.click();
    });

    expect(useAnalysisStore.getState().status).toBe("idle");
    expect(chrome.runtime.sendMessage).toHaveBeenCalledWith({ type: "RETRY_ANALYSIS" });
  });

  it("analyze button sends RETRY_ANALYSIS message", () => {
    act(() => {
      useAnalysisStore.getState().setEnabled(true);
    });
    render(<SidePanel />);

    const analyzeButton = screen.getByRole("button", { name: /analyze this page/i });
    act(() => {
      analyzeButton.click();
    });

    expect(chrome.runtime.sendMessage).toHaveBeenCalledWith({ type: "RETRY_ANALYSIS" });
  });

  it("renders verification verdict for a claim", () => {
    act(() => {
      useAnalysisStore.getState().handleSSEEvent("claims.extracted", { claims: [makeClaim("c1")] });
      useAnalysisStore.getState().handleSSEEvent("claim.verified", { result: makeVerification("c1") });
    });
    render(<SidePanel />);
    expect(screen.getByText(/Supported/)).toBeInTheDocument();
  });
});
