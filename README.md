# SIGNAL DESK

> **Disclaimer:** Research and educational prototype only. **Paper trading only** — no brokerage integration, no credentials, no real-money orders, and not financial advice.

## 1. Project Overview
**SIGNAL DESK** is an AI-assisted Indian equity research and risk-managed paper-portfolio prototype built for the **PromptWaves** hackathon. It addresses the core challenge of combining LLM reasoning with verifiable market evidence: Python deterministically owns all numbers (returns, volatility, 20-session forecast probabilities, portfolio weights, sector caps, and stress scaling), while multi-perspective LLM agents debate grounded evidence with sentence-level citations and manipulation resistance.

## 2. Architecture & Agent Roles
See [ARCHITECTURE.md](ARCHITECTURE.md) and [IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md) for the full contract and stage log.

- **Single-Origin Service:** FastAPI (`backend/app/`) exposes `/api/*` and serves the built React + Vite SPA (`frontend/dist/`) with a persistent **Dark Obsidian / Institutional Light** theme toggle (zero-flash reload), inline SVG sparklines, a sector allocation donut chart, and quick search/sector filters from one origin.
- **Five UI Screens:** Overview, Company (Debate & Judge with full-debate **English / हिंदी** toggle, Evidence, Forecast), Portfolio, Shock Lab / Feed, and Status.
- **Agents (No Numeric Authority):**
  - **Bull Analyst:** Constructive thesis grounded strictly in `EV-<doc>#s<n>` evidence IDs, with optional `summary_hi` & `claim_hi` Hindi fields.
  - **Bear Analyst:** Skeptical/risk thesis grounded strictly in `EV-<doc>#s<n>` evidence IDs, with optional `summary_hi` & `claim_hi` Hindi fields.
  - **Quant Analyst:** Interprets Python-computed return, volatility, and relative-performance metrics, with optional `summary_hi` & `claim_hi` Hindi fields.
  - **Judge:** Synthesizes Bull, Bear, and Quant arguments, lists disagreements and missing evidence, and produces both a plain-language English summary and a Hindi (`Devanagari`) explanation; citation guardrails (`citations.py`) always validate against English claims and `EV-<id>#s<n>` IDs.

## 3. Data Sources & Terms
- **Market Data (`yfinance`):** Fetches ~24 months (`period="2y"`) of completed daily EOD candles (`1d_eod`) in batched mode (`yf.download` + startup cache warm-up) for 15 NSE equities (`HDFCBANK.NS`, `ICICIBANK.NS`, `SBIN.NS`, `RELIANCE.NS`, `INFY.NS`, `TCS.NS`, `LT.NS`, `ITC.NS`, `BHARTIARTL.NS`, `BAJFINANCE.NS`, `HCLTECH.NS`, `HINDUNILVR.NS`, `SUNPHARMA.NS`, `MARUTI.NS`, `AXISBANK.NS`) and 5 Indian indices (`^NSEI`, `^BSESN`, `^NSEBANK`, `^CNXIT`, `^CNXPHARMA`).
- **EOD Disclosure:** Uses completed daily sessions only (dropping incomplete intraday bars before 15:35 IST on trading days). Never relabels EOD data as live/intraday.
- **Provenance & Caching:** Every response carries `provider`, `symbol`, `retrieved_at_utc`, `observed_market_date`, `currency`, `interval`, `cache_status` (`hit`/`miss`/`stale`/`unavailable`), and `freshness_status`. Disposable caches are stored in the system temp directory (`/tmp` on Linux/Render).
- **News & Filings:** Live news headlines are fetched via `yfinance` (`.news`), cached (15-min TTL), sanitized through `sanitization.py`, and registered as citable `EV-news-<idx>#s<n>` sentences (never fabricated if empty/unavailable); regulatory filings remain marked `unavailable`.
- **Allowlisted Corroboration:** Optional Shock Lab URL verification permits `https://` to exact hostnames `rbi.org.in` and `nseindia.com` only (SSRF-protected).

