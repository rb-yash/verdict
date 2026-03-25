from typing import Protocol
from dataclasses import dataclass


@dataclass
class SearchResult:
    title: str
    url: str
    snippet: str
    date: str | None
    source: str  # domain name


class SearchProvider(Protocol):
    async def search(self, query: str, *, num_results: int = 5,
                     date_restrict: str | None = None) -> list[SearchResult]: ...
