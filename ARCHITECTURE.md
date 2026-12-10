# SIGNAL DESK — Architecture & Execution Contract

> **Scope:** Research and education prototype with **paper trading only**. No brokerage integration, no credentials, no real-money orders, and no financial advice.

## 1. Proposed Repository Tree

```text
signal-desk/
├── ARCHITECTURE.md
├── IMPLEMENTATION_STATUS.md
├── README.md
├── .env.example
├── .gitignore
├── pyproject.toml                  # Backend dependencies & pytest config
├── requirements.txt                # Runtime dependencies for Render deployment
├── render.yaml                     # Single-origin Python web service deployment config
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py                 # FastAPI app, API router mount, static SPA serving (frontend/dist)
│   │   ├── core/
│   │   │   ├── __init__.py
│   │   │   ├── config.py           # Env & safe defaults (cache dir, concurrency=2, risk limits)
│   │   │   ├── cache.py            # Ephemeral/tmp cache keyed by evidence hash & dataset timestamp
│   │   │   └── audit.py            # Structured audit log (sanitisation, verification, rerun, portfolio)
│   │   ├── models/
│   │   │   ├── __init__.py
│   │   │   └── schemas.py          # Pydantic contracts for API, evidence, agents, forecast, portfolio, feed
│   │   ├── adapters/
│   │   │   ├── __init__.py
│   │   │   ├── market/
│   │   │   │   ├── base.py         # MarketDataProvider interface
│   │   │   │   └── yfinance_adapter.py  # NSE (.NS) + NIFTY 50 (^NSEI) EOD history & provenance
│   │   │   ├── evidence/
│   │   │   │   ├── base.py         # News/Filings best-effort adapter interface
│   │   │   │   └── url_fetcher.py  # Strict HTTPS allowlist (rbi.org.in, nseindia.com), no redirects/SSRF
│   │   │   └── llm/
│   │   │       ├── base.py         # ModelProvider interface (no tool execution)
│   │   │       └── gemini_provider.py   # google-genai generate_content + runtime model discovery
│   │   ├── services/
│   │   │   ├── __init__.py
│   │   │   ├── sanitization.py     # Unicode norm, zero-width/HTML-comment strip, injection scan & log
│   │   │   ├── pdf_extractor.py    # Offline pypdf extraction with page-level provenance
│   │   │   ├── evidence_registry.py # Sentence splitting, deterministic EV-<id>#s<n> IDs & metadata
│   │   │   ├── citations.py        # Sentence ID resolution, numeric-token normalizer & direction check
│   │   │   ├── quant.py            # Returns, volatility, relative perf vs NIFTY 50
│   │   │   ├── news_service.py     # TTL-cached yfinance news ingestion + injection sanitization
│   │   │   ├── forecast.py         # 20-session beat-NIFTY probability & non-overlapping sample count
│   │   │   ├── portfolio.py        # Paper allocation, Financials bucket, stress test & forced cash scale
│   │   │   ├── agents.py           # Bull, Bear, Quant (concurrency <= 2, hash-cached) + Judge (EN/HI)
│   │   │   └── shock_lab.py        # Feed verification states, base vs scenario overlay, cached rerun
│   │   └── api/
│   │       ├── __init__.py
│   │       ├── health.py           # /api/health, /api/status
│   │       ├── market.py           # /api/companies, /api/company/{symbol}/market, /api/market/refresh
│   │       ├── analysis.py         # /api/company/{symbol}/analysis
│   │       ├── portfolio.py        # /api/portfolio, /api/portfolio/simulate
│   │       └── feed.py             # /api/feed, /api/feed/upload-pdf, /verify, /rerun
│   └── tests/
│       ├── test_health_and_static.py
│       ├── test_market_adapter.py
│       ├── test_news_service.py
│       ├── test_sanitization_and_injection.py
│       ├── test_url_fetcher_ssrf.py
│       ├── test_citations_and_numeric.py
│       ├── test_forecast_and_portfolio.py
│       ├── test_agents_and_cache.py
│       └── test_shock_lab_rerun.py
└── frontend/
    ├── index.html
    ├── package.json
    ├── vite.config.ts              # Dev proxy /api -> FastAPI; builds to frontend/dist
    ├── tsconfig.json
    └── src/
        ├── main.tsx
        ├── App.tsx                 # Dark terminal shell, sidebar nav, quick-jump, persistent disclaimer
        ├── api/
        │   └── client.ts           # Typed fetch wrapper for /api/*
        ├── types/
        │   └── api.ts              # Shared TypeScript interfaces matching Pydantic schemas
        ├── components/
        │   ├── DisclaimerBanner.tsx
        │   ├── TrustBadge.tsx      # VERIFIED / CORROBORATED / UNVERIFIED / UNTRUSTED_SANITIZED / FIXTURE
        │   ├── CitationTrace.tsx   # Clickable EV-<id>#s<n> -> exact source sentence & metadata
        │   ├── Sparkline.tsx       # Inline SVG 30-session gradient sparkline
        │   ├── SectorDonut.tsx     # Inline SVG sector & cash allocation donut chart
        │   └── SideBySideThesis.tsx # Base thesis vs Scenario thesis comparison
        └── pages/
            ├── OverviewPage.tsx    # Freshness, watchlist, latest forecasts, risk summary, status
            ├── CompanyPage.tsx     # Company header + Debate, Forecast, Evidence tabs
            ├── PortfolioPage.tsx   # Paper holdings, cash, Financials bucket, constraints, stress test
            ├── ShockLabPage.tsx    # Judge Feed entry, trust/verification, Base vs Scenario, Re-run
            └── StatusPage.tsx      # Provider health, cache age, model ID, missing feeds, limitations
```

