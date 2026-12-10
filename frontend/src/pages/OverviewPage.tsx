import { useEffect, useMemo, useRef, useState } from "react";
import { getCompaniesOverview, getPaperPortfolio, refreshMarketData } from "../api/client";
import { Sparkline } from "../components/Sparkline";
import { TrustBadge } from "../components/TrustBadge";
import type {
  InstrumentSnapshot,
  MarketOverviewResponse,
  PaperPortfolioResponse,
  StatusResponse,
} from "../types/api";

interface OverviewPageProps {
  status: StatusResponse | null;
  error: string | null;
  onSelectCompany: (symbol: string) => void;
  onOpenPortfolio: () => void;
}

const SECTOR_FILTERS: { key: string; label: string; match: (sector?: string | null) => boolean }[] = [
  { key: "all", label: "All", match: () => true },
  { key: "financials", label: "Financials", match: (s) => (s ?? "").toLowerCase().includes("financial") },
  { key: "it", label: "IT", match: (s) => (s ?? "").toLowerCase().includes("technology") },
  { key: "energy", label: "Energy", match: (s) => (s ?? "").toLowerCase().includes("energy") },
  { key: "auto", label: "Auto", match: (s) => (s ?? "").toLowerCase().includes("auto") },
  { key: "consumer", label: "Consumer", match: (s) => (s ?? "").toLowerCase().includes("consumer") },
  { key: "healthcare", label: "Healthcare", match: (s) => (s ?? "").toLowerCase().includes("health") || (s ?? "").toLowerCase().includes("pharma") },
  { key: "industrials", label: "Industrials", match: (s) => (s ?? "").toLowerCase().includes("industrial") },
];

function fmtPct(val: number | null): string {
  if (val === null || Number.isNaN(val)) return "N/A";
  const sign = val > 0 ? "+" : "";
  return `${sign}${val.toFixed(2)}%`;
}

interface SwipableDeckProps {
  title: string;
  items: InstrumentSnapshot[];
  activeIdx: number;
  onChangeIdx: (idx: number) => void;
  onInspect: (symbol: string) => void;
  benchmarkSymbol: string;
}

