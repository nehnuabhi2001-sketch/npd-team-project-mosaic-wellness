from __future__ import annotations

from typing import Dict


def _scale_to_100(value: float, max_reference: float) -> float:
    if max_reference <= 0:
        return 0.0
    return max(0.0, min((value / max_reference) * 100.0, 100.0))



def score_opportunity(
    complaint_count: int,
    trend_demand: int,
    conversation_volume: int,
) -> Dict[str, object]:
    """Score opportunity quality using complaint severity, demand, and data volume."""
    complaint_signal = _scale_to_100(float(max(0, complaint_count)), max_reference=40.0)
    trend_signal = max(0.0, min(float(trend_demand), 100.0))
    volume_signal = _scale_to_100(float(max(0, conversation_volume)), max_reference=140.0)

    weighted_score = round(
        (0.48 * complaint_signal) + (0.34 * trend_signal) + (0.18 * volume_signal),
        2,
    )

    if weighted_score >= 70:
        classification = "High"
    elif weighted_score >= 45:
        classification = "Moderate"
    else:
        classification = "Weak"

    confidence = round(min(1.0, (conversation_volume / 120.0) + (complaint_count / 60.0)), 2)

    return {
        "score": weighted_score,
        "classification": classification,
        "confidence": confidence,
        "signal_breakdown": {
            "consumer_complaints": round(complaint_signal, 2),
            "trend_demand": round(trend_signal, 2),
            "conversation_volume": round(volume_signal, 2),
        },
    }
