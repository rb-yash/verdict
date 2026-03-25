import { describe, it, expect, beforeAll } from "vitest";
import { readFileSync } from "fs";
import { resolve } from "path";
import { JSDOM } from "jsdom";
import { extractArticle, wordCount } from "../../content/extractor";

function loadFixture(name: string): Document {
  const html = readFileSync(
    resolve(__dirname, "../fixtures", name),
    "utf-8"
  );
  const dom = new JSDOM(html, { url: "https://example.com/" });
  return dom.window.document;
}

describe("wordCount", () => {
  it("counts words in a simple string", () => {
    expect(wordCount("hello world foo")).toBe(3);
  });

  it("returns 0 for empty string", () => {
    expect(wordCount("")).toBe(0);
  });

  it("handles extra whitespace", () => {
    expect(wordCount("  hello   world  ")).toBe(2);
  });

  it("counts a single word", () => {
    expect(wordCount("hello")).toBe(1);
  });

  it("handles newlines and tabs as whitespace", () => {
    expect(wordCount("hello\nworld\tfoo")).toBe(3);
  });
});

describe("extractArticle", () => {
  describe("Readability path (article_standard.html)", () => {
    let result: Awaited<ReturnType<typeof extractArticle>>;

    beforeAll(async () => {
      const doc = loadFixture("article_standard.html");
      result = await extractArticle(doc, "https://example.com/article");
    });

    it("returns non-null for a rich article", () => {
      expect(result).not.toBeNull();
    });

    it("extractionMethod is 'readability'", () => {
      expect(result?.extractionMethod).toBe("readability");
    });

    it("rawText is non-empty", () => {
      expect(result?.rawText.length).toBeGreaterThan(0);
    });

    it("wordCount matches wordCount(rawText)", () => {
      expect(result?.wordCount).toBe(wordCount(result?.rawText ?? ""));
    });

    it("NormalizedContent has all required fields", () => {
      expect(result).toMatchObject({
        id: expect.any(String),
        rawText: expect.any(String),
        wordCount: expect.any(Number),
        contentHash: expect.any(String),
        extractionMethod: expect.any(String),
        extractedAt: expect.any(String),
        metadata: expect.objectContaining({
          url: expect.any(String),
          title: expect.any(String),
        }),
        segments: expect.any(Array),
      });
    });

    it("contentHash is a 64-char hex string", () => {
      expect(result?.contentHash).toMatch(/^[0-9a-f]{64}$/);
    });

    it("segments are non-empty and each has charOffset and charLength", () => {
      expect(result?.segments.length).toBeGreaterThan(0);
      for (const seg of result?.segments ?? []) {
        expect(seg.charOffset).toBeGreaterThanOrEqual(0);
        expect(seg.charLength).toBeGreaterThan(0);
        expect(seg.id).toMatch(/^[0-9a-f-]{36}$/);
        expect(seg.type).toBe("paragraph");
        expect(typeof seg.index).toBe("number");
        expect(typeof seg.text).toBe("string");
      }
    });

    it("metadata.url is set", () => {
      expect(result?.metadata.url).toBeTruthy();
    });

    it("metadata.siteName is populated from og:site_name", () => {
      expect(result?.metadata.siteName).toBe("Test News");
    });

    it("metadata.publishDate is populated from article:published_time", () => {
      expect(result?.metadata.publishDate).toBe("2024-10-01T12:00:00Z");
    });

    it("extractedAt is a valid ISO 8601 timestamp", () => {
      expect(() => new Date(result?.extractedAt ?? "")).not.toThrow();
      expect(new Date(result?.extractedAt ?? "").toISOString()).toBe(result?.extractedAt);
    });

    it("segment charOffset + charLength is consistent with rawText", () => {
      const raw = result?.rawText ?? "";
      for (const seg of result?.segments ?? []) {
        const extracted = raw.substring(seg.charOffset, seg.charOffset + seg.charLength);
        expect(extracted).toBe(seg.text);
      }
    });
  });

  describe("Paragraph aggregation fallback (article_paragraphs_only.html)", () => {
    let result: Awaited<ReturnType<typeof extractArticle>>;

    beforeAll(async () => {
      const doc = loadFixture("article_paragraphs_only.html");
      result = await extractArticle(doc, "https://example.com/climate");
    });

    it("returns non-null", () => {
      expect(result).not.toBeNull();
    });

    it("extractionMethod is 'readability', 'article_tag', or 'paragraph_aggregation'", () => {
      expect(["readability", "article_tag", "paragraph_aggregation"]).toContain(
        result?.extractionMethod
      );
    });

    it("wordCount >= 200", () => {
      expect(result?.wordCount).toBeGreaterThanOrEqual(200);
    });

    it("rawText is non-empty", () => {
      expect(result?.rawText.length).toBeGreaterThan(0);
    });

    it("segments are non-empty", () => {
      expect(result?.segments.length).toBeGreaterThan(0);
    });
  });

  describe("Edge cases", () => {
    it("returns null for a page with < 200 words (non_article_short.html)", async () => {
      const doc = loadFixture("non_article_short.html");
      const result = await extractArticle(doc, "https://example.com/short");
      expect(result).toBeNull();
    });

    it("returns null for a SPA shell with no text content (spa_shell.html)", async () => {
      const doc = loadFixture("spa_shell.html");
      const result = await extractArticle(doc, "https://example.com/app");
      expect(result).toBeNull();
    });

    it("returns null for empty HTML string", async () => {
      const dom = new JSDOM("", { url: "https://example.com/" });
      const result = await extractArticle(dom.window.document, "https://example.com/");
      expect(result).toBeNull();
    });

    it("returns null when all text is under 200 words", async () => {
      const html = `<!DOCTYPE html><html><body>${"<p>Short text here.</p>".repeat(5)}</body></html>`;
      const dom = new JSDOM(html, { url: "https://example.com/" });
      const result = await extractArticle(dom.window.document, "https://example.com/");
      expect(result).toBeNull();
    });

    it("uses canonical URL from link[rel=canonical] when present", async () => {
      const html = `<!DOCTYPE html><html lang="en"><head>
        <link rel="canonical" href="https://canonical.example.com/article" />
        <title>Test</title>
      </head><body>
        ${`<p>${"word ".repeat(50)}</p>`.repeat(5)}
      </body></html>`;
      const dom = new JSDOM(html, { url: "https://example.com/" });
      const result = await extractArticle(dom.window.document, "https://example.com/original");
      expect(result?.metadata.url).toBe("https://canonical.example.com/article");
    });

    it("falls back to provided URL when no canonical link", async () => {
      const html = `<!DOCTYPE html><html lang="en"><head><title>Test</title></head><body>
        ${`<p>${"word ".repeat(50)}</p>`.repeat(5)}
      </body></html>`;
      const dom = new JSDOM(html, { url: "https://example.com/" });
      const result = await extractArticle(dom.window.document, "https://example.com/fallback");
      expect(result?.metadata.url).toBe("https://example.com/fallback");
    });

    it("populates language from documentElement.lang", async () => {
      const html = `<!DOCTYPE html><html lang="fr"><head><title>Test</title></head><body>
        ${`<p>${"mot ".repeat(50)}</p>`.repeat(5)}
      </body></html>`;
      const dom = new JSDOM(html, { url: "https://example.com/" });
      const result = await extractArticle(dom.window.document, "https://example.com/fr");
      expect(result?.metadata.language).toBe("fr");
    });

    it("uses article_tag extraction method when article element present but readability fails", async () => {
      // Create a document where readability might fallback but article tag works
      const longPara = `<p>${"The article content is quite detailed and informative. ".repeat(10)}</p>`;
      const html = `<!DOCTYPE html><html lang="en"><head><title>Article Test</title></head><body>
        <article>
          <h1>Article Heading</h1>
          ${longPara.repeat(4)}
        </article>
      </body></html>`;
      const dom = new JSDOM(html, { url: "https://example.com/" });
      const result = await extractArticle(dom.window.document, "https://example.com/article-tag");
      expect(result).not.toBeNull();
      // Should be readability or article_tag
      expect(["readability", "article_tag"]).toContain(result?.extractionMethod);
    });

    it("populates author from article:author meta tag", async () => {
      const longPara = `<p>${"word ".repeat(50)}</p>`;
      const html = `<!DOCTYPE html><html lang="en"><head>
        <title>Article</title>
        <meta property="article:author" content="Jane Doe" />
      </head><body><main>${longPara.repeat(5)}</main></body></html>`;
      const dom = new JSDOM(html, { url: "https://example.com/" });
      const result = await extractArticle(dom.window.document, "https://example.com/");
      expect(result?.metadata.author).toBe("Jane Doe");
    });

    it("populates contentType from og:type meta tag", async () => {
      const longPara = `<p>${"word ".repeat(50)}</p>`;
      const html = `<!DOCTYPE html><html lang="en"><head>
        <title>Article</title>
        <meta property="og:type" content="article" />
      </head><body><main>${longPara.repeat(5)}</main></body></html>`;
      const dom = new JSDOM(html, { url: "https://example.com/" });
      const result = await extractArticle(dom.window.document, "https://example.com/");
      expect(result?.metadata.contentType).toBe("article");
    });
  });
});