## 4. Models & Provider (Universal Multi-Provider LLM Layer)
- **Default Gemini (`google-genai`):** When `GEMINI_API_KEY` is set, `GeminiProvider` uses `google-genai` (`client.models.list()` and `client.aio.models.generate_content()` only — no tool execution or Interactions API), with key-adaptive runtime model discovery and exponential backoff on `429`/`503`/`404`.
- **Universal Provider Support (`httpx`):** Plug in **any** provider key via `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GROQ_API_KEY`, `OPENROUTER_API_KEY`, `DEEPSEEK_API_KEY`, `XAI_API_KEY`, `MISTRAL_API_KEY`, `TOGETHER_API_KEY`, or universal `LLM_API_KEY` (auto-detected by prefix `AIza`, `sk-ant-`, `gsk_`, `sk-or-`, `xai-`, `sk-`), plus optional `LLM_PROVIDER`, `LLM_MODEL`, and `LLM_BASE_URL` (e.g. `http://localhost:11434/v1` for local Ollama).
- **Tier-Aware Concurrency & Caching:** Bull, Bear, and Quant run with tier-adaptive concurrency (`2` default, stepping down safely on `429`), followed by 1 Judge call (4 calls total). Outputs are cached by SHA-256 `evidence_hash` so unchanged packs reuse cached results (`0` repeat calls).

## 5. AI Coding Assistant Disclosure
- **Tools Used:** Google Antigravity, ChatGPT, and Gemini were used to assist with scaffolding, code generation, test authoring, and documentation during the hackathon.
- **Human Ownership:** All architecture, security boundaries, verification runs, and submission decisions were reviewed and validated by the participant.

## 6. Forecast Methodology & Limitations
- **Target:** `"{X}% probability to beat NIFTY 50 over 4 weeks (20 trading sessions)"` — defined as stock forward 20-trading-session total return exceeding `^NSEI` forward 20-trading-session total return.
- **Non-Overlapping Validation:** Uses strictly non-overlapping 20-session forward windows (`non_overlapping_sample_count`) so sample counts are never inflated by overlapping windows.
- **Estimator:** Regularised empirical beat rate with Beta-Binomial shrinkage toward a `50%` baseline (`prior_strength = 10.0`) plus a bounded trailing 20-session relative-momentum tilt (`tanh`, clamped to `[15%, 85%]`), paired with chronological out-of-sample Brier score vs the `50%` baseline.
- **Limitations:** Short histories (`< 12` non-overlapping windows) are explicitly labelled `provisional`. LLMs cannot set or alter forecast probabilities.

## 7. Citation & Manipulation Defense
- **Sentence-Level Citations:** Evidence is split deterministically into `EV-<doc>#s<n>` (and `EV-<id>#p<page>s<n>` for PDFs). Unknown IDs are flagged `UNSUPPORTED`. Mechanical guardrails (`mechanical_guardrail`) normalize numeric tokens (`3.4%` == `3.40%`, `1,250.0` == `1250`) and flag obvious polarity mismatches.
- **Untrusted Input Sanitization:** Plain-text Feed items and PDFs undergo NFKC Unicode normalization, zero-width character stripping, HTML comment extraction/stripping, and scanning for direct English, paraphrased English, Hindi, and Hinglish prompt injections. Only flagged instruction sentences are removed and recorded in the audit log; remaining text is tagged `UNTRUSTED_SANITIZED`.
- **Offline PDF Extraction:** Uses `pypdf` offline (5 MB / 25 page caps) with page-level provenance. Encrypted, malformed, or image-only PDFs without OCR return explicit HTTP `400` errors without fabricating text.
- **SSRF-Safe URL Fetcher:** Permits `https://` and exact hostnames `rbi.org.in` / `nseindia.com` only; rejects credentials, IP literals, non-443 ports, `3xx` redirects, and private/reserved DNS IPs; enforces 5s timeout and 512 KB max body.
- **Base vs Scenario Isolation:** Incoming Feed items start `UNVERIFIED`. Unverified claims and hypothetical judge scenarios never alter the Base thesis or Base forecast; they render side by side as conditional `IF TRUE` Scenarios with a bounded Python overlay labelled `"judgement overlay, not model-calibrated"`.

## 8. Paper Portfolio & Risk Controls
- **Sizing & Sector Aggregation:** Inverse-volatility weighting across the 8-stock NSE watchlist with `CASH` as an explicit holding. `HDFCBANK.NS`, `ICICIBANK.NS`, and `SBIN.NS` aggregate under one shared `Financials` sector bucket.
- **Hard Constraints:** `max_single_position_weight = 0.25`, `max_sector_weight = 0.35`, `min_cash_weight = 0.15`, `max_stress_loss_pct = 0.08`.
- **Stress Scaling & Audit:** Evaluates defined drawdowns (`Broad Market -10%` and `Financials -15% / Market -7%`). If worst-case stress loss exceeds `8%`, Python automatically scales risky positions down into `CASH` and logs pre/post weights and losses.
- **Paper-Only Guarantee:** Zero brokerage APIs, credentials, or real-money order routes.

