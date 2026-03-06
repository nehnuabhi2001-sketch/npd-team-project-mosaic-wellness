from __future__ import annotations

from typing import Dict, List, Optional



def _format_currency(value: int) -> str:
    return f"${value:,.0f}"



def _baseline_recommendations(top_title: str, classification: str, gap_score: float) -> List[str]:
    recommendations: List[str] = [
        f"Build an MVP around '{top_title}' and test conversion using a dedicated landing page with waitlist capture.",
        "Run rapid customer interviews from target Reddit communities before committing manufacturing budget.",
        "Validate pricing with preorder experiments across at least two price points and bundle options.",
    ]

    if classification == "High":
        recommendations.append("Prioritize speed-to-market and creator-led distribution partnerships in the first 90 days.")
    elif classification == "Moderate":
        recommendations.append("Focus on formula and packaging differentiation before scaling paid acquisition.")
    else:
        recommendations.append("Increase data coverage across more communities to reduce false-positive opportunity signals.")

    if gap_score >= 60:
        recommendations.append("Use explicit comparison messaging against incumbents where complaints remain unresolved.")

    return recommendations[:5]



def generate_founder_report(
    category: str,
    market_opportunity: Dict[str, object],
    competition_gap: Dict[str, object],
    top_opportunity: Dict[str, object],
    opportunity_score: Dict[str, object],
    ai_recommendations: Optional[List[str]] = None,
    report_mode: str = "Heuristic",
) -> Dict[str, object]:
    """Create a structured founder-facing strategy report."""
    market_value = int(market_opportunity.get("estimated_market_value", 0))
    market_label = str(market_opportunity.get("market_label", "Unknown"))
    demand_index = float(market_opportunity.get("demand_index", 0.0))

    gap_score = float(competition_gap.get("gap_score", 0.0))
    score_value = float(opportunity_score.get("score", 0.0))
    classification = str(opportunity_score.get("classification", "Weak"))

    top_title = str(top_opportunity.get("title", "No clear opportunity identified"))
    top_rationale = str(top_opportunity.get("rationale", "Collect additional data for stronger signal."))

    recommendations = ai_recommendations or _baseline_recommendations(top_title, classification, gap_score)

    return {
        "category": category,
        "market_opportunity": {
            "estimated_market_value": _format_currency(market_value),
            "market_label": market_label,
            "demand_index": round(demand_index, 2),
        },
        "competition_gap": {
            "gap_score": round(gap_score, 2),
            "insight": competition_gap.get("insight", ""),
        },
        "top_opportunity": {
            "title": top_title,
            "rationale": top_rationale,
            "priority": top_opportunity.get("priority", "Watchlist"),
        },
        "strategic_recommendations": recommendations,
        "opportunity_strength": {
            "score": round(score_value, 2),
            "classification": classification,
        },
        "report_mode": report_mode,
    }
