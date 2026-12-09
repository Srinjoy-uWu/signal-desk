import { useEffect, useState } from "react";
import { getCompaniesOverview, getPaperPortfolio, refreshMarketData } from "../api/client";
import type {
  MarketOverviewResponse,
  PaperPortfolioResponse,
  StatusResponse,
} from "../types/api";

interface OverviewPageProps {
  status: StatusResponse | null;
  error: string | null;
  onSelectCompany: (symbol: string) => void;
}

function fmtPct(val: number | null): string {
  if (val === null || Number.isNaN(val)) return "N/A";
  const sign = val > 0 ? "+" : "";
  return `${sign}${val.toFixed(2)}%`;
}

export function OverviewPage({
  status,
  error,
  onSelectCompany,
}: OverviewPageProps) {
  const [overview, setOverview] = useState<MarketOverviewResponse | null>(null);
  const [portfolio, setPortfolio] = useState<PaperPortfolioResponse | null>(null);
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

  return (
    <section>
      <div className="page-header" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "0.75rem" }}>
        <div>
          <h1>Overview</h1>
          <p>
            EOD market-data provenance, deterministic Python quant metrics, and
            system status.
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

      {marketError && (
        <div className="card" style={{ marginBottom: "1rem" }}>
          <div className="empty-state">
            Market overview unavailable: {marketError}
          </div>
        </div>
      )}

      {loading && !overview ? (
        <div className="card" style={{ marginBottom: "1rem" }}>
          <div className="empty-state">Loading EOD market data...</div>
        </div>
      ) : (
        overview && (
          <div className="grid" style={{ marginBottom: "1rem" }}>
            {overview.instruments.map((inst) => (
              <div key={inst.symbol} className="card">
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: "0.5rem" }}>
                  <div>
                    <h2 style={{ marginBottom: "0.15rem" }}>
                      {inst.name} ({inst.symbol})
                    </h2>
                    <div className="muted">
                      Provider: {inst.provider} · Interval: EOD (1d)
                    </div>
                  </div>
                  <div style={{ display: "flex", gap: "0.35rem", flexWrap: "wrap" }}>
                    {inst.is_fixture && (
                      <span className="badge" style={{ background: "#fee2e2", color: "#991b1b" }}>
                        {inst.fixture_label ?? "FIXTURE / NOT LIVE"}
                      </span>
                    )}
                    <span
                      className={`badge ${
                        inst.freshness_status === "fresh" ? "badge-ok" : ""
                      }`}
                    >
                      {inst.freshness_status} ({inst.cache_status})
                    </span>
                  </div>
                </div>

                {inst.freshness_status === "unavailable" || inst.metrics.latest_close === null ? (
                  <div className="empty-state" style={{ marginTop: "0.75rem" }}>
                    Data unavailable: {inst.error ?? "No EOD bars returned."}
                  </div>
                ) : (
                  <ul className="status-list" style={{ marginTop: "0.75rem" }}>
                    <li className="status-item">
                      <span>Latest EOD Close</span>
                      <strong>
                        {inst.currency} {inst.metrics.latest_close.toFixed(2)}
                      </strong>
                    </li>
                    <li className="status-item">
                      <span>Observed Market Date</span>
                      <span>{inst.observed_market_date ?? "N/A"}</span>
                    </li>
                    <li className="status-item">
                      <span>Daily / Cumulative Return</span>
                      <span>
                        {fmtPct(inst.metrics.daily_return_pct)} /{" "}
                        {fmtPct(inst.metrics.cumulative_return_pct)}
                      </span>
                    </li>
                    <li className="status-item">
                      <span>Annualised Volatility</span>
                      <span>{fmtPct(inst.metrics.annualised_volatility_pct)}</span>
                    </li>
                    <li className="status-item">
                      <span>Relative Perf vs {inst.metrics.benchmark_symbol}</span>
                      <span>
                        {fmtPct(inst.metrics.relative_performance_vs_benchmark_pct)}
                      </span>
                    </li>
                    <li className="status-item">
                      <span>Observations</span>
                      <span>{inst.metrics.observation_count} EOD sessions</span>
                    </li>
                  </ul>
                )}

                {inst.error && inst.freshness_status === "stale" && (
                  <p className="muted" style={{ marginTop: "0.5rem" }}>
                    Warning: {inst.error}
                  </p>
                )}

                <div style={{ marginTop: "0.75rem" }}>
                  <button
                    type="button"
                    className="nav-btn active"
                    onClick={() => onSelectCompany(inst.symbol)}
                  >
                    Inspect {inst.symbol} →
                  </button>
                </div>
              </div>
            ))}
          </div>
        )
      )}

      <div className="grid">
        <div className="card">
          <h2>20-Session Forecasts (Python)</h2>
          {overview?.instruments.some((i) => i.forecast && i.forecast.probability_pct !== null) ? (
            <ul className="status-list">
              {overview.instruments
                .filter((i) => i.forecast && i.forecast.probability_pct !== null)
                .map((i) => (
                  <li key={i.symbol} className="status-item">
                    <div>
                      <strong>{i.symbol}</strong>
                      <div className="muted">{i.forecast?.label}</div>
                    </div>
                    <span className="badge">{i.forecast?.status}</span>
                  </li>
                ))}
            </ul>
          ) : (
            <div className="empty-state">
              No calibrated or provisional forecasts available yet.
            </div>
          )}
        </div>

        <div className="card">
          <h2>Paper Portfolio Risk Summary</h2>
          {portfolio ? (
            <ul className="status-list">
              <li className="status-item">
                <span>Holdings / CASH</span>
                <span>
                  {portfolio.holdings.length} equities · {(portfolio.cash_weight * 100).toFixed(1)}% CASH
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
                <span>
                  {(portfolio.stress_audit.post_stress_loss * 100).toFixed(2)}% (limit{" "}
                  {(portfolio.constraints.max_stress_loss_pct * 100).toFixed(0)}%)
                </span>
              </li>
            </ul>
          ) : (
            <div className="empty-state">Loading paper portfolio summary...</div>
          )}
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
            </div>
          ) : (
            <div className="empty-state">Checking backend status...</div>
          )}
        </div>
      </div>
    </section>
  );
}
