HIGH_TRUST_DOMAINS = {
    "reuters.com", "apnews.com", "bbc.com", "nytimes.com",
    "washingtonpost.com", "theguardian.com", "nature.com",
    "science.org", "nejm.org", "who.int", "cdc.gov",
    "snopes.com", "politifact.com", "factcheck.org",
}

MEDIUM_TRUST_DOMAINS = {
    "wikipedia.org", "britannica.com", "bloomberg.com",
    "economist.com", "ft.com", "wsj.com",
}


def extract_domain(url: str) -> str:
    """Extract domain from URL. e.g. https://www.reuters.com/... -> reuters.com"""
    from urllib.parse import urlparse
    parsed = urlparse(url)
    host = parsed.netloc or parsed.path
    # Strip www. prefix
    return host.removeprefix("www.")


def get_trust_score(domain_or_url: str) -> float:
    """Return trust score 0.0–1.0 for a domain or URL."""
    # Handle both bare domains and full URLs
    domain = domain_or_url if "://" not in domain_or_url else extract_domain(domain_or_url)
    domain = domain.removeprefix("www.")
    if domain in HIGH_TRUST_DOMAINS:
        return 1.0
    if domain in MEDIUM_TRUST_DOMAINS:
        return 0.7
    if domain.endswith(".gov") or domain.endswith(".edu"):
        return 0.85
    return 0.4
