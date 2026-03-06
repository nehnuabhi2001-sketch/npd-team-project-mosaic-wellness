from __future__ import annotations

from collections import Counter
from html import unescape
from statistics import mean
from typing import Dict, List

THEME_BLUEPRINTS = {
    "irritation": {
        "label": "Irritation & Sensitivity",
        "complaint_terms": ["irritation", "itch", "rash", "burn", "redness", "stinging", "sensitive"],
        "workaround_terms": ["patch test", "dilute", "alternate days", "mix with", "use less"],
        "missing_features": [
            "Dermatology-tested low-irritation formulation",
            "Clear concentration ladder for first-time users",
            "Barrier-support ingredients built into the formula",
        ],
        "concept_template": "Barrier-Safe {category} System",
        "differentiation": "Dual-phase formula: efficacy core + irritation shield with phased onboarding protocol.",
        "target_user": "Sensitive-skin users who churn after adverse reactions.",
    },
    "packaging": {
        "label": "Packaging Reliability",
        "complaint_terms": ["leak", "broken", "damaged", "pump", "packaging", "spilled", "cracked"],
        "workaround_terms": ["tape", "transfer", "store upright", "travel bag", "wrap"],
        "missing_features": [
            "Airless leak-proof dispensing",
            "Travel-safe lock mechanism",
            "Oxidation-resistant opaque packaging",
        ],
        "concept_template": "Leak-Proof {category} Delivery Format",
        "differentiation": "Mechanically validated packaging with drop-test and travel-proof guarantee.",
        "target_user": "Frequent travelers and users frustrated by product wastage.",
    },
    "smell": {
        "label": "Smell / Fragrance Acceptance",
        "complaint_terms": ["smell", "odor", "odour", "fragrance", "scent", "stinks"],
        "workaround_terms": ["mask", "mix", "use only at night", "rinse quickly"],
        "missing_features": [
            "Fragrance-free or low-odor variant",
            "Ingredient transparency around scent contributors",
            "Consumer-selectable scent profile",
        ],
        "concept_template": "Low-Odor {category} Variant",
        "differentiation": "Odor-neutralization without reducing active ingredient stability.",
        "target_user": "Users avoiding daily use due to strong smell fatigue.",
    },
    "dryness": {
        "label": "Dryness & Barrier Damage",
        "complaint_terms": ["dry", "dehydrated", "tight", "flaky", "peel", "dryness"],
        "workaround_terms": ["layer moisturizer", "sandwich", "skip days", "add oil", "seal with"],
        "missing_features": [
            "Humectant + barrier-lipid co-formulation",
            "Climate-adaptive hydration profile",
            "Usage protocol by skin type",
        ],
        "concept_template": "Hydration-Lock {category} Formula",
        "differentiation": "Clinical hydration retention targets alongside core efficacy claims.",
        "target_user": "Users who abandon products due to dryness side effects.",
    },
    "oxidation": {
        "label": "Stability / Oxidation",
        "complaint_terms": ["oxidized", "turned orange", "yellow", "went bad", "unstable", "degrade"],
        "workaround_terms": ["refrigerate", "small bottle", "keep in dark", "finish quickly"],
        "missing_features": [
            "Stabilized active system with shelf-life transparency",
            "Batch freshness indicator",
            "Smaller-dose replenishment options",
        ],
        "concept_template": "Stability-Guard {category} Formula",
        "differentiation": "Oxidation-tracking and freshness assurance integrated into product lifecycle.",
        "target_user": "High-intent users losing trust due to premature product degradation.",
    },
    "ineffective": {
        "label": "Perceived Ineffectiveness",
        "complaint_terms": ["didn't work", "doesn't work", "not effective", "no result", "waste", "useless"],
        "workaround_terms": ["increase concentration", "switch brands", "combine actives", "double use"],
        "missing_features": [
            "Outcome-based claims with expected timeline",
            "User segmentation by concern severity",
            "Progress tracking guidance",
        ],
        "concept_template": "Outcome-Verified {category} Program",
        "differentiation": "Usage protocol + measurable progress checkpoints to reduce perceived non-performance.",
        "target_user": "Users cycling through products without visible results.",
    },
    "texture": {
        "label": "Texture & Wearability",
        "complaint_terms": ["sticky", "greasy", "heavy", "residue", "tacky"],
        "workaround_terms": ["use tiny amount", "night only", "mix with", "blot"],
        "missing_features": [
            "Fast-absorb, low-residue texture system",
            "Layering compatibility with sunscreen/makeup",
            "Humidity-tested finish",
        ],
        "concept_template": "Fast-Absorb {category} Texture",
        "differentiation": "Performance texture engineered for daily wear in humid climates.",
        "target_user": "Users dropping off due to poor daytime usability.",
    },
    "breakout": {
        "label": "Breakout / Comedogenic Risk",
        "complaint_terms": ["breakout", "breakouts", "acne", "pimples", "clogged", "comedogenic"],
        "workaround_terms": ["spot use", "alternate", "short contact", "switch routine"],
        "missing_features": [
            "Non-comedogenic validation",
            "Acne-prone skin variant",
            "Irritation-safe active pairing",
        ],
        "concept_template": "Acne-Safe {category} Variant",
        "differentiation": "Comedogenic-risk controlled formulation with dermatologist validation.",
        "target_user": "Acne-prone users avoiding efficacy products due to breakout fear.",
    },
}

