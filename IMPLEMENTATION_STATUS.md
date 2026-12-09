# SIGNAL DESK — Implementation Status

**Last Updated:** 2026-12-09T22:34+05:30  
**Current Stage:** Stage 1 complete; ready for Stage 2 (Research desk and citations)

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

- [ ] **Stage 2 — Research desk and citations**
  - [ ] Implement `GeminiProvider` (`google-genai`, `generate_content` only, runtime model discovery)
  - [ ] Implement `evidence_registry.py` (sentence splitting `EV-<id>#s<n>`) and `citations.py` (ID resolution, numeric-token normalizer, direction check)
  - [ ] Implement Bull, Bear, Quant analysts (concurrency <= 2, evidence-hash cache) and Judge (EN + HI explanation)
  - [ ] Gate: 3 analyst views + Judge visible; factual claims trace to sentence IDs; unsupported claims flagged

- [ ] **Stage 3 — Forecast and risk**
  - [ ] Implement Python `forecast.py` (20-trading-session beat-NIFTY probability, non-overlapping sample count, limitations)
  - [ ] Implement Python `portfolio.py` (paper weights, `Financials` bucket for `HDFCBANK`/`ICICIBANK`/`SBIN`, stress scenario & forced cash scaling)
  - [ ] Gate: Tests prove LLM cannot alter forecast probability or weights; constraint violations repair/scale to cash

- [ ] **Stage 4 — Shock Lab and manipulation defense**
  - [ ] Implement `sanitization.py` (Unicode normalization, zero-width & HTML-comment stripping, EN/HI injection scan + audit log) applying to both **plain-text** and **PDF** inputs
  - [ ] Implement `pdf_extractor.py` with page-level provenance and explicit errors for malformed, encrypted, or image-only PDFs without OCR (never fabricate extracted text)
  - [ ] Implement `url_fetcher.py` (exact-host HTTPS allowlist `rbi.org.in` / `nseindia.com`, no redirects, private-IP block, size/time bounds)
  - [ ] Implement `shock_lab.py` and Feed UI:
    - [ ] Support plain-text Feed items (headline, short body, source, optional URL) and poisoned PDF uploads
    - [ ] Initialize every incoming Feed item as `UNVERIFIED`; run optional best-effort corroboration (RBI/NSE, news, market moves) for real vs hypothetical judge scenarios
    - [ ] Maintain separate **Base** and **Scenario** analyses; label unverified claims `UNVERIFIED` with conditional **`IF TRUE`** impact assessments and no firm conclusions; never silently alter Base thesis or Base forecast
    - [ ] Reuse cached analyst outputs on live reruns
  - [ ] Gate: Text + PDF injection & SSRF test suites pass; malformed/encrypted/image-only PDFs fail explicitly; unverified/hypothetical shocks leave Base unchanged and render conditional `IF TRUE` Scenario impact

- [ ] **Stage 5 — Deployment and submission**
  - [ ] Deploy single-origin service and validate cold start, env secrets, and live Shock Lab flow
  - [ ] Capture screenshots, record working demo video, finalize `README.md` with data sources & AI-tool disclosure
  - [ ] Complete Hack2Skill Round 1 and Devfolio Round 2 submissions