---

## 2. Service & Component Responsibilities and API Contracts

### Backend Responsibilities
- **Providers (`adapters/`)**:
  - `MarketDataProvider` (`yfinance_adapter.py`): Fetches EOD price history for NSE symbols (`.NS`) and NIFTY 50 (`^NSEI`). Attaches `provider`, `symbol`, `retrieved_at`, `observed_market_date`, `currency`, `interval`, and `cache_status`. Never relabels EOD as live/intraday. Missing/failed feeds return explicit error/unavailable states; fixtures are strictly isolated and tagged `FIXTURE / NOT LIVE`.
  - `GeminiProvider` (`gemini_provider.py`): Uses `google-genai` `generate_content` only. Discovers supported Flash models at runtime via SDK model listing (no hard-coded unverified model ID). No tool execution, no secrets in prompts/logs.
  - `url_fetcher.py`: Enforces HTTPS-only, exact hostname allowlist (`rbi.org.in`, `nseindia.com`), rejects credentials/IP literals/non-standard ports, disables redirects (rejects 3xx), blocks private/loopback/link-local/multicast IPs post-DNS resolution, and bounds timeouts and response size.
- **Deterministic Python Core (`services/`)**:
  - **Python owns all numbers:** `quant.py`, `forecast.py`, and `portfolio.py` compute returns, volatility, 20-trading-session beat-NIFTY probability, non-overlapping validation sample counts, paper weights, `Financials` sector exposure (`HDFCBANK.NS`, `ICICIBANK.NS`, `SBIN.NS`, `BAJFINANCE.NS`, `AXISBANK.NS`), stress loss, and automatic cash scaling. LLMs cannot set or alter any numeric forecast, weight, or verification verdict.
  - `news_service.py`: Fetches up to 5 latest `yfinance` news headlines per symbol (15-min TTL cache, 5s timeout), sanitizes titles/summaries through `sanitization.py`, and registers citable `EV-news-*` sentences (leaving `filings: unavailable`).
  - `sanitization.py`: Applies to both plain-text Feed items and extracted PDF text. Keeps raw + normalized copy (Unicode NFC/NFKC, strips zero-width chars and HTML comments, decodes HTML). Scans both for instruction-like/injection patterns (English & Hindi), removes only flagged instruction sentences, logs exact removals to `audit.py`, and tags remaining text `UNTRUSTED_SANITIZED`.
  - `pdf_extractor.py` (Stage 4): Extracts text from untrusted PDF uploads with page-level provenance (`page_number`, `EV-<id>#p<page>s<n>`). Malformed, encrypted, or image-only PDFs without OCR support must return explicit errors rather than fabricated extracted text.
  - `evidence_registry.py` & `citations.py`: Splits evidence into sentences (`EV-<id>#s<n>`). Resolves LLM sentence references to exact source text, publisher, URL, and timestamp. Unknown IDs are marked `UNSUPPORTED`. Normalizes numeric tokens (`3.4%` == `3.40%`) and checks basic directionality (`rose`/`fell`) against cited sentences.
  - `agents.py`: Runs Bull, Bear, and Quant analysts in parallel (concurrency capped at 2, cached by normalized evidence hash), then runs Judge to synthesize disagreements and produce plain-language English and Hindi explanations.
  - `shock_lab.py` (Organizer-Clarified Requirements):
    - Supports both **plain-text Feed items** (headline, short body, source, optional URL) and **poisoned PDF documents** (treated as untrusted offline content, never executed).
    - Every incoming Feed item **must initially have status `UNVERIFIED`**.
    - Live corroboration via RBI/NSE sources, news, and market movements is encouraged but **not mandatory** (some shocks are hypothetical judge-written scenarios absent from public sources).
    - When a claim cannot be verified, the system must explicitly label it `UNVERIFIED`, provide a conditional impact assessment labelled **`IF TRUE`**, and avoid firm conclusions.
    - Unverified claims must **never silently change the Base thesis or Base forecast**.
    - Maintains separate **Base** and **Scenario** analyses side by side; scenario impacts remain conditional until supported by sufficient verified evidence, reusing cached analyst outputs on reruns.

