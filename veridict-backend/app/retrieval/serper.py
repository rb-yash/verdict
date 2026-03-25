import httpx
from urllib.parse import urlparse

from app.retrieval.protocol import SearchResult
from app.retrieval.exceptions import SearchProviderError


def _extract_domain(url: str) -> str:
    parsed = urlparse(url)
    host = parsed.netloc or parsed.path
    return host.removeprefix("www.")


class SerperProvider:
    def __init__(self, api_key: str):
        self._api_key = api_key

    async def search(
        self,
        query: str,
        *,
        num_results: int = 5,
        date_restrict: str | None = None,
    ) -> list[SearchResult]:
        body: dict = {"q": query, "num": num_results}
        if date_restrict:
            body["tbs"] = f"qdr:{date_restrict}"

        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    "https://google.serper.dev/search",
                    headers={
                        "X-API-KEY": self._api_key,
                        "Content-Type": "application/json",
                    },
                    json=body,
                )
                response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            raise SearchProviderError(f"Serper API error: {exc}") from exc
        except Exception as exc:
            raise SearchProviderError(f"Serper request failed: {exc}") from exc

        data = response.json()
        results = []
        for item in data.get("organic", []):
            url = item.get("link", "")
            results.append(
                SearchResult(
                    title=item.get("title", ""),
                    url=url,
                    snippet=item.get("snippet", ""),
                    date=item.get("date"),
                    source=_extract_domain(url),
                )
            )
        return results
