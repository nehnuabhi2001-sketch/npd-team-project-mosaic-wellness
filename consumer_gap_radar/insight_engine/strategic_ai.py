from __future__ import annotations

import re
from typing import Dict, List

from core.http_client import post_json_with_retries

ANTHROPIC_MESSAGES_URL = "https://api.anthropic.com/v1/messages"



def _extract_text(data: Dict[str, object]) -> str:
    content = data.get("content", [])
    if not isinstance(content, list):
        return ""

    parts: List[str] = []
    for item in content:
        if not isinstance(item, dict):
            continue
        if item.get("type") == "text":
            parts.append(str(item.get("text", "")))
    return "\n".join(parts).strip()



def _to_recommendations(raw_text: str, limit: int = 4) -> List[str]:
    lines = [line.strip(" -*\t") for line in raw_text.splitlines() if line.strip()]
    cleaned = []
    for line in lines:
        normalized = re.sub(r"^\d+\.\s*", "", line).strip()
        if len(normalized) >= 12:
            cleaned.append(normalized)

    deduped: List[str] = []
    seen = set()
    for line in cleaned:
        key = line.lower()
        if key in seen:
            continue
        seen.add(key)
        deduped.append(line)
        if len(deduped) >= limit:
            break

    return deduped



def generate_anthropic_recommendations(
    *,
    api_key: str,
    model: str,
    category: str,
    top_opportunity: Dict[str, object],
    market_opportunity: Dict[str, object],
    competition_gap: Dict[str, object],
    trend_score: int,
    discussion_volume: int,
) -> List[str]:
    """Generate strategic recommendations using Anthropic, with deterministic parsing."""
    if not api_key:
        return []

    prompt = (
        "You are a D2C product strategy expert. Provide exactly 4 short strategic recommendations "
        "as bullet points for a founder.\n"
        f"Category: {category}\n"
        f"Top opportunity: {top_opportunity.get('title', 'N/A')}\n"
        f"Pain point focus: {top_opportunity.get('pain_point', 'N/A')}\n"
        f"Complaint count: {top_opportunity.get('count', 0)}\n"
        f"Trend score: {trend_score}\n"
        f"Discussion volume: {discussion_volume}\n"
        f"Estimated market value: {market_opportunity.get('estimated_market_value', 0)}\n"
        f"Market label: {market_opportunity.get('market_label', 'N/A')}\n"
        f"Competition gap score: {competition_gap.get('gap_score', 0)}\n"
        "Focus on validation experiments, product differentiation, go-to-market, and pricing strategy."
    )

    headers = {
        "x-api-key": api_key,
        "anthropic-version": "2023-06-01",
        "content-type": "application/json",
    }
    payload = {
        "model": model,
        "max_tokens": 420,
        "temperature": 0.3,
        "messages": [{"role": "user", "content": prompt}],
    }

    try:
        response = post_json_with_retries(
            ANTHROPIC_MESSAGES_URL,
            payload=payload,
            headers=headers,
            timeout=25,
            retries=2,
            backoff_factor=1.0,
        )
    except Exception:
        return []

    text = _extract_text(response)
    if not text:
        return []

    return _to_recommendations(text, limit=4)
