import { useEffect, useState } from "react";
import { getPaperPortfolio } from "../api/client";
import { TrustBadge } from "../components/TrustBadge";
import type { PaperPortfolioResponse } from "../types/api";

export function PortfolioPage() {
  const [portfolio, setPortfolio] = useState<PaperPortfolioResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadPortfolio = async (force = false) => {
    try {
      if (force) setRefreshing(true);
      else setLoading(true);
      const data = await getPaperPortfolio(force);
      setPortfolio(data);
      setError(null);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load portfolio");
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  };

  useEffect(() => {
    void loadPortfolio(false);
  }, []);

  return (
    <section>
      <div
        className="page-header"
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          flexWrap: "wrap",
          gap: "0.75rem",
        }}
      >
        <div>
          <h1>Risk-Managed Paper Portfolio</h1>
          <p>
            Deterministic Python inverse-volatility sizing, Financials bucket
            aggregation, and stress-loss cash scaling (paper trading only).
          </p>
        </div>
        <button
          type="button"
          className="nav-btn active"
          onClick={() => void loadPortfolio(true)}
          disabled={refreshing}
        >
          {refreshing ? "Recalculating..." : "Recalculate Portfolio"}
        </button>
      </div>

      {error && (
        <div className="card" style={{ marginBottom: "1rem" }}>
          <div className="empty-state">Portfolio error: {error}</div>
        </div>
      )}

      {loading && !portfolio ? (
        <div className="card">
          <div className="muted" style={{ marginBottom: "0.75rem", fontWeight: 600 }}>
            Fetching 8-stock NSE watchlist &amp; running deterministic Python risk controls...
          </div>
          <div className="skeleton-box" style={{ height: "18px", width: "40%", marginBottom: "0.6rem" }} />
          <div className="skeleton-box" style={{ height: "80px", width: "100%", marginBottom: "0.6rem" }} />
          <div className="skeleton-box" style={{ height: "48px", width: "70%" }} />
        </div>
      ) : (
        portfolio && (
          <>
            <div className="grid" style={{ marginBottom: "1rem" }}>
              <div className="card">
                <h2>Allocation Summary</h2>
                <ul className="status-list">
                  <li className="status-item">
                    <span>Paper CASH Reserve</span>
                    <strong>{(portfolio.cash_weight * 100).toFixed(2)}%</strong>
                  </li>
                  <li className="status-item">
                    <span>Constraints Valid</span>
                    <TrustBadge
                      label={portfolio.constraints_valid ? "SUPPORTED" : "UNSUPPORTED"}
                    />
                  </li>
                  <li className="status-item">
                    <span>Sizing Method</span>
                    <span>{portfolio.sizing_method}</span>
                  </li>
                  <li className="status-item">
                    <span>Active Limits</span>
                    <span className="muted">
                      Name ≤ {(portfolio.constraints.max_single_position_weight * 100).toFixed(0)}% ·
                      Sector ≤ {(portfolio.constraints.max_sector_weight * 100).toFixed(0)}% ·
                      Cash ≥ {(portfolio.constraints.min_cash_weight * 100).toFixed(0)}% ·
                      Stress ≤ {(portfolio.constraints.max_stress_loss_pct * 100).toFixed(0)}%
                    </span>
                  </li>
                </ul>
              </div>

              <div className="card">
                <h2>Financials Sector Exposure Meter</h2>
                {portfolio.sector_exposures.length === 0 ? (
                  <div className="empty-state">100% CASH (no equity positions).</div>
                ) : (
                  <ul className="status-list">
                    {portfolio.sector_exposures.map((s) => {
                      const pctOfCap = Math.min(100, (s.weight / s.limit) * 100);
                      return (
                        <li key={s.sector} className="status-item" style={{ display: "block" }}>
                          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline", marginBottom: "0.25rem" }}>
                            <div>
                              <strong>{s.sector}</strong>{" "}
                              <span className="muted">({s.symbols.join(", ")})</span>
                            </div>
                            <strong>
                              {(s.weight * 100).toFixed(2)}% / {(s.limit * 100).toFixed(0)}% cap
                            </strong>
                          </div>
                          <div className="meter-track">
                            <div
                              className={`meter-fill ${s.within_limit ? "emerald" : "amber"}`}
                              style={{ width: `${pctOfCap}%` }}
                            />
                          </div>
                        </li>
                      );
                    })}
                  </ul>
                )}
              </div>
            </div>

            <div className="card" style={{ marginBottom: "1rem" }}>
              <h2>Paper Holdings ({portfolio.holdings.length} equities + CASH)</h2>
              <div style={{ overflowX: "auto" }}>
                <table style={{ width: "100%", borderCollapse: "collapse", fontSize: "0.88rem" }}>
                  <thead>
                    <tr style={{ textAlign: "left", borderBottom: "1px solid var(--border)" }}>
                      <th style={{ padding: "0.4rem" }}>Symbol</th>
                      <th style={{ padding: "0.4rem" }}>Sector</th>
                      <th style={{ padding: "0.4rem" }}>Weight</th>
                      <th style={{ padding: "0.4rem" }}>Ann. Vol</th>
                      <th style={{ padding: "0.4rem" }}>Last EOD Close</th>
                      <th style={{ padding: "0.4rem" }}>Observed Date</th>
                    </tr>
                  </thead>
                  <tbody>
                    {portfolio.holdings.map((h) => (
                      <tr key={h.symbol} style={{ borderBottom: "1px solid var(--border)" }}>
                        <td style={{ padding: "0.4rem" }}>
                          <strong>{h.symbol}</strong>
                        </td>
                        <td style={{ padding: "0.4rem" }}>{h.sector}</td>
                        <td style={{ padding: "0.4rem", minWidth: "130px" }}>
                          <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
                            <strong>{(h.weight * 100).toFixed(2)}%</strong>
                            <div className="meter-track" style={{ height: "6px", flex: 1 }}>
                              <div
                                className="meter-fill"
                                style={{ width: `${Math.min(100, h.weight * 400)}%` }}
                              />
                            </div>
                          </div>
                        </td>
                        <td style={{ padding: "0.4rem" }}>
                          {h.annualised_volatility_pct?.toFixed(2) ?? "-"}%
                        </td>
                        <td style={{ padding: "0.4rem" }}>
                          INR {h.latest_close?.toFixed(2) ?? "-"}
                        </td>
                        <td style={{ padding: "0.4rem" }}>{h.observed_market_date ?? "-"}</td>
                      </tr>
                    ))}
                    <tr>
                      <td style={{ padding: "0.4rem" }}>
                        <strong>CASH (Paper)</strong>
                      </td>
                      <td style={{ padding: "0.4rem" }}>Liquidity Reserve</td>
                      <td style={{ padding: "0.4rem" }}>
                        <strong>{(portfolio.cash_weight * 100).toFixed(2)}%</strong>
                      </td>
                      <td style={{ padding: "0.4rem" }}>0.00%</td>
                      <td style={{ padding: "0.4rem" }}>-</td>
                      <td style={{ padding: "0.4rem" }}>-</td>
                    </tr>
                  </tbody>
                </table>
              </div>
              {portfolio.unavailable_symbols.length > 0 && (
                <p className="muted" style={{ marginTop: "0.5rem" }}>
                  Unavailable tickers excluded: {portfolio.unavailable_symbols.join(", ")}
                </p>
              )}
            </div>

            <div className="grid">
              <div className="card">
                <h2>Stress Test Scenarios</h2>
                <ul className="status-list">
                  {portfolio.stress_scenarios.map((sc) => (
                    <li key={sc.name} className="status-item">
                      <div>
                        <strong>{sc.name}</strong>
                        <div className="muted">{sc.description}</div>
                      </div>
                      <div style={{ textAlign: "right" }}>
                        <strong>-{sc.estimated_loss_pct.toFixed(2)}%</strong>
                        <div className="muted">
                          {sc.breaches_limit ? "BREACH" : "Within limit"}
                        </div>
                      </div>
                    </li>
                  ))}
                </ul>
              </div>

              <div className="card stress-callout">
                <h2>Forced Cash-Scaling Audit Log</h2>
                <ul className="status-list">
                  <li className="status-item">
                    <span>Scaling Triggered</span>
                    <TrustBadge
                      label={portfolio.stress_audit.triggered ? "stale" : "fresh"}
                    />
                  </li>
                  <li className="status-item">
                    <span>Binding Scenario</span>
                    <span>{portfolio.stress_audit.scenario_name}</span>
                  </li>
                  <li className="status-item">
                    <span>Pre → Post Stress Loss</span>
                    <span>
                      {(portfolio.stress_audit.pre_stress_loss * 100).toFixed(2)}% →{" "}
                      {(portfolio.stress_audit.post_stress_loss * 100).toFixed(2)}%
                    </span>
                  </li>
                  <li className="status-item">
                    <span>Pre → Post CASH Weight</span>
                    <span>
                      {(portfolio.stress_audit.pre_stress_cash_weight * 100).toFixed(2)}% →{" "}
                      {(portfolio.stress_audit.post_stress_cash_weight * 100).toFixed(2)}%
                    </span>
                  </li>
                </ul>
                {portfolio.stress_audit.notes.length > 0 && (
                  <ul style={{ marginTop: "0.5rem" }}>
                    {portfolio.stress_audit.notes.map((n) => (
                      <li key={n} className="muted">
                        {n}
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </div>
          </>
        )
      )}
    </section>
  );
}
