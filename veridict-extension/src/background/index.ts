import { getEnabledState, getOpenAIKey } from "@/shared/utils/storage";
import { openSSEConnection } from "./api-client";
import type { NormalizedContent } from "@/types";

console.log("Veridict SW started");

// Inject content script when side panel opens
// eslint-disable-next-line @typescript-eslint/no-explicit-any
(chrome.sidePanel as any).onOpen?.addListener(async ({ tabId }: { tabId: number }) => {
  if (tabId == null) return;
  const enabled = await getEnabledState();
  if (!enabled) return;

  try {
    await chrome.scripting.executeScript({
      target: { tabId },
      files: ["content.js"],
    });
  } catch (err) {
    console.error("Failed to inject content script", err);
  }
});

// Handle messages from content script and side panel
chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  if (message.type === "ARTICLE_EXTRACTED") {
    const content = message.payload as NormalizedContent;

    // Forward to side panel so it shows "extracting" state
    chrome.runtime.sendMessage({
      type: "ARTICLE_EXTRACTED",
      payload: content,
    }).catch(() => {});

    // Start the analysis pipeline
    startAnalysis(content);
  }

  if (message.type === "RETRY_ANALYSIS") {
    // Side panel requested a retry — re-inject content script on active tab
    chrome.tabs.query({ active: true, currentWindow: true }, (tabs) => {
      const tabId = tabs[0]?.id;
      if (tabId) {
        chrome.scripting.executeScript({
          target: { tabId },
          files: ["content.js"],
        }).catch(console.error);
      }
    });
  }

  return false;
});

// Also inject content script when user clicks the extension icon (activates tab)
chrome.action.onClicked.addListener(async (tab) => {
  if (!tab.id) return;
  const enabled = await getEnabledState();
  if (!enabled) return;

  try {
    await chrome.scripting.executeScript({
      target: { tabId: tab.id },
      files: ["content.js"],
    });
  } catch (err) {
    console.error("Failed to inject content script", err);
  }
});

// ======================== Private helper methods ========================

async function startAnalysis(content: NormalizedContent) {
  const openaiKey = await getOpenAIKey();
  if (!openaiKey) {
    chrome.runtime.sendMessage({
      type: "ANALYSIS_EVENT",
      payload: {
        event: "analysis.failed",
        data: {
          code: "NO_API_KEY",
          message: "No OpenAI API key set. Right-click the Veridict icon → Options to add your key.",
          retryable: false,
        },
      },
    }).catch(() => {});
    return;
  }

  await openSSEConnection(
    {
      url: content.metadata.url,
      content,
    },
    {
      onEvent: (event) => {
        const data = event.data ? JSON.parse(event.data) : {};
        chrome.runtime.sendMessage({
          type: "ANALYSIS_EVENT",
          payload: {
            event: event.event ?? "unknown",
            data,
          },
        }).catch(() => {});
      },
      onError: (error) => {
        chrome.runtime.sendMessage({
          type: "ANALYSIS_EVENT",
          payload: {
            event: "analysis.failed",
            data: {
              code: "CONNECTION_ERROR",
              message: error.message,
              retryable: true,
            },
          },
        }).catch(() => {});
      },
      onDone: () => {
        console.log("Analysis stream complete");
      },
    }
  );
}
