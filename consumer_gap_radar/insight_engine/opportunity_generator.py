from __future__ import annotations

from typing import Dict, List

PAIN_POINT_SOLUTIONS = {
    "irritation": "Develop a sensitive-skin-safe formula with anti-inflammatory actives and no added fragrance.",
    "smell": "Launch odor-neutral variants with controlled scent profile and transparent ingredient claims.",
    "dry": "Create a moisture-locking version using humectants + barrier-support ingredients for long wear.",
    "breakout": "Build a non-comedogenic line with lightweight texture and acne-safe validation tests.",
    "leak": "Redesign packaging with lock-seal pumps and travel-safe caps to eliminate leakage complaints.",
    "sticky": "Engineer a quick-absorb finish that dries matte without tacky residue.",
    "burn": "Offer pH-balanced low-sensitivity variants backed by patch testing standards.",
    "expensive": "Introduce value SKUs with refill packs and subscriptions to reduce cost per use.",
    "ineffective": "Ship a performance-focused formula with measurable claim benchmarks and before/after proof.",
}



def _priority_from_count(count: int) -> str:
    if count >= 14:
        return "Critical"
    if count >= 7:
        return "High"
    if count >= 3:
        return "Medium"
    return "Watchlist"



def generate_opportunities(pain_counts: Dict[str, int], top_n: int = 5) -> List[Dict[str, object]]:
    """Generate ranked product opportunities from complaint frequencies."""
    sorted_pains = sorted(pain_counts.items(), key=lambda item: item[1], reverse=True)

    opportunities: List[Dict[str, object]] = []
    for pain_point, count in sorted_pains:
        if count <= 0:
            continue

        opportunities.append(
            {
                "title": f"{pain_point.title()}-Focused Product Innovation",
                "pain_point": pain_point,
                "count": count,
                "rationale": PAIN_POINT_SOLUTIONS.get(
                    pain_point,
                    "Design a differentiated D2C offer that directly resolves this recurring complaint.",
                ),
                "priority": _priority_from_count(count),
            }
        )
        if len(opportunities) >= top_n:
            break

    if opportunities:
        return opportunities

    # Fallback for low-signal categories.
    for pain_point, _ in sorted_pains[:top_n]:
        opportunities.append(
            {
                "title": f"{pain_point.title()} Optimization Opportunity",
                "pain_point": pain_point,
                "count": 0,
                "rationale": PAIN_POINT_SOLUTIONS.get(
                    pain_point,
                    "Collect deeper consumer feedback to validate whether this should be prioritized.",
                ),
                "priority": "Watchlist",
            }
        )

    return opportunities
