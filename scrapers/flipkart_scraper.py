from __future__ import annotations

import re
import time
from dataclasses import dataclass
from typing import Dict, List
from urllib.parse import quote_plus, urljoin

import requests
from bs4 import BeautifulSoup

FLIPKART_BASE_URL = "https://www.flipkart.com"
REQUEST_TIMEOUT = 20
DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/123.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}

COMPLAINT_KEYWORDS = [
    "dry",
    "irritation",
    "itch",
    "breakout",
    "rash",
    "burn",
    "sticky",
    "smell",
    "expensive",
    "leak",
    "damaged",
    "not effective",
    "didn't work",
    "doesn't work",
    "waste",
]


@dataclass
class FlipkartProduct:
    name: str
    url: str


def _clean_text(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def _extract_complaint_signals(text: str) -> List[str]:
    lowered = text.lower()
    return [keyword for keyword in COMPLAINT_KEYWORDS if keyword in lowered]


def _request(url: str) -> requests.Response:
    time.sleep(1.0)
    response = requests.get(url, headers=DEFAULT_HEADERS, timeout=REQUEST_TIMEOUT)
    if response.status_code in {403, 429, 503}:
        raise requests.RequestException(f"blocked_status_{response.status_code}")
    response.raise_for_status()
    return response


def _is_blocked(html: str) -> bool:
    lowered = html.lower()
    return "access denied" in lowered or "captcha" in lowered or ("sorry" in lowered and "flipkart" in lowered)


def _extract_product_links(soup: BeautifulSoup, max_products: int) -> List[FlipkartProduct]:
    products: List[FlipkartProduct] = []
    seen = set()

    for anchor in soup.select("a[href]"):
        href = anchor.get("href", "")
        if "/p/" not in href or "pid=" not in href:
            continue

        title = _clean_text(anchor.get_text(" ", strip=True))
        if not title or len(title) < 8:
            continue

        clean_href = href.split("?")[0]
        product_url = urljoin(FLIPKART_BASE_URL, clean_href)
        if product_url in seen:
            continue
        seen.add(product_url)

        products.append(FlipkartProduct(name=title, url=product_url))
        if len(products) >= max_products:
            break

    return products


def search_products(category: str, max_products: int = 4) -> List[FlipkartProduct]:
    search_url = f"{FLIPKART_BASE_URL}/search?q={quote_plus(category)}"
    response = _request(search_url)
    html = response.text
    if _is_blocked(html):
        return []

    soup = BeautifulSoup(html, "html.parser")
    return _extract_product_links(soup, max_products=max_products)


def _review_text_candidates(soup: BeautifulSoup) -> List[str]:
    snippets: List[str] = []

    selectors = [
        "div.ZmyHeo",
        "div._11pzQk",
        "div.t-ZTKy",
        "p._2-N8zT",
        "div[data-testid='review-text']",
    ]

    for selector in selectors:
        for node in soup.select(selector):
            text = _clean_text(node.get_text(" ", strip=True))
            if len(text) >= 35:
                snippets.append(text)

    if snippets:
        return snippets

    for node in soup.find_all(["div", "p", "span"]):
        class_names = " ".join(node.get("class", [])) if node.get("class") else ""
        node_text = _clean_text(node.get_text(" ", strip=True))
        if len(node_text) < 45 or len(node_text) > 420:
            continue
        if "review" in class_names.lower() or "review" in node_text.lower():
            snippets.append(node_text)

    return snippets


def fetch_product_reviews(product: FlipkartProduct, max_reviews: int = 10) -> List[Dict]:
    try:
        response = _request(product.url)
    except requests.RequestException:
        return []

    html = response.text
    if _is_blocked(html):
        return []

    soup = BeautifulSoup(html, "html.parser")
    snippets = _review_text_candidates(soup)

    reviews: List[Dict] = []
    seen = set()
    for snippet in snippets:
        key = snippet.lower()
        if key in seen:
            continue
        seen.add(key)

        reviews.append(
            {
                "source": "flipkart",
                "asin": "",
                "product_name": product.name,
                "product_url": product.url,
                "review_title": "",
                "review_text": snippet,
                "rating": None,
                "review_date": "",
                "review_url": product.url,
                "complaint_signals": _extract_complaint_signals(snippet),
            }
        )
        if len(reviews) >= max_reviews:
            break

    return reviews


def fetch_flipkart_reviews(category: str, max_products: int = 4, reviews_per_product: int = 10) -> List[Dict]:
    products = search_products(category=category, max_products=max_products)
    all_reviews: List[Dict] = []

    for product in products:
        all_reviews.extend(fetch_product_reviews(product, max_reviews=reviews_per_product))

    return all_reviews


def collect_flipkart_data(category: str, max_products: int = 4, reviews_per_product: int = 10) -> Dict:
    try:
        reviews = fetch_flipkart_reviews(
            category=category,
            max_products=max_products,
            reviews_per_product=reviews_per_product,
        )
        return {
            "status": "ok" if reviews else "limited",
            "count": len(reviews),
            "reviews": reviews,
            "warning": "" if reviews else "Flipkart reviews unavailable in this run (anti-bot or low coverage).",
        }
    except Exception:
        return {
            "status": "limited",
            "count": 0,
            "reviews": [],
            "warning": "Flipkart reviews unavailable in this run (anti-bot or low coverage).",
        }
