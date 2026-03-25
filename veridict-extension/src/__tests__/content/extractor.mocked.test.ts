// This file tests extraction paths that require readability to fail.
// vi.mock must be at the top level to be properly hoisted.
import { vi } from "vitest";

vi.mock("@mozilla/readability", () => ({
  Readability: class {
    parse() {
      return null;
    }
  },
}));

import { describe, it, expect } from "vitest";
import { JSDOM } from "jsdom";
import { extractArticle } from "../../content/extractor";

describe("extractArticle — paragraph_aggregation tier (readability mocked to null)", () => {
  it("uses paragraph_aggregation when readability returns null and no article tag", async () => {
    const longPara = `<p>${"This is a detailed paragraph about a scientific discovery with many specific findings. ".repeat(4)}</p>`;
    const navPara = `<p>${"This nav text should be excluded from content. ".repeat(4)}</p>`;
    const footerPara = `<p>${"This footer text should be excluded from content. ".repeat(4)}</p>`;
    const asidePara = `<p>${"This aside text should be excluded from content. ".repeat(4)}</p>`;
    const headerPara = `<p>${"This header text should be excluded from content. ".repeat(4)}</p>`;
    const shortPara = `<p>Short.</p>`;
    const html = `<!DOCTYPE html><html lang="en"><head><title>Science Article</title></head><body>
      <nav>${navPara}</nav>
      <header>${headerPara}</header>
      <aside>${asidePara}</aside>
      <main>
        ${shortPara}
        ${longPara.repeat(6)}
      </main>
      <footer>${footerPara}</footer>
    </body></html>`;
    const dom = new JSDOM(html, { url: "https://example.com/" });
    const result = await extractArticle(dom.window.document, "https://example.com/science");
    expect(result).not.toBeNull();
    expect(result?.extractionMethod).toBe("paragraph_aggregation");
    expect(result?.wordCount).toBeGreaterThanOrEqual(200);
  });

  it("excludes paragraphs nested inside nav/footer/aside/header ancestors", async () => {
    const longPara = `<p>${"Detailed content in the main body of the page with specific information. ".repeat(4)}</p>`;
    const skipPara = `<p>${"Content that is inside a skipped parent element nav footer aside header. ".repeat(4)}</p>`;
    const html = `<!DOCTYPE html><html lang="en"><head><title>Test</title></head><body>
      <nav><div>${skipPara}</div></nav>
      <footer><section>${skipPara}</section></footer>
      <aside>${skipPara}</aside>
      <header><div>${skipPara}</div></header>
      <main>${longPara.repeat(6)}</main>
    </body></html>`;
    const dom = new JSDOM(html, { url: "https://example.com/" });
    const result = await extractArticle(dom.window.document, "https://example.com/");
    expect(result).not.toBeNull();
    expect(result?.extractionMethod).toBe("paragraph_aggregation");
    expect(result?.rawText).not.toContain("Content that is inside a skipped parent element");
  });

  it("skips short paragraphs with fewer than 40 characters", async () => {
    const shortPara = `<p>Short text.</p>`;
    const longPara = `<p>${"Substantive paragraph content with many words and specific information about the topic. ".repeat(4)}</p>`;
    const html = `<!DOCTYPE html><html lang="en"><head><title>Mixed</title></head><body>
      <main>
        ${shortPara.repeat(10)}
        ${longPara.repeat(6)}
      </main>
    </body></html>`;
    const dom = new JSDOM(html, { url: "https://example.com/" });
    const result = await extractArticle(dom.window.document, "https://example.com/");
    expect(result).not.toBeNull();
    expect(result?.extractionMethod).toBe("paragraph_aggregation");
    // Short paragraphs should not appear in rawText
    expect(result?.rawText).not.toContain("Short text.");
  });

  it("returns null when all paragraphs are in skipped parent elements", async () => {
    const skipPara = `<p>${"Content in nav that should be completely excluded from paragraph aggregation. ".repeat(8)}</p>`;
    const html = `<!DOCTYPE html><html lang="en"><head><title>Nav Only</title></head><body>
      <nav>${skipPara.repeat(5)}</nav>
      <footer>${skipPara.repeat(5)}</footer>
    </body></html>`;
    const dom = new JSDOM(html, { url: "https://example.com/" });
    const result = await extractArticle(dom.window.document, "https://example.com/");
    expect(result).toBeNull();
  });

  it("uses h1 text as title in paragraph_aggregation path", async () => {
    const longPara = `<p>${"This is substantive article content that covers many different aspects of the topic. ".repeat(4)}</p>`;
    const html = `<!DOCTYPE html><html lang="en"><head><title>Fallback Title</title></head><body>
      <main>
        <h1>The Real Article Title</h1>
        ${longPara.repeat(6)}
      </main>
    </body></html>`;
    const dom = new JSDOM(html, { url: "https://example.com/" });
    const result = await extractArticle(dom.window.document, "https://example.com/");
    expect(result).not.toBeNull();
    expect(result?.metadata.title).toBe("The Real Article Title");
  });

  it("falls back to doc.title when no h1 element present in paragraph_aggregation path", async () => {
    const longPara = `<p>${"This is substantive article content that covers many different aspects of the topic. ".repeat(4)}</p>`;
    const html = `<!DOCTYPE html><html lang="en"><head><title>Document Title From Head Tag</title></head><body>
      <main>${longPara.repeat(6)}</main>
    </body></html>`;
    const dom = new JSDOM(html, { url: "https://example.com/" });
    const result = await extractArticle(dom.window.document, "https://example.com/");
    expect(result).not.toBeNull();
    expect(result?.metadata.title).toBe("Document Title From Head Tag");
  });
});

