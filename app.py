from __future__ import annotations

import asyncio
import os
from datetime import datetime, timedelta
from html import unescape
from pathlib import Path
from threading import Lock
from time import monotonic
from typing import Dict, List, Tuple

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field, ValidationError
from starlette.requests import Request

from analysis.insight_engine import aggregate_signal_summary, analyze_consumer_gap
from database.db import init_db, save_analysis_run
from scrapers.amazon_scraper import collect_amazon_data
from scrapers.flipkart_scraper import collect_flipkart_data
from scrapers.nykaa_scraper import collect_nykaa_data
from scrapers.reddit_scraper import collect_reddit_data
from scrapers.trends_scraper import collect_trends_data

try:
    from dotenv import load_dotenv

    load_dotenv()
except Exception:
    pass

BASE_DIR = Path(__file__).resolve().parent

CACHE_TTL_SECONDS = max(120, int(os.getenv("ANALYSIS_CACHE_TTL", "900")))
DEFAULT_TRENDS_GEO = os.getenv("TRENDS_GEO", "IN").strip().upper() or "IN"
CACHE_SCHEMA_VERSION = "v6"
_ANALYSIS_CACHE: Dict[str, Tuple[float, Dict]] = {}
_CACHE_LOCK = Lock()

app = FastAPI(title="Consumer Gap Radar", version="2.1.1")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/frontend", StaticFiles(directory=str(BASE_DIR / "frontend")), name="frontend")
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))


class AnalyzeRequest(BaseModel):
    category: str = Field(..., min_length=2, max_length=120)
    max_products: int = Field(default=5, ge=1, le=10)
    reviews_per_product: int = Field(default=15, ge=5, le=30)
    reddit_posts: int = Field(default=25, ge=5, le=80)
    comments_per_post: int = Field(default=6, ge=2, le=16)


@app.on_event("startup")
def startup_event() -> None:
    init_db()


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    return templates.TemplateResponse(
        "index.html",
        {
            "request": request,
            "page_title": "Consumer Gap Radar",
        },
    )


@app.get("/health")
async def health() -> dict:
    return {
        "status": "ok",
        "timestamp": datetime.utcnow().isoformat(),
        "cache_ttl_seconds": CACHE_TTL_SECONDS,
        "app_version": "2.1.1",
        "cache_schema": CACHE_SCHEMA_VERSION,
        "trends_geo": DEFAULT_TRENDS_GEO,
    }


def _cache_key(category: str) -> str:
    return f"{CACHE_SCHEMA_VERSION}::{' '.join(category.lower().split())}"


def _get_cached(category: str) -> Dict | None:
    now = monotonic()
    key = _cache_key(category)
    with _CACHE_LOCK:
        value = _ANALYSIS_CACHE.get(key)
        if not value:
            return None

        expires_at, payload = value
        if expires_at < now:
            _ANALYSIS_CACHE.pop(key, None)
            return None

        output = dict(payload)
        output["cached"] = True
        return output


def _set_cached(category: str, payload: Dict) -> None:
    key = _cache_key(category)
    with _CACHE_LOCK:
        _ANALYSIS_CACHE[key] = (monotonic() + CACHE_TTL_SECONDS, dict(payload))


def _clean_text(value: str) -> str:
    return " ".join(unescape(str(value or "")).replace("\u200b", " ").split())


def _is_quality_text(text: str) -> bool:
    tokens = text.lower().split()
    if len(text) < 26 or len(tokens) < 5:
        return False

    unique_ratio = len(set(tokens)) / max(len(tokens), 1)
    alpha_ratio = sum(ch.isalpha() for ch in text) / max(len(text), 1)

    if unique_ratio < 0.28:
        return False
    if alpha_ratio < 0.40:
        return False
    return True


def _dedupe_marketplace_reviews(rows: List[Dict]) -> List[Dict]:
    output: List[Dict] = []
    seen = set()

    for row in rows:
        source = str(row.get("source", "unknown")).lower()
        text = _clean_text(f"{row.get('review_title', '')} {row.get('review_text', '')}")
        if not _is_quality_text(text):
            continue

        key = (source, text.lower()[:280])
        if key in seen:
            continue
        seen.add(key)

        item = dict(row)
        item["review_title"] = _clean_text(item.get("review_title", ""))
        item["review_text"] = _clean_text(item.get("review_text", ""))
        output.append(item)

    return output


