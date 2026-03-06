from __future__ import annotations

from typing import Dict, List

from core.config import get_settings
from core.http_client import get_json_with_retries

REDDIT_SEARCH_URL = "https://www.reddit.com/search.json"



def _normalize_text(value: str) -> str:
    return " ".join((value or "").split())



def fetch_reddit_documents(query: str, limit: int | None = None) -> List[Dict[str, object]]:
    """Fetch Reddit search results and return structured conversation records."""
    settings = get_settings()
    cleaned_query = (query or "").strip()
    if not cleaned_query:
        return []

    effective_limit = settings.reddit_limit if limit is None else max(10, min(limit, 100))
    params = {
        "q": cleaned_query,
        "sort": "relevance",
        "t": "year",
        "limit": effective_limit,
        "type": "link",
        "include_over_18": "off",
    }
    headers = {"User-Agent": settings.reddit_user_agent}

    try:
        payload = get_json_with_retries(
            REDDIT_SEARCH_URL,
            params=params,
            headers=headers,
            timeout=settings.request_timeout_seconds,
            retries=3,
            backoff_factor=0.8,
        )
    except Exception:
        return []

    documents: List[Dict[str, object]] = []
    seen = set()
    children = payload.get("data", {}).get("children", [])

    for child in children:
        data = child.get("data", {}) if isinstance(child, dict) else {}
        title = _normalize_text(str(data.get("title", "")))
        body = _normalize_text(str(data.get("selftext", "")))
        if not title and not body:
            continue

        permalink = str(data.get("permalink", ""))
        source_url = f"https://www.reddit.com{permalink}" if permalink else "https://www.reddit.com"
        conversation_text = f"{title}. {body}".strip().strip(".")

        dedupe_key = (title.lower(), body.lower())
        if dedupe_key in seen:
            continue
        seen.add(dedupe_key)

        documents.append(
            {
                "text": conversation_text,
                "title": title,
                "body": body,
                "source_url": source_url,
                "subreddit": str(data.get("subreddit", "unknown")),
                "upvotes": int(data.get("score", 0) or 0),
                "num_comments": int(data.get("num_comments", 0) or 0),
            }
        )

    return documents



def fetch_reddit_posts(query: str) -> List[str]:
    """Compatibility function returning only conversation text values."""
    return [record["text"] for record in fetch_reddit_documents(query)]
