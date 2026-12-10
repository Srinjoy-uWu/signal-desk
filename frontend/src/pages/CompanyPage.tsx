import { useCallback, useEffect, useId, useMemo, useRef, useState } from "react";
import { getCompanyAnalysis } from "../api/client";
import { CitationTrace } from "../components/CitationTrace";
import { Sparkline } from "../components/Sparkline";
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

const UNIVERSE_SYMBOLS = [
  "HDFCBANK.NS",
  "ICICIBANK.NS",
  "SBIN.NS",
  "RELIANCE.NS",
  "INFY.NS",
  "TCS.NS",
  "LT.NS",
  "ITC.NS",
  "BHARTIARTL.NS",
  "BAJFINANCE.NS",
  "HCLTECH.NS",
  "HINDUNILVR.NS",
  "SUNPHARMA.NS",
  "MARUTI.NS",
  "AXISBANK.NS",
  "^NSEI",
  "^BSESN",
  "^NSEBANK",
  "^CNXIT",
  "^CNXPHARMA",
];

function analystRoleTitle(role: "bull" | "bear" | "quant", isHindi: boolean): string {
  if (!isHindi) return `${role} Analyst`;
  if (role === "bull") return "बुल विश्लेषक (Bull)";
  if (role === "bear") return "बियर विश्लेषक (Bear)";
  return "क्वांट विश्लेषक (Quant)";
}

function fmtPct(val: number | null): string {
  if (val === null || Number.isNaN(val)) return "N/A";
  const sign = val > 0 ? "+" : "";
  return `${sign}${val.toFixed(2)}%`;
}

