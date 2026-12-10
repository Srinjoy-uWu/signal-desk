import { useEffect, useState } from "react";
import { getPaperPortfolio, simulatePaperPortfolio } from "../api/client";
import { SectorDonut, sectorColor } from "../components/SectorDonut";
import { TrustBadge } from "../components/TrustBadge";
import type { PaperPortfolioResponse } from "../types/api";

const WATCHLIST_TICKERS = [
  "HDFCBANK.NS",
  "ICICIBANK.NS",
  "SBIN.NS",
  "RELIANCE.NS",
  "INFY.NS",
  "TCS.NS",
  "LT.NS",
  "ITC.NS",
];

const ALL_SIMULATABLE_TICKERS = [
  ...WATCHLIST_TICKERS,
  "BHARTIARTL.NS",
  "BAJFINANCE.NS",
  "HCLTECH.NS",
  "HINDUNILVR.NS",
  "SUNPHARMA.NS",
  "MARUTI.NS",
  "AXISBANK.NS",
];

function fmtInr(val: number | undefined): string {
  if (val === undefined || Number.isNaN(val)) return "-";
  return `₹${val.toLocaleString("en-IN", { maximumFractionDigits: 0 })}`;
}

export function PortfolioPage() {
  const [portfolio, setPortfolio] = useState<PaperPortfolioResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [simulating, setSimulating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [showCustomizer, setShowCustomizer] = useState(false);
  const [selectedSymbols, setSelectedSymbols] = useState<string[]>(WATCHLIST_TICKERS);
  const [capitalInr, setCapitalInr] = useState<number>(100000);
  const [maxSingle, setMaxSingle] = useState<number>(0.25);
  const [maxSector, setMaxSector] = useState<number>(0.35);
  const [minCash, setMinCash] = useState<number>(0.15);
  const [maxStress, setMaxStress] = useState<number>(0.08);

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

  const runSimulation = async (overrides?: {
    symbols?: string[];
    capital?: number;
    single?: number;
    sector?: number;
    cash?: number;
    stress?: number;
  }) => {
    const syms = overrides?.symbols ?? selectedSymbols;
    const cap = overrides?.capital ?? capitalInr;
    const sng = overrides?.single ?? maxSingle;
    const sec = overrides?.sector ?? maxSector;
    const csh = overrides?.cash ?? minCash;
    const str = overrides?.stress ?? maxStress;

    try {
      setSimulating(true);
      setError(null);
      const data = await simulatePaperPortfolio({
        symbols: syms,
        paper_capital_inr: Math.max(1000, cap),
        max_single_position_weight: sng,
        max_sector_weight: sec,
        min_cash_weight: csh,
        max_stress_loss_pct: str,
      });
      setPortfolio(data);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Simulation failed");
    } finally {
      setSimulating(false);
    }
  };

  const toggleSymbol = (sym: string) => {
    setSelectedSymbols((prev) => {
      if (prev.includes(sym)) {
        if (prev.length <= 1) return prev; // Keep at least 1 symbol
        return prev.filter((s) => s !== sym);
      }
      return [...prev, sym];
    });
  };

  const applyPreset = (preset: "default" | "financials" | "tight_stress") => {
    if (preset === "default") {
      setSelectedSymbols(WATCHLIST_TICKERS);
      setMaxSingle(0.25);
      setMaxSector(0.35);
      setMinCash(0.15);
      setMaxStress(0.08);
      void runSimulation({
        symbols: WATCHLIST_TICKERS,
        single: 0.25,
        sector: 0.35,
        cash: 0.15,
        stress: 0.08,
      });
    } else if (preset === "financials") {
      const syms = ["HDFCBANK.NS", "ICICIBANK.NS", "SBIN.NS", "TCS.NS"];
      setSelectedSymbols(syms);
      setMaxSingle(0.25);
      setMaxSector(0.35);
      setMinCash(0.15);
      setMaxStress(0.08);
      void runSimulation({
        symbols: syms,
        single: 0.25,
        sector: 0.35,
        cash: 0.15,
        stress: 0.08,
      });
    } else {
      setSelectedSymbols(WATCHLIST_TICKERS);
      setMaxSingle(0.25);
      setMaxSector(0.35);
      setMinCash(0.15);
      setMaxStress(0.05);
      void runSimulation({
        symbols: WATCHLIST_TICKERS,
        single: 0.25,
        sector: 0.35,
        cash: 0.15,
        stress: 0.05,
      });
    }
  };

  const resetDefaults = () => {
    setSelectedSymbols(WATCHLIST_TICKERS);
    setCapitalInr(100000);
    setMaxSingle(0.25);
    setMaxSector(0.35);
    setMinCash(0.15);
    setMaxStress(0.08);
    void loadPortfolio(false);
  };

  const activeCapital = portfolio?.paper_capital_inr ?? capitalInr;
  const cashInr = portfolio?.cash_value_inr ?? (portfolio ? portfolio.cash_weight * activeCapital : 0);

  return (
    <section>
      <div className="page-header">
        <div>
          <h1>Risk-Managed Paper Portfolio</h1>
          <p>
            Deterministic Python inverse-volatility sizing, Financials bucket
            aggregation, and stress-loss cash scaling (paper trading only).
          </p>
        </div>
        <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap" }}>
          <button
            type="button"
            className="btn-outline"
            aria-expanded={showCustomizer}
            onClick={() => setShowCustomizer((prev) => !prev)}
          >
            {showCustomizer
              ? "Customize Portfolio & Limits ▴"
              : "Customize Portfolio & Limits ▾"}
          </button>
          <button
            type="button"
            className="nav-btn active"
            onClick={() => void loadPortfolio(true)}
            disabled={refreshing || simulating}
          >
            {refreshing ? "Recalculating..." : "Recalculate Portfolio"}
          </button>
        </div>
      </div>

      {showCustomizer && (
        <div className="card" style={{ marginBottom: "1rem" }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "0.5rem" }}>
            <h2 style={{ margin: 0 }}>Interactive Paper Portfolio Customizer</h2>
            <div style={{ display: "flex", gap: "0.4rem", flexWrap: "wrap" }}>
              <button type="button" className="chip-btn" onClick={() => applyPreset("default")}>
                Default Watchlist (8)
              </button>
              <button type="button" className="chip-btn" onClick={() => applyPreset("financials")}>
                Financials Heavy (Test 35% Cap)
              </button>
              <button type="button" className="chip-btn" onClick={() => applyPreset("tight_stress")}>
                Tight Stress Limit (5%)
              </button>
            </div>
          </div>

          <div style={{ marginTop: "0.75rem" }}>
            <div className="muted" style={{ marginBottom: "0.35rem", fontWeight: 600 }}>
              Select Watchlist Tickers ({selectedSymbols.length} / {ALL_SIMULATABLE_TICKERS.length}):
            </div>
            <div style={{ display: "flex", gap: "0.4rem", flexWrap: "wrap" }}>
              {ALL_SIMULATABLE_TICKERS.map((sym) => {
                const active = selectedSymbols.includes(sym);
                return (
                  <button
                    key={sym}
                    type="button"
                    className={`chip-btn ${active ? "active" : ""}`}
                    onClick={() => toggleSymbol(sym)}
                  >
                    {active ? "✓ " : "+ "}
                    {sym}
                  </button>
                );
              })}
            </div>
          </div>

          <div className="slider-grid">
            <label className="slider-row">
              <span>
                Paper Capital (INR): <strong>{fmtInr(capitalInr)}</strong>
              </span>
              <input
                type="number"
                className="input-control"
                min={1000}
                step={10000}
                value={capitalInr}
                onChange={(e) => setCapitalInr(Number(e.target.value) || 100000)}
              />
            </label>
            <label className="slider-row">
              <span>
                Max Single Stock: <strong>{(maxSingle * 100).toFixed(0)}%</strong>
              </span>
              <input
                type="range"
                min={0.10}
                max={0.50}
                step={0.01}
                value={maxSingle}
                onChange={(e) => setMaxSingle(Number(e.target.value))}
              />
            </label>
            <label className="slider-row">
              <span>
                Max Sector Cap: <strong>{(maxSector * 100).toFixed(0)}%</strong>
              </span>
              <input
                type="range"
                min={0.15}
                max={0.60}
                step={0.01}
                value={maxSector}
                onChange={(e) => setMaxSector(Number(e.target.value))}
              />
            </label>
            <label className="slider-row">
              <span>
                Min Cash Reserve: <strong>{(minCash * 100).toFixed(0)}%</strong>
              </span>
              <input
                type="range"
                min={0.05}
                max={0.50}
                step={0.01}
                value={minCash}
                onChange={(e) => setMinCash(Number(e.target.value))}
              />
            </label>
            <label className="slider-row">
              <span>
                Max Stress Loss: <strong>{(maxStress * 100).toFixed(0)}%</strong>
              </span>
              <input
                type="range"
                min={0.03}
                max={0.20}
                step={0.01}
                value={maxStress}
                onChange={(e) => setMaxStress(Number(e.target.value))}
              />
            </label>
          </div>

          <div style={{ display: "flex", gap: "0.5rem", marginTop: "0.85rem" }}>
            <button
              type="button"
              className="nav-btn active"
              onClick={() => void runSimulation()}
              disabled={simulating}
            >
              {simulating ? "Simulating..." : "Apply Changes"}
            </button>
            <button
              type="button"
              className="btn-outline"
              onClick={resetDefaults}
              disabled={simulating || refreshing}
            >
              Reset to Defaults
            </button>
          </div>
        </div>
      )}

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
                    <span>Paper Capital / CASH Reserve</span>
                    <strong>
                      {fmtInr(activeCapital)} · {(portfolio.cash_weight * 100).toFixed(2)}% ({fmtInr(cashInr)})
                    </strong>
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
                    <span className="muted num">
                      Name ≤ {(portfolio.constraints.max_single_position_weight * 100).toFixed(0)}% ·
                      Sector ≤ {(portfolio.constraints.max_sector_weight * 100).toFixed(0)}% ·
                      Cash ≥ {(portfolio.constraints.min_cash_weight * 100).toFixed(0)}% ·
                      Stress ≤ {(portfolio.constraints.max_stress_loss_pct * 100).toFixed(0)}%
                    </span>
                  </li>
                </ul>
                <div style={{ marginTop: "0.85rem", paddingTop: "0.75rem", borderTop: "1px solid var(--border)" }}>
                  <SectorDonut
                    centerLabel="EQUITY"
                    centerValue={`${((1 - portfolio.cash_weight) * 100).toFixed(0)}%`}
                    slices={[
                      ...portfolio.sector_exposures.map((s, idx) => ({
                        label: s.sector,
                        weight: s.weight,
                        color: sectorColor(idx, s.sector),
                      })),
                      {
                        label: "CASH",
                        weight: portfolio.cash_weight,
                        color: sectorColor(99, "CASH"),
                      },
                    ]}
                  />
                </div>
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
                            <strong className="num">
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
                      <th style={{ padding: "0.4rem" }}>Paper Value (₹)</th>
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
                          <strong>{fmtInr(h.paper_value_inr ?? h.weight * activeCapital)}</strong>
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
                      <td style={{ padding: "0.4rem" }}>
                        <strong>{fmtInr(cashInr)}</strong>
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
                    <span className="num">
                      {(portfolio.stress_audit.pre_stress_loss * 100).toFixed(2)}% →{" "}
                      {(portfolio.stress_audit.post_stress_loss * 100).toFixed(2)}%
                    </span>
                  </li>
                  <li className="status-item">
                    <span>Pre → Post CASH Weight</span>
                    <span className="num">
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
