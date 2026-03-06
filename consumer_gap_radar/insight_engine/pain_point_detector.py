from __future__ import annotations

import re
from typing import Dict, Iterable, List

COMPLAINT_KEYWORDS = [
    "irritation",
    "smell",
    "dry",
    "breakout",
    "leak",
    "sticky",
    "burn",
    "expensive",
    "ineffective",
]

COMPLAINT_LEXICON = {
    "irritation": ["irritation", "irritated", "itchy", "rash", "stings"],
    "smell": ["smell", "odor", "odour", "stinky", "fragrance"],
    "dry": ["dry", "dryness", "dehydrated", "flaky", "tight"],
    "breakout": ["breakout", "breakouts", "acne", "pimples", "clogged pores"],
    "leak": ["leak", "leaks", "leaking", "spill", "drips"],
    "sticky": ["sticky", "greasy", "tacky", "gooey", "residue"],
    "burn": ["burn", "burning", "tingle", "stinging", "redness"],
    "expensive": ["expensive", "pricey", "overpriced", "costly"],
    "ineffective": ["ineffective", "doesn't work", "didn't work", "no results", "useless"],
}

_PATTERN_MAP = {
    key: re.compile(
        "|".join(rf"\b{re.escape(term)}\b" for term in terms),
        flags=re.IGNORECASE,
    )
    for key, terms in COMPLAINT_LEXICON.items()
}



def detect_pain_points(texts: Iterable[str]) -> Dict[str, int]:
    """Count complaint intensity using canonical pain points + synonym lexicon."""
    counts = {keyword: 0 for keyword in COMPLAINT_KEYWORDS}

    for text in texts or []:
        if not text:
            continue
        for keyword, pattern in _PATTERN_MAP.items():
            counts[keyword] += len(pattern.findall(text))

    return counts



def _trim_text(value: str, max_chars: int = 240) -> str:
    cleaned = " ".join((value or "").split())
    if len(cleaned) <= max_chars:
        return cleaned
    return f"{cleaned[: max_chars - 3]}..."



def extract_evidence_snippets(records: Iterable[Dict[str, object]] | Iterable[str], top_n: int = 8) -> List[Dict[str, object]]:
    """Return top complaint-bearing snippets for explainable insights."""
    ranked: List[Dict[str, object]] = []

    for item in records or []:
        if isinstance(item, str):
            text = item
            source_url = "https://www.reddit.com"
            upvotes = 0
            comments = 0
        else:
            text = str(item.get("text", ""))
            source_url = str(item.get("source_url", "https://www.reddit.com"))
            upvotes = int(item.get("upvotes", 0) or 0)
            comments = int(item.get("num_comments", 0) or 0)

        if not text:
            continue

        matched = [key for key, pattern in _PATTERN_MAP.items() if pattern.search(text)]
        if not matched:
            continue

        score = (len(matched) * 2.0) + (upvotes / 150.0) + (comments / 90.0)
        ranked.append(
            {
                "score": score,
                "text": _trim_text(text),
                "source_url": source_url,
                "pain_points": sorted(set(matched)),
            }
        )

    ranked.sort(key=lambda item: item["score"], reverse=True)

    seen = set()
    output: List[Dict[str, object]] = []
    for item in ranked:
        dedupe_key = item["text"].lower()
        if dedupe_key in seen:
            continue
        seen.add(dedupe_key)
        output.append(
            {
                "text": item["text"],
                "source_url": item["source_url"],
                "pain_points": item["pain_points"],
            }
        )
        if len(output) >= top_n:
            break

    return output
