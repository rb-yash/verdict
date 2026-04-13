import { describe, it, expect, beforeEach, vi } from "vitest";
import { render, screen, act } from "@testing-library/react";
import "@testing-library/jest-dom";
import { SidePanel } from "@/sidepanel/components/SidePanel";
import { useAnalysisStore } from "@/sidepanel/store";

let portListeners: Array<(message: { type: string; payload: unknown }) => void> = [];
const mockDisconnect = vi.fn();

function setupChromeMock() {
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
}

beforeEach(() => {
  portListeners = [];
  vi.clearAllMocks();
  setupChromeMock();
  useAnalysisStore.getState().reset();
});

describe("Toggle gate", () => {
  it("shows disabled message when enabled is false and status is idle", () => {
    // enabled defaults to false after reset
    expect(useAnalysisStore.getState().enabled).toBe(false);
    render(<SidePanel />);
    expect(screen.getByText(/fact-checking is paused/i)).toBeInTheDocument();
    expect(screen.getByText(/enable veridict from the toolbar popup/i)).toBeInTheDocument();
  });

  it("shows analyze button when enabled is true and status is idle", () => {
    act(() => {
      useAnalysisStore.getState().setEnabled(true);
    });
    render(<SidePanel />);
    expect(screen.getByRole("button", { name: /analyze this page/i })).toBeInTheDocument();
    expect(screen.queryByText(/fact-checking is paused/i)).not.toBeInTheDocument();
  });

  it("does not show disabled message when status is not idle", () => {
    act(() => {
      useAnalysisStore.getState().startAnalysis("https://example.com", "hash", "en");
    });
    render(<SidePanel />);
    // Should show extracting state, not disabled message
    expect(screen.queryByText(/fact-checking is paused/i)).not.toBeInTheDocument();
  });
});
