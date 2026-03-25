import httpx
from urllib.parse import urlparse

from app.retrieval.protocol import SearchResult
from app.retrieval.exceptions import SearchProviderError


def _extract_domain(url: str) -> str:
    parsed = urlparse(url)
    host = parsed.netloc or parsed.path
    return host.removeprefix("www.")


class BraveSearchProvider:
    def __init__(self, api_key: str):
        self._api_key = api_key

    async def search(
        self,
        query: str,
        *,
        num_results: int = 5,
        date_restrict: str | None = None,
    ) -> list[SearchResult]:
        params: dict = {"q": query, "count": num_results}
        if date_restrict:
            params["freshness"] = date_restrict

        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    "https://api.search.brave.com/res/v1/web/search",
                    headers={
                        "Accept": "application/json",
                        "X-Subscription-Token": self._api_key,
                    },
                    params=params,
                )
                response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            raise SearchProviderError(f"Brave Search API error: {exc}") from exc
        except Exception as exc:
            raise SearchProviderError(f"Brave Search request failed: {exc}") from exc

        data = response.json()
        results = []
        for item in data.get("web", {}).get("results", []):
            url = item.get("url", "")
            results.append(
                SearchResult(
                    title=item.get("title", ""),
                    url=url,
                    snippet=item.get("description", ""),
                    date=item.get("age"),
                    source=_extract_domain(url),
                )
            )
        return results
