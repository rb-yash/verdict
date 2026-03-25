export function extractDomain(url: string): string {
  try {
    return new URL(url).hostname.replace(/^www\./, "");
  } catch {
    return url;
  }
}

export function isArticlePage(url: string): boolean {
  // Exclude obvious non-article pages
  const EXCLUDED_PATTERNS = [
    /^chrome(-extension)?:\/\//,
    /^about:/,
    /^file:/,
    /\/(search|login|signup|register|checkout|cart)\b/i,
  ];
  return !EXCLUDED_PATTERNS.some((p) => p.test(url));
}