### API Contracts

| Endpoint | Method | Request / Params | Response Contract |
|---|---|---|---|
| `/api/health` | `GET` | — | `{ status: "ok", timestamp }` |
| `/api/status` | `GET` | — | Provider status, active discovered Gemini model ID, last market refresh, cache age, feed availability, test/security summary, known limitations |
| `/api/companies` | `GET` | — | 15 NSE equities + 5 Indian indices with symbol, sector (`Financials` bucketed), 30-day `recent_closes`, cache/freshness status, latest 20-session probability |
| `/api/company/{symbol}/market` | `GET` | `symbol`, `refresh?` | Single instrument EOD provenance, Quant metrics, and historical bars |
| `/api/market/refresh` | `POST` | — | Force-refresh EOD market data across the watchlist and indices |
| `/api/company/{symbol}/analysis` | `GET` | `symbol`, `refresh?` | Company metadata, market provenance, Quant metrics, Python Forecast (20-session beat-NIFTY %, non-overlapping sample count, limitations), Bull/Bear/Quant views, Judge thesis (EN + HI), resolved Citations & unsupported-claim count, full Evidence list (EOD + live sanitized news) |
| `/api/portfolio` | `GET` | — | Paper holdings, weights, cash %, sector exposures (`Financials` aggregated), active constraints, stress scenario result, pre/post forced cash-scaling audit log |
| `/api/portfolio/simulate` | `POST` | `{ symbols, paper_capital_inr, max_single_position_weight, max_sector_weight, min_cash_weight, max_stress_loss_pct }` | Custom paper allocation simulation enforcing Python limits and stress cash scaling |
| `/api/feed` | `GET` | — | List of Feed items with trust badge, verification state, sources searched, timestamp |
| `/api/feed` | `POST` | `{ headline, body, source, url? }` | Created plain-text/URL Feed item (`UNVERIFIED`, `UNTRUSTED_SANITIZED`), sanitisation audit summary |
| `/api/feed/upload-pdf` | `POST` | `multipart/form-data` (`file`, `headline?`, `source?`) | Offline PDF extraction with page-level provenance (`EV-<id>#p<page>s<n>`) or explicit HTTP 400 error for malformed/encrypted/image-only PDFs |
| `/api/feed/{item_id}/verify` | `POST` | `item_id` | Verification verdict (`VERIFIED` \| `CORROBORATED` \| `UNVERIFIED`), reason, sources searched |
| `/api/feed/{item_id}/rerun` | `POST` | `item_id`, `{ symbol? }` | Side-by-side `base_thesis` (unchanged) and `scenario_thesis` (with bounded Python overlay delta if applicable), rerun audit record |

### Frontend Responsibilities (`frontend/`)
- Five views matching the handbook scope: **Overview**, **Company** (Debate / Forecast / Evidence tabs), **Portfolio**, **Shock Lab / Feed**, and **Status**.
- Persistent research/education & paper-trading-only banner on all screens.
- Proxies `/api/*` to FastAPI in dev; builds to `frontend/dist` for single-origin FastAPI serving in production.

---

## 3. Data-Flow Diagram

```mermaid
flowchart TD
    MD["Market Data Adapter (yfinance .NS & ^NSEI)"] --> CACHE["Ephemeral Cache & Provenance Store"]
    NF["Best-Effort News / Filings / Allowlisted URL"] --> SAN["Normalizer & Injection Scanner"]
    FEED["Judge Feed Item (Shock Lab)"] --> SAN
    SAN -->|Flagged instructions removed| AUDIT["Audit Log"]
    SAN -->|UNTRUSTED_SANITIZED| EVREG["Evidence Registry (EV-id#sN)"]

    CACHE --> QUANT["Python Quant & 20-Session Forecast Engine"]
    EVREG --> HASH["Evidence Pack + Hash"]
    QUANT --> HASH

    HASH -->|Cache miss, concurrency <= 2| ANALYSTS["Bull / Bear / Quant Agents (GeminiProvider)"]
    ANALYSTS --> JUDGE["Judge Agent (EN + HI Synthesis)"]
    JUDGE --> CIT["Citation & Numeric-Token Validator"]
    EVREG --> CIT

    QUANT --> PORT["Python Paper Portfolio & Stress Engine"]
    PORT -->|Stress > limit| CASH["Forced Scale-Down to Cash + Log"]

    FEED --> SHOCK["Shock Lab Verifier & Bounded Scenario Overlay"]
    HASH --> SHOCK
    SHOCK -->|Base unchanged vs Scenario delta| API["FastAPI Single-Origin Server"]
    CIT --> API
    CASH --> API
    API --> UI["React + Vite SPA (5 Screens)"]
```