function SwipableDeck({
  title,
  items,
  activeIdx,
  onChangeIdx,
  onInspect,
  benchmarkSymbol,
}: SwipableDeckProps) {
  const [expanded, setExpanded] = useState(false);
  const touchStartX = useRef<number | null>(null);

  if (items.length === 0) {
    return (
      <div className="card">
        <h2>{title}</h2>
        <div className="empty-state">No instruments match the current filter.</div>
      </div>
    );
  }

  const safeIdx = Math.min(activeIdx, items.length - 1);
  const inst = items[safeIdx];
  const daily = inst.metrics.daily_return_pct;
  const dailyBadgeClass =
    daily === null ? "badge" : daily >= 0 ? "badge badge-ok" : "badge badge-rose";

  const goPrev = () => onChangeIdx((safeIdx - 1 + items.length) % items.length);
  const goNext = () => onChangeIdx((safeIdx + 1) % items.length);

  return (
    <div
      className="card clickable-card"
      tabIndex={0}
      onClick={() => setExpanded((prev) => !prev)}
      onKeyDown={(e) => {
        if (e.key === "ArrowLeft") {
          e.preventDefault();
          goPrev();
        } else if (e.key === "ArrowRight") {
          e.preventDefault();
          goNext();
        }
      }}
      onTouchStart={(e) => {
        touchStartX.current = e.touches[0]?.clientX ?? null;
      }}
      onTouchEnd={(e) => {
        if (touchStartX.current === null) return;
        const endX = e.changedTouches[0]?.clientX ?? touchStartX.current;
        const diff = endX - touchStartX.current;
        if (Math.abs(diff) > 36) {
          if (diff < 0) goNext();
          else goPrev();
        }
        touchStartX.current = null;
      }}
    >
      <div className="deck-header">
        <div>
          <span
            className="muted"
            style={{
              fontWeight: 700,
              textTransform: "uppercase",
              fontSize: "0.74rem",
              letterSpacing: "0.05em",
            }}
          >
            {title} ({safeIdx + 1} / {items.length})
          </span>
        </div>
        <div className="deck-controls" onClick={(e) => e.stopPropagation()}>
          <button
            type="button"
            className="btn-outline"
            onClick={goPrev}
            aria-label={`Previous ${title}`}
          >
            ←
          </button>
          <button
            type="button"
            className="btn-outline"
            onClick={goNext}
            aria-label={`Next ${title}`}
          >
            →
          </button>
          <button
            type="button"
            className="nav-btn active"
            onClick={() => onInspect(inst.symbol)}
          >
            Inspect →
          </button>
        </div>
      </div>

      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "flex-start",
          gap: "0.5rem",
          flexWrap: "wrap",
        }}
      >
        <div>
          <h2 style={{ marginBottom: "0.2rem" }}>{inst.name}</h2>
          <div style={{ display: "flex", gap: "0.35rem", flexWrap: "wrap" }}>
            <span className="badge mono">{inst.symbol}</span>
            {inst.sector && <span className="badge">{inst.sector}</span>}
          </div>
        </div>
        <div style={{ display: "flex", gap: "0.35rem", flexWrap: "wrap" }}>
          {inst.is_fixture && (
            <TrustBadge label={inst.fixture_label ?? "FIXTURE / NOT LIVE"} />
          )}
          <TrustBadge label={inst.freshness_status} />
        </div>
      </div>

      {inst.freshness_status === "unavailable" || inst.metrics.latest_close === null ? (
        <div className="empty-state" style={{ marginTop: "0.75rem" }}>
          Data unavailable: {inst.error ?? "No EOD bars returned."}
        </div>
      ) : (
        <>
          <div className="deck-price-row">
            <div>
              <div className="muted" style={{ fontSize: "0.76rem" }}>
                Latest EOD Close ({inst.observed_market_date ?? "N/A"})
              </div>
              <div style={{ display: "flex", alignItems: "center", gap: "0.6rem", flexWrap: "wrap" }}>
                <div className="deck-price">
                  {inst.currency} {inst.metrics.latest_close.toFixed(2)}
                </div>
                <span
                  className={`${dailyBadgeClass} num`}
                  style={{ fontSize: "0.82rem", padding: "0.22rem 0.65rem" }}
                >
                  {fmtPct(daily)}
                </span>
              </div>
            </div>
            <Sparkline
              values={inst.recent_closes}
              positive={(daily ?? 0) >= 0}
              height={44}
              width={150}
            />
          </div>

          {expanded && (
            <ul
              className="status-list"
              style={{
                marginTop: "0.65rem",
                paddingTop: "0.65rem",
                borderTop: "1px solid var(--border)",
              }}
            >
              <li className="status-item">
                <span>Cumulative Return</span>
                <strong className="num">{fmtPct(inst.metrics.cumulative_return_pct)}</strong>
              </li>
              <li className="status-item">
                <span>Annualised Volatility</span>
                <strong className="num">{fmtPct(inst.metrics.annualised_volatility_pct)}</strong>
              </li>
              <li className="status-item">
                <span>Relative Perf vs {benchmarkSymbol}</span>
                <strong className="num">
                  {fmtPct(inst.metrics.relative_performance_vs_benchmark_pct)}
                </strong>
              </li>
              <li className="status-item">
                <span>Observations</span>
                <span className="num">{inst.metrics.observation_count} EOD sessions</span>
              </li>
              <li className="status-item">
                <span>Provider / Interval</span>
                <span>
                  {inst.provider} · {inst.interval}
                </span>
              </li>
            </ul>
          )}

          <div className="expander-hint">
            {expanded ? "Hide detailed metrics ▴" : "Click card to expand metrics ▾"}
          </div>
        </>
      )}

      {items.length > 1 && (
        <div className="deck-scrubber" onClick={(e) => e.stopPropagation()}>
          <input
            type="range"
            min={0}
            max={items.length - 1}
            value={safeIdx}
            onChange={(e) => onChangeIdx(Number(e.target.value))}
            aria-label={`Slide through ${title}`}
          />
          <span className="muted mono" style={{ fontSize: "0.75rem", whiteSpace: "nowrap" }}>
            {safeIdx + 1} / {items.length}
          </span>
        </div>
      )}
    </div>
  );
}