def _dedupe_reddit_discussions(rows: List[Dict]) -> List[Dict]:
    output: List[Dict] = []
    seen = set()

    for row in rows:
        source = str(row.get("source", "reddit")).lower()
        text = _clean_text(f"{row.get('title', '')} {row.get('text', '')}")
        if not _is_quality_text(text):
            continue

        key = (source, text.lower()[:320])
        if key in seen:
            continue
        seen.add(key)

        item = dict(row)
        item["title"] = _clean_text(item.get("title", ""))
        item["text"] = _clean_text(item.get("text", ""))
        output.append(item)

    return output


def _trend_proxy_score(marketplace_reviews: List[Dict], reddit_discussions: List[Dict]) -> int:
    marketplace_signal = len(marketplace_reviews) * 0.30
    community_signal = len(reddit_discussions) * 0.42
    proxy = int(marketplace_signal + community_signal)
    return max(8, min(100, proxy))


def _build_proxy_trend_points(category: str, latest_interest: int, growth_3m: float, periods: int = 12) -> List[Dict]:
    latest = max(5, min(100, int(latest_interest)))
    growth = float(growth_3m or 0)

    if growth != 0:
        start = int(round(latest / (1 + (growth / 100.0))))
        start = max(5, min(100, start))
    else:
        start = max(5, min(100, latest - ((sum(ord(c) for c in category.lower()) % 9) - 4)))

    points: List[Dict] = []
    periods = max(2, periods)
    base_date = datetime.utcnow() - timedelta(days=30 * (periods - 1))

    for idx in range(periods):
        ratio = idx / (periods - 1)
        raw_value = start + ((latest - start) * ratio)
        wiggle = ((idx % 3) - 1) * 1.2 if growth == 0 else ((idx % 2) * 0.8)
        value = int(round(max(0, min(100, raw_value + wiggle))))
        point_date = (base_date + timedelta(days=30 * idx)).date().isoformat()
        points.append({"date": point_date, "value": value})

    points[-1]["value"] = latest
    return points


def _normalize_trend_data(category: str, trends_data: Dict, marketplace_reviews: List[Dict], reddit_discussions: List[Dict]) -> Dict:
    trend_points = trends_data.get("points", []) or []
    latest_interest = int(trends_data.get("latest_interest", 0) or 0)

    if trend_points and latest_interest > 0:
        trends_data["source"] = "google_trends"
        trends_data["status"] = "ok"
        return trends_data

    proxy_interest = _trend_proxy_score(marketplace_reviews, reddit_discussions)
    proxy_growth = float(trends_data.get("growth_3m", 0) or 0)
    proxy_points = _build_proxy_trend_points(category, proxy_interest, proxy_growth, periods=12)

    warning = trends_data.get("warning", "")
    if warning:
        warning = f"{warning} Using estimated demand proxy."
    else:
        warning = "Google Trends unavailable this run; using estimated demand proxy."

    trends_data.update(
        {
            "status": "degraded",
            "source": "proxy",
            "latest_interest": proxy_interest,
            "average_interest": round(sum(p["value"] for p in proxy_points) / len(proxy_points), 2),
            "growth_3m": proxy_growth,
            "points": proxy_points,
            "related_rising": trends_data.get("related_rising", []),
            "warning": warning,
        }
    )
    return trends_data


def _build_source_health(
    amazon_data: Dict,
    flipkart_data: Dict,
    nykaa_data: Dict,
    reddit_data: Dict,
    trends_data: Dict,
    analysis: Dict,
) -> Dict:
    amazon_count = len(amazon_data.get("reviews", []))
    flipkart_count = len(flipkart_data.get("reviews", []))
    nykaa_count = len(nykaa_data.get("reviews", []))
    reddit_count = len(reddit_data.get("discussions", []))

    def _status(count: int) -> str:
        return "healthy" if count > 0 else "limited"

    return {
        "amazon": {
            "status": _status(amazon_count),
            "count": amazon_count,
            "note": "Live Amazon reviews" if amazon_count > 0 else "No Amazon sample this run",
        },
        "flipkart": {
            "status": _status(flipkart_count),
            "count": flipkart_count,
            "note": "Live Flipkart reviews" if flipkart_count > 0 else "No Flipkart sample this run",
        },
        "nykaa": {
            "status": _status(nykaa_count),
            "count": nykaa_count,
            "note": "Live Nykaa reviews" if nykaa_count > 0 else "No Nykaa sample this run",
        },
        "reddit": {
            "status": _status(reddit_count),
            "count": reddit_count,
            "note": "Live Reddit conversations" if reddit_count > 0 else "No Reddit sample this run",
        },
        "trends": {
            "status": "healthy" if trends_data.get("source") == "google_trends" else "degraded",
            "count": len(trends_data.get("points", [])),
            "note": "Google Trends" if trends_data.get("source") == "google_trends" else "Estimated demand curve",
        },
        "analysis": {
            "status": "healthy",
            "engine": analysis.get("analysis_engine", "evidence_engine_v2"),
            "note": "Evidence-backed unmet-need ranking",
        },
    }


