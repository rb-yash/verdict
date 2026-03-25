// Tests the buildSegments empty-chunk branch when rawText has consecutive double-newlines.
// This is reached when readability returns textContent with \n\n\n\n (e.g. multiple blank lines).
import { vi } from "vitest";

// Mock readability to return textContent containing empty chunks (double double-newlines)
vi.mock("@mozilla/readability", () => ({
  Readability: class {
    parse() {
      // Produce a rawText with empty chunks when split on "\n\n"
      // E.g. "para1\n\n\n\npara2" splits into ["para1", "", "para2"]
      const para = "word ".repeat(30);
      const textContent = `${para}\n\n\n\n${para}\n\n${para}\n\n\n\n${para}\n\n${para}\n\n${para}\n\n${para}`;
      return {
        textContent,
        title: "Article With Empty Chunks",
        siteName: "",
      };
    }
  },
}));

import { describe, it, expect } from "vitest";
import { JSDOM } from "jsdom";
import { extractArticle } from "../../content/extractor";

describe("buildSegments — empty chunk branch coverage", () => {
  it("skips empty chunks in rawText split on double-newlines", async () => {
    const html = `<!DOCTYPE html><html lang="en"><head><title>Test</title></head><body>
      <p>placeholder</p>
    </body></html>`;
    const dom = new JSDOM(html, { url: "https://example.com/" });
    const result = await extractArticle(dom.window.document, "https://example.com/");
    expect(result).not.toBeNull();
    expect(result?.extractionMethod).toBe("readability");
    // All segments should have positive charLength (empty chunks skipped)
    expect(result?.segments.every((s) => s.charLength > 0)).toBe(true);
    expect(result?.segments.every((s) => s.text.trim().length > 0)).toBe(true);
    // Verify charOffset + charLength maps correctly to rawText
    const raw = result?.rawText ?? "";
    for (const seg of result?.segments ?? []) {
      expect(raw.substring(seg.charOffset, seg.charOffset + seg.charLength)).toBe(seg.text);
    }
  });
});
