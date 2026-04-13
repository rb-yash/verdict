import { getEnabledState, getOpenAIKey } from "@/shared/utils/storage";
import { openSSEConnection } from "./api-client";
import { getCachedResult } from "@/shared/utils/cache";
import { extractDomain } from "@/shared/utils/url";
import type { NormalizedContent } from "@/types";

console.log("[veridict:bg] SW started");

// ── Abort controller for active SSE connection ──────────────────────────────
let currentAbortController: AbortController | null = null;

// ── Port management ─────────────────────────────────────────────────────────
const sidePanelPorts: Set<chrome.runtime.Port> = new Set();
let disconnectTimer: ReturnType<typeof setTimeout> | null = null;

chrome.runtime.onConnect.addListener((port) => {
  if (port.name === "sidepanel") {
    console.log("[veridict:bg] Side panel connected");
    sidePanelPorts.add(port);
    // Cancel any pending disconnect abort — panel reconnected in time
    if (disconnectTimer) {
      clearTimeout(disconnectTimer);
      disconnectTimer = null;
    }
    port.onDisconnect.addListener(() => {
      console.log("[veridict:bg] Side panel disconnected");
      sidePanelPorts.delete(port);
      if (sidePanelPorts.size === 0) {
        // Delay abort to allow React StrictMode remount / brief reconnection
        disconnectTimer = setTimeout(() => {
          if (sidePanelPorts.size === 0) {
            console.log("[veridict:bg] No side panels after 2s — aborting SSE");
            currentAbortController?.abort();
            currentAbortController = null;
          }
          disconnectTimer = null;
        }, 2000);
      }
    });
  }
});

function sendToSidePanel(message: unknown) {
  for (const port of sidePanelPorts) {
    try {
      port.postMessage(message);
    } catch {
      sidePanelPorts.delete(port);
    }
  }
}

// ── Tab navigation detection ───────────────────────────────────────────────
chrome.tabs.onUpdated.addListener((tabId, changeInfo, tab) => {
  if (changeInfo.url) {
    console.log("[veridict:bg] Tab URL changed:", changeInfo.url);
    // Abort any in-progress analysis
    currentAbortController?.abort();
    currentAbortController = null;
    // Notify side panel to reset
    sendToSidePanel({ type: "TAB_CHANGED", payload: { url: changeInfo.url } });
  }
});

// ── Message handling ────────────────────────────────────────────────────────
chrome.runtime.onMessage.addListener((message, _sender, _sendResponse) => {
  console.log("[veridict:bg] Received message:", message.type);

  if (message.type === "ARTICLE_EXTRACTED") {
    void (async () => {
      const enabled = await getEnabledState();
      if (!enabled) {
        console.log("[veridict:bg] Extension disabled, skipping analysis");
        return;
      }
      const content = message.payload as NormalizedContent;
      console.log("[veridict:bg] Article extracted:", content.wordCount, "words");
      sendToSidePanel({ type: "ARTICLE_EXTRACTED", payload: content });
      startAnalysis(content);
    })();
  }

  if (message.type === "EXTRACTION_FAILED") {
    console.log("[veridict:bg] Extraction failed:", (message.payload as { reason: string }).reason);
    sendToSidePanel({
      type: "ANALYSIS_EVENT",
      payload: {
        event: "analysis.failed",
        data: {
          code: "EXTRACTION_FAILED",
          message: (message.payload as { reason: string }).reason,
          retryable: true,
        },
      },
    });
  }

  if (message.type === "TOGGLE_CHANGED") {
    const { enabled } = message.payload as { enabled: boolean };
    console.log("[veridict:bg] Toggle changed:", enabled);
    if (!enabled && currentAbortController) {
      currentAbortController.abort();
      currentAbortController = null;
      sendToSidePanel({
        type: "ANALYSIS_EVENT",
        payload: {
          event: "analysis.failed",
          data: { code: "DISABLED", message: "Fact-checking has been disabled.", retryable: false },
        },
      });
    }
  }

  if (message.type === "INJECT_CONTENT_SCRIPT" || message.type === "RETRY_ANALYSIS") {
    console.log("[veridict:bg] Injecting content script");
    injectContentScript();
  }

  return false;
});

// ── Content script injection ────────────────────────────────────────────────

