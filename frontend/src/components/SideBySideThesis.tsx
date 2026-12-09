import { useState } from "react";
import type { ShockRerunResponse } from "../types/api";
import { TrustBadge } from "./TrustBadge";

interface SideBySideThesisProps {
  rerun: ShockRerunResponse;
}

export function SideBySideThesis({ rerun }: SideBySideThesisProps) {
  const [showHindi, setShowHindi] = useState(false);
  const { base_case, scenario_case } = rerun;

  return (
    <div className="card" style={{ marginTop: "1rem" }}>
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          flexWrap: "wrap",
          gap: "0.5rem",
          marginBottom: "0.75rem",
        }}
      >
        <div>
          <h2 style={{ margin: 0 }}>
            Base vs Scenario Thesis ({base_case.symbol})
          </h2>
          <span className="muted">
            Analyst cache reused: {rerun.analyst_cache_reused ? "Yes (0 extra analyst calls)" : "No (initial run)"} ·{" "}
            Rerun at {rerun.rerun_at_utc}
          </span>
        </div>
        <button
          type="button"
          className="nav-btn active"
          onClick={() => setShowHindi((prev) => !prev)}
        >
          {showHindi ? "Show English" : "हिंदी में देखें (Hindi)"}
        </button>
      </div>

      <div className="two-col-split">
        <div className="empty-state" style={{ background: "#f8fafc", borderStyle: "solid", borderColor: "#cbd5e1" }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "0.5rem" }}>
            <strong style={{ color: "var(--text)" }}>Base Case (Locked / Unchanged)</strong>
            <TrustBadge label="VERIFIED_MARKET_DATA" />
          </div>
          <p style={{ margin: "0.4rem 0", color: "var(--text)", fontWeight: 600 }}>
            {base_case.forecast.label}
          </p>
          <p style={{ margin: "0.4rem 0", color: "var(--text)" }}>
            {base_case.debate.judge
              ? showHindi
                ? base_case.debate.judge.hindi_explanation
                : base_case.debate.judge.plain_language_summary
              : base_case.debate.reason ?? "Base debate unavailable."}
          </p>
        </div>

        <div className="empty-state" style={{ background: "#fffbeb", borderColor: "#f59e0b" }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "0.5rem", flexWrap: "wrap" }}>
            <strong style={{ color: "#78350f" }}>
              {scenario_case.scenario_badge}
            </strong>
            <TrustBadge label={scenario_case.verification_status} />
          </div>
          <p style={{ margin: "0.4rem 0", color: "var(--text)", fontWeight: 600 }}>
            Scenario Overlay: {scenario_case.overlay.scenario_probability_pct ?? "N/A"}%{" "}
            ({scenario_case.overlay.scenario_delta_pct >= 0 ? "+" : ""}
            {scenario_case.overlay.scenario_delta_pct.toFixed(1)} pp ·{" "}
            {scenario_case.overlay.overlay_label})
          </p>
          <p style={{ margin: "0.4rem 0", color: "var(--text)" }}>
            {showHindi
              ? scenario_case.scenario_summary_hi
              : scenario_case.scenario_summary_en}
          </p>
          <div className="muted" style={{ marginTop: "0.4rem" }}>
            <strong>Affected:</strong> {scenario_case.affected_sectors_and_companies.join(", ")} ·{" "}
            <strong>Portfolio valid:</strong> {scenario_case.portfolio_constraints_valid ? "Yes" : "No"} (CASH {(scenario_case.portfolio_cash_weight * 100).toFixed(1)}%)
          </div>
        </div>
      </div>

      {rerun.sources_searched.length > 0 && (
        <div style={{ marginTop: "0.75rem" }}>
          <strong style={{ fontSize: "0.85rem" }}>Sources Searched:</strong>
          <ul style={{ margin: "0.25rem 0 0 1.2rem", padding: 0 }}>
            {rerun.sources_searched.map((s) => (
              <li key={s} className="muted">
                {s}
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
