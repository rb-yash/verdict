import { extractArticle } from "./extractor";

(async () => {
  if ((window as any).__veridict_injected) {
    console.log("[veridict:content] Already injected, skipping");
    return;
  }
  (window as any).__veridict_injected = true;

  console.log("[veridict:content] Content script running on", window.location.href);

  await waitForContent();

  try {
    const result = await extractArticle(document, window.location.href);
    if (result) {
      console.log("[veridict:content] Extracted:", result.wordCount, "words, method:", result.extractionMethod);
      chrome.runtime.sendMessage({ type: "ARTICLE_EXTRACTED", payload: result });
    } else {
      console.log("[veridict:content] Extraction returned null (not an article or < 200 words)");
      chrome.runtime.sendMessage({
        type: "EXTRACTION_FAILED",
        payload: { url: window.location.href, reason: "Could not extract article content. The page may be too short or not an article." },
      });
    }
  } catch (err) {
    console.error("[veridict:content] Extraction error:", err);
    chrome.runtime.sendMessage({
      type: "EXTRACTION_FAILED",
      payload: { url: window.location.href, reason: `Extraction error: ${err instanceof Error ? err.message : String(err)}` },
    });
  }
})();

// ======================== Private helper methods ========================

async function waitForContent(maxWait = 3000): Promise<void> {
  if (document.readyState === "complete") return;
  await new Promise<void>((resolve) => {
    const handler = () => { resolve(); document.removeEventListener("DOMContentLoaded", handler); };
    document.addEventListener("DOMContentLoaded", handler);
    setTimeout(resolve, maxWait);
  });
  // Extra delay for SPA content to render
  await new Promise(r => setTimeout(r, 500));
}
