from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from fastapi import FastAPI, HTTPException, Path as PathParam, Query, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from core.cache import TTLCache
from core.config import get_settings
from data_pipeline.reddit_collector import fetch_reddit_documents
from data_pipeline.trends_collector import get_trend_details
from insight_engine.competition_analyzer import analyze_competition_gap
from insight_engine.market_estimator import estimate_market_size
from insight_engine.opportunity_generator import generate_opportunities
from insight_engine.opportunity_scorer import score_opportunity
from insight_engine.pain_point_detector import detect_pain_points, extract_evidence_snippets
from insight_engine.report_generator import generate_founder_report
from insight_engine.strategic_ai import generate_anthropic_recommendations
from schemas import AnalysisResponse, HealthResponse, HistoryItem
from storage.history_store import HistoryStore

BASE_DIR = Path(__file__).resolve().parent
settings = get_settings()

analysis_cache: TTLCache[Dict[str, Any]] = TTLCache(ttl_seconds=settings.cache_ttl_seconds)
history_store = HistoryStore(BASE_DIR / "storage" / "analysis_history.db")

app = FastAPI(
    title=settings.app_name,
    description=(
        "AI product discovery platform for identifying unmet D2C consumer needs "
        "from Reddit conversations and Google Trends demand signals."
    ),
    version="2.0.0",
)

app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))



def _cache_key(query: str) -> str:
    return " ".join(query.lower().split())



def _fallback_top_opportunity() -> Dict[str, object]:
    return {
        "title": "No high-signal opportunity detected",
        "pain_point": "none",
        "count": 0,
        "rationale": "Collect broader consumer conversations for stronger direction.",
        "priority": "Watchlist",
    }



def _build_analysis_payload(query: str) -> Dict[str, Any]:
    reddit_documents = fetch_reddit_documents(query)
    conversation_texts = [str(doc.get("text", "")) for doc in reddit_documents if doc.get("text")]
    discussion_volume = len(conversation_texts)

    pain_points = detect_pain_points(conversation_texts)
    evidence_snippets = extract_evidence_snippets(reddit_documents, top_n=8)

    opportunities = generate_opportunities(pain_points, top_n=5)
    top_opportunity = opportunities[0] if opportunities else _fallback_top_opportunity()

    trend_details = get_trend_details(query)
    trend_score = int(trend_details.get("latest", 0))

    market_opportunity = estimate_market_size(trend_score, discussion_volume)
    competition_gap = analyze_competition_gap(pain_points)

    opportunity_score = score_opportunity(
        complaint_count=int(top_opportunity.get("count", 0)),
        trend_demand=trend_score,
        conversation_volume=discussion_volume,
    )

    ai_recommendations: List[str] = []
    ai_mode = "Heuristic"

    if settings.use_anthropic_reports and settings.anthropic_api_key:
        ai_recommendations = generate_anthropic_recommendations(
            api_key=settings.anthropic_api_key,
            model=settings.anthropic_model,
            category=query,
            top_opportunity=top_opportunity,
            market_opportunity=market_opportunity,
            competition_gap=competition_gap,
            trend_score=trend_score,
            discussion_volume=discussion_volume,
        )
        if ai_recommendations:
            ai_mode = "Anthropic"

    founder_report = generate_founder_report(
        category=query,
        market_opportunity=market_opportunity,
        competition_gap=competition_gap,
        top_opportunity=top_opportunity,
        opportunity_score=opportunity_score,
        ai_recommendations=ai_recommendations,
        report_mode=ai_mode,
    )

    return {
        "query": query,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "trend_score": trend_score,
        "trend_details": trend_details,
        "discussion_volume": discussion_volume,
        "ai_mode": ai_mode,
        "cache_hit": False,
        "pain_points": pain_points,
        "evidence_snippets": evidence_snippets,
        "top_opportunities": opportunities,
        "market_opportunity": market_opportunity,
        "competition_gap": competition_gap,
        "opportunity_score": opportunity_score,
        "founder_report": founder_report,
        "source_diagnostics": {
            "reddit_documents": len(reddit_documents),
            "evidence_items": len(evidence_snippets),
            "complaint_mentions": int(sum(pain_points.values())),
        },
    }


@app.get("/", response_class=HTMLResponse)
async def home(request: Request) -> HTMLResponse:
    return templates.TemplateResponse("index.html", {"request": request})


@app.get("/analyze/{query}", response_model=AnalysisResponse, response_class=JSONResponse)
async def analyze_query(
    query: str = PathParam(..., min_length=2, max_length=120),
) -> Dict[str, Any]:
    cleaned_query = " ".join(query.split()).strip()
    if len(cleaned_query) < 2:
        raise HTTPException(status_code=400, detail="Query must be at least 2 characters.")

    key = _cache_key(cleaned_query)
    cached = analysis_cache.get(key)
    if cached is not None:
        cached_payload = deepcopy(cached)
        cached_payload["cache_hit"] = True
        return cached_payload

    try:
        payload = _build_analysis_payload(cleaned_query)
        run_id = history_store.save(payload)
        payload["run_id"] = run_id

        analysis_cache.set(key, deepcopy(payload))
        return payload
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to analyze query: {exc}") from exc


@app.get("/history", response_model=List[HistoryItem], response_class=JSONResponse)
async def history(limit: int = Query(default=settings.history_limit, ge=1, le=100)) -> List[Dict[str, Any]]:
    return history_store.recent(limit=limit)


@app.get("/history/{run_id}", response_model=AnalysisResponse, response_class=JSONResponse)
async def history_by_id(run_id: int = PathParam(..., ge=1)) -> Dict[str, Any]:
    payload = history_store.get(run_id)
    if payload is None:
        raise HTTPException(status_code=404, detail="Analysis run not found.")
    payload["run_id"] = run_id
    payload["cache_hit"] = False
    return payload


@app.get("/config", response_class=JSONResponse)
async def runtime_config() -> Dict[str, Any]:
    return {
        "app_name": settings.app_name,
        "app_env": settings.app_env,
        "cache_ttl_seconds": settings.cache_ttl_seconds,
        "anthropic_enabled": bool(settings.use_anthropic_reports and settings.anthropic_api_key),
        "anthropic_model": settings.anthropic_model,
    }


@app.get("/health", response_model=HealthResponse, response_class=JSONResponse)
async def health_check() -> Dict[str, Any]:
    return {
        "status": "ok",
        "app_env": settings.app_env,
        "cache_ttl_seconds": settings.cache_ttl_seconds,
        "anthropic_enabled": bool(settings.use_anthropic_reports and settings.anthropic_api_key),
    }
