# SIGNAL DESK — Implementation Status

**Last Updated:** 2026-12-10T17:51+05:30
**Current Stage:** Stages 0–4 + Pillars 1–4 + Full EN/Hindi Debate & Light/Dark Theme Toggle complete; ready for Round 1 & Render deployment

## Stage Checklist

- [x] **Stage 0 — Repo and app skeleton**
  - [x] Initialized Git repo, `.gitignore` (ignoring `.env`, `.venv/`, `node_modules/`, `frontend/dist/`, caches, secrets), `.env.example`, `pyproject.toml`, `README.md`
  - [x] Verified Python 3.15.2 `.venv` (`pip 26.2.2`) and installed minimal Stage 0 dependencies (`fastapi-0.166.0`, `uvicorn-0.56.0`, `pydantic-settings-2.16.4`, `pytest-9.2.0`, `httpx-0.29.0`) with compatible `pydantic_core-2.50.5-cp315-cp315-win_amd64.whl`
  - [x] Created FastAPI app shell (`/api/health`, `/api/status`, single-origin `frontend/dist` SPA serving) and React/Vite frontend shell with 5 screens (Overview, Company, Portfolio, Shock Lab / Feed, Status) and persistent paper-only/non-advice disclaimer
  - [x] **Gate verified:**
    - `.\.venv\Scripts\python.exe -m pytest -v` → **3 passed in 0.76s** (`test_health_endpoint`, `test_status_endpoint`, `test_single_origin_spa_serving`)
    - `npm --prefix frontend run build` → **built in 495ms** (`tsc -b && vite build`, 36 modules)
    - Local `uvicorn` probe → `GET /api/health` returned `200`, `GET /` returned `200` serving built SPA
    - `git status --short` → `.env`, `.venv/`, `frontend/node_modules/`, `frontend/dist/` not tracked

- [x] **Stage 1 — Real-data vertical slice**
  - [x] Implemented `MarketDataProvider` (`backend/app/adapters/market/base.py`) and `YFinanceMarketDataProvider` (`yfinance_adapter.py`) for `HDFCBANK.NS` + `^NSEI` (completed daily EOD candles only, NaN/malformed/holiday/intraday-cutoff handling)
  - [x] Implemented ephemeral `MarketDataCache` (`backend/app/core/cache.py`) with TTL (`900s`), hit/miss/stale/unavailable tracking, and provenance (`provider`, `retrieved_at_utc`, `observed_market_date`, `interval`, `is_fixture`)
  - [x] Implemented deterministic Python `quant.py` (latest close, daily/cumulative returns, annualised volatility, relative performance vs `^NSEI`, insufficient-history guard) and `market_service.py` + `/api/companies`, `/api/company/{symbol}/market`, `/api/market/refresh`
  - [x] Connected frontend `OverviewPage` and `CompanyPage` to real backend market APIs with loading, stale, and unavailable states; kept Portfolio and Shock Lab as honest empty states
  - [x] **Gate verified:**
    - `.\.venv\Scripts\python.exe -m pytest -v` → **14 passed in 15.32s** (3 Stage 0 + 11 Stage 1 mocked/deterministic tests)
    - Live `yfinance` smoke test (`BypassSandbox: true`): `HDFCBANK.NS` (`496` EOD bars, `2026-12-09`, close `866.5`), `^NSEI` (`495` EOD bars, `2026-12-09`, close `25963.3496`)
    - `npm --prefix frontend run build` → **built in 5.91s** (`tsc -b && vite build`, 36 modules)
    - Live FastAPI probe → `/api/health`, `/api/status`, `/api/companies`, `/api/company/HDFCBANK.NS/market`, and `/` all returned `200` with cached real data (`hit`, `fresh`)

