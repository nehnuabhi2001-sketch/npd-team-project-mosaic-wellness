# Consumer Gap Radar (Placement Build)

Consumer Gap Radar is an evidence-first D2C product discovery platform that validates **real unmet consumer needs** before generating concepts.

## What this build does

- Pulls live signals from:
  - Amazon reviews (when accessible)
  - Flipkart review snippets
  - Nykaa review snippets
  - Reddit posts + comments
  - Google Trends (with fallback demand proxy if rate-limited)
- Identifies unmet-need clusters using complaint density, workaround behavior, sentiment pressure, and source diversity.
- Produces 5-10 opportunity concepts with PM-ready context:
  - market size band
  - competition intensity
  - execution risk
  - first 90-day plan
- Generates a Founder Strategy Brief and a <=500-word challenge write-up in the UI.

## Tech stack

- Backend: FastAPI
- Frontend: React (browser modules) + CSS
- Data extraction: requests + BeautifulSoup + pytrends
- Storage: SQLite

## Local run

```bash
pip install -r requirements.txt
uvicorn app:app --reload
```

Open: `http://127.0.0.1:8000`

## API endpoints

- `GET /`
- `POST /api/analyze`
- `GET /analyze/{query}` (compat route)
- `GET /health`

## Environment variables

- `ANALYSIS_CACHE_TTL` (optional, default: `900` seconds)
- `TRENDS_GEO` (optional, default: `IN`; use `US`, `IN`, etc.)
- `AMAZON_BASE_URL` (optional, default: `https://www.amazon.in`)

No Anthropic key is required for this version.

## Deployment

### Docker

```bash
docker build -t consumer-gap-radar .
docker run -p 8000:8000 consumer-gap-radar
```

### Render

1. Push repo to GitHub.
2. Create a Web Service in Render.
3. Use `render.yaml` from this repo.

## Reliability notes

- If any source is blocked/throttled, the app does not crash.
- Source health, warnings, and demand proxy status are shown in the dashboard.
- Output stays evidence-cited and PM-actionable even in degraded runs.