def _add_signal_coverage(signal_summary: Dict, trends_data: Dict, marketplace_reviews: List[Dict], reddit_discussions: List[Dict]) -> Dict:
    updated = dict(signal_summary)

    marketplace_count = len(marketplace_reviews)
    reddit_count = len(reddit_discussions)
    trend_interest = int(trends_data.get("latest_interest", 0) or 0)

    review_signal_count = marketplace_count
    if review_signal_count == 0 and reddit_count > 0:
        review_signal_count = max(12, min(90, reddit_count // 2))

    review_component = min(40.0, (review_signal_count / 110.0) * 40.0)
    reddit_component = min(35.0, (reddit_count / 230.0) * 35.0)
    trend_component = min(25.0, (trend_interest / 100.0) * 25.0)
    coverage_score = int(round(review_component + reddit_component + trend_component))

    if coverage_score >= 70:
        coverage_label = "Strong"
    elif coverage_score >= 45:
        coverage_label = "Moderate"
    else:
        coverage_label = "Early"

    source_breakdown = signal_summary.get("source_breakdown", {})
    active_marketplaces = [
        name for name in ["amazon", "flipkart", "nykaa"] if int(source_breakdown.get(name, 0) or 0) > 0
    ]

    source_parts = []
    if active_marketplaces:
        source_parts.append(", ".join(name.title() for name in active_marketplaces))
    if reddit_count > 0:
        source_parts.append("Reddit")
    source_parts.append("Google Trends" if trends_data.get("source") == "google_trends" else "Estimated Demand")
    source_mix = " + ".join(source_parts) if source_parts else "Limited Signals"

    updated.update(
        {
            "review_signal_count": review_signal_count,
            "coverage_score": coverage_score,
            "coverage_label": coverage_label,
            "source_mix": source_mix,
            "analysis_confidence": "high" if coverage_score >= 70 else "medium" if coverage_score >= 45 else "low",
        }
    )
    return updated


def _collect_source_warnings(
    amazon_data: Dict,
    flipkart_data: Dict,
    nykaa_data: Dict,
    reddit_data: Dict,
    trends_data: Dict,
    coverage_score: int,
) -> List[str]:
    warnings: List[str] = []
    blocked_marketplaces: List[str] = []

    marketplace_rows = [
        ("Amazon", amazon_data),
        ("Flipkart", flipkart_data),
        ("Nykaa", nykaa_data),
    ]

    for label, data in marketplace_rows:
        warning = str(data.get("warning", "")).strip()
        if not warning:
            continue

        lowered = warning.lower()
        if any(token in lowered for token in ["403", "429", "503", "forbidden", "captcha", "blocked", "access denied", "anti-bot"]):
            blocked_marketplaces.append(label)
        else:
            warnings.append(warning)

    if blocked_marketplaces:
        warnings.append(
            f"{', '.join(blocked_marketplaces)} marketplace signals were blocked this run; analysis continues on available live sources."
        )

    reddit_warning = str(reddit_data.get("warning", "")).strip()
    if reddit_warning:
        warnings.append(reddit_warning)

    trends_warning = str(trends_data.get("warning", "")).strip()
    if trends_warning:
        warnings.append(trends_warning)

    if coverage_score < 35:
        warnings.append("Low signal coverage in this run. Try a broader category keyword or rerun in a few minutes.")

    deduped: List[str] = []
    seen = set()
    for warning in warnings:
        key = warning.lower()
        if key in seen:
            continue
        seen.add(key)
        deduped.append(warning)

    return deduped

async def _run_analysis(payload: AnalyzeRequest) -> dict:
    category = payload.category.strip()
    if not category:
        raise HTTPException(status_code=400, detail="Category cannot be empty")

    cached_payload = _get_cached(category)
    if cached_payload is not None:
        return cached_payload

    started_at = monotonic()

    amazon_task = asyncio.to_thread(
        collect_amazon_data,
        category,
        payload.max_products,
        payload.reviews_per_product,
    )
    flipkart_task = asyncio.to_thread(
        collect_flipkart_data,
        category,
        payload.max_products,
        payload.reviews_per_product,
    )
    nykaa_task = asyncio.to_thread(
        collect_nykaa_data,
        category,
        payload.max_products,
        payload.reviews_per_product,
    )
    reddit_task = asyncio.to_thread(
        collect_reddit_data,
        category,
        payload.reddit_posts,
        payload.comments_per_post,
    )
    trends_task = asyncio.to_thread(collect_trends_data, category, DEFAULT_TRENDS_GEO, "today 12-m")

    amazon_data, flipkart_data, nykaa_data, reddit_data, trends_data = await asyncio.gather(
        amazon_task,
        flipkart_task,
        nykaa_task,
        reddit_task,
        trends_task,
    )

    amazon_reviews = _dedupe_marketplace_reviews(amazon_data.get("reviews", []))
    flipkart_reviews = _dedupe_marketplace_reviews(flipkart_data.get("reviews", []))
    nykaa_reviews = _dedupe_marketplace_reviews(nykaa_data.get("reviews", []))
    marketplace_reviews = amazon_reviews + flipkart_reviews + nykaa_reviews
    reddit_discussions = _dedupe_reddit_discussions(reddit_data.get("discussions", []))

    amazon_data = {**amazon_data, "reviews": amazon_reviews, "count": len(amazon_reviews)}
    flipkart_data = {**flipkart_data, "reviews": flipkart_reviews, "count": len(flipkart_reviews)}
    nykaa_data = {**nykaa_data, "reviews": nykaa_reviews, "count": len(nykaa_reviews)}
    reddit_data = {**reddit_data, "discussions": reddit_discussions, "count": len(reddit_discussions)}

    trends_data = _normalize_trend_data(category, trends_data, marketplace_reviews, reddit_discussions)
    trend_points = trends_data.get("points", [])

    analysis = await asyncio.to_thread(
        analyze_consumer_gap,
        category,
        marketplace_reviews,
        reddit_discussions,
        trends_data,
    )

    signal_summary = aggregate_signal_summary(
        marketplace_reviews=marketplace_reviews,
        reddit_discussions=reddit_discussions,
        trend_data=trends_data,
    )
    signal_summary = _add_signal_coverage(signal_summary, trends_data, marketplace_reviews, reddit_discussions)

    opportunities = analysis.get("opportunities", [])
    run_id = await asyncio.to_thread(
        save_analysis_run,
        category,
        analysis.get("analysis_engine", "evidence_engine_v2"),
        signal_summary,
        marketplace_reviews,
        reddit_discussions,
        trend_points,
        opportunities,
    )

    source_health = _build_source_health(
        amazon_data=amazon_data,
        flipkart_data=flipkart_data,
        nykaa_data=nykaa_data,
        reddit_data=reddit_data,
        trends_data=trends_data,
        analysis=analysis,
    )

    warnings = _collect_source_warnings(
        amazon_data=amazon_data,
        flipkart_data=flipkart_data,
        nykaa_data=nykaa_data,
        reddit_data=reddit_data,
        trends_data=trends_data,
        coverage_score=int(signal_summary.get("coverage_score", 0) or 0),
    )

    elapsed_ms = int((monotonic() - started_at) * 1000)

    response_payload = {
        "run_id": run_id,
        "category": category,
        "generated_at": datetime.utcnow().isoformat(),
        "analysis_engine": analysis.get("analysis_engine", "evidence_engine_v2"),
        "summary": analysis.get("summary", {}),
        "signal_summary": signal_summary,
        "unmet_needs": analysis.get("unmet_needs", []),
        "pain_point_themes": analysis.get("pain_point_themes", []),
        "opportunities": opportunities,
        "founder_report": analysis.get("founder_report", {}),
        "trend_signal": {
            "source": trends_data.get("source", "google_trends"),
            "average_interest": trends_data.get("average_interest", 0),
            "latest_interest": trends_data.get("latest_interest", 0),
            "growth_3m": trends_data.get("growth_3m", 0),
            "related_rising": trends_data.get("related_rising", []),
            "points": trend_points,
        },
        "raw_evidence": {
            "marketplace_reviews": marketplace_reviews,
            "reddit_discussions": reddit_discussions,
        },
        "source_health": source_health,
        "submission_writeup": analysis.get("submission_writeup", ""),
        "warnings": warnings,
        "runtime_ms": elapsed_ms,
        "cached": False,
    }

    _set_cached(category, response_payload)
    return response_payload


@app.post("/api/analyze")
async def analyze(payload: AnalyzeRequest) -> dict:
    return await _run_analysis(payload)


@app.get("/analyze/{query}")
async def analyze_compat(query: str) -> dict:
    try:
        payload = AnalyzeRequest(category=query)
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return await _run_analysis(payload)