function MiniCloseChart({ bars }: { bars: MarketBar[] }) {
  const rawId = useId();
  const gradId = `area-grad-${rawId.replace(/:/g, "")}`;
  if (bars.length < 2) return null;
  const closes = bars.map((b) => b.close);
  const min = Math.min(...closes);
  const max = Math.max(...closes);
  const span = max - min || 1;
  const width = 560;
  const height = 128;
  const coords = closes.map((c, idx) => {
    const x = (idx / (closes.length - 1)) * width;
    const y = height - ((c - min) / span) * (height - 20) - 10;
    return { x, y };
  });
  const points = coords.map((p) => `${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(" ");
  const first = coords[0];
  const last = coords[coords.length - 1];
  const areaPath = `M ${first.x.toFixed(1)} ${height} L ${coords
    .map((p) => `${p.x.toFixed(1)} ${p.y.toFixed(1)}`)
    .join(" L ")} L ${last.x.toFixed(1)} ${height} Z`;

  return (
    <svg
      viewBox={`0 0 ${width} ${height}`}
      style={{ width: "100%", height: "128px", display: "block" }}
      role="img"
      aria-label="Historical EOD closing price chart"
    >
      <defs>
        <linearGradient id={gradId} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#3b82f6" stopOpacity="0.32" />
          <stop offset="100%" stopColor="#3b82f6" stopOpacity="0.0" />
        </linearGradient>
      </defs>
      <line x1="0" y1={height * 0.25} x2={width} y2={height * 0.25} stroke="var(--border)" strokeDasharray="4 4" />
      <line x1="0" y1={height * 0.65} x2={width} y2={height * 0.65} stroke="var(--border)" strokeDasharray="4 4" />
      <path d={areaPath} fill={`url(#${gradId})`} />
      <polyline fill="none" stroke="var(--accent)" strokeWidth="2.2" points={points} />
      <circle cx={last.x} cy={last.y} r="5" fill="#3b82f6" fillOpacity="0.3" />
      <circle cx={last.x} cy={last.y} r="2.6" fill="#60a5fa" />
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
  const [showTechDetails, setShowTechDetails] = useState(false);
  const [showJudgeClaims, setShowJudgeClaims] = useState(false);
  const [expandedAnalysts, setExpandedAnalysts] = useState<Record<string, boolean>>({});
  const [loading, setLoading] = useState(true);
  const [symbolFilter, setSymbolFilter] = useState("");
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
    setExpandedAnalysts({});
    setShowJudgeClaims(false);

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
  const totalGuardrailChecks = analysis
    ? analysis.citations.numeric_mismatch_count +
      analysis.citations.direction_mismatch_count
    : 0;

  return (
    <section>
      <div className="page-header">
        <div>
          <h1>Company Research Desk</h1>
          <p>
            Stage 1 EOD provenance, Bull/Bear/Quant &amp; Judge (EN/HI) debate,
            and Python 20-session forecast.
          </p>
        </div>
        <button
          type="button"
          className="btn-outline"
          onClick={() => void loadAnalysis(selectedSymbol, true)}
          disabled={loading || refreshing}
        >
          {refreshing ? "Refreshing..." : "Refresh Analysis"}
        </button>
      </div>

      <div className="filter-toolbar">
        <div className="search-box" style={{ maxWidth: "230px", flex: "0 1 230px" }}>
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <circle cx="11" cy="11" r="8" />
            <line x1="21" y1="21" x2="16.65" y2="16.65" />
          </svg>
          <input
            type="text"
            aria-label="Filter tickers"
            placeholder="Filter tickers..."
            value={symbolFilter}
            onChange={(e) => setSymbolFilter(e.target.value)}
          />
          {symbolFilter && (
            <button
              type="button"
              className="search-clear"
              aria-label="Clear ticker filter"
              onClick={() => setSymbolFilter("")}
            >
              ×
            </button>
          )}
        </div>
        <div className="ticker-scroll-strip" role="group" aria-label="Ticker selector">
          {UNIVERSE_SYMBOLS.filter((sym) =>
            sym.toLowerCase().includes(symbolFilter.trim().toLowerCase())
          ).map((sym) => (
            <button
              key={sym}
              type="button"
              className={`sector-pill mono ${selectedSymbol === sym ? "active" : ""}`}
              aria-pressed={selectedSymbol === sym}
              onClick={() => onChangeSymbol(sym)}
              style={{ whiteSpace: "nowrap" }}
            >
              {sym}
            </button>
          ))}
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
                  <>
                    <div className="deck-price-row" style={{ marginTop: "0.25rem", marginBottom: "0.65rem" }}>
                      <div>
                        <div className="deck-price">
                          {snapshot.currency} {snapshot.metrics.latest_close.toFixed(2)}
                        </div>
                        <div className="muted num" style={{ fontSize: "0.78rem" }}>
                          Observed {snapshot.observed_market_date} · Daily {fmtPct(snapshot.metrics.daily_return_pct)}
                        </div>
                      </div>
                      <Sparkline
                        values={snapshot.recent_closes}
                        positive={(snapshot.metrics.daily_return_pct ?? 0) >= 0}
                        height={44}
                        width={170}
                      />
                    </div>
                    <ul className="status-list">
                      <li className="status-item">
                        <span>Cumulative Return</span>
                        <strong className="num">{fmtPct(snapshot.metrics.cumulative_return_pct)}</strong>
                      </li>
                      <li className="status-item">
                        <span>Volatility / Rel Perf vs {snapshot.metrics.benchmark_symbol}</span>
                        <span className="num">
                          {fmtPct(snapshot.metrics.annualised_volatility_pct)} /{" "}
                          {fmtPct(snapshot.metrics.relative_performance_vs_benchmark_pct)}
                        </span>
                      </li>
                    </ul>
                  </>
                )}
              </div>

              <div className="card">
                <h2>Analysis &amp; Citation Guardrails</h2>
                <div style={{ display: "flex", gap: "0.4rem", flexWrap: "wrap", marginTop: "0.45rem" }}>
                  <span className="badge badge-ok">
                    {analysis.citations.supported_claim_count} Verified Claims
                  </span>
                  <span className={`badge ${analysis.citations.unsupported_claim_count > 0 ? "badge-rose" : ""}`}>
                    {analysis.citations.unsupported_claim_count} Unverified
                  </span>
                  <span className={`badge ${totalGuardrailChecks > 0 ? "badge-warn" : ""}`}>
                    {totalGuardrailChecks} Guardrail Check{totalGuardrailChecks === 1 ? "" : "s"}
                  </span>
                  <span className="badge">
                    {analysis.model_used ?? "Model unavailable"}
                  </span>
                </div>

                <div style={{ marginTop: "0.75rem" }}>
                  <button
                    type="button"
                    className="chip-btn"
                    aria-expanded={showTechDetails}
                    onClick={() => setShowTechDetails((prev) => !prev)}
                  >
                    {showTechDetails ? "Technical Details ▴" : "Technical Details ▾"}
                  </button>
                </div>

                {showTechDetails && (
                  <ul className="status-list" style={{ marginTop: "0.65rem" }}>
                    <li className="status-item">
                      <span>Cache Status</span>
                      <span>{analysis.cache_status}</span>
                    </li>
                    <li className="status-item">
                      <span>Numeric / Direction Flags</span>
                      <span className="num">
                        {analysis.citations.numeric_mismatch_count} numeric ·{" "}
                        {analysis.citations.direction_mismatch_count} direction
                      </span>
                    </li>
                    <li className="status-item">
                      <span>Evidence Hash</span>
                      <span className="muted">{analysis.evidence_pack.evidence_hash}</span>
                    </li>
                  </ul>
                )}
              </div>
            </div>

            <div
              style={{
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
                flexWrap: "wrap",
                gap: "0.65rem",
                marginBottom: "1rem",
              }}
            >
              <div className="nav">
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
                <div className="sector-pills" role="group" aria-label="Debate language toggle">
                  <button
                    type="button"
                    className={`sector-pill ${!showHindiJudge ? "active" : ""}`}
                    aria-pressed={!showHindiJudge}
                    onClick={() => setShowHindiJudge(false)}
                  >
                    English
                  </button>
                  <button
                    type="button"
                    className={`sector-pill ${showHindiJudge ? "active" : ""}`}
                    aria-pressed={showHindiJudge}
                    onClick={() => setShowHindiJudge(true)}
                  >
                    हिंदी (Hindi)
                  </button>
                </div>
              )}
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
                        <h2 style={{ margin: 0 }}>
                          {showHindiJudge
                            ? `जज सारांश (Judge Synthesis · ${analysis.model_used})`
                            : `Judge Synthesis (${analysis.model_used})`}
                        </h2>
                        <span className="badge">
                          {showHindiJudge ? "सरल हिंदी मोड" : "English Mode"}
                        </span>
                      </div>
                      <p>{analysis.debate.judge.balanced_thesis}</p>
                      <div className="empty-state" style={{ marginTop: "0.75rem" }}>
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
                          <button
                            type="button"
                            className="chip-btn"
                            aria-expanded={showJudgeClaims}
                            onClick={() => setShowJudgeClaims((prev) => !prev)}
                          >
                            {showJudgeClaims
                              ? showHindiJudge
                                ? `जज के दावे छिपाएँ (${analysis.debate.judge.claims.length}) ▴`
                                : `Hide Judge Claims & Citations (${analysis.debate.judge.claims.length}) ▴`
                              : showHindiJudge
                              ? `जज के दावे और प्रमाण (${analysis.debate.judge.claims.length}) ▾`
                              : `Judge Claims & Citations (${analysis.debate.judge.claims.length} claims) ▾`}
                          </button>

                          {showJudgeClaims && (
                            <ul className="status-list" style={{ marginTop: "0.6rem" }}>
                              {analysis.debate.judge.claims.map((c, idx) => (
                                <li key={idx} className="status-item" style={{ display: "block" }}>
                                  <div>
                                    <span className="badge" style={{ opacity: 0.75 }}>{c.claim_type === "fact" ? "Fact" : "Analysis"}</span>{" "}
                                    {showHindiJudge && c.claim_hi ? c.claim_hi : c.text}
                                  </div>
                                  <CitationTrace
                                    evidenceIds={c.evidence_ids}
                                    evidenceMap={evidenceMap}
                                    trace={traceByRoleAndText.get(`judge::${c.text}`)}
                                  />
                                </li>
                              ))}
                            </ul>
                          )}
                        </div>
                      )}
                    </div>

                    <div className="grid">
                      {analysis.debate.analysts.map((a) => {
                        const isOpen = Boolean(expandedAnalysts[a.role]);
                        const checkCount = a.claims.reduce((acc, c) => {
                          const t = traceByRoleAndText.get(`${a.role}::${c.text}`);
                          return acc + (t?.mechanical_warnings.length ?? 0);
                        }, 0);
                        return (
                          <div
                            key={a.role}
                            className={`card clickable-card analyst-card ${a.role}`}
                            onClick={() =>
                              setExpandedAnalysts((prev) => ({
                                ...prev,
                                [a.role]: !prev[a.role],
                              }))
                            }
                          >
                            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "0.5rem" }}>
                              <h2 style={{ textTransform: showHindiJudge ? "none" : "uppercase", margin: 0 }}>
                                {analystRoleTitle(a.role, showHindiJudge)}
                              </h2>
                              <div style={{ display: "flex", gap: "0.3rem" }}>
                                <span className="badge">{a.claims.length} claims</span>
                                {checkCount > 0 && (
                                  <span className="badge badge-warn">{checkCount} check</span>
                                )}
                              </div>
                            </div>
                            <p className="muted" style={{ marginTop: "0.45rem" }}>
                              {showHindiJudge && a.summary_hi ? a.summary_hi : a.stance_summary}
                            </p>

                            {isOpen && (
                              <div style={{ marginTop: "0.65rem", paddingTop: "0.65rem", borderTop: "1px solid var(--border)" }}>
                                <strong>{showHindiJudge ? "मुख्य तर्क (Claims)" : "Claims"}</strong>
                                <ul className="status-list">
                                  {a.claims.map((c, idx) => (
                                    <li key={idx} className="status-item" style={{ display: "block" }}>
                                      <div>
                                        <span className="badge" style={{ opacity: 0.75 }}>
                                          {c.claim_type === "fact" ? "Fact" : "Analysis"}
                                        </span>{" "}
                                        {showHindiJudge && c.claim_hi ? c.claim_hi : c.text}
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
                                  <p className="muted" style={{ marginTop: "0.55rem", marginBottom: 0 }}>
                                    <strong>{showHindiJudge ? "प्रमुख जोखिम (Risks):" : "Risks:"}</strong>{" "}
                                    {a.key_risks.join("; ")}
                                  </p>
                                )}
                              </div>
                            )}

                            <div className="expander-hint">
                              {isOpen
                                ? showHindiJudge
                                  ? "तर्क और जोखिम छिपाएँ ▴"
                                  : "Hide claims & risks ▴"
                                : showHindiJudge
                                ? "तर्क और जोखिम देखने के लिए क्लिक करें ▾"
                                : "Click to view claims & risks ▾"}
                            </div>
                          </div>
                        );
                      })}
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
                          <span className="badge">{s.evidence_id}</span>
                          <TrustBadge label={s.trust_label} />
                          <span className="badge">{s.source_category}</span>
                          <span className="muted">
                            {s.publisher} · {s.observed_published_at ?? s.retrieved_at_utc}
                          </span>
                          {(s.canonical_url.startsWith("https://") || s.canonical_url.startsWith("http://")) && (
                            <a
                              href={s.canonical_url}
                              target="_blank"
                              rel="noopener noreferrer"
                              style={{ fontSize: "0.82rem", fontWeight: 600 }}
                            >
                              Source ↗
                            </a>
                          )}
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
                      <span className="num">
                        {analysis.forecast.empirical_beat_rate !== null
                          ? `${(analysis.forecast.empirical_beat_rate * 100).toFixed(1)}%`
                          : "N/A"}{" "}
                        (baseline {(analysis.forecast.baseline_probability * 100).toFixed(0)}%)
                      </span>
                    </li>
                    <li className="status-item">
                      <span>Chronological Brier Score (Model vs Baseline)</span>
                      <span className="num">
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