- [x] **Stage 2 — Research desk and citations**
  - [x] Installed `google-genai-3.8.0` in Python 3.15.2 `.venv` and added `GEMINI_MAX_CONCURRENCY=2`, `GEMINI_CACHE_TTL_SECONDS=1800` to `config.py`
  - [x] Implemented `GeminiProvider` (`backend/app/adapters/llm/gemini_provider.py`) with `generate_content` only, runtime model discovery via `client.models.list()`, and strict Pydantic validation (`extra="forbid"`)
  - [x] Implemented `evidence_registry.py` (deterministic `EV-<doc_id>#s<n>` splitting, SHA-256 `evidence_hash`, `page_number` field, explicit `unavailable_feeds`) and `citations.py` (exact ID trace, `UNSUPPORTED` flagging, `mechanical_guardrail` numeric normalization & direction checks)
  - [x] Implemented `agents.py` (Bull, Bear, Quant with `asyncio.Semaphore(2)` + Judge with English plain-language & Hindi explanations; `evidence_hash` caching; honest `unavailable`/quota fallback)
  - [x] Added `GET /api/company/{symbol}/analysis`, updated `GET /api/status`, and connected `CompanyPage` (Debate/Evidence/Forecast tabs + `TrustBadge` + `CitationTrace`) and `StatusPage`
  - [x] **Gate verified:**
    - `.\.venv\Scripts\python.exe -m pytest -v` → **24 passed** (Stage 0, 1, and 2 deterministic unit tests)
    - `npm --prefix frontend run build` → `tsc -b && vite build` succeeded (`38` modules)
    - Live API probe: runtime discovery selected `gemini-3.8-flash`; live `generate_content` returned `503 UNAVAILABLE` (high demand) and the app returned an explicit `unavailable` state without fabricating a thesis

- [x] **Stage 3 — Forecast and risk**
  - [x] Implemented Python `forecast.py` (`{X}% probability to beat NIFTY 50 over 4 weeks (20 trading sessions)`, non-overlapping 20-session windows, base-rate shrinkage, chronological Brier score, `provisional`/`calibrated` status & limitations)
  - [x] Implemented Python `portfolio.py` (inverse-volatility sizing, `Financials` bucket for `HDFCBANK.NS`/`ICICIBANK.NS`/`SBIN.NS`, `validate_and_repair_allocation()`, stress scenarios, forced cash scaling with pre/post audit log)
  - [x] Added `GET /api/portfolio`, replaced Stage 2 forecast placeholder in `GET /api/company/{symbol}/analysis` & `GET /api/companies`, and connected `CompanyPage`, `PortfolioPage`, and `OverviewPage`
  - [x] **Gate verified:**
    - `.\.venv\Scripts\python.exe -m pytest -v` → **32 passed in 2.79s** (all Stage 0, 1, 2, and 3 tests)
    - `npm --prefix frontend run build` → `tsc -b && vite build` succeeded in `568ms` (`38` modules)
    - Live API probe: `HDFCBANK.NS` forecast `37.0% probability to beat NIFTY 50 over 4 weeks (20 trading sessions)` (`calibrated`, `24` non-overlapping windows, Brier `0.2315` vs `0.25`); `GET /api/portfolio` `status: ready` across all 8 NSE tickers (`Financials: 0.3189`, `CASH: 0.2232`, stress scaling triggered `0.0874 -> 0.0799`)

