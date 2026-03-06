from __future__ import annotations

from typing import Dict, List, Optional

from pydantic import BaseModel, Field


class EvidenceSnippet(BaseModel):
    text: str
    source_url: str
    pain_points: List[str] = Field(default_factory=list)


class Opportunity(BaseModel):
    title: str
    pain_point: str
    count: int
    rationale: str
    priority: str


class OpportunityScore(BaseModel):
    score: float
    classification: str
    confidence: float
    signal_breakdown: Dict[str, float]


class MarketOpportunity(BaseModel):
    estimated_market_value: int
    market_label: str
    demand_index: float


class CompetitionGap(BaseModel):
    gap_score: float
    insight: str


class FounderReport(BaseModel):
    category: str
    market_opportunity: Dict[str, str | float]
    competition_gap: Dict[str, str | float]
    top_opportunity: Dict[str, str | int]
    strategic_recommendations: List[str]
    opportunity_strength: Dict[str, str | float]
    report_mode: str


class TrendDetails(BaseModel):
    latest: int
    average: float
    momentum: str


class SourceDiagnostics(BaseModel):
    reddit_documents: int
    evidence_items: int
    complaint_mentions: int


class AnalysisResponse(BaseModel):
    run_id: Optional[int] = None
    query: str
    generated_at: str
    trend_score: int
    trend_details: TrendDetails
    discussion_volume: int
    ai_mode: str
    cache_hit: bool
    pain_points: Dict[str, int]
    evidence_snippets: List[EvidenceSnippet]
    top_opportunities: List[Opportunity]
    market_opportunity: MarketOpportunity
    competition_gap: CompetitionGap
    opportunity_score: OpportunityScore
    founder_report: FounderReport
    source_diagnostics: SourceDiagnostics


class HistoryItem(BaseModel):
    run_id: int
    query: str
    generated_at: str
    trend_score: int
    discussion_volume: int
    opportunity_score: float
    classification: str


class HealthResponse(BaseModel):
    status: str
    app_env: str
    cache_ttl_seconds: int
    anthropic_enabled: bool
