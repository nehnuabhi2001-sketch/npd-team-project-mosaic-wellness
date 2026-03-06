from __future__ import annotations

import time
from datetime import datetime
from typing import Dict, List

from pytrends.request import TrendReq



def _to_point(index_value, metric_value: int) -> Dict:
    if hasattr(index_value, "to_pydatetime"):
        index_value = index_value.to_pydatetime()
    if isinstance(index_value, datetime):
        index_value = index_value.date().isoformat()
    else:
        index_value = str(index_value)

    return {"date": index_value, "value": int(metric_value)}



def _empty_response(warning: str = "") -> Dict:
    return {
        "status": "ok",
        "source": "google_trends",
        "points": [],
        "average_interest": 0,
        "latest_interest": 0,
        "growth_3m": 0,
        "related_rising": [],
        "warning": warning,
    }



def fetch_google_trends(category: str, geo: str = "US", timeframe: str = "today 12-m") -> Dict:
    pytrends = TrendReq(hl="en-US", tz=360)
    pytrends.build_payload([category], cat=0, timeframe=timeframe, geo=geo)

    trend_df = pytrends.interest_over_time()
    if trend_df.empty:
        return _empty_response("Google Trends returned no data for this category.")

    values = trend_df[category].tolist()
    points = [_to_point(idx, value) for idx, value in zip(trend_df.index, values)]

    latest_interest = int(values[-1]) if values else 0
    average_interest = round(sum(values) / len(values), 2) if values else 0

    growth_3m = 0.0
    if len(values) >= 12:
        recent = sum(values[-12:]) / 12
        previous = sum(values[-24:-12]) / 12 if len(values) >= 24 else sum(values[:-12]) / max(len(values[:-12]), 1)
        if previous > 0:
            growth_3m = round(((recent - previous) / previous) * 100, 2)

    related_rising: List[Dict] = []
    try:
        related_queries = pytrends.related_queries()
        category_queries = related_queries.get(category, {}) if related_queries else {}
        rising = category_queries.get("rising") if category_queries else None
        if rising is not None and not rising.empty:
            for _, row in rising.head(10).iterrows():
                related_rising.append({"query": row.get("query", ""), "value": str(row.get("value", ""))})
    except Exception:
        related_rising = []

    return {
        "status": "ok",
        "source": "google_trends",
        "points": points,
        "average_interest": average_interest,
        "latest_interest": latest_interest,
        "growth_3m": growth_3m,
        "related_rising": related_rising,
        "warning": "",
    }



def collect_trends_data(category: str, geo: str = "US", timeframe: str = "today 12-m") -> Dict:
    timeframes = [timeframe, "today 5-y"]
    errors: List[str] = []

    for attempt in range(3):
        for tf in timeframes:
            try:
                return fetch_google_trends(category=category, geo=geo, timeframe=tf)
            except Exception as exc:
                errors.append(str(exc))
        time.sleep(1.3 * (attempt + 1))

    latest_error = errors[-1] if errors else "unknown error"
    return {
        "status": "error",
        "source": "google_trends",
        "points": [],
        "average_interest": 0,
        "latest_interest": 0,
        "growth_3m": 0,
        "related_rising": [],
        "warning": f"Google Trends unavailable: {latest_error}",
    }