- [x] **Stage 4 — Shock Lab and manipulation defense**
  - [x] Installed `pypdf-7.3.1` and `python-multipart-0.0.34` in Python 3.15.2 `.venv` and updated `pyproject.toml`
  - [x] Implemented `audit.py`, `sanitization.py` (NFKC, zero-width & HTML-comment strip, EN/paraphrased/Hindi/Hinglish injection scan + audit log), and `evidence_registry.py` Hindi danda (`।`) sentence splitting
  - [x] Implemented `pdf_extractor.py` (offline `pypdf`, 5 MB / 25 page limits, page provenance `EV-<id>#p<page>s<n>`, explicit HTTP 400 for malformed/encrypted/image-only PDFs)
  - [x] Implemented `url_fetcher.py` (exact-host HTTPS allowlist `rbi.org.in` / `nseindia.com`, no credentials/IP-literals/non-443 ports, `follow_redirects=False` rejecting 3xx, private-IP DNS block, 5s timeout & 512 KB cap)
  - [x] Implemented `shock_lab.py` & `api/feed.py` (`GET/POST /api/feed`, `POST /api/feed/upload-pdf`, `POST /api/feed/{id}/verify`, `POST /api/feed/{id}/rerun`) + `ShockLabPage`, `SideBySideThesis`, and `StatusPage` audit stats
  - [x] **Gate verified:**
    - `.\.venv\Scripts\python.exe -m pytest -v` → **52 passed in 2.97s** (all Stage 0–4 tests)
    - `npm --prefix frontend run build` → `tsc -b && vite build` succeeded in `504ms` (`39` modules)
    - Live probe: fake allegation + injection + lookalike URL (`rbi.org.in.attacker.example`) stripped injection, stayed `UNVERIFIED`, reused cached Base analysts (`cache_reused: True`), kept `base_prob=37.0` unchanged, and rendered `IF TRUE` Scenario (`34.0`, `-3.0 pp`); hypothetical macro shock applied `-4.0 pp` `judgement overlay, not model-calibrated` (`33.0`) with `port_valid: True`

- [x] **Pillars 1–4 — Expanded Universe, Live Sanitized News & Dark Obsidian Terminal UI**
  - [x] Expanded `watchlist_symbols` to 15 NSE equities (`HDFCBANK.NS` .. `AXISBANK.NS`) + 5 Indian indices (`^NSEI`, `^BSESN`, `^NSEBANK`, `^CNXIT`, `^CNXPHARMA`) with batched `yf.download` `fetch_many_eod`, 30-day `recent_closes`, startup warm-up, and `"healthy"` `market_data` status reporting
  - [x] Added `NewsService` (`backend/app/services/news_service.py`) with 15-minute TTL cache, 5s timeout, nested & flat `yfinance` schema parsing, mandatory `sanitization.py` stripping, citable `EV-news-<idx>#s<n>` evidence registration, and `/api/status` `news_filings` live/degraded/configured reporting
  - [x] Upgraded frontend to Dark Obsidian Terminal UI (`Inter` + `JetBrains Mono`, radial top-glow, left sidebar + top ticker quick-jump, pure SVG `<Sparkline />`, `<SectorDonut />`, gradient EOD area chart, and search + sector filter toolbar) while preserving 100% of Python numeric authority, citations, Hindi toggle, and Shock Lab isolation
  - [x] Extended **English / हिंदी** toggle across Bull, Bear, Quant, and Judge (`aef3ef0`) and added **Institutional Light / Dark Obsidian** theme toggle with zero-flash `localStorage` persistence (`8ea1762`)
  - [x] **Gate verified:**
    - `.\.venv\Scripts\python.exe -m pytest -v` → **61 passed in 3.02s** (0 warnings)
    - `.\frontend\node_modules\.bin\tsc.cmd -p .\frontend\tsconfig.json --noEmit` → exit code `0`
    - `npm --prefix frontend run build` → `tsc -b && vite build` succeeded in `533ms` (`41` modules)

- [ ] **Stage 5 — Deployment and submission**
  - [x] Added `render.yaml`, `requirements.txt`, and complete handbook-compliant `README.md`
  - [ ] Deploy single-origin service on Render and validate cold start, env secrets, and live Shock Lab flow
  - [ ] Capture screenshots, record working demo video, finalize `README.md` links (`[ADD DEPLOYED URL]`, `[ADD DEMO VIDEO LINK]`, `[ADD SCREENSHOTS]`)
  - [ ] Complete Hack2Skill Round 1 and Devfolio Round 2 submissions
