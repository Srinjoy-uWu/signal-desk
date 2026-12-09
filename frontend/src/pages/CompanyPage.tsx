import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { getCompanyAnalysis } from "../api/client";
import { CitationTrace } from "../components/CitationTrace";
import { TrustBadge } from "../components/TrustBadge";
import type {
  CompanyAnalysisResponse,
  EvidenceSentence,
  MarketBar,
  ResolvedCitation,
} from "../types/api";

interface CompanyPageProps {
  selectedSymbol: string;
  onChangeSymbol: (symbol: string) => void;
}

type TabKey = "debate" | "evidence" | "forecast";

const STAGE1_SYMBOLS = [
  "HDFCBANK.NS",
  "ICICIBANK.NS",
  "SBIN.NS",
  "RELIANCE.NS",
  "INFY.NS",
  "^NSEI",
];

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
  const height = 110;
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
      style={{ width: "100%", height: "110px", display: "block" }}
      role="img"
      aria-label="Historical EOD closing price chart"
    >
      <polyline fill="none" stroke="#1d4ed8" strokeWidth="2" points={points} />
    </svg>
  );
}

export function CompanyPage({
  selectedSymbol,
  onChangeSymbol,
}: CompanyPageProps) {
  const [analysis, setAnalysis] = useState<CompanyAnalysisResponse | null>(null);
  const [tab, setTab] = useState<TabKey>("debate");
  const [showHindiJudge, setShowHindiJudge] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [refreshing, setRefreshing] = useState(false);
  const abortRef = useRef<AbortController | null>(null);
  const requestIdRef = useRef(0);

  const loadAnalysis = useCallback(async (sym: string, force = false) => {
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    const reqId = ++requestIdRef.current;

    setLoading(true);
    setRefreshing(force);
    setError(null);
    setAnalysis(null);

    try {
      const data = await getCompanyAnalysis(sym, {
        refresh: force,
        signal: controller.signal,
      });
      if (reqId !== requestIdRef.current) return;
      setAnalysis(data);
    } catch (err: unknown) {
      if (err instanceof DOMException && err.name === "AbortError") {
        return;
      }
      if (reqId !== requestIdRef.current) return;
      setError(err instanceof Error ? err.message : "Failed to load analysis");
    } finally {
      if (reqId === requestIdRef.current) {
        setLoading(false);
        setRefreshing(false);
      }
    }
  }, []);

  useEffect(() => {
    void loadAnalysis(selectedSymbol, false);
    return () => {
      abortRef.current?.abort();
    };
  }, [selectedSymbol, loadAnalysis]);

  const evidenceMap = useMemo(() => {
    const map: Record<string, EvidenceSentence> = {};
    for (const s of analysis?.evidence_pack.sentences ?? []) {
      map[s.evidence_id] = s;
    }
    return map;
  }, [analysis]);

  const traceByRoleAndText = useMemo(() => {
    const map = new Map<string, ResolvedCitation>();
    for (const t of analysis?.citations.traces ?? []) {
      map.set(`${t.author_role}::${t.claim_text}`, t);
    }
    return map;
  }, [analysis]);

  const snapshot = analysis?.market_snapshot;
  const recentBars = snapshot ? [...snapshot.bars].slice(-10).reverse() : [];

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
          <h1>Company Research Desk</h1>
          <p>
            Stage 1 EOD provenance + Stage 2 Evidence Registry, Bull/Bear/Quant
            Debate, and Judge (EN/HI).
          </p>
        </div>
        <div style={{ display: "flex", gap: "0.5rem", alignItems: "center", flexWrap: "wrap" }}>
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
            onClick={() => void loadAnalysis(selectedSymbol, true)}
            disabled={loading || refreshing}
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

      {loading && !analysis ? (
        <div className="card">
          <div className="muted" style={{ marginBottom: "0.75rem", fontWeight: 600 }}>
            {refreshing
              ? `Refreshing EOD market data & re-running Bull, Bear, Quant + Judge for ${selectedSymbol} (typically 15–25s)...`
              : `Loading analysis for ${selectedSymbol}...`}
          </div>
          <div className="skeleton-box" style={{ height: "18px", width: "45%", marginBottom: "0.6rem" }} />
          <div className="skeleton-box" style={{ height: "64px", width: "100%", marginBottom: "0.6rem" }} />
          <div className="skeleton-box" style={{ height: "42px", width: "80%" }} />
        </div>
      ) : (
        analysis &&
        snapshot && (
          <>
            <div className="grid" style={{ marginBottom: "1rem" }}>
              <div className="card">
                <h2>
                  {snapshot.name} ({snapshot.symbol})
                </h2>
                <div style={{ display: "flex", gap: "0.4rem", marginBottom: "0.6rem", flexWrap: "wrap" }}>
                  <TrustBadge label={snapshot.freshness_status} />
                  <span className="badge">EOD ({snapshot.interval})</span>
                  {snapshot.is_fixture && (
                    <TrustBadge label={snapshot.fixture_label ?? "FIXTURE"} />
                  )}
                </div>
                {snapshot.metrics.latest_close === null ? (
                  <div className="empty-state">
                    Market data unavailable: {snapshot.error ?? "No EOD bars."}
                  </div>
                ) : (
                  <ul className="status-list">
                    <li className="status-item">
                      <span>Latest EOD Close ({snapshot.observed_market_date})</span>
                      <strong>
                        {snapshot.currency} {snapshot.metrics.latest_close.toFixed(2)}
                      </strong>
                    </li>
                    <li className="status-item">
                      <span>Daily / Cumulative Return</span>
                      <span>
                        {fmtPct(snapshot.metrics.daily_return_pct)} /{" "}
                        {fmtPct(snapshot.metrics.cumulative_return_pct)}
                      </span>
                    </li>
                    <li className="status-item">
                      <span>Volatility / Rel Perf vs {snapshot.metrics.benchmark_symbol}</span>
                      <span>
                        {fmtPct(snapshot.metrics.annualised_volatility_pct)} /{" "}
                        {fmtPct(snapshot.metrics.relative_performance_vs_benchmark_pct)}
                      </span>
                    </li>
                  </ul>
                )}
              </div>

              <div className="card">
                <h2>Analysis &amp; Citation Guardrails</h2>
                <ul className="status-list">
                  <li className="status-item">
                    <span>Model / Cache</span>
                    <span>
                      {analysis.model_used ?? "unavailable"} ({analysis.cache_status})
                    </span>
                  </li>
                  <li className="status-item">
                    <span>Supported / Unsupported Claims</span>
                    <span>
                      {analysis.citations.supported_claim_count} supported ·{" "}
                      {analysis.citations.unsupported_claim_count} unsupported
                    </span>
                  </li>
                  <li className="status-item">
                    <span>Mechanical Guardrail Flags</span>
                    <span>
                      {analysis.citations.numeric_mismatch_count} numeric ·{" "}
                      {analysis.citations.direction_mismatch_count} direction
                    </span>
                  </li>
                  <li className="status-item">
                    <span>Evidence Hash</span>
                    <span className="muted">
                      {analysis.evidence_pack.evidence_hash.slice(0, 12)}...
                    </span>
                  </li>
                </ul>
              </div>
            </div>

            <div className="nav" style={{ marginBottom: "1rem" }}>
              <button
                type="button"
                className={`nav-btn ${tab === "debate" ? "active" : ""}`}
                onClick={() => setTab("debate")}
              >
                Debate &amp; Judge
              </button>
              <button
                type="button"
                className={`nav-btn ${tab === "evidence" ? "active" : ""}`}
                onClick={() => setTab("evidence")}
              >
                Evidence ({analysis.evidence_pack.sentences.length})
              </button>
              <button
                type="button"
                className={`nav-btn ${tab === "forecast" ? "active" : ""}`}
                onClick={() => setTab("forecast")}
              >
                Forecast ({analysis.forecast.probability_pct !== null ? `${analysis.forecast.probability_pct.toFixed(1)}%` : analysis.forecast.status})
              </button>
            </div>

            {tab === "debate" && (
              <div>
                {analysis.debate.status === "unavailable" || !analysis.debate.judge ? (
                  <div className="card">
                    <h2>Debate &amp; Judge Unavailable</h2>
                    <div className="empty-state">
                      {analysis.debate.reason ??
                        "LLM debate is unavailable. Configure GEMINI_API_KEY in .env to run Bull, Bear, Quant, and Judge."}
                    </div>
                  </div>
                ) : (
                  <>
                    <div className="card judge-card" style={{ marginBottom: "1rem" }}>
                      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "0.5rem", marginBottom: "0.5rem" }}>
                        <h2 style={{ margin: 0 }}>Judge Synthesis ({analysis.model_used})</h2>
                        <button
                          type="button"
                          className="nav-btn active"
                          onClick={() => setShowHindiJudge((prev) => !prev)}
                        >
                          {showHindiJudge ? "Show Plain English" : "सरल हिंदी में देखें (Hindi)"}
                        </button>
                      </div>
                      <p>{analysis.debate.judge.balanced_thesis}</p>
                      <div className="empty-state" style={{ marginTop: "0.75rem", background: "#ffffff" }}>
                        <strong>
                          {showHindiJudge
                            ? "सरल हिंदी व्याख्या (First-Time Investor Guide)"
                            : "Plain-Language Summary (First-Time Investor Guide)"}
                        </strong>
                        <p style={{ margin: "0.35rem 0 0 0", color: "var(--text)" }}>
                          {showHindiJudge
                            ? analysis.debate.judge.hindi_explanation
                            : analysis.debate.judge.plain_language_summary}
                        </p>
                      </div>
                      {analysis.debate.judge.claims.length > 0 && (
                        <div style={{ marginTop: "0.75rem" }}>
                          <strong>Judge Claims &amp; Citations</strong>
                          <ul className="status-list">
                            {analysis.debate.judge.claims.map((c, idx) => (
                              <li key={idx} className="status-item" style={{ display: "block" }}>
                                <div>
                                  <span className="badge">{c.claim_type}</span> {c.text}
                                </div>
                                <CitationTrace
                                  evidenceIds={c.evidence_ids}
                                  evidenceMap={evidenceMap}
                                  trace={traceByRoleAndText.get(`judge::${c.text}`)}
                                />
                              </li>
                            ))}
                          </ul>
                        </div>
                      )}
                    </div>

                    <div className="grid">
                      {analysis.debate.analysts.map((a) => (
                        <div key={a.role} className={`card analyst-card ${a.role}`}>
                          <h2 style={{ textTransform: "uppercase" }}>{a.role} Analyst</h2>
                          <p className="muted">{a.stance_summary}</p>
                          <strong>Claims</strong>
                          <ul className="status-list">
                            {a.claims.map((c, idx) => (
                              <li key={idx} className="status-item" style={{ display: "block" }}>
                                <div>
                                  <span className="badge">{c.claim_type}</span> {c.text}
                                </div>
                                <CitationTrace
                                  evidenceIds={c.evidence_ids}
                                  evidenceMap={evidenceMap}
                                  trace={traceByRoleAndText.get(`${a.role}::${c.text}`)}
                                />
                              </li>
                            ))}
                          </ul>
                          {a.key_risks.length > 0 && (
                            <p className="muted" style={{ marginTop: "0.5rem" }}>
                              <strong>Risks:</strong> {a.key_risks.join("; ")}
                            </p>
                          )}
                        </div>
                      ))}
                    </div>
                  </>
                )}
              </div>
            )}

            {tab === "evidence" && (
              <div>
                <div className="card" style={{ marginBottom: "1rem" }}>
                  <h2>Evidence Sentences (EV-&lt;doc&gt;#s&lt;n&gt;)</h2>
                  <ul className="status-list">
                    {analysis.evidence_pack.sentences.map((s) => (
                      <li key={s.evidence_id} className="status-item" style={{ display: "block" }}>
                        <div style={{ display: "flex", gap: "0.4rem", alignItems: "center", flexWrap: "wrap" }}>
                          <strong>{s.evidence_id}</strong>
                          <TrustBadge label={s.trust_label} />
                          <span className="badge">{s.source_category}</span>
                          <span className="muted">
                            {s.publisher} · {s.retrieved_at_utc}
                          </span>
                        </div>
                        <div style={{ marginTop: "0.25rem" }}>{s.original_text}</div>
                      </li>
                    ))}
                  </ul>
                </div>

                <div className="card" style={{ marginBottom: "1rem" }}>
                  <h2>Unavailable Feeds</h2>
                  <ul>
                    {analysis.evidence_pack.unavailable_feeds.map((u) => (
                      <li key={u} className="muted">
                        {u}
                      </li>
                    ))}
                  </ul>
                </div>

                {snapshot.bars.length >= 2 && (
                  <div className="card">
                    <h2>Historical EOD Close ({snapshot.bars.length} sessions)</h2>
                    <MiniCloseChart bars={snapshot.bars} />
                    <div style={{ overflowX: "auto", marginTop: "0.75rem" }}>
                      <table style={{ width: "100%", borderCollapse: "collapse", fontSize: "0.85rem" }}>
                        <thead>
                          <tr style={{ textAlign: "left", borderBottom: "1px solid var(--border)" }}>
                            <th style={{ padding: "0.35rem" }}>Date</th>
                            <th style={{ padding: "0.35rem" }}>Close</th>
                            <th style={{ padding: "0.35rem" }}>Volume</th>
                          </tr>
                        </thead>
                        <tbody>
                          {recentBars.map((b) => (
                            <tr key={b.date} style={{ borderBottom: "1px solid var(--border)" }}>
                              <td style={{ padding: "0.35rem" }}>{b.date}</td>
                              <td style={{ padding: "0.35rem" }}>
                                <strong>{b.close.toFixed(2)}</strong>
                              </td>
                              <td style={{ padding: "0.35rem" }}>
                                {b.volume?.toLocaleString() ?? "-"}
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </div>
                )}
              </div>
            )}

            {tab === "forecast" && (
              <div className="grid">
                <div className="card">
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "0.5rem" }}>
                    <h2 style={{ margin: 0 }}>{analysis.forecast.label}</h2>
                    <TrustBadge
                      label={
                        analysis.forecast.status === "calibrated"
                          ? "fresh"
                          : analysis.forecast.status === "provisional"
                          ? "stale"
                          : "unavailable"
                      }
                    />
                  </div>
                  <p className="muted" style={{ marginTop: "0.4rem" }}>
                    {analysis.forecast.target_definition}
                  </p>
                  {analysis.forecast.probability_pct !== null && (
                    <div style={{ margin: "0.75rem 0" }}>
                      <div style={{ display: "flex", justifyContent: "space-between", fontSize: "0.82rem", marginBottom: "0.25rem" }}>
                        <span>0%</span>
                        <strong>{analysis.forecast.probability_pct.toFixed(1)}% (50% baseline)</strong>
                        <span>100%</span>
                      </div>
                      <div className="meter-track">
                        <div
                          className={`meter-fill ${
                            analysis.forecast.probability_pct >= 50 ? "emerald" : "amber"
                          }`}
                          style={{ width: `${Math.min(100, Math.max(0, analysis.forecast.probability_pct))}%` }}
                        />
                      </div>
                    </div>
                  )}
                  <ul className="status-list">
                    <li className="status-item">
                      <span>Forecast Status</span>
                      <strong>{analysis.forecast.status}</strong>
                    </li>
                    <li className="status-item">
                      <span>Non-Overlapping 20-Session Windows</span>
                      <span>{analysis.forecast.non_overlapping_sample_count}</span>
                    </li>
                    <li className="status-item">
                      <span>Empirical Beat Rate vs Baseline</span>
                      <span>
                        {analysis.forecast.empirical_beat_rate !== null
                          ? `${(analysis.forecast.empirical_beat_rate * 100).toFixed(1)}%`
                          : "N/A"}{" "}
                        (baseline {(analysis.forecast.baseline_probability * 100).toFixed(0)}%)
                      </span>
                    </li>
                    <li className="status-item">
                      <span>Chronological Brier Score (Model vs Baseline)</span>
                      <span>
                        {analysis.forecast.brier_score !== null
                          ? `${analysis.forecast.brier_score.toFixed(4)} vs ${analysis.forecast.baseline_brier_score?.toFixed(4)}`
                          : "N/A (< 5 non-overlapping windows)"}
                      </span>
                    </li>
                    <li className="status-item">
                      <span>Numeric Authority</span>
                      <span>Python-owned (LLM cannot override)</span>
                    </li>
                  </ul>
                </div>

                <div className="card">
                  <h2>Model Notes &amp; Limitations</h2>
                  {analysis.forecast.model_notes.length > 0 && (
                    <ul>
                      {analysis.forecast.model_notes.map((n) => (
                        <li key={n} className="muted">
                          {n}
                        </li>
                      ))}
                    </ul>
                  )}
                  <strong style={{ display: "block", marginTop: "0.5rem" }}>
                    Disclosed Limitations
                  </strong>
                  <ul>
                    {analysis.forecast.limitations.map((lim) => (
                      <li key={lim} className="muted">
                        {lim}
                      </li>
                    ))}
                  </ul>
                </div>
              </div>
            )}
          </>
        )
      )}
    </section>
  );
}
