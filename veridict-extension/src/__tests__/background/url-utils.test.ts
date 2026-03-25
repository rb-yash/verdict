import { describe, it, expect } from "vitest";
import { extractDomain, isArticlePage } from "@/shared/utils/url";

describe("extractDomain", () => {
  it("strips www", () => {
    expect(extractDomain("https://www.reuters.com/article")).toBe("reuters.com");
  });

  it("handles no www", () => {
    expect(extractDomain("https://apnews.com/article")).toBe("apnews.com");
  });

  it("handles invalid url", () => {
    expect(extractDomain("not-a-url")).toBe("not-a-url");
  });
});

describe("isArticlePage", () => {
  it("returns false for chrome extension", () => {
    expect(isArticlePage("chrome-extension://abc/popup.html")).toBe(false);
  });

  it("returns false for about:blank", () => {
    expect(isArticlePage("about:blank")).toBe(false);
  });

  it("returns true for news article", () => {
    expect(isArticlePage("https://reuters.com/article/economics")).toBe(true);
  });

  it("returns false for login page", () => {
    expect(isArticlePage("https://example.com/login")).toBe(false);
  });
});
