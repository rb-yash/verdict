from app.retrieval.protocol import SearchResult
from app.retrieval.trust import extract_domain

MAX_PER_DOMAIN = 1
MAX_PER_MEDIA_GROUP = 2

MEDIA_GROUPS: dict[str, str] = {
    "cnn.com": "warner",
    "bleacherreport.com": "warner",
    "nytimes.com": "nyt",
    "theatlantic.com": "nyt",
    "wsj.com": "newscorp",
    "nypost.com": "newscorp",
    "foxnews.com": "newscorp",
    "washingtonpost.com": "bezos",
    "bbc.com": "bbc",
    "bbc.co.uk": "bbc",
}


def diversify_results(results: list[SearchResult], max_total: int = 5) -> list[SearchResult]:
    selected: list[SearchResult] = []
    domain_count: dict[str, int] = {}
    group_count: dict[str, int] = {}

    for result in results:
        domain = extract_domain(result.url)
        group = MEDIA_GROUPS.get(domain, domain)
        if domain_count.get(domain, 0) >= MAX_PER_DOMAIN:
            continue
        if group_count.get(group, 0) >= MAX_PER_MEDIA_GROUP:
            continue
        selected.append(result)
        domain_count[domain] = domain_count.get(domain, 0) + 1
        group_count[group] = group_count.get(group, 0) + 1
        if len(selected) >= max_total:
            break

    return selected
