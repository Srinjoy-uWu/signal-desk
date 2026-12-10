import type { HealthResponse, StatusResponse } from "../types/api";

interface StatusPageProps {
  health: HealthResponse | null;
  status: StatusResponse | null;
  error: string | null;
}

export function StatusPage({ health, status, error }: StatusPageProps) {
  return (
    <section>
      <div className="page-header">
        <h1>System Status</h1>
        <p>
          Provider availability, cache freshness, model configuration, and known
          limitations.
        </p>
      </div>

      {error && (
        <div className="card">
          <div className="empty-state">Error querying backend: {error}</div>
        </div>
      )}

      <div className="grid">
        <div className="card">
          <h2>Backend Liveness</h2>
          {health ? (
            <ul className="status-list">
              <li className="status-item">
                <span>Status</span>
                <span className="badge badge-ok">{health.status}</span>
              </li>
              <li className="status-item">
                <span>Service</span>
                <span>
                  {health.service} v{health.version}
                </span>
              </li>
              <li className="status-item">
                <span>Server Time (UTC)</span>
                <span className="muted">{health.timestamp}</span>
              </li>
              {status && (
                <>
                  <li className="status-item">
                    <span>Discovered Gemini Model</span>
                    <span>{status.llm_model_id ?? "Not yet discovered"}</span>
                  </li>
                  <li className="status-item">
                    <span>Cached Debate Analyses</span>
                    <span>{status.analysis_cache_entries}</span>
                  </li>
                  <li className="status-item">
                    <span>Security &amp; Rerun Audit Events</span>
                    <span>
                      {status.audit_stats?.total ?? 0} total (
                      {status.audit_stats?.sanitization ?? 0} sanitization ·{" "}
                      {status.audit_stats?.verification ?? 0} verification ·{" "}
                      {status.audit_stats?.shock_rerun ?? 0} rerun)
                    </span>
                  </li>
                </>
              )}
            </ul>
          ) : (
            <div className="empty-state">Loading /api/health...</div>
          )}
        </div>

        <div className="card">
          <h2>Providers</h2>
          {status ? (
            <ul className="status-list">
              {status.providers.map((p) => (
                <li key={p.name} className="status-item">
                  <div>
                    <strong>{p.name}</strong>
                    <div className="muted">{p.detail}</div>
                  </div>
                  <span
                    className={`badge ${
                      p.status === "healthy" || p.status === "available" || p.status === "live"
                        ? "badge-ok"
                        : p.status === "degraded" || p.status === "unavailable"
                        ? "badge-warn"
                        : ""
                    }`}
                  >
                    {p.status}
                  </span>
                </li>
              ))}
            </ul>
          ) : (
            <div className="empty-state">Loading /api/status...</div>
          )}
        </div>
      </div>

      {status && status.known_limitations.length > 0 && (
        <div className="card" style={{ marginTop: "1rem" }}>
          <h2>Known Limitations</h2>
          <ul>
            {status.known_limitations.map((item) => (
              <li key={item} className="muted">
                {item}
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}
