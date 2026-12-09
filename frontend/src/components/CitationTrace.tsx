import { useState } from "react";
import type { EvidenceSentence, ResolvedCitation } from "../types/api";
import { TrustBadge } from "./TrustBadge";

interface CitationTraceProps {
  evidenceIds: string[];
  evidenceMap: Record<string, EvidenceSentence>;
  trace?: ResolvedCitation;
}

export function CitationTrace({
  evidenceIds,
  evidenceMap,
  trace,
}: CitationTraceProps) {
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const activeSentence = selectedId ? evidenceMap[selectedId] : undefined;

  return (
    <div style={{ marginTop: "0.3rem" }}>
      <div style={{ display: "flex", gap: "0.35rem", flexWrap: "wrap", alignItems: "center" }}>
        {evidenceIds.length === 0 ? (
          <TrustBadge label="UNSUPPORTED" />
        ) : (
          evidenceIds.map((id) => {
            const exists = Boolean(evidenceMap[id]);
            return (
              <button
                key={id}
                type="button"
                className="nav-btn"
                style={{
                  padding: "0.1rem 0.45rem",
                  fontSize: "0.75rem",
                  border: "1px solid var(--border)",
                  background: selectedId === id ? "#eff6ff" : exists ? "#f8fafc" : "#fee2e2",
                  color: exists ? "#1d4ed8" : "#991b1b",
                }}
                onClick={() => setSelectedId(selectedId === id ? null : id)}
              >
                {id}{!exists ? " (UNKNOWN)" : ""}
              </button>
            );
          })
        )}
        {trace && trace.mechanical_warnings.length > 0 && (
          <span className="badge" style={{ background: "#fef3c7", color: "#78350f" }}>
            {trace.mechanical_warnings.length} guardrail warning(s)
          </span>
        )}
      </div>

      {selectedId && (
        <div
          className="empty-state"
          style={{ marginTop: "0.4rem", padding: "0.6rem", fontSize: "0.82rem" }}
        >
          {activeSentence ? (
            <>
              <div style={{ display: "flex", gap: "0.4rem", alignItems: "center", marginBottom: "0.25rem" }}>
                <strong>{activeSentence.evidence_id}</strong>
                <TrustBadge label={activeSentence.trust_label} />
                <span className="muted">
                  {activeSentence.publisher} · {activeSentence.retrieved_at_utc}
                </span>
              </div>
              <div>{activeSentence.original_text}</div>
            </>
          ) : (
            <div>
              <strong>{selectedId}</strong> — Unknown sentence ID (UNSUPPORTED).
            </div>
          )}
        </div>
      )}

      {trace && trace.mechanical_warnings.length > 0 && (
        <ul style={{ margin: "0.3rem 0 0 1.1rem", padding: 0, fontSize: "0.78rem", color: "#92400e" }}>
          {trace.mechanical_warnings.map((w) => (
            <li key={w}>{w}</li>
          ))}
        </ul>
      )}
    </div>
  );
}
