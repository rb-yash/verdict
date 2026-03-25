import { useEffect } from "react";
import { useAnalysisStore } from "../store";
import { StatusBar } from "./StatusBar";
import { ClaimCard } from "./ClaimCard";

export function SidePanel() {
  const { status, currentUrl, progress, claims, verifications, summary, error, handleSSEEvent, setEnabled } = useAnalysisStore();

  useEffect(() => {
    // Listen for messages from background SW
    const listener = (message: { type: string; payload: unknown }) => {
      if (message.type === "ANALYSIS_EVENT") {
        const evt = message.payload as { event: string; data: unknown };
        handleSSEEvent(evt.event, evt.data);
      }
      if (message.type === "TOGGLE_CHANGED") {
        const { enabled } = message.payload as { enabled: boolean };
        setEnabled(enabled);
      }
    };
    chrome.runtime.onMessage.addListener(listener);
    return () => chrome.runtime.onMessage.removeListener(listener);
  }, [handleSSEEvent, setEnabled]);

  if (status === "idle") {
    return (
      <div style={{ padding: 16, textAlign: "center", color: "#6b7280" }}>
        <p>Open an article page to start fact-checking.</p>
      </div>
    );
  }

  return (
    <div style={{ fontFamily: "system-ui, sans-serif", height: "100vh", display: "flex", flexDirection: "column" }}>
      <StatusBar status={status} progress={progress} url={currentUrl} />

      {error && (
        <div style={{ padding: 12, background: "#fef2f2", color: "#dc2626", fontSize: 13 }}>
          {error}
        </div>
      )}

      {summary && (
        <div style={{ padding: 12, background: "#f0fdf4", fontSize: 13, borderBottom: "1px solid #e5e7eb" }}>
          <strong>Summary:</strong> {summary.overview}
        </div>
      )}

      <div style={{ flex: 1, overflow: "auto", padding: 12 }}>
        {claims.length === 0 && status === "extracting" && (
          <p style={{ color: "#6b7280", textAlign: "center" }}>Extracting claims from article…</p>
        )}
        {claims.map((claim) => (
          <ClaimCard key={claim.id} claim={claim} verification={verifications.get(claim.id)} />
        ))}
      </div>
    </div>
  );
}
