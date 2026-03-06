# Consumer Gap Radar

Consumer Gap Radar is a FastAPI-based product discovery system that mines Reddit conversations plus Google Trends demand to detect D2C product gaps.

## What is upgraded
- Retry/backoff for external API calls.
- In-memory TTL caching for faster repeated queries.
- SQLite analysis history with replay endpoint.
- Improved pain-point detection with synonym lexicon.
- Evidence snippets tied to detected pain points.
- Confidence-aware opportunity scoring.
- Optional Anthropic-powered founder recommendations (with fallback heuristic mode).
- Expanded dashboard with heatmap, evidence panel, diagnostics, and run history.

## Setup
```bash
pip install -r requirements.txt
```

Optional config:
1. Copy `.env.example` to `.env`.
2. Fill only what you need.

## Run
```bash
uvicorn app:app --reload
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000)

## Anthropic key: required or not?
- Not required for the app to work.
- If `ANTHROPIC_API_KEY` is empty, the app uses deterministic heuristic recommendations.
- If key is provided, report mode can switch to `Anthropic` for richer strategic suggestions.

## API endpoints
- `GET /` Dashboard
- `GET /analyze/{query}` Full analysis
- `GET /history?limit=10` Recent runs
- `GET /history/{run_id}` Replay a prior run
- `GET /config` Runtime config flags (includes Anthropic enabled status)
- `GET /health` Health status