GENERIC_WORKAROUND_TERMS = [
    "mix",
    "dilute",
    "alternate",
    "use less",
    "pair with",
    "add oil",
    "patch test",
    "refrigerate",
    "store upright",
    "transfer",
]

NEGATIVE_TERMS = [
    "hate",
    "worse",
    "bad",
    "awful",
    "disappointed",
    "never again",
    "waste",
    "burn",
    "irritation",
    "breakout",
    "refund",
]

DESIRE_TERMS = [
    "wish",
    "need",
    "looking for",
    "would love",
    "can't find",
    "hard to find",
    "if only",
]

MARKETPLACE_SOURCES = {"amazon", "flipkart", "nykaa"}


def _clean_text(value: str) -> str:
    raw = unescape(str(value or "")).replace("\u200b", " ")
    return " ".join(raw.split())


def _is_low_quality_text(text: str) -> bool:
    tokens = text.lower().split()
    if len(text) < 32 or len(tokens) < 6:
        return True

    unique_ratio = len(set(tokens)) / max(len(tokens), 1)
    alpha_ratio = sum(char.isalpha() for char in text) / max(len(text), 1)

    if unique_ratio < 0.32:
        return True
    if alpha_ratio < 0.45:
        return True
    return False


def _to_text(record: Dict) -> str:
    fields = [
        record.get("review_text", ""),
        record.get("review_title", ""),
        record.get("text", ""),
        record.get("title", ""),
    ]
    return _clean_text(" ".join(value for value in fields if value))


def _to_url(record: Dict) -> str:
    return str(record.get("review_url") or record.get("product_url") or record.get("url") or "")


def _to_source(record: Dict) -> str:
    source = str(record.get("source", "unknown")).strip().lower()
    return source if source else "unknown"


def _to_rating(record: Dict):
    value = record.get("rating")
    if isinstance(value, (int, float)):
        return float(value)
    return None


def _snippet(text: str, max_chars: int = 220) -> str:
    clean = _clean_text(text)
    if len(clean) <= max_chars:
        return clean
    return f"{clean[: max_chars - 3]}..."


def _normalize_records(marketplace_reviews: List[Dict], reddit_discussions: List[Dict]) -> List[Dict]:
    records: List[Dict] = []
    seen = set()

    for row in marketplace_reviews:
        text = _to_text(row)
        if not text or _is_low_quality_text(text):
            continue

        source = _to_source(row)
        dedupe_key = (source, text.lower())
        if dedupe_key in seen:
            continue
        seen.add(dedupe_key)

        records.append(
            {
                "source": source,
                "text": text,
                "url": _to_url(row),
                "rating": _to_rating(row),
                "upvotes": 0,
                "record_type": "review",
            }
        )

    for row in reddit_discussions:
        text = _to_text(row)
        if not text or _is_low_quality_text(text):
            continue

        source = _to_source(row)
        dedupe_key = (source, text.lower())
        if dedupe_key in seen:
            continue
        seen.add(dedupe_key)

        records.append(
            {
                "source": source,
                "text": text,
                "url": _to_url(row),
                "rating": None,
                "upvotes": int(row.get("score", 0) or 0),
                "record_type": "discussion",
            }
        )

    return records


