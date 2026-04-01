import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";
import "@testing-library/jest-dom";
import { VerdictBadge } from "@/sidepanel/components/VerdictBadge";

describe("VerdictBadge", () => {
  it("renders Supported for supported verdict", () => {
    render(<VerdictBadge verdict="supported" />);
    expect(screen.getByText(/Supported/)).toBeInTheDocument();
  });

  it("renders Likely False for likely_false verdict", () => {
    render(<VerdictBadge verdict="likely_false" />);
    expect(screen.getByText(/Likely False/)).toBeInTheDocument();
  });

  it("renders Pending when verdict is null", () => {
    render(<VerdictBadge verdict={null} />);
    expect(screen.getByText("Pending")).toBeInTheDocument();
  });

  it("renders Not Checkable for not_fact_checkable", () => {
    render(<VerdictBadge verdict="not_fact_checkable" />);
    expect(screen.getByText(/Not Checkable/)).toBeInTheDocument();
  });

  it("renders Partial for partially_supported verdict", () => {
    render(<VerdictBadge verdict="partially_supported" />);
    expect(screen.getByText(/Partial/)).toBeInTheDocument();
  });

  it("renders Questionable for questionable verdict", () => {
    render(<VerdictBadge verdict="questionable" />);
    expect(screen.getByText(/Questionable/)).toBeInTheDocument();
  });

  it("renders Outdated for outdated verdict", () => {
    render(<VerdictBadge verdict="outdated" />);
    expect(screen.getByText(/Outdated/)).toBeInTheDocument();
  });
});
