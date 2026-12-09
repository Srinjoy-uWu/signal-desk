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
  const [showGuardrail, setShowGuardrail] = useState(false);
  const activeSentence = selectedId ? evidenceMap[selectedId] : undefined;
  const warnings = trace?.mechanical_warnings ?? [];
  const isUnsupported = trace?.status === "UNSUPPORTED" || evidenceIds.length === 0;

  return (
    <div style={{ marginTop: "0.35rem" }} onClick={(e) => e.stopPropagation()}>
      <div style={{ display: "flex", gap: "0.35rem", flexWrap: "wrap", alignItems: "center" }}>
        {evidenceIds.length === 0 ? (
          <span className="chip-btn rose">Unverified</span>
        ) : (
          evidenceIds.map((id, idx) => {
            const exists = Boolean(evidenceMap[id]);
            return (
              <button
                key={id}
                type="button"
                className={`chip-btn ${selectedId === id ? "active" : ""} ${
                  !exists ? "rose" : ""
                }`}
                onClick={(e) => {
                  e.stopPropagation();
                  setSelectedId(selectedId === id ? null : id);
                }}
                title={id}
              >
                {exists ? `Source ${idx + 1}` : `Unverified (${id})`}
              </button>
            );
          })
        )}

        {warnings.length > 0 && (
          <button
            type="button"
            className={`chip-btn ${isUnsupported ? "rose" : "warn"}`}
            onClick={(e) => {
              e.stopPropagation();
              setShowGuardrail((prev) => !prev);
            }}
          >
            {isUnsupported
              ? "Unverified"
              : `⚠ ${warnings.length} Check${warnings.length > 1 ? "s" : ""}`}
          </button>
        )}
      </div>

      {selectedId && (
        <div
          className="empty-state"
          style={{ marginTop: "0.45rem", padding: "0.65rem", fontSize: "0.82rem" }}
        >
          {activeSentence ? (
            <>
              <div style={{ display: "flex", gap: "0.4rem", alignItems: "center", flexWrap: "wrap", marginBottom: "0.25rem" }}>
                <strong>{activeSentence.evidence_id}</strong>
                <TrustBadge label={activeSentence.trust_label} />
                <span className="muted">
                  {activeSentence.publisher} · {activeSentence.retrieved_at_utc}
                </span>
              </div>
              <div style={{ color: "var(--text)" }}>{activeSentence.original_text}</div>
            </>
          ) : (
            <div>
              <strong>{selectedId}</strong> — Unknown sentence ID (UNSUPPORTED).
            </div>
          )}
        </div>
      )}

      {showGuardrail && warnings.length > 0 && (
        <div
          className="empty-state"
          style={{
            marginTop: "0.4rem",
            padding: "0.55rem 0.7rem",
            fontSize: "0.8rem",
            background: "#fffbeb",
            borderColor: "#fcd34d",
            color: "#78350f",
          }}
        >
          <strong>Mechanical Guardrail Note:</strong>
          <ul style={{ margin: "0.25rem 0 0 1.1rem", padding: 0 }}>
            {warnings.map((w) => (
              <li key={w}>{w}</li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
