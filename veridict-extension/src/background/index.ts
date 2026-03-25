import { getEnabledState } from "@/shared/utils/storage";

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

// Relay messages from content script to side panel
chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  if (message.type === "ARTICLE_EXTRACTED") {
    // Forward to side panel
    chrome.runtime.sendMessage({ type: "ARTICLE_EXTRACTED", payload: message.payload }).catch(() => {
      // Side panel may not be open yet — ignore
    });
  }
  return false;
});