def _has_any(text_lower: str, terms: List[str]) -> bool:
    return any(term in text_lower for term in terms)


def _build_theme_stats(records: List[Dict]) -> Dict[str, Dict]:
    stats = {
        theme: {
            "mentions": 0,
            "workaround_mentions": 0,
            "negative_mentions": 0,
            "desire_mentions": 0,
            "sources": set(),
            "records": [],
            "term_hits": Counter(),
        }
        for theme in THEME_BLUEPRINTS
    }

    for record in records:
        text = record["text"]
        text_lower = text.lower()

        generic_workaround = _has_any(text_lower, GENERIC_WORKAROUND_TERMS)
        negative_signal = _has_any(text_lower, NEGATIVE_TERMS) or (
            record.get("rating") is not None and record.get("rating") <= 3.0
        )
        desire_signal = _has_any(text_lower, DESIRE_TERMS)

        for theme, blueprint in THEME_BLUEPRINTS.items():
            hit_terms = [term for term in blueprint["complaint_terms"] if term in text_lower]
            if not hit_terms:
                continue

            item = stats[theme]
            item["mentions"] += 1
            item["term_hits"].update(hit_terms)
            item["sources"].add(record["source"])

            theme_workaround = _has_any(text_lower, blueprint["workaround_terms"])
            if generic_workaround or theme_workaround:
                item["workaround_mentions"] += 1

            if negative_signal:
                item["negative_mentions"] += 1

            if desire_signal:
                item["desire_mentions"] += 1

            record_score = (record.get("upvotes", 0) / 18.0) + (1.0 if record["record_type"] == "review" else 0.6)
            if negative_signal:
                record_score += 0.8
            if theme_workaround or generic_workaround:
                record_score += 0.6

            item["records"].append(
                {
                    "score": record_score,
                    "source": record["source"],
                    "url": record["url"],
                    "quote": _snippet(text),
                    "record_type": record["record_type"],
                }
            )

    return stats


def _sorted_citations(theme_stat: Dict, source_filter: str | None = None, limit: int = 5) -> List[Dict]:
    rows = []
    for row in theme_stat["records"]:
        if source_filter == "marketplace" and row["source"] not in MARKETPLACE_SOURCES:
            continue
        if source_filter == "reddit" and not row["source"].startswith("reddit"):
            continue
        rows.append(row)

    rows.sort(key=lambda entry: entry["score"], reverse=True)

    output: List[Dict] = []
    seen = set()
    for row in rows:
        key = row["quote"].lower()
        if key in seen:
            continue
        seen.add(key)
        output.append(
            {
                "source": row["source"],
                "url": row["url"],
                "quote": row["quote"],
            }
        )
        if len(output) >= limit:
            break
    return output


def _confidence_label(mentions: int, source_count: int) -> str:
    if mentions >= 28 and source_count >= 3:
        return "High"
    if mentions >= 14 and source_count >= 2:
        return "Moderate"
    return "Early"


def _market_size_band(trend_latest: int, mentions: int) -> str:
    signal = (trend_latest * 0.62) + (min(mentions, 80) * 0.38)
    if signal >= 72:
        return "$25M-$60M wedge (large and active demand)"
    if signal >= 48:
        return "$10M-$25M wedge (commercially attractive)"
    return "$3M-$10M wedge (niche but buildable)"


def _competition_intensity(marketplace_count: int, theme_gap_score: float) -> str:
    if marketplace_count >= 140 and theme_gap_score < 6.2:
        return "High"
    if marketplace_count >= 60:
        return "Moderate"
    return "Low"


