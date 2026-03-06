from __future__ import annotations

import os
import re
import time
from dataclasses import dataclass
from typing import Dict, List
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

AMAZON_BASE_URL = os.getenv("AMAZON_BASE_URL", "https://www.amazon.in").rstrip("/")
REQUEST_TIMEOUT = 20
DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/123.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Connection": "keep-alive",
}

COMPLAINT_KEYWORDS = [
    "dry",
    "irritation",
    "itch",
    "breakout",
    "rash",
    "bloating",
    "burn",
    "oxidized",
    "sticky",
    "smell",
    "waste",
    "expensive",
    "leak",
    "damaged",
    "didn't work",
    "doesn't work",
    "not effective",
]


@dataclass
class AmazonProduct:
    asin: str
    name: str
    url: str


def _extract_complaint_signals(text: str) -> List[str]:
    lowered = text.lower()
    return [keyword for keyword in COMPLAINT_KEYWORDS if keyword in lowered]


def _clean_text(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def _parse_rating(raw_rating: str) -> float | None:
    match = re.search(r"(\d+(?:\.\d+)?)", raw_rating)
    if not match:
        return None
    return float(match.group(1))


def _request(url: str, params: Dict | None = None) -> requests.Response:
    time.sleep(1.5)
    response = requests.get(url, params=params, headers=DEFAULT_HEADERS, timeout=REQUEST_TIMEOUT)

    if response.status_code in {403, 429, 503}:
        raise requests.RequestException(f"blocked_status_{response.status_code}")

    response.raise_for_status()
    return response


def _is_captcha_page(html: str) -> bool:
    lowered = html.lower()
    return "enter the characters you see below" in lowered or "captcha" in lowered


def search_products(category: str, max_products: int = 5) -> List[AmazonProduct]:
    search_url = f"{AMAZON_BASE_URL}/s"
    response = _request(search_url, params={"k": category})
    html = response.text
    if _is_captcha_page(html):
        return []

    soup = BeautifulSoup(html, "html.parser")
    products: List[AmazonProduct] = []

    for card in soup.select("div[data-component-type='s-search-result'][data-asin]"):
        asin = (card.get("data-asin") or "").strip()
        if not asin:
            continue

        title_el = card.select_one("h2 a span")
        link_el = card.select_one("h2 a")
        if not title_el or not link_el:
            continue

        name = _clean_text(title_el.get_text(" ", strip=True))
        href = link_el.get("href") or ""
        url = urljoin(AMAZON_BASE_URL, href)
        products.append(AmazonProduct(asin=asin, name=name, url=url))

        if len(products) >= max_products:
            break

    return products


def fetch_product_reviews(product: AmazonProduct, max_reviews: int = 20) -> List[Dict]:
    collected: List[Dict] = []
    page = 1

    while len(collected) < max_reviews and page <= 5:
        review_url = f"{AMAZON_BASE_URL}/product-reviews/{product.asin}/"
        response = _request(review_url, params={"pageNumber": page, "sortBy": "recent"})
        html = response.text
        if _is_captcha_page(html):
            break

        soup = BeautifulSoup(html, "html.parser")
        reviews = soup.select("div[data-hook='review']")
        if not reviews:
            break

        for review in reviews:
            body_el = review.select_one("span[data-hook='review-body']")
            if not body_el:
                continue

            text = _clean_text(body_el.get_text(" ", strip=True))
            rating_text = ""

            rating_el = review.select_one("i[data-hook='review-star-rating'] span")
            if rating_el:
                rating_text = rating_el.get_text(" ", strip=True)
            else:
                alt_rating = review.select_one("i[data-hook='cmps-review-star-rating'] span")
                if alt_rating:
                    rating_text = alt_rating.get_text(" ", strip=True)

            rating = _parse_rating(rating_text) if rating_text else None
            title_el = review.select_one("a[data-hook='review-title'] span")
            date_el = review.select_one("span[data-hook='review-date']")

            row = {
                "source": "amazon",
                "asin": product.asin,
                "product_name": product.name,
                "product_url": product.url,
                "review_title": _clean_text(title_el.get_text(" ", strip=True)) if title_el else "",
                "review_text": text,
                "rating": rating,
                "review_date": _clean_text(date_el.get_text(" ", strip=True)) if date_el else "",
                "complaint_signals": _extract_complaint_signals(text),
            }
            collected.append(row)

            if len(collected) >= max_reviews:
                break

        page += 1

    return collected


def fetch_amazon_reviews(
    category: str,
    max_products: int = 5,
    reviews_per_product: int = 20,
) -> List[Dict]:
    products = search_products(category=category, max_products=max_products)
    reviews: List[Dict] = []

    for product in products:
        try:
            product_reviews = fetch_product_reviews(product, max_reviews=reviews_per_product)
            reviews.extend(product_reviews)
        except requests.RequestException:
            continue

    return reviews


def collect_amazon_data(
    category: str,
    max_products: int = 5,
    reviews_per_product: int = 20,
) -> Dict:
    try:
        reviews = fetch_amazon_reviews(
            category=category,
            max_products=max_products,
            reviews_per_product=reviews_per_product,
        )
        return {
            "status": "ok" if reviews else "limited",
            "count": len(reviews),
            "reviews": reviews,
            "warning": "" if reviews else "Amazon reviews unavailable in this run (anti-bot or low coverage).",
        }
    except Exception:
        return {
            "status": "limited",
            "count": 0,
            "reviews": [],
            "warning": "Amazon reviews unavailable in this run (anti-bot or low coverage).",
        }
