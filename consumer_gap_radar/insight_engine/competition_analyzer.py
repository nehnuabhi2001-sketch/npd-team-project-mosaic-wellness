from __future__ import annotations

from typing import Dict



def analyze_competition_gap(pain_counts: Dict[str, int]) -> Dict[str, object]:
    """Estimate white-space opportunity from complaint volume and concentration."""
    total_complaints = sum(max(0, int(value)) for value in pain_counts.values())
    if total_complaints == 0:
        return {
            "gap_score": 0.0,
            "insight": "Insufficient complaint density to confirm a strong unmet need.",
            "concentration_index": 0.0,
            "unresolved_intensity": 0.0,
        }

    active_points = [int(value) for value in pain_counts.values() if int(value) > 0]
    max_complaint = max(active_points)

    concentration = max_complaint / total_complaints
    breadth = len(active_points) / max(len(pain_counts), 1)
    volume_signal = min(total_complaints / 75.0, 1.0)

    gap_score = round(
        min(100.0, (volume_signal * 52.0) + (concentration * 33.0) + ((1.0 - breadth) * 15.0)),
        2,
    )

    if gap_score >= 70:
        insight = "Strong white-space opportunity with concentrated unresolved consumer frustration."
    elif gap_score >= 45:
        insight = "Moderate opportunity; differentiation and execution quality will decide outcomes."
    else:
        insight = "Competitive gap appears limited; broaden data before committing major resources."

    return {
        "gap_score": gap_score,
        "insight": insight,
        "concentration_index": round(concentration, 3),
        "unresolved_intensity": round(volume_signal, 3),
    }
