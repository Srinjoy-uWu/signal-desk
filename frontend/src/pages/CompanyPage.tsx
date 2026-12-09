import { useEffect, useState } from "react";
import { getCompanyMarket } from "../api/client";
import type { InstrumentSnapshot, MarketBar } from "../types/api";

interface CompanyPageProps {
  selectedSymbol: string;
  onChangeSymbol: (symbol: string) => void;
}

const STAGE1_SYMBOLS = ["HDFCBANK.NS", "^NSEI"];

function fmtPct(val: number | null): string {
  if (val === null || Number.isNaN(val)) return "N/A";
  const sign = val > 0 ? "+" : "";
  return `${sign}${val.toFixed(2)}%`;
}

function MiniCloseChart({ bars }: { bars: MarketBar[] }) {
  if (bars.length < 2) return null;
  const closes = bars.map((b) => b.close);
  const min = Math.min(...closes);
  const max = Math.max(...closes);
  const span = max - min || 1;
  const width = 560;
  const height = 120;
  const points = closes
    .map((c, idx) => {
      const x = (idx / (closes.length - 1)) * width;
      const y = height - ((c - min) / span) * (height - 16) - 8;
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(" ");

  return (
    <svg
      viewBox={`0 0 ${width} ${height}`}
      style={{ width: "100%", height: "120px", display: "block" }}
      role="img"
      aria-label="Historical EOD closing price chart"
    >
      <polyline
        fill="none"
        stroke="#1d4ed8"
        strokeWidth="2"
        points={points}
      />
    </svg>
  );
}

export function CompanyPage({
  selectedSymbol,
  onChangeSymbol,
}: CompanyPageProps) {
  const [snapshot, setSnapshot] = useState<InstrumentSnapshot | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [refreshing, setRefreshing] = useState(false);

  const loadSymbol = async (sym: string, force = false) => {
    try {
      if (force) setRefreshing(true);
      else setLoading(true);
      const data = await getCompanyMarket(sym, force);
      setSnapshot(data);
      setError(null);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load instrument");
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  };

  useEffect(() => {
    void loadSymbol(selectedSymbol, false);
  }, [selectedSymbol]);

  const recentBars = snapshot ? [...snapshot.bars].slice(-12).reverse() : [];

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
          <h1>Company &amp; Market Evidence</h1>
          <p>
            Completed daily EOD history, provenance metadata, and deterministic
            Python quant metrics.
          </p>
        </div>
        <div style={{ display: "flex", gap: "0.5rem", alignItems: "center" }}>
          {STAGE1_SYMBOLS.map((sym) => (
            <button
              key={sym}
              type="button"
              className={`nav-btn ${selectedSymbol === sym ? "active" : ""}`}
              onClick={() => onChangeSymbol(sym)}
            >
              {sym}
            </button>
          ))}
          <button
            type="button"
            className="nav-btn"
            onClick={() => void loadSymbol(selectedSymbol, true)}
            disabled={refreshing}
          >
            {refreshing ? "Refreshing..." : "Refresh"}
          </button>
        </div>
      </div>

      {error && (
        <div className="card" style={{ marginBottom: "1rem" }}>
          <div className="empty-state">Error loading {selectedSymbol}: {error}</div>
        </div>
      )}

      {loading && !snapshot ? (
        <div className="card" style={{ marginBottom: "1rem" }}>
          <div className="empty-state">Loading market data for {selectedSymbol}...</div>
        </div>
      ) : (
        snapshot && (
          <>
            <div className="grid" style={{ marginBottom: "1rem" }}>
              <div className="card">
                <h2>
                  {snapshot.name} ({snapshot.symbol})
                </h2>
                <div style={{ display: "flex", gap: "0.4rem", marginBottom: "0.75rem", flexWrap: "wrap" }}>
                  <span
                    className={`badge ${
                      snapshot.freshness_status === "fresh" ? "badge-ok" : ""
                    }`}
                  >
                    {snapshot.freshness_status} ({snapshot.cache_status})
                  </span>
                  <span className="badge">EOD ({snapshot.interval})</span>
                  {snapshot.is_fixture && (
                    <span className="badge" style={{ background: "#fee2e2", color: "#991b1b" }}>
                      {snapshot.fixture_label ?? "FIXTURE / NOT LIVE"}
                    </span>
                  )}
                </div>

                {snapshot.freshness_status === "unavailable" ||
                snapshot.metrics.latest_close === null ? (
                  <div className="empty-state">
                    Market data unavailable:{" "}
                    {snapshot.error ?? "No EOD bars available."}
                  </div>
                ) : (
                  <ul className="status-list">
                    <li className="status-item">
                      <span>Latest EOD Close</span>
                      <strong>
                        {snapshot.currency}{" "}
                        {snapshot.metrics.latest_close.toFixed(2)}
                      </strong>
                    </li>
                    <li className="status-item">
                      <span>Daily Return</span>
                      <span>{fmtPct(snapshot.metrics.daily_return_pct)}</span>
                    </li>
                    <li className="status-item">
                      <span>Cumulative Return</span>
                      <span>
                        {fmtPct(snapshot.metrics.cumulative_return_pct)}
                      </span>
                    </li>
                    <li className="status-item">
                      <span>Annualised Volatility</span>
                      <span>
                        {fmtPct(snapshot.metrics.annualised_volatility_pct)}
                      </span>
                    </li>
                    <li className="status-item">
                      <span>
                        Relative Perf vs {snapshot.metrics.benchmark_symbol}
                      </span>
                      <span>
                        {fmtPct(
                          snapshot.metrics.relative_performance_vs_benchmark_pct
                        )}
                      </span>
                    </li>
                  </ul>
                )}
              </div>

              <div className="card">
                <h2>Data Provenance</h2>
                <ul className="status-list">
                  <li className="status-item">
                    <span>Provider</span>
                    <span>{snapshot.provider}</span>
                  </li>
                  <li className="status-item">
                    <span>Observed Market Date</span>
                    <span>{snapshot.observed_market_date ?? "N/A"}</span>
                  </li>
                  <li className="status-item">
                    <span>Retrieved (UTC)</span>
                    <span className="muted">{snapshot.retrieved_at_utc}</span>
                  </li>
                  <li className="status-item">
                    <span>History Window</span>
                    <span>
                      {snapshot.metrics.period_start_date ?? "N/A"} to{" "}
                      {snapshot.metrics.period_end_date ?? "N/A"} (
                      {snapshot.metrics.observation_count} sessions)
                    </span>
                  </li>
                </ul>
                {snapshot.error && (
                  <p className="muted" style={{ marginTop: "0.5rem" }}>
                    Note: {snapshot.error}
                  </p>
                )}
              </div>
            </div>

            {snapshot.bars.length >= 2 && (
              <div className="card" style={{ marginBottom: "1rem" }}>
                <h2>Historical EOD Close ({snapshot.bars.length} sessions)</h2>
                <MiniCloseChart bars={snapshot.bars} />
                <div style={{ overflowX: "auto", marginTop: "0.75rem" }}>
                  <table style={{ width: "100%", borderCollapse: "collapse", fontSize: "0.85rem" }}>
                    <thead>
                      <tr style={{ textAlign: "left", borderBottom: "1px solid var(--border)" }}>
                        <th style={{ padding: "0.35rem" }}>Date</th>
                        <th style={{ padding: "0.35rem" }}>Open</th>
                        <th style={{ padding: "0.35rem" }}>High</th>
                        <th style={{ padding: "0.35rem" }}>Low</th>
                        <th style={{ padding: "0.35rem" }}>Close</th>
                        <th style={{ padding: "0.35rem" }}>Volume</th>
                      </tr>
                    </thead>
                    <tbody>
                      {recentBars.map((b) => (
                        <tr key={b.date} style={{ borderBottom: "1px solid var(--border)" }}>
                          <td style={{ padding: "0.35rem" }}>{b.date}</td>
                          <td style={{ padding: "0.35rem" }}>{b.open?.toFixed(2) ?? "-"}</td>
                          <td style={{ padding: "0.35rem" }}>{b.high?.toFixed(2) ?? "-"}</td>
                          <td style={{ padding: "0.35rem" }}>{b.low?.toFixed(2) ?? "-"}</td>
                          <td style={{ padding: "0.35rem" }}><strong>{b.close.toFixed(2)}</strong></td>
                          <td style={{ padding: "0.35rem" }}>{b.volume?.toLocaleString() ?? "-"}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </>
        )
      )}

      <div className="grid">
        <div className="card">
          <h2>Debate Tab (Stage 2)</h2>
          <div className="empty-state">
            Bull, Bear, Quant, and Judge perspectives (with English &amp; Hindi
            explanations) are not enabled yet (planned Stage 2).
          </div>
        </div>

        <div className="card">
          <h2>Forecast Tab (Stage 3)</h2>
          <div className="empty-state">
            20-session beat-NIFTY-50 probability forecast is not enabled yet
            (planned Stage 3).
          </div>
        </div>

        <div className="card">
          <h2>News &amp; Filings Evidence (Not Available)</h2>
          <div className="empty-state">
            News and regulatory filings feeds are currently unavailable. No
            synthetic news is generated.
          </div>
        </div>
      </div>
    </section>
  );
}
