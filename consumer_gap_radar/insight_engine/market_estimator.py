from __future__ import annotations

from typing import Dict



def estimate_market_size(trend_score: int, discussion_volume: int) -> Dict[str, object]:
    """Estimate market value potential from trend demand and discussion volume."""
    safe_trend = max(0, int(trend_score))
    safe_volume = max(0, int(discussion_volume))

    demand_index = round(min(100.0, (0.65 * safe_trend) + (0.35 * min(safe_volume, 100))), 2)
    estimated_market_value = int((safe_trend * 130_000) + (safe_volume * 4_250))

    if estimated_market_value >= 12_000_000:
        market_label = "Large"
    elif estimated_market_value >= 5_000_000:
        market_label = "Growing"
    elif estimated_market_value >= 2_000_000:
        market_label = "Emerging"
    else:
        market_label = "Niche"

    return {
        "estimated_market_value": estimated_market_value,
        "market_label": market_label,
        "demand_index": demand_index,
    }