def _competition_penalty(label: str) -> float:
    return {"High": 0.9, "Moderate": 0.45, "Low": 0.15}.get(label, 0.45)


def _overall_confidence(total_records: int, distinct_sources: int) -> str:
    if total_records >= 220 and distinct_sources >= 4:
        return "high"
    if total_records >= 100 and distinct_sources >= 2:
        return "medium"
    return "low"


def _build_unmet_needs(theme_rankings: List[Dict], top_n: int = 3) -> List[Dict]:
    unmet_needs: List[Dict] = []

    for row in theme_rankings[:top_n]:
        unmet_needs.append(
            {
                "need_title": row["label"],
                "unmet_need_statement": (
                    f"Consumers repeatedly report {row['label'].lower()} issues and rely on workarounds, "
                    "indicating incumbent solutions are not reliably solving the core problem."
                ),
                "why_unmet": (
                    f"Workaround prevalence is {row['workaround_rate_pct']}% with confidence level {row['confidence']} "
                    f"across sources: {', '.join(row['sources']) or 'limited'}"
                ),
                "evidence_count": row["mentions"],
                "source_coverage": row["sources"],
                "confidence": row["confidence"],
                "gap_score": row["gap_score"],
                "citations": row["citations"][:3],
            }
        )

    return unmet_needs


def _build_submission_writeup(
    category: str,
    unmet_needs: List[Dict],
    signal_summary: Dict,
    top_opportunities: List[Dict],
) -> str:
    need_names = ", ".join(need["need_title"] for need in unmet_needs[:3]) or "core pain-point clusters"
    top_opportunity_title = top_opportunities[0]["opportunity_title"] if top_opportunities else "the top validated concept"

    return (
        f"This system was designed to answer one question for the '{category}' category: where does real unmet demand exist that "
        "current D2C products are failing to serve? Instead of generating broad idea lists, the engine triangulates live marketplace "
        "reviews (Amazon, Flipkart, Nykaa where available), Reddit discussions, and Google Trends demand data. The strongest insight "
        f"clusters in this run were {need_names}. These gaps matter because consumers are not only complaining, they are also describing "
        "workarounds, which is a stronger indicator of unmet need than complaint keywords alone.\n\n"
        "The ranking logic prioritizes need clusters with high complaint density, workaround frequency, negative outcome signals, and "
        "multi-source confirmation. Each opportunity concept is tied to direct cited snippets and scored using demand strength, evidence "
        "depth, and competitive pressure. This reduces the risk of producing wishful concepts.\n\n"
        f"The highest-priority concept in this run is '{top_opportunity_title}'. Signal confidence is "
        f"{signal_summary.get('analysis_confidence', 'medium')} with source mix '{signal_summary.get('source_mix', 'mixed')}'. "
        "Design choices focused on reliability under real-world data failures: source health reporting, graceful fallback behavior, and "
        "transparent evidence citations so product managers can validate decisions quickly and move into experiments (MVP, pricing, and "
        "positioning) without waiting for a separate research cycle."
    )