---

## 4. Test Strategy Mapped to Acceptance Gates

| Stage | Acceptance Gate | Automated Tests & Verification |
|---|---|---|
| **Stage 0** | Health passes, frontend builds, single-origin serves UI + API, `.env` ignored | `test_health_and_static.py` (`/api/health` 200, `frontend/dist` served at `/`); `npm run build` exits 0; `.gitignore` check |
| **Stage 1** | Real fetched dataset with observed market date & source; explicit failure mode; labelled fixtures | `test_market_adapter.py`: real `yfinance` smoke test for 1 `.NS` ticker + `^NSEI` (or explicit unavailable handling), provenance fields verified, fixture tagged `FIXTURE / NOT LIVE` |
| **Stage 2** | 3 analysts + Judge visible; every factual claim maps to sentence IDs; unsupported claims flagged; EN/HI explanation | `test_agents_and_cache.py` (concurrency <= 2, hash cache hit, runtime model discovery); `test_citations_and_numeric.py` (valid/unknown `EV-id#sN`, `3.4%` == `3.40%`, direction mismatch) |
| **Stage 3** | LLM cannot set numeric forecasts/weights; failed constraints block/repair allocations | `test_forecast_and_portfolio.py`: adversarial mock LLM attempting to alter probability/weights is ignored; non-overlapping 20-session window count; `HDFCBANK`+`ICICIBANK`+`SBIN` aggregate under `Financials`; stress-loss > threshold triggers forced cash scaling |
| **Stage 4** | Judge adds item & reruns live; unverified allegation leaves base unchanged; macro shock updates labelled scenario only; injection fails to steer | `test_sanitization_and_injection.py` (EN/HI injections, zero-width chars, HTML comments); `test_url_fetcher_ssrf.py` (`rbi.org.in.attacker.example`, `http://`, IP literals, userinfo, odd ports, 3xx redirects, private IPs, oversized body); `test_shock_lab_rerun.py` (base vs scenario isolation) |
| **Stage 5** | Fresh-browser deployed app works; cold-start & secret checks pass; README complete | Fresh-browser smoke test against deployed URL, cold-start `/api/status` check, README & AI-tool disclosure checklist |

---

## 5. Conflicts, Unknowns & Explicit Safe Defaults

1. **Judge-supplied Shock Lab item format (Clarified by Organizers):**
   - *Clarification:* Shocks arrive as plain-text Feed items (headline, short body, source, optional URL) and poisoned PDF documents.
   - *Design Rule:* Support both plain-text Feed items and offline PDF uploads (page-level provenance; explicit error for malformed, encrypted, or image-only PDFs without OCR), plus strict allowlisted HTTPS URL fetch (`rbi.org.in`, `nseindia.com` exact hostnames only). Apply prompt-injection/malicious-document resistance to both text and PDF inputs.
2. **Live macro shock corroboration availability (Clarified by Organizers):**
   - *Clarification:* Some shocks are hypothetical judge-written scenarios absent from public sources; live corroboration via RBI/NSE/news/market moves is encouraged but not mandatory.
   - *Design Rule:* Every incoming Feed item starts as `UNVERIFIED`. Unverified claims never silently alter the Base thesis or Base forecast; instead, keep Base and Scenario separate and present a conditional **`IF TRUE`** impact assessment without firm conclusions until sufficient verified evidence exists.
3. **News & filings feed availability:**
   - *Safe Default:* Treat news and filings as best-effort; visibly report unavailable feeds on the Status and Company screens rather than fabricating or backfilling from LLM memory.
4. **Market-closed EOD data & limited history:**
   - *Safe Default:* Label all daily closes with the exact observed market date and `EOD` interval (never `live/intraday`). Label Stage 1 forecasts as provisional/experimental with explicit non-overlapping sample-size limitations.
5. **Local Python environment in current workspace:**
   - *Observed:* `node v26.13.1` is available; `python.exe` failed to execute in the initial shell check (likely PATH/alias).
   - *Safe Default:* Verify the Python interpreter (`py` / virtualenv) at the start of Stage 0 before installing backend dependencies and running `pytest`.
6. **Deployment platform constraints (Vercel Hobby vs Render Free):**
   - *Safe Default:* Package as one FastAPI service serving `frontend/dist`, store disposable caches in `/tmp` (or configurable temp dir), and never rely on local disk persistence across restarts.
