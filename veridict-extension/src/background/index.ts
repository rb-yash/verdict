import { getEnabledState, getOpenAIKey } from "@/shared/utils/storage";
import { openSSEConnection } from "./api-client";
import type { NormalizedContent } from "@/types";

console.log("[veridict:bg] SW started");

// ── Abort controller for active SSE connection ──────────────────────────────
let currentAbortController: AbortController | null = null;

// ── Port management ─────────────────────────────────────────────────────────
const sidePanelPorts: Set<chrome.runtime.Port> = new Set();

chrome.runtime.onConnect.addListener((port) => {
  if (port.name === "sidepanel") {
    console.log("[veridict:bg] Side panel connected");
    sidePanelPorts.add(port);
    port.onDisconnect.addListener(() => {
      console.log("[veridict:bg] Side panel disconnected");
      sidePanelPorts.delete(port);
      if (sidePanelPorts.size === 0) {
        currentAbortController?.abort();
        currentAbortController = null;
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

// ── Message handling ────────────────────────────────────────────────────────
chrome.runtime.onMessage.addListener((message, _sender, _sendResponse) => {
  console.log("[veridict:bg] Received message:", message.type);

  if (message.type === "ARTICLE_EXTRACTED") {
    const content = message.payload as NormalizedContent;
    console.log("[veridict:bg] Article extracted:", content.wordCount, "words");
    sendToSidePanel({ type: "ARTICLE_EXTRACTED", payload: content });
    startAnalysis(content);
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

  console.log("[veridict:bg] Starting SSE connection to backend");

  currentAbortController?.abort();
  currentAbortController = new AbortController();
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
        console.log("[veridict:bg] SSE stream complete");
        currentAbortController = null;
      },
    },
    signal
  );
}
