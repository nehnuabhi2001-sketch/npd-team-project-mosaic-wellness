from __future__ import annotations

import random
import time
from typing import Dict, List

import requests

REDDIT_BASE = "https://www.reddit.com"
REQUEST_TIMEOUT = 20
DEFAULT_HEADERS = {
    "Accept": "application/json",
}
USER_AGENTS = [
    "consumer-gap-radar/2.0 (+placement-project)",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
]


def _request(url: str, params: Dict | None = None) -> requests.Response:
    params = dict(params or {})
    params.setdefault("raw_json", 1)

    for attempt in range(4):
        headers = {**DEFAULT_HEADERS, "User-Agent": random.choice(USER_AGENTS)}
        try:
            response = requests.get(
                url,
                params=params,
                headers=headers,
                timeout=REQUEST_TIMEOUT,
            )
        except requests.RequestException:
            if attempt == 3:
                raise
            time.sleep(0.8 * (attempt + 1))
            continue

        if response.status_code in {429, 502, 503}:
            if attempt == 3:
                response.raise_for_status()
            time.sleep(1.0 * (attempt + 1))
            continue

        response.raise_for_status()
        return response

    raise requests.RequestException("Reddit request failed after retries")


def search_posts(category: str, limit: int = 30) -> List[Dict]:
    url = f"{REDDIT_BASE}/search.json"
    params = {
        "q": category,
        "sort": "relevance",
        "t": "year",
        "limit": min(max(limit, 1), 100),
        "restrict_sr": False,
        "include_over_18": True,
    }

    response = _request(url, params=params)
    payload = response.json()

    posts: List[Dict] = []
    for child in payload.get("data", {}).get("children", []):
        data = child.get("data", {})
        post_text = str(data.get("selftext", "") or "").strip()
        post_title = str(data.get("title", "") or "").strip()
        if not post_title and not post_text:
            continue

        posts.append(
            {
                "source": "reddit_post",
                "id": data.get("id", ""),
                "title": post_title,
                "text": post_text,
                "subreddit": data.get("subreddit", ""),
                "score": data.get("score", 0),
                "num_comments": data.get("num_comments", 0),
                "url": f"{REDDIT_BASE}{data.get('permalink', '')}",
                "created_utc": data.get("created_utc"),
                "permalink": data.get("permalink", ""),
            }
        )
    return posts


def fetch_post_comments(permalink: str, limit: int = 10) -> List[Dict]:
    if not permalink:
        return []

    url = f"{REDDIT_BASE}{permalink}.json"
    response = _request(url, params={"limit": limit, "depth": 1, "sort": "top"})
    payload = response.json()

    comments: List[Dict] = []
    if len(payload) < 2:
        return comments

    for child in payload[1].get("data", {}).get("children", []):
        if child.get("kind") != "t1":
            continue

        data = child.get("data", {})
        body = str(data.get("body", "") or "").strip()
        if not body or body in {"[deleted]", "[removed]"}:
            continue

        comments.append(
            {
                "source": "reddit_comment",
                "id": data.get("id", ""),
                "parent_id": data.get("parent_id", ""),
                "text": body,
                "score": data.get("score", 0),
                "subreddit": data.get("subreddit", ""),
                "url": f"{REDDIT_BASE}{permalink}",
                "created_utc": data.get("created_utc"),
            }
        )

        if len(comments) >= limit:
            break

    return comments


def fetch_reddit_discussions(category: str, post_limit: int = 30, comments_per_post: int = 8) -> List[Dict]:
    posts = search_posts(category, limit=post_limit)
    discussions: List[Dict] = []

    for post in posts:
        discussions.append(post)
        permalink = post.get("permalink", "")
        try:
            comments = fetch_post_comments(permalink=permalink, limit=comments_per_post)
            discussions.extend(comments)
        except requests.RequestException:
            continue

    return discussions


def collect_reddit_data(category: str, post_limit: int = 30, comments_per_post: int = 8) -> Dict:
    try:
        data = fetch_reddit_discussions(
            category=category,
            post_limit=post_limit,
            comments_per_post=comments_per_post,
        )
        return {
            "status": "ok",
            "count": len(data),
            "discussions": data,
            "warning": "" if data else "No Reddit discussions returned for this category.",
        }
    except Exception as exc:
        return {
            "status": "error",
            "count": 0,
            "discussions": [],
            "warning": f"Reddit API fetch failed: {exc}",
        }