function injectContentScript() {
  chrome.tabs.query({ active: true, currentWindow: true }, (tabs) => {
    const tabId = tabs[0]?.id;
    const tabUrl = tabs[0]?.url ?? "";
    if (!tabId) {
      console.log("[veridict:bg] No active tab found");
      return;
    }
    // Skip chrome:// and other internal pages
    if (tabUrl.startsWith("chrome") || tabUrl.startsWith("about:") || tabUrl.startsWith("chrome-extension:")) {
      console.log("[veridict:bg] Skipping internal page:", tabUrl);
      sendToSidePanel({
        type: "ANALYSIS_EVENT",
        payload: {
          event: "analysis.failed",
          data: { code: "NOT_ARTICLE", message: "This page cannot be fact-checked.", retryable: false },
        },
      });
      return;
    }
    chrome.scripting.executeScript(
      { target: { tabId }, files: ["content.js"] },
      () => {
        if (chrome.runtime.lastError) {
          console.error("[veridict:bg] Injection failed:", chrome.runtime.lastError.message);
          sendToSidePanel({
            type: "ANALYSIS_EVENT",
            payload: {
              event: "analysis.failed",
              data: { code: "INJECTION_FAILED", message: chrome.runtime.lastError.message ?? "Failed to inject content script", retryable: true },
            },
          });
        } else {
          console.log("[veridict:bg] Content script injected into tab", tabId);
        }
      }
    );
  });
}

// ── Analysis pipeline ───────────────────────────────────────────────────────

async function startAnalysis(content: NormalizedContent) {
  const openaiKey = await getOpenAIKey();
  if (!openaiKey) {
    console.log("[veridict:bg] No OpenAI key set");
    sendToSidePanel({
      type: "ANALYSIS_EVENT",
      payload: {
        event: "analysis.failed",
        data: {
          code: "NO_API_KEY",
          message: "No OpenAI API key set. Right-click the Veridict icon → Options to add your key.",
          retryable: false,
        },
      },
    });
    return;
  }

  // Check cache first
  const domain = extractDomain(content.metadata.url);
  const language = content.metadata.language ?? "en";
  const cached = await getCachedResult(content.metadata.url, content.contentHash, domain, language);
  if (cached) {
    console.log("[veridict:bg] Cache hit for", content.metadata.url);
    sendToSidePanel({ type: "CACHE_HIT", payload: cached.analysis });
    return;
  }

  console.log("[veridict:bg] Starting SSE connection to backend");

  currentAbortController?.abort();
  currentAbortController = new AbortController();

  const SSE_TIMEOUT_MS = 5 * 60 * 1000; // 5 minutes
  const timeoutId = setTimeout(() => {
    console.log("[veridict:bg] SSE timeout after 5 minutes");
    currentAbortController?.abort();
    sendToSidePanel({
      type: "ANALYSIS_EVENT",
      payload: {
        event: "analysis.failed",
        data: { code: "TIMEOUT", message: "Analysis timed out after 5 minutes. Please try again.", retryable: true },
      },
    });
  }, SSE_TIMEOUT_MS);

  const signal = currentAbortController.signal;

  await openSSEConnection(
    { url: content.metadata.url, content },
    {
      onEvent: (event) => {
        let data = {};
        try {
          data = event.data ? JSON.parse(event.data) : {};
        } catch (e) {
          console.error("[veridict:bg] Failed to parse SSE data:", e, event.data?.substring(0, 200));
          return;
        }
        console.log("[veridict:bg] SSE event:", event.event);
        sendToSidePanel({
          type: "ANALYSIS_EVENT",
          payload: { event: event.event ?? "unknown", data },
        });
      },
      onError: (error) => {
        clearTimeout(timeoutId);
        console.error("[veridict:bg] SSE error:", error.message);
        let message = error.message;
        if (message.includes("Failed to fetch") || message.includes("NetworkError") || message.includes("ERR_CONNECTION_REFUSED")) {
          message = "Veridict backend is not running. Please run the installer (bash install.sh) or check if the service is active.";
        }
        sendToSidePanel({
          type: "ANALYSIS_EVENT",
          payload: {
            event: "analysis.failed",
            data: { code: "CONNECTION_ERROR", message, retryable: true },
          },
        });
      },
      onDone: () => {
        clearTimeout(timeoutId);
        console.log("[veridict:bg] SSE stream complete");
        currentAbortController = null;
        // TODO: Cache the completed analysis result for future lookups
      },
    },
    signal
  );
}
