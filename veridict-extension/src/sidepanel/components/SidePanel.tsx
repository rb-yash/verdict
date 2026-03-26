import { useEffect, useRef } from "react";
import { useAnalysisStore } from "../store";
import { StatusBar } from "./StatusBar";
import { ClaimCard } from "./ClaimCard";
import type { NormalizedContent } from "@/types";

export function SidePanel() {
  const {
    status, currentUrl, progress, claims, verifications,
    summary, error,
  } = useAnalysisStore();

  // Use refs so the port listener always calls the latest store methods
  // without causing useEffect to re-run and reconnect the port
  const storeRef = useRef(useAnalysisStore.getState);
  storeRef.current = useAnalysisStore.getState;

  useEffect(() => {
    console.log("[veridict:panel] Connecting port to background");
    const port = chrome.runtime.connect({ name: "sidepanel" });

    port.onMessage.addListener((message: { type: string; payload: unknown }) => {
      const store = storeRef.current();
      console.log("[veridict:panel] Received:", message.type);

      if (message.type === "ARTICLE_EXTRACTED") {
        const content = message.payload as NormalizedContent;
        console.log("[veridict:panel] Article:", content.wordCount, "words");
        store.startAnalysis(
          content.metadata.url,
          content.contentHash,
          content.metadata.language ?? "en",
        );
      }
      if (message.type === "ANALYSIS_EVENT") {
        const evt = message.payload as { event: string; data: unknown };
        console.log("[veridict:panel] SSE:", evt.event);
        store.handleSSEEvent(evt.event, evt.data);
      }
      if (message.type === "TOGGLE_CHANGED") {
        const { enabled } = message.payload as { enabled: boolean };
        store.setEnabled(enabled);
      }
    });

    console.log("[veridict:panel] Requesting content script injection");
    chrome.runtime.sendMessage({ type: "INJECT_CONTENT_SCRIPT" });

    return () => {
      console.log("[veridict:panel] Disconnecting port");
      port.disconnect();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []); // Empty deps — connect once, never reconnect

  if (status === "idle") {
    return (
      <div style={{ padding: 16, textAlign: "center", color: "#6b7280" }}>
        <p>Open an article page to start fact-checking.</p>
        <button
          onClick={() => chrome.runtime.sendMessage({ type: "RETRY_ANALYSIS" })}
          style={{
            marginTop: 8, padding: "8px 16px", background: "#2563eb", color: "#fff",
            border: "none", borderRadius: 6, cursor: "pointer", fontSize: 14,
          }}
        >
          Analyze this page
        </button>
      </div>
    );
  }

  return (
    <div style={{ fontFamily: "system-ui, sans-serif", height: "100vh", display: "flex", flexDirection: "column" }}>
      <StatusBar status={status} progress={progress} url={currentUrl} />

      {error && (
        <div style={{ padding: 12, background: "#fef2f2", color: "#dc2626", fontSize: 13 }}>
          {error}
          <button
            onClick={() => {
              useAnalysisStore.getState().reset();
              chrome.runtime.sendMessage({ type: "RETRY_ANALYSIS" });
            }}
            style={{
              display: "block", marginTop: 8, padding: "6px 12px", background: "#dc2626", color: "#fff",
              border: "none", borderRadius: 4, cursor: "pointer", fontSize: 12,
            }}
          >
            Retry
          </button>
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
