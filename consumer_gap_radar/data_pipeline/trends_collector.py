from __future__ import annotations

from typing import Dict

from pytrends.request import TrendReq



def get_trend_details(keyword: str) -> Dict[str, object]:
    """Return latest trend score and supporting trend-demand diagnostics."""
    cleaned_keyword = (keyword or "").strip()
    if not cleaned_keyword:
        return {
            "latest": 0,
            "average": 0.0,
            "momentum": "Unknown",
        }

    try:
        pytrends = TrendReq(hl="en-US", tz=330)
        pytrends.build_payload([cleaned_keyword], timeframe="today 12-m")
        trend_data = pytrends.interest_over_time()

        if trend_data.empty or cleaned_keyword not in trend_data.columns:
            return {
                "latest": 0,
                "average": 0.0,
                "momentum": "Unknown",
            }

        series = trend_data[cleaned_keyword].dropna()
        if series.empty:
            return {
                "latest": 0,
                "average": 0.0,
                "momentum": "Unknown",
            }

        latest = int(series.iloc[-1])
        average = float(series.mean())

        if len(series) >= 4:
            recent = float(series.tail(4).mean())
            prior = float(series.head(4).mean())
            delta = recent - prior
            if delta >= 8:
                momentum = "Accelerating"
            elif delta <= -8:
                momentum = "Cooling"
            else:
                momentum = "Stable"
        else:
            momentum = "Stable"

        return {
            "latest": max(0, min(latest, 100)),
            "average": round(max(0.0, min(average, 100.0)), 2),
            "momentum": momentum,
        }
    except Exception:
        return {
            "latest": 0,
            "average": 0.0,
            "momentum": "Unknown",
        }



def get_trend_score(keyword: str) -> int:
    return int(get_trend_details(keyword).get("latest", 0))