def _build_founder_report(
    category: str,
    unmet_needs: List[Dict],
    opportunities: List[Dict],
    summary: Dict,
    trend_data: Dict,
    total_records: int,
    distinct_sources: int,
) -> Dict:
    top_concept = opportunities[0] if opportunities else {}
    top_need = unmet_needs[0] if unmet_needs else {}

    trend_latest = int(trend_data.get("latest_interest", 0) or 0)
    trend_growth = float(trend_data.get("growth_3m", 0) or 0)

    if total_records >= 220 and distinct_sources >= 4:
        signal_quality = "High"
    elif total_records >= 100 and distinct_sources >= 2:
        signal_quality = "Moderate"
    else:
        signal_quality = "Early"

    evidence_highlights = []
    for need in unmet_needs[:3]:
        for citation in need.get("citations", [])[:2]:
            evidence_highlights.append(
                {
                    "need": need.get("need_title", ""),
                    "source": citation.get("source", ""),
                    "url": citation.get("url", ""),
                    "quote": citation.get("quote", ""),
                }
            )

    evidence_highlights = evidence_highlights[:6]

    competition_intensity = str(top_concept.get("competition_intensity", "Moderate"))
    execution_risk = str(top_concept.get("execution_risk", "Medium"))

    risks = [
        f"Competitive response risk: {competition_intensity} intensity in incumbent landscape.",
        f"Execution risk currently rated {execution_risk}; requires fast validation loop and controlled claims.",
    ]

    if signal_quality == "Early":
        risks.append("Evidence depth is early; expand source count before committing manufacturing spend.")
    if trend_latest < 30:
        risks.append("Demand depth is still forming; test messaging and bundle strategy before scale.")

    return {
        "category": category,
        "investment_thesis": summary.get("high_level_gap", ""),
        "why_now": (
            f"Demand signal is {trend_latest}/100 with 3-month growth {trend_growth}%. "
            f"Observed signal quality is {signal_quality} from {total_records} records across {distinct_sources} sources."
        ),
        "validated_unmet_needs": [need.get("need_title", "") for need in unmet_needs[:3]],
        "top_opportunity": top_concept.get("opportunity_title", ""),
        "opportunity_wedge": top_need.get("unmet_need_statement", ""),
        "go_to_market_experiments": [
            "Run pricing and value-proposition test with a waitlist landing page and 2-3 promise variants.",
            "Recruit 30 users from complaint-heavy communities for guided product usage study.",
            "Measure complaint reduction vs benchmark products in a 4-week pilot.",
        ],
        "key_risks": risks,
        "decision_gates": [
            "Launch only if pilot shows >=30% reduction in top complaint cluster.",
            "Proceed to paid acquisition only if landing page conversion exceeds target benchmark.",
            "Finalize positioning after confirming repeat purchase intent in follow-up interviews.",
        ],
        "evidence_highlights": evidence_highlights,
    }