export function OverviewPage({
  status,
  error,
  onSelectCompany,
  onOpenPortfolio,
}: OverviewPageProps) {
  const [overview, setOverview] = useState<MarketOverviewResponse | null>(null);
  const [portfolio, setPortfolio] = useState<PaperPortfolioResponse | null>(null);
  const [companyIdx, setCompanyIdx] = useState(0);
  const [indexIdx, setIndexIdx] = useState(0);
  const [searchQuery, setSearchQuery] = useState("");
  const [sectorFilter, setSectorFilter] = useState("all");
  const [loading, setLoading] = useState(true);
  const [marketError, setMarketError] = useState<string | null>(null);
  const [refreshing, setRefreshing] = useState(false);

  const loadOverview = async (force = false) => {
    try {
      if (force) setRefreshing(true);
      else setLoading(true);
      const [data, port] = await Promise.all([
        force ? refreshMarketData() : getCompaniesOverview(false),
        getPaperPortfolio(false).catch(() => null),
      ]);
      setOverview(data);
      if (port) setPortfolio(port);
      setMarketError(null);
    } catch (err: unknown) {
      setMarketError(
        err instanceof Error ? err.message : "Failed to load market overview"
      );
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  };

  useEffect(() => {
    void loadOverview(false);
  }, []);

  const instruments = overview?.instruments ?? [];
  const allEquities = useMemo(
    () => instruments.filter((i) => i.asset_type !== "index" && !i.symbol.startsWith("^")),
    [instruments]
  );
  const indices = useMemo(
    () => instruments.filter((i) => i.asset_type === "index" || i.symbol.startsWith("^")),
    [instruments]
  );

  const filteredEquities = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    const sectorRule = SECTOR_FILTERS.find((f) => f.key === sectorFilter) ?? SECTOR_FILTERS[0];
    return allEquities.filter((item) => {
      if (!sectorRule.match(item.sector)) return false;
      if (!q) return true;
      return (
        item.symbol.toLowerCase().includes(q) ||
        item.name.toLowerCase().includes(q) ||
        (item.sector ?? "").toLowerCase().includes(q)
      );
    });
  }, [allEquities, searchQuery, sectorFilter]);

  const activeCompany =
    filteredEquities[Math.min(companyIdx, Math.max(0, filteredEquities.length - 1))];
  const activeForecast = activeCompany?.forecast ?? null;

  return (
    <section>
      <div className="page-header">
        <div>
          <h1>Market Overview</h1>
          <p>
            15 NSE equities &amp; 5 benchmark indices with 30-session sparklines,
            reactive 20-session forecasts, and paper portfolio risk summary.
          </p>
        </div>
        <button
          type="button"
          className="nav-btn active"
          onClick={() => void loadOverview(true)}
          disabled={refreshing}
        >
          {refreshing ? "Refreshing..." : "Refresh Market Data"}
        </button>
      </div>

      {/* KPI Bento Strip */}
      <div className="kpi-strip">
        <div className="kpi-tile">
          <span className="kpi-label">Universe Coverage</span>
          <span className="kpi-value">
            {allEquities.length} NSE · {indices.length} Indices
          </span>
          <span className="muted">Completed EOD bars only</span>
        </div>
        <div className="kpi-tile">
          <span className="kpi-label">
            Active Focus {activeCompany ? `(${activeCompany.symbol})` : ""}
          </span>
          <span className="kpi-value">
            {activeCompany?.metrics.latest_close != null
              ? `${activeCompany.currency} ${activeCompany.metrics.latest_close.toFixed(2)}`
              : "—"}
          </span>
          <span className="muted num">
            Daily {fmtPct(activeCompany?.metrics.daily_return_pct ?? null)}
          </span>
        </div>
        <div className="kpi-tile">
          <span className="kpi-label">20-Session Beat Prob</span>
          <span className="kpi-value">
            {activeForecast?.probability_pct != null
              ? `${activeForecast.probability_pct.toFixed(1)}%`
              : "—"}
          </span>
          <span className="muted">
            {activeForecast ? `${activeForecast.status} · Python` : "Select equity"}
          </span>
        </div>
        <div className="kpi-tile">
          <span className="kpi-label">Paper Portfolio CASH</span>
          <span className="kpi-value">
            {portfolio ? `${(portfolio.cash_weight * 100).toFixed(1)}%` : "—"}
          </span>
          <span className="muted">
            {portfolio?.constraints_valid ? "All risk caps valid" : "Checking limits"}
          </span>
        </div>
      </div>

      {marketError && (
        <div className="card error-banner" style={{ marginBottom: "0.9rem" }}>
          <div className="empty-state">
            Market overview unavailable: {marketError}
          </div>
        </div>
      )}

      {/* Modern Search & Sector Filter Toolbar */}
      <div className="filter-toolbar">
        <div className="search-box">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <circle cx="11" cy="11" r="8" />
            <line x1="21" y1="21" x2="16.65" y2="16.65" />
          </svg>
          <input
            type="text"
            aria-label="Search 15 NSE stocks"
            placeholder="Search 15 NSE stocks..."
            value={searchQuery}
            onChange={(e) => {
              setSearchQuery(e.target.value);
              setCompanyIdx(0);
            }}
          />
          {searchQuery && (
            <button
              type="button"
              className="search-clear"
              aria-label="Clear search"
              onClick={() => {
                setSearchQuery("");
                setCompanyIdx(0);
              }}
            >
              ×
            </button>
          )}
        </div>
        <div className="sector-pills" role="group" aria-label="Sector filter">
          {SECTOR_FILTERS.map((f) => (
            <button
              key={f.key}
              type="button"
              className={`sector-pill ${sectorFilter === f.key ? "active" : ""}`}
              aria-pressed={sectorFilter === f.key}
              onClick={() => {
                setSectorFilter(f.key);
                setCompanyIdx(0);
              }}
            >
              {f.label}
            </button>
          ))}
        </div>
      </div>

      {loading && !overview ? (
        <div className="two-col-split" style={{ marginBottom: "0.9rem" }}>
          <div className="card">
            <div className="muted" style={{ marginBottom: "0.6rem", fontWeight: 600 }}>
              Loading watchlist company deck...
            </div>
            <div className="skeleton-box" style={{ height: "120px", width: "100%" }} />
          </div>
          <div className="card">
            <div className="muted" style={{ marginBottom: "0.6rem", fontWeight: 600 }}>
              Loading benchmark index deck...
            </div>
            <div className="skeleton-box" style={{ height: "120px", width: "100%" }} />
          </div>
        </div>
      ) : (
        <div className="two-col-split" style={{ marginBottom: "0.9rem" }}>
          <SwipableDeck
            title="Watchlist Companies"
            items={filteredEquities}
            activeIdx={companyIdx}
            onChangeIdx={setCompanyIdx}
            onInspect={onSelectCompany}
            benchmarkSymbol={overview?.benchmark_symbol ?? "^NSEI"}
          />
          <SwipableDeck
            title="Market Indices"
            items={indices}
            activeIdx={indexIdx}
            onChangeIdx={setIndexIdx}
            onInspect={onSelectCompany}
            benchmarkSymbol={overview?.benchmark_symbol ?? "^NSEI"}
          />
        </div>
      )}

      <div className="grid">
        <div
          className={`card ${activeCompany ? "clickable-card" : ""}`}
          onClick={() => activeCompany && onSelectCompany(activeCompany.symbol)}
        >
          <div
            style={{
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
              gap: "0.5rem",
            }}
          >
            <h2 style={{ margin: 0 }}>
              20-Session Forecast {activeCompany ? `(${activeCompany.symbol})` : ""}
            </h2>
            {activeForecast && (
              <TrustBadge
                label={
                  activeForecast.status === "calibrated"
                    ? "fresh"
                    : activeForecast.status === "provisional"
                    ? "stale"
                    : "unavailable"
                }
              />
            )}
          </div>
          {activeForecast && activeForecast.probability_pct !== null ? (
            <div style={{ marginTop: "0.65rem" }}>
              <div style={{ fontWeight: 600, fontSize: "0.96rem", marginBottom: "0.45rem" }}>
                {activeForecast.label}
              </div>
              <div className="meter-track" style={{ marginBottom: "0.4rem" }}>
                <div
                  className={`meter-fill ${
                    activeForecast.probability_pct >= 50 ? "emerald" : "amber"
                  }`}
                  style={{
                    width: `${Math.min(100, Math.max(0, activeForecast.probability_pct))}%`,
                  }}
                />
              </div>
              <div className="muted num">
                {activeForecast.non_overlapping_sample_count} non-overlapping 20-session
                windows · Click to inspect →
              </div>
            </div>
          ) : (
            <div className="empty-state" style={{ marginTop: "0.65rem" }}>
              {activeForecast?.label ??
                "Select a company in the deck to view its 20-session forecast."}
            </div>
          )}
        </div>

        <div className="card clickable-card" onClick={onOpenPortfolio}>
          <h2>Paper Portfolio Risk Summary</h2>
          {portfolio ? (
            <ul className="status-list">
              <li className="status-item">
                <span>Holdings / CASH</span>
                <span className="num">
                  {portfolio.holdings.length} equities ·{" "}
                  {(portfolio.cash_weight * 100).toFixed(1)}% CASH
                </span>
              </li>
              <li className="status-item">
                <span>Constraints Valid</span>
                <span className="badge badge-ok">
                  {portfolio.constraints_valid ? "All limits satisfied" : "Violations"}
                </span>
              </li>
              <li className="status-item">
                <span>Worst Stress Loss</span>
                <span className="num">
                  {(portfolio.stress_audit.post_stress_loss * 100).toFixed(2)}% (limit{" "}
                  {(portfolio.constraints.max_stress_loss_pct * 100).toFixed(0)}%)
                </span>
              </li>
            </ul>
          ) : (
            <div className="empty-state">Loading paper portfolio summary...</div>
          )}
          <div className="expander-hint">Open Paper Portfolio →</div>
        </div>

        <div className="card">
          <h2>System Health</h2>
          {error ? (
            <div className="empty-state">Backend status unavailable: {error}</div>
          ) : status ? (
            <div>
              <span className="badge badge-ok">API Connected</span>
              <p className="muted">
                {status.service} v{status.version} ({status.environment})
              </p>
              <p className="muted">
                Model: {status.llm_model_id ?? "Discovers on analysis"} · Audit events:{" "}
                {status.audit_stats?.total ?? 0}
              </p>
            </div>
          ) : (
            <div className="empty-state">Checking backend status...</div>
          )}
        </div>
      </div>
    </section>
  );
}
