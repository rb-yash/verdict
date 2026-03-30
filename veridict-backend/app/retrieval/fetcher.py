import asyncio
import httpx
from readability import Document

_fetch_semaphore = asyncio.Semaphore(10)
_page_cache: dict[str, str | None] = {}


async def fetch_source_text(url: str, *, timeout: int = 10,
                             page_cache: dict[str, str | None] | None = None) -> str | None:
    """Fetch full page text. Respects semaphore and per-run page cache."""
    cache = page_cache if page_cache is not None else _page_cache
    if url in cache:
        return cache[url]

    if not url.startswith(("http://", "https://")):
        cache[url] = None
        return None

    async with _fetch_semaphore:
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                response = await client.get(url, follow_redirects=True)
                response.raise_for_status()
            doc = Document(response.text)
            text = doc.summary(html_partial=False)[:3000]
            cache[url] = text
            return text
        except Exception:
            cache[url] = None
            return None
