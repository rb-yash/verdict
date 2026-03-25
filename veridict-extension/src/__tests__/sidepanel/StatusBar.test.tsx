import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";
import "@testing-library/jest-dom";
import { StatusBar } from "@/sidepanel/components/StatusBar";

describe("StatusBar", () => {
  it("shows Ready for idle status", () => {
    render(<StatusBar status="idle" progress={{ extracted: 0, verified: 0, total: 0 }} url={null} />);
    expect(screen.getByText("Ready")).toBeInTheDocument();
  });

  it("shows No page when url is null", () => {
    render(<StatusBar status="idle" progress={{ extracted: 0, verified: 0, total: 0 }} url={null} />);
    expect(screen.getByText("No page")).toBeInTheDocument();
  });

  it("shows url when provided", () => {
    render(<StatusBar status="idle" progress={{ extracted: 0, verified: 0, total: 0 }} url="https://example.com" />);
    expect(screen.getByText("https://example.com")).toBeInTheDocument();
  });

  it("shows Extracting claims message for extracting status", () => {
    render(<StatusBar status="extracting" progress={{ extracted: 0, verified: 0, total: 0 }} url={null} />);
    expect(screen.getByText("Extracting claims…")).toBeInTheDocument();
  });

  it("shows verifying progress label for verifying status", () => {
    render(<StatusBar status="verifying" progress={{ extracted: 5, verified: 2, total: 5 }} url={null} />);
    expect(screen.getByText("Verifying 2/5 claims")).toBeInTheDocument();
  });

  it("shows Complete for complete status", () => {
    render(<StatusBar status="complete" progress={{ extracted: 5, verified: 5, total: 5 }} url={null} />);
    expect(screen.getByText("Complete")).toBeInTheDocument();
  });

  it("shows Error for error status", () => {
    render(<StatusBar status="error" progress={{ extracted: 0, verified: 0, total: 0 }} url={null} />);
    expect(screen.getByText("Error")).toBeInTheDocument();
  });

  it("shows progress bar when verifying with total > 0", () => {
    const { container } = render(
      <StatusBar status="verifying" progress={{ extracted: 4, verified: 2, total: 4 }} url={null} />
    );
    // Progress bar should be rendered — look for the inner bar div
    const progressBar = container.querySelector('[style*="background: rgb(37, 99, 235)"]');
    expect(progressBar).toBeInTheDocument();
  });

  it("shows progress bar when complete with total > 0", () => {
    const { container } = render(
      <StatusBar status="complete" progress={{ extracted: 4, verified: 4, total: 4 }} url={null} />
    );
    const progressBar = container.querySelector('[style*="background: rgb(37, 99, 235)"]');
    expect(progressBar).toBeInTheDocument();
  });

  it("does not show progress bar when total is 0", () => {
    const { container } = render(
      <StatusBar status="verifying" progress={{ extracted: 0, verified: 0, total: 0 }} url={null} />
    );
    const progressBar = container.querySelector('[style*="background: rgb(37, 99, 235)"]');
    expect(progressBar).not.toBeInTheDocument();
  });

  it("falls back to status string for unknown status", () => {
    render(<StatusBar status="unknown_state" progress={{ extracted: 0, verified: 0, total: 0 }} url={null} />);
    expect(screen.getByText("unknown_state")).toBeInTheDocument();
  });
});
