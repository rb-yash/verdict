import { extractArticle } from "./extractor";

(async () => {
  const result = await extractArticle(document, window.location.href);
  if (result) {
    chrome.runtime.sendMessage({ type: "ARTICLE_EXTRACTED", payload: result });
  }
})();