describe("extractArticle — article_tag tier (readability mocked to null)", () => {
  it("uses article_tag when article element has enough words", async () => {
    const longPara = `<p>${"This is detailed article content with multiple sentences and specific information. ".repeat(5)}</p>`;
    const html = `<!DOCTYPE html><html lang="en"><head><title>Article Tag Test</title></head><body>
      <article>
        <h1>Main Article Heading</h1>
        ${longPara.repeat(5)}
      </article>
    </body></html>`;
    const dom = new JSDOM(html, { url: "https://example.com/" });
    const result = await extractArticle(dom.window.document, "https://example.com/");
    expect(result).not.toBeNull();
    expect(result?.extractionMethod).toBe("article_tag");
    expect(result?.wordCount).toBeGreaterThan(100);
  });

  it("picks the longest article element when multiple exist", async () => {
    const shortArticle = `<article><p>Short article with a few words.</p></article>`;
    const longPara = `<p>${"Long article content with many words covering the topic in detail. ".repeat(5)}</p>`;
    const longArticle = `<article>${longPara.repeat(5)}</article>`;
    const html = `<!DOCTYPE html><html lang="en"><head><title>Multi Article</title></head><body>
      ${shortArticle}
      ${longArticle}
    </body></html>`;
    const dom = new JSDOM(html, { url: "https://example.com/" });
    const result = await extractArticle(dom.window.document, "https://example.com/");
    expect(result).not.toBeNull();
    expect(result?.extractionMethod).toBe("article_tag");
    expect(result?.wordCount).toBeGreaterThan(100);
  });

  it("keeps the first article when it is longer than subsequent articles", async () => {
    const longPara = `<p>${"Long article content covering the main research topic with substantial detail. ".repeat(6)}</p>`;
    const shortArticle = `<article><p>Short second article with just a few words of content.</p></article>`;
    const longArticle = `<article>${longPara.repeat(5)}</article>`;
    const html = `<!DOCTYPE html><html lang="en"><head><title>Multi Article First Longer</title></head><body>
      ${longArticle}
      ${shortArticle}
    </body></html>`;
    const dom = new JSDOM(html, { url: "https://example.com/" });
    const result = await extractArticle(dom.window.document, "https://example.com/");
    expect(result).not.toBeNull();
    expect(result?.extractionMethod).toBe("article_tag");
    expect(result?.wordCount).toBeGreaterThan(100);
  });

  it("falls through to paragraph_aggregation when article element has fewer than 100 words", async () => {
    const longPara = `<p>${"Detailed paragraph content in the main body with specific information. ".repeat(5)}</p>`;
    const html = `<!DOCTYPE html><html lang="en"><head><title>Short Article</title></head><body>
      <article><p>Just a few words here. Not enough content for extraction.</p></article>
      <main>${longPara.repeat(5)}</main>
    </body></html>`;
    const dom = new JSDOM(html, { url: "https://example.com/" });
    const result = await extractArticle(dom.window.document, "https://example.com/");
    // article_tag returns null (< 100 words), falls through to paragraph_aggregation
    expect(result?.extractionMethod).toBe("paragraph_aggregation");
  });

  it("uses h1 title in article_tag path", async () => {
    const longPara = `<p>${"This is detailed article content with multiple sentences and specific information about the research topic. ".repeat(5)}</p>`;
    const html = `<!DOCTYPE html><html lang="en"><head><title>Doc Title</title></head><body>
      <article>
        <h1>Article H1 Title</h1>
        ${longPara.repeat(6)}
      </article>
    </body></html>`;
    const dom = new JSDOM(html, { url: "https://example.com/" });
    const result = await extractArticle(dom.window.document, "https://example.com/");
    expect(result?.extractionMethod).toBe("article_tag");
    expect(result?.metadata.title).toBe("Article H1 Title");
  });

  it("falls back to doc.title when no h1 in article_tag path", async () => {
    const longPara = `<p>${"This is detailed article content with multiple sentences and specific information about the research topic. ".repeat(5)}</p>`;
    const html = `<!DOCTYPE html><html lang="en"><head><title>Document Title No H1</title></head><body>
      <article>
        ${longPara.repeat(6)}
      </article>
    </body></html>`;
    const dom = new JSDOM(html, { url: "https://example.com/" });
    const result = await extractArticle(dom.window.document, "https://example.com/");
    expect(result?.extractionMethod).toBe("article_tag");
    expect(result?.metadata.title).toBe("Document Title No H1");
  });

  it("uses og:title when raw.title is empty (paragraph_aggregation with no h1 and og:title set)", async () => {
    const longPara = `<p>${"This is substantive article content that covers many different aspects of the topic. ".repeat(4)}</p>`;
    const html = `<!DOCTYPE html><html lang="en"><head>
      <title></title>
      <meta property="og:title" content="OG Title Value" />
    </head><body>
      <main>${longPara.repeat(6)}</main>
    </body></html>`;
    const dom = new JSDOM(html, { url: "https://example.com/" });
    const result = await extractArticle(dom.window.document, "https://example.com/");
    expect(result).not.toBeNull();
    // raw.title from paragraph_aggregation comes from h1 or doc.title (empty)
    // so it falls to og:title
    expect(result?.metadata.title).toBe("OG Title Value");
  });

  it("metadata.language is undefined when lang attribute is empty", async () => {
    const longPara = `<p>${"This is substantive article content that covers many different aspects of the topic. ".repeat(4)}</p>`;
    const html = `<!DOCTYPE html><html lang=""><head><title>Test</title></head><body>
      <main>${longPara.repeat(6)}</main>
    </body></html>`;
    const dom = new JSDOM(html, { url: "https://example.com/" });
    const result = await extractArticle(dom.window.document, "https://example.com/");
    expect(result).not.toBeNull();
    expect(result?.metadata.language).toBeUndefined();
  });

  it("title falls to empty string when raw.title, og:title, and doc.title are all empty", async () => {
    const longPara = `<p>${"This is substantive article content that covers many different aspects of the topic. ".repeat(4)}</p>`;
    // No h1, no og:title, empty <title>
    const html = `<!DOCTYPE html><html lang="en"><head><title></title></head><body>
      <main>${longPara.repeat(6)}</main>
    </body></html>`;
    const dom = new JSDOM(html, { url: "https://example.com/" });
    const result = await extractArticle(dom.window.document, "https://example.com/");
    expect(result).not.toBeNull();
    expect(result?.metadata.title).toBe("");
  });
});

describe("buildSegments — empty chunk handling", () => {
  it("handles rawText that produces empty chunks when split on double-newline", async () => {
    const longPara = `<p>${"Word-filled paragraph content that is quite long. ".repeat(5)}</p>`;
    const html = `<!DOCTYPE html><html lang="en"><head><title>Test</title></head><body>
      <main>${longPara.repeat(6)}</main>
    </body></html>`;
    const dom = new JSDOM(html, { url: "https://example.com/" });
    const result = await extractArticle(dom.window.document, "https://example.com/");
    expect(result).not.toBeNull();
    // All segments should have positive charLength
    expect(result?.segments.every((s) => s.charLength > 0)).toBe(true);
    // Segment charOffset + charLength must map back to the correct text in rawText
    const raw = result?.rawText ?? "";
    for (const seg of result?.segments ?? []) {
      expect(raw.substring(seg.charOffset, seg.charOffset + seg.charLength)).toBe(seg.text);
    }
  });
});
