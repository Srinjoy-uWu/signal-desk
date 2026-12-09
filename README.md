# SIGNAL DESK

> **Disclaimer:** Research and educational prototype only. **Paper trading only** — no brokerage integration, no credentials, no real-money orders, and not financial advice.

## Project Purpose
SIGNAL DESK is an AI-assisted equity research and paper-portfolio prototype built for the PromptWaves hackathon. It pairs a deterministic Python quantitative, forecasting, and risk-control core with multi-perspective LLM analysis (Bull, Bear, Quant, and Judge) grounded in sentence-level evidence citations and manipulation-resistant document handling.

## Architecture (Stage 0 Placeholder)
See [ARCHITECTURE.md](ARCHITECTURE.md) for the full component layout, API contracts, data-flow diagram, and security boundaries:
- **Backend:** FastAPI (`backend/app/`) serving `/api/*` and the built React SPA (`frontend/dist`) on a single origin.
- **Frontend:** React + Vite (`frontend/`) with five screens: Overview, Company, Portfolio, Shock Lab / Feed, and Status.
- **Data & Model Boundaries:** Python owns all numbers (probabilities, weights, sector exposure, stress scaling, citation/numeric validation). LLMs operate behind a replaceable `GeminiProvider` without tool execution.

## Data Sources & Market Adapter (Stage 1)
- **Market data provider:** Yahoo Finance via `yfinance` (`1.8.0`) behind a provider-neutral `MarketDataProvider` interface.
- **Initial instruments:** `HDFCBANK.NS` (HDFC Bank Ltd) and `^NSEI` (NIFTY 50 Index), ~24 months (`period="2y"`) of completed daily EOD candles (`1d_eod`).
- **Provenance & caching:** Every response exposes `provider`, `symbol`, `retrieved_at_utc`, `observed_market_date`, `currency`, `interval`, `cache_status` (`hit` / `miss` / `stale` / `unavailable`), and `freshness_status`. Cached in the system temp dir with configurable TTL (`900s` default) and stale-data fallback if the provider is unreachable.
- **News & filings:** Best-effort; currently unavailable (no synthetic news is generated).
- **Limitations:** EOD daily close only (not live intraday); Stage 2–4 features (Gemini Debate/Judge, 20-session Forecast probability, Paper Portfolio, Shock Lab) are not yet enabled.

## Local Setup

### 1. Environment Variables
```powershell
Copy-Item .env.example .env
```
Edit `.env` locally as needed. Never commit `.env` or API keys.

### 2. Backend (Python 3.15.2 `.venv`)
```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install fastapi uvicorn pydantic-settings pytest httpx
uvicorn backend.app.main:app --reload --port 8000
```

### 3. Frontend (React + Vite)
```powershell
cd frontend
npm install
npm run dev       # Dev server on http://localhost:5173 (proxies /api -> 127.0.0.1:8000)
npm run build     # Production build to frontend/dist (served by FastAPI at http://127.0.0.1:8000)
```

## Test Commands
```powershell
.\.venv\Scripts\python.exe -m pytest -v
npm --prefix frontend run build
```

## AI-Coding-Assistant Disclosure (Placeholder)
- **Tools used:** Google Antigravity (AI coding assistant) — to be finalized with exact usage notes in Stage 5.
- **Human ownership:** All architecture, verification, and hackathon submission decisions are reviewed by the participant.
