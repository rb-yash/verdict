import { useEffect, useRef } from "react";
import { useAnalysisStore } from "../store";
import { StatusBar } from "./StatusBar";
import { ClaimCard } from "./ClaimCard";
import type { NormalizedContent, Claim } from "@/types";

export function SidePanel() {
  const {
    status, currentUrl, progress, claims, verifications,
    summary, error, enabled,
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
      if (message.type === "TAB_CHANGED") {
        store.reset();
      }
      if (message.type === "CACHE_HIT") {
        // Parse the cached analysis and populate the store
        const analysis = message.payload as { summary?: { overview: string; verdictCounts: Record<string, number>; dominantVerdict: string }; claims?: Claim[] };
        if (analysis.claims) {
          store.handleSSEEvent("claims.extracted", { claims: analysis.claims });
        }
        if (analysis.summary) {
          store.handleSSEEvent("analysis.completed", { summary: analysis.summary });
        }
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

  const header = (
    <header className="vd-header">
      <div className="vd-header-brand">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
          <path d="M9 12l2 2 4-4"/>
          <path d="M12 22c5.523 0 10-4.477 10-10S17.523 2 12 2 2 6.477 2 12s4.477 10 10 10z"/>
        </svg>
        Veridict
      </div>
      <button className="vd-header-settings" onClick={() => chrome.runtime.openOptionsPage()} title="Settings">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <circle cx="12" cy="12" r="3"/><path d="M12 1v2m0 18v2M4.22 4.22l1.42 1.42m12.72 12.72l1.42 1.42M1 12h2m18 0h2M4.22 19.78l1.42-1.42M18.36 5.64l1.42-1.42"/>
        </svg>
      </button>
    </header>
  );

  if (status === "idle") {
    if (!enabled) {
      return (
        <>
          {header}
          <div className="vd-empty">
            <div className="vd-empty-icon" style={{ background: "var(--neutral-light)" }}>
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" style={{ color: "var(--neutral)" }}>
                <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>
                <path d="M4 4l16 16"/>
              </svg>
            </div>
            <div className="vd-empty-title">Fact-checking is paused</div>
            <div className="vd-empty-desc">Enable Veridict from the toolbar popup to start analyzing articles.</div>
          </div>
        </>
      );
    }
    return (
      <>
        {header}
        <div className="vd-empty">
          <div className="vd-empty-icon">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
              <path d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 012-2h2a2 2 0 012 2M9 5h6m-3 7l2 2 4-4"/>
            </svg>
          </div>
          <div className="vd-empty-title">Ready to fact-check</div>
          <div className="vd-empty-desc">Navigate to a news article and Veridict will analyze it for you.</div>
          <button
            className="vd-btn vd-btn-primary"
            onClick={() => chrome.runtime.sendMessage({ type: "RETRY_ANALYSIS" })}
          >
            Analyze this page
          </button>
        </div>
      </>
    );
  }

  return (
    <div style={{ height: "100vh", display: "flex", flexDirection: "column" }}>
      {header}
      <StatusBar status={status} progress={progress} url={currentUrl} />

      {error && (
        <div className="vd-error">
          <div className="vd-error-text">{error}</div>
          <button
            className="vd-error-retry"
            onClick={() => {
              useAnalysisStore.getState().reset();
              chrome.runtime.sendMessage({ type: "RETRY_ANALYSIS" });
            }}
          >
            Try again
          </button>
        </div>
      )}

      {summary && (
        <div className="vd-summary">
          <div className="vd-summary-label">Summary</div>
          {summary.overview}
        </div>
      )}

      <div className="vd-claim-list" style={{ flex: 1, overflow: "auto" }}>
        {claims.length === 0 && status === "extracting" && (
          <>
            <div className="vd-loading-dots"><span/><span/><span/></div>
            <p style={{ textAlign: "center", color: "var(--text-tertiary)", fontSize: 13 }}>Analyzing article content...</p>
          </>
        )}
        {claims.map((claim, i) => (
          <ClaimCard key={claim.id} claim={claim} verification={verifications.get(claim.id)} index={i} />
        ))}
      </div>
    </div>
  );
}
