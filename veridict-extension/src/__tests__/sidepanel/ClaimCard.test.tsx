import { describe, it, expect } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import "@testing-library/jest-dom";
import { ClaimCard } from "@/sidepanel/components/ClaimCard";
import type { Claim, ClaimVerificationResult } from "@/types";

const makeClaim = (id: string): Claim => ({
  id,
  text: "The unemployment rate is 3.7%",
  originalText: "The unemployment rate is 3.7%",
  segmentId: "seg-1",
  type: "statistical",
  temporalScope: "current",
  checkWorthy: true,
  rank: 1,
  context: "Economic data shows the unemployment rate is 3.7%.",
  charOffset: 0,
  charLength: 30,
});

const makeVerification = (claimId: string): ClaimVerificationResult => ({
  claimId,
  verificationStatus: "verified",
  verdict: "supported",
  evidenceStrength: "strong",
  internalConfidence: 0.9,
  explanation: "Bureau of Labor Statistics confirms this figure.",
  evidence: [
    {
      id: "ev-1",
      url: "https://bls.gov/news.release/empsit.nr0.htm",
      title: "Employment Situation Summary",
      siteName: "BLS.gov",
      snippet: "The unemployment rate was 3.7 percent in November.",
      relevanceScore: 0.95,
      trustScore: 0.99,
      strength: "strong",
      stance: "supports",
      accessedAt: "2024-01-01T00:00:00Z",
    },
  ],
  verifiedAt: "2024-01-01T00:00:00Z",
});

describe("ClaimCard", () => {
  it("renders claim text", () => {
    render(<ClaimCard claim={makeClaim("c1")} verification={undefined} index={0} />);
    expect(screen.getByText("The unemployment rate is 3.7%")).toBeInTheDocument();
  });

  it("renders VerdictBadge with verdict", () => {
    const verification = makeVerification("c1");
    render(<ClaimCard claim={makeClaim("c1")} verification={verification} index={0} />);
    expect(screen.getByText(/Supported/)).toBeInTheDocument();
  });

  it("shows Pending when no verification", () => {
    render(<ClaimCard claim={makeClaim("c1")} verification={undefined} index={0} />);
    expect(screen.getByText("Pending")).toBeInTheDocument();
  });

  it("shows explanation when verification present", () => {
    const verification = makeVerification("c1");
    render(<ClaimCard claim={makeClaim("c1")} verification={verification} index={0} />);
    expect(screen.getByText("Bureau of Labor Statistics confirms this figure.")).toBeInTheDocument();
  });

  it("renders evidence with non-http URL as plain text", () => {
    const verification: ClaimVerificationResult = {
      ...makeVerification("c1"),
      evidence: [
        {
          id: "ev-2",
          url: "internal://doc/123",
          title: "Internal Doc",
          siteName: "",
          snippet: "",
          relevanceScore: 0.8,
          trustScore: 0.7,
          strength: "moderate",
          stance: "supports",
          accessedAt: "2024-01-01T00:00:00Z",
        },
      ],
    };
    render(<ClaimCard claim={makeClaim("c1")} verification={verification} index={0} />);
    fireEvent.click(screen.getByRole("button", { name: /1 source/i }));
    // Non-http URL should render as span, not link
    expect(screen.getByText("internal://doc/123")).toBeInTheDocument();
    const link = screen.queryByRole("link");
    expect(link).not.toBeInTheDocument();
  });

  it("renders multiple sources with plural label", () => {
    const verification: ClaimVerificationResult = {
      ...makeVerification("c1"),
      evidence: [
        {
          id: "ev-1",
          url: "https://example.com/a",
          title: "Source A",
          siteName: "Example A",
          snippet: "Snippet A text here",
          relevanceScore: 0.9,
          trustScore: 0.9,
          strength: "strong",
          stance: "supports",
          accessedAt: "2024-01-01T00:00:00Z",
        },
        {
          id: "ev-2",
          url: "https://example.com/b",
          title: "Source B",
          siteName: "Example B",
          snippet: "",
          relevanceScore: 0.8,
          trustScore: 0.8,
          strength: "moderate",
          stance: "supports",
          accessedAt: "2024-01-01T00:00:00Z",
        },
      ],
    };
    render(<ClaimCard claim={makeClaim("c1")} verification={verification} index={0} />);
    expect(screen.getByRole("button", { name: /2 sources/i })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /2 sources/i }));
    expect(screen.getByText("Example A")).toBeInTheDocument();
    expect(screen.getByText("Example B")).toBeInTheDocument();
  });

  it("evidence toggle shows and hides sources", () => {
    const verification = makeVerification("c1");
    render(<ClaimCard claim={makeClaim("c1")} verification={verification} index={0} />);

    // Evidence list should not be visible initially
    expect(screen.queryByText("BLS.gov")).not.toBeInTheDocument();

    // Click to show
    const showBtn = screen.getByRole("button", { name: /1 source/i });
    fireEvent.click(showBtn);
    expect(screen.getByText("BLS.gov")).toBeInTheDocument();

    // Click to hide (same button text since no Show/Hide prefix now)
    const hideBtn = screen.getByRole("button", { name: /1 source/i });
    fireEvent.click(hideBtn);
    expect(screen.queryByText("BLS.gov")).not.toBeInTheDocument();
  });

  it("renders claim number based on index", () => {
    render(<ClaimCard claim={makeClaim("c1")} verification={undefined} index={4} />);
    expect(screen.getByText("5")).toBeInTheDocument();
  });
});
