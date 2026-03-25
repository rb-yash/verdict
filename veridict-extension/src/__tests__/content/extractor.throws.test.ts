// Tests the catch branch in tryReadability when Readability throws.
import { vi } from "vitest";

vi.mock("@mozilla/readability", () => ({
  Readability: class {
    parse() {
      throw new Error("Readability parse error");
    }
  },
}));

import { describe, it, expect } from "vitest";
import { JSDOM } from "jsdom";
import { extractArticle } from "../../content/extractor";

describe("extractArticle — readability throws", () => {
  it("falls through to article_tag when readability throws", async () => {
    const longPara = `<p>${"Detailed article content with specific information and research findings. ".repeat(5)}</p>`;
    const html = `<!DOCTYPE html><html lang="en"><head><title>Test</title></head><body>
      <article>
        <h1>Article Title</h1>
        ${longPara.repeat(6)}
      </article>
    </body></html>`;
    const dom = new JSDOM(html, { url: "https://example.com/" });
    const result = await extractArticle(dom.window.document, "https://example.com/");
    // Readability throws → tryReadability returns null → falls to article_tag
    expect(result).not.toBeNull();
    expect(result?.extractionMethod).toBe("article_tag");
  });

  it("falls through to paragraph_aggregation when readability throws and no article tag", async () => {
    const longPara = `<p>${"Detailed paragraph content with specific information and research findings. ".repeat(5)}</p>`;
    const html = `<!DOCTYPE html><html lang="en"><head><title>Test</title></head><body>
      <main>${longPara.repeat(6)}</main>
    </body></html>`;
    const dom = new JSDOM(html, { url: "https://example.com/" });
    const result = await extractArticle(dom.window.document, "https://example.com/");
    expect(result).not.toBeNull();
    expect(result?.extractionMethod).toBe("paragraph_aggregation");
  });

  it("returns null when readability throws and no extractable content", async () => {
    const html = `<!DOCTYPE html><html lang="en"><head><title>Empty</title></head><body>
      <nav><p>nav only content here.</p></nav>
    </body></html>`;
    const dom = new JSDOM(html, { url: "https://example.com/" });
    const result = await extractArticle(dom.window.document, "https://example.com/");
    expect(result).toBeNull();
  });
});