def analyze_consumer_gap(
    category: str,
    marketplace_reviews: List[Dict],
    reddit_discussions: List[Dict],
    trend_data: Dict,
) -> Dict:
    records = _normalize_records(marketplace_reviews, reddit_discussions)
    total_records = len(records)
    distinct_sources = len({row["source"] for row in records})

    theme_stats = _build_theme_stats(records)
    trend_latest = int(trend_data.get("latest_interest", 0) or 0)

    rankings: List[Dict] = []

    for theme, stat in theme_stats.items():
        mentions = stat["mentions"]
        if mentions == 0:
            continue

        sources_sorted = sorted(stat["sources"])
        complaint_rate = mentions / max(total_records, 1)
        workaround_rate = stat["workaround_mentions"] / max(mentions, 1)
        negative_rate = stat["negative_mentions"] / max(mentions, 1)
        desire_rate = stat["desire_mentions"] / max(mentions, 1)
        source_diversity = min(1.0, len(sources_sorted) / 4.0)

        gap_score_raw = (
            (complaint_rate * 4.0)
            + (workaround_rate * 2.0)
            + (negative_rate * 1.5)
            + (desire_rate * 1.0)
            + (source_diversity * 1.5)
        )
        gap_score = round(min(10.0, gap_score_raw * 3.0), 1)

        confidence = _confidence_label(mentions=mentions, source_count=len(sources_sorted))

        blueprint = THEME_BLUEPRINTS[theme]
        citations = _sorted_citations(stat, source_filter=None, limit=6)
        marketplace_citations = _sorted_citations(stat, source_filter="marketplace", limit=5)
        reddit_citations = _sorted_citations(stat, source_filter="reddit", limit=5)

        rankings.append(
            {
                "theme_key": theme,
                "label": blueprint["label"],
                "mentions": mentions,
                "complaint_frequency": round(complaint_rate, 3),
                "workaround_rate_pct": int(round(workaround_rate * 100)),
                "negative_rate_pct": int(round(negative_rate * 100)),
                "desire_rate_pct": int(round(desire_rate * 100)),
                "gap_score": gap_score,
                "confidence": confidence,
                "sources": sources_sorted,
                "top_terms": [term for term, _ in stat["term_hits"].most_common(4)],
                "missing_features": blueprint["missing_features"][:3],
                "citations": citations,
                "marketplace_citations": marketplace_citations,
                "reddit_citations": reddit_citations,
                "blueprint": blueprint,
            }
        )

    rankings.sort(key=lambda item: (item["gap_score"], item["mentions"]), reverse=True)

    if not rankings:
        fallback_summary = {
            "high_level_gap": (
                f"Signal density for '{category}' is currently low. Collect more conversations and reviews for stronger validation."
            ),
            "key_demand_signal": f"Trend latest interest {trend_latest} (source: {trend_data.get('source', 'unknown')}).",
            "confidence": "low",
            "evidence_depth": {"records": total_records, "source_count": distinct_sources},
        }

        empty_report = _build_founder_report(
            category=category,
            unmet_needs=[],
            opportunities=[],
            summary=fallback_summary,
            trend_data=trend_data,
            total_records=total_records,
            distinct_sources=distinct_sources,
        )

        return {
            "analysis_engine": "evidence_engine_v2",
            "pain_point_themes": [],
            "unmet_needs": [],
            "opportunities": [],
            "summary": fallback_summary,
            "founder_report": empty_report,
            "submission_writeup": _build_submission_writeup(
                category,
                [],
                {"analysis_confidence": "low", "source_mix": "limited"},
                [],
            ),
        }

    unmet_needs = _build_unmet_needs(rankings, top_n=3)

    pain_point_themes = []
    for item in rankings[:8]:
        pain_point_themes.append(
            {
                "theme": item["label"],
                "complaint_frequency": item["complaint_frequency"],
                "example_complaints": [entry["quote"] for entry in item["citations"][:4]],
                "workarounds": [entry["quote"] for entry in item["citations"][:3] if "mix" in entry["quote"].lower()][:3],
                "missing_features": item["missing_features"][:2],
                "gap_score": item["gap_score"],
                "confidence": item["confidence"],
            }
        )

    marketplace_count = len(marketplace_reviews)
    opportunities = []

    for item in rankings[:8]:
        blueprint = item["blueprint"]
        competition_intensity = _competition_intensity(
            marketplace_count=marketplace_count,
            theme_gap_score=item["gap_score"],
        )

        demand_component = min(3.0, trend_latest / 34.0)
        gap_component = min(3.8, item["gap_score"] / 2.2)
        evidence_component = min(2.3, item["mentions"] / 15.0)
        source_component = min(1.2, len(item["sources"]) / 2.2)

        opportunity_score = round(
            max(
                1.0,
                min(
                    10.0,
                    1.2
                    + demand_component
                    + gap_component
                    + evidence_component
                    + source_component
                    - _competition_penalty(competition_intensity),
                ),
            ),
            1,
        )

        opportunity_title = blueprint["concept_template"].format(category=category.title())

        opportunity = {
            "opportunity_title": opportunity_title,
            "consumer_problem": (
                f"Consumers in {category} repeatedly experience {item['label'].lower()} and report unreliable outcomes with current options."
            ),
            "unmet_need": item["label"],
            "target_user": blueprint["target_user"],
            "evidence_from_reviews": [f"[{c['source']}] {c['quote']}" for c in item["marketplace_citations"][:4]],
            "evidence_from_reddit": [f"[{c['source']}] {c['quote']}" for c in item["reddit_citations"][:4]],
            "evidence_citations": item["citations"][:6],
            "trend_signal": (
                f"Latest interest {trend_latest} ({trend_data.get('source', 'unknown')}), "
                f"3-month growth {trend_data.get('growth_3m', 0)}%."
            ),
            "proposed_product_concept": (
                f"Launch a {category} product line focused on {item['label'].lower()} with explicit protocol-based usage guidance."
            ),
            "differentiation": blueprint["differentiation"],
            "market_size_estimate": _market_size_band(trend_latest=trend_latest, mentions=item["mentions"]),
            "competition_intensity": competition_intensity,
            "execution_risk": "Medium" if competition_intensity in {"Low", "Moderate"} else "Medium-High",
            "first_90_day_plan": [
                "Run 30 customer interviews from complaint-heavy communities to validate formulation priorities.",
                "Ship landing-page + preorder test for top value proposition and price point.",
                "Prototype packaging/formula variant and benchmark complaint reduction vs current alternatives.",
            ],
            "opportunity_score": opportunity_score,
            "proof_confidence": item["confidence"],
        }
        opportunities.append(opportunity)

    opportunities.sort(key=lambda row: row["opportunity_score"], reverse=True)

    summary = {
        "high_level_gap": (
            f"{category.title()} buyers show repeat unresolved pain around {unmet_needs[0]['need_title'].lower()}, "
            "with clear workaround behavior indicating unmet product-market fit."
        ),
        "key_demand_signal": (
            f"Demand trend latest interest {trend_latest} from {trend_data.get('source', 'unknown')} "
            f"with growth {trend_data.get('growth_3m', 0)}%."
        ),
        "confidence": _overall_confidence(total_records=total_records, distinct_sources=distinct_sources),
        "top_unmet_need": unmet_needs[0]["need_title"],
        "recommended_focus": opportunities[0]["opportunity_title"] if opportunities else "Collect additional signal data",
        "evidence_depth": {"records": total_records, "source_count": distinct_sources},
    }

    founder_report = _build_founder_report(
        category=category,
        unmet_needs=unmet_needs,
        opportunities=opportunities,
        summary=summary,
        trend_data=trend_data,
        total_records=total_records,
        distinct_sources=distinct_sources,
    )

    submission_writeup = _build_submission_writeup(
        category=category,
        unmet_needs=unmet_needs,
        signal_summary={"analysis_confidence": summary["confidence"], "source_mix": "marketplace + communities"},
        top_opportunities=opportunities,
    )

    return {
        "analysis_engine": "evidence_engine_v2",
        "pain_point_themes": pain_point_themes,
        "unmet_needs": unmet_needs,
        "opportunities": opportunities[:10],
        "summary": summary,
        "founder_report": founder_report,
        "submission_writeup": submission_writeup,
    }