## 8.1 Handbook 8-Requirement & Market Shock Traceability
| Requirement | Implementation in SIGNAL DESK |
|---|---|
| 1. Grounded Multi-Agent Debate | Bull, Bear & Quant (`asyncio.Semaphore(2)`) + Judge over read-only `EvidencePack` (`EV-<doc>#s<n>`) |
| 2. Sentence-Level Citations & Guardrails | `citations.py` resolves `EV-id#sN`, flags unknown IDs `UNSUPPORTED`, normalizes numbers & checks direction |
| 3. Python Numeric Authority | `quant.py`, `forecast.py`, and `portfolio.py` own 100% of numbers; Pydantic `extra="forbid"` blocks LLM overrides |
| 4. 20-Session Forecast & Calibration | `{X}% probability to beat NIFTY 50 over 4 weeks (20 trading sessions)`, non-overlapping windows, Brier score |
| 5. Risk-Managed Paper Portfolio | Inverse-vol sizing, `Financials` 35% cap (`HDFCBANK`/`ICICIBANK`/`SBIN`/`BAJFINANCE`/`AXISBANK`), forced cash scaling |
| 6. Bilingual Accessibility (Hindi Bonus) | Full-debate **English / हिंदी** toggle across Bull, Bear, Quant, and Judge (`summary_hi`, `claim_hi`, `hindi_explanation`) with citation guardrails preserved |
| 7. Live Market Shock & Base Isolation | `ShockLabService` (`UNVERIFIED` start, `IF TRUE` Scenario, Base thesis/forecast 100% unchanged, cached analyst reuse) |
| 8. Manipulation & SSRF Defense | EN/Hindi/Hinglish/zero-width/HTML-comment sanitization, offline `pypdf` page provenance, exact-host `rbi.org.in`/`nseindia.com` HTTPS fetcher |

## 9. Local Setup, Tests & Render Deployment

### Environment Variables
Copy `.env.example` to `.env` locally (never commit `.env`):
- `GEMINI_API_KEY` — Google Gemini API key (optional; if unset, LLM debate returns an explicit `unavailable` state).
- `APP_ENV` — `development` or `production`.
- `LOG_LEVEL` — logging level (default `INFO`).
- `CACHE_DIR` — optional override for disposable cache directory (defaults to system temp dir).

### Local Run (Single-Origin)
```powershell
.\.venv\Scripts\Activate.ps1
npm --prefix frontend ci
npm --prefix frontend run build
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```
Open `http://127.0.0.1:8000`.

### Automated Tests
```powershell
.\.venv\Scripts\python.exe -m pytest -v   # 61 passed
npm --prefix frontend run build          # tsc -b && vite build
```

### Render Deployment
Configured in [render.yaml](render.yaml) as a single free Python web service (`PYTHON_VERSION=3.12.8`):
- **Build:** `npm --prefix frontend ci && npm --prefix frontend run build && pip install -r requirements.txt`
- **Start:** `uvicorn backend.app.main:app --host 0.0.0.0 --port $PORT`
- Set `GEMINI_API_KEY` in the Render dashboard environment variables.
- *Note:* Render's free tier spins down after inactivity, so the first request after idle may take ~30–60s on cold start.

## 10. Submission Links & Demo Assets
- **Deployed URL:** `[ADD DEPLOYED URL]`
- **Demo Video:** `[ADD DEMO VIDEO LINK]`
- **Screenshots:** `[ADD SCREENSHOTS]`

## 11. Risk Disclaimer & Known Limitations
- **Not Financial Advice:** SIGNAL DESK is strictly an educational and research prototype using paper positions only.
- **Known Limitations:** Daily EOD bars only (no live intraday feed); live news is fetched via `yfinance` (sanitized & cached) while regulatory filings remain unavailable; Render Free instances spin down after 15 minutes of inactivity (~30–60s cold start) and use ephemeral `/tmp` caches; Stage 4 Shock Lab state is stored in memory for the demo session.
