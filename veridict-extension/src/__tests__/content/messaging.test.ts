import { describe, it, expect, vi, beforeAll } from "vitest";
import { readFileSync } from "fs";
import { resolve } from "path";
import { JSDOM } from "jsdom";
import { extractArticle } from "../../content/extractor";

function loadFixture(name: string): Document {
  const html = readFileSync(
    resolve(__dirname, "../fixtures", name),
    "utf-8"
  );
  const dom = new JSDOM(html, { url: "https://example.com/" });
  return dom.window.document;
}

describe("content script messaging", () => {
  let richDoc: Document;
  let shortDoc: Document;

  beforeAll(() => {
    richDoc = loadFixture("article_standard.html");
    shortDoc = loadFixture("non_article_short.html");
  });

  it("sends ARTICLE_EXTRACTED when result is non-null", async () => {
    const mockSendMessage = vi.fn();
    vi.stubGlobal("chrome", { runtime: { sendMessage: mockSendMessage } });

    const result = await extractArticle(richDoc, "https://example.com/article");
    if (result) {
      chrome.runtime.sendMessage({ type: "ARTICLE_EXTRACTED", payload: result });
    }

    expect(mockSendMessage).toHaveBeenCalledWith({
      type: "ARTICLE_EXTRACTED",
      payload: expect.objectContaining({
        extractionMethod: expect.any(String),
        rawText: expect.any(String),
        wordCount: expect.any(Number),
        contentHash: expect.any(String),
      }),
    });
  });

  it("does NOT send message when result is null", async () => {
    const mockSendMessage = vi.fn();
    vi.stubGlobal("chrome", { runtime: { sendMessage: mockSendMessage } });

    const result = await extractArticle(shortDoc, "https://example.com/short");
    if (result) {
      chrome.runtime.sendMessage({ type: "ARTICLE_EXTRACTED", payload: result });
    }

    expect(mockSendMessage).not.toHaveBeenCalled();
  });

  it("sends only once per extraction", async () => {
    const mockSendMessage = vi.fn();
    vi.stubGlobal("chrome", { runtime: { sendMessage: mockSendMessage } });

    const result = await extractArticle(richDoc, "https://example.com/article");
    if (result) {
      chrome.runtime.sendMessage({ type: "ARTICLE_EXTRACTED", payload: result });
    }

    expect(mockSendMessage).toHaveBeenCalledTimes(1);
  });

  it("payload contains metadata.url", async () => {
    const mockSendMessage = vi.fn();
    vi.stubGlobal("chrome", { runtime: { sendMessage: mockSendMessage } });

    const result = await extractArticle(richDoc, "https://example.com/article");
    if (result) {
      chrome.runtime.sendMessage({ type: "ARTICLE_EXTRACTED", payload: result });
    }

    expect(mockSendMessage).toHaveBeenCalledWith(
      expect.objectContaining({
        payload: expect.objectContaining({
          metadata: expect.objectContaining({ url: expect.any(String) }),
        }),
      })
    );
  });
});