def aggregate_signal_summary(marketplace_reviews: List[Dict], reddit_discussions: List[Dict], trend_data: Dict) -> Dict:
    review_ratings = [entry.get("rating") for entry in marketplace_reviews if isinstance(entry.get("rating"), (float, int))]
    avg_rating = round(mean(review_ratings), 2) if review_ratings else None

    complaint_terms = Counter()
    source_breakdown = Counter()

    for entry in marketplace_reviews:
        source_breakdown[str(entry.get("source", "unknown")).lower()] += 1
        for term in entry.get("complaint_signals", []):
            complaint_terms[term] += 1

    reddit_posts = 0
    reddit_comments = 0
    for row in reddit_discussions:
        source = str(row.get("source", ""))
        if source == "reddit_post":
            reddit_posts += 1
        elif source == "reddit_comment":
            reddit_comments += 1

    source_breakdown["reddit_posts"] = reddit_posts
    source_breakdown["reddit_comments"] = reddit_comments

    return {
        "marketplace_review_count": len(marketplace_reviews),
        "amazon_review_count": source_breakdown.get("amazon", 0),
        "flipkart_review_count": source_breakdown.get("flipkart", 0),
        "nykaa_review_count": source_breakdown.get("nykaa", 0),
        "reddit_discussion_count": len(reddit_discussions),
        "reddit_post_count": reddit_posts,
        "reddit_comment_count": reddit_comments,
        "avg_marketplace_rating": avg_rating,
        "top_complaint_terms": [{"term": term, "count": count} for term, count in complaint_terms.most_common(10)],
        "trend_latest_interest": trend_data.get("latest_interest", 0),
        "trend_growth_3m": trend_data.get("growth_3m", 0),
        "trend_source": trend_data.get("source", "unknown"),
        "source_breakdown": dict(source_breakdown),
        "unique_source_count": len([src for src, count in source_breakdown.items() if count > 0]),
    }
