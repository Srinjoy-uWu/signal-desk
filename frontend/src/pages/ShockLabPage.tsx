import { useEffect, useState } from "react";
import {
  createFeedItem,
  getCompanyAnalysis,
  listFeedItems,
  rerunFeedItem,
  uploadPdfFeedItem,
  verifyFeedItem,
} from "../api/client";
import { SideBySideThesis } from "../components/SideBySideThesis";
import { TrustBadge } from "../components/TrustBadge";
import type {
  CompanyAnalysisResponse,
  FeedItem,
  ShockRerunResponse,
} from "../types/api";

export function ShockLabPage() {
  const [items, setItems] = useState<FeedItem[]>([]);
  const [baseAnalysis, setBaseAnalysis] = useState<CompanyAnalysisResponse | null>(null);
  const [rerun, setRerun] = useState<ShockRerunResponse | null>(null);
  const [mode, setMode] = useState<"text" | "pdf">("text");

  const [headline, setHeadline] = useState("");
  const [body, setBody] = useState("");
  const [source, setSource] = useState("judge-supplied");
  const [url, setUrl] = useState("");
  const [pdfFile, setPdfFile] = useState<File | null>(null);

  const [submitting, setSubmitting] = useState(false);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void Promise.all([
      listFeedItems().then(setItems),
      getCompanyAnalysis("HDFCBANK.NS").then(setBaseAnalysis),
    ]).catch((err: unknown) => {
      setError(err instanceof Error ? err.message : "Failed to preload Shock Lab");
    });
  }, []);

  const handleAddText = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      setSubmitting(true);
      setError(null);
      const created = await createFeedItem({
        headline,
        body,
        source,
        url: url.trim() || undefined,
      });
      setItems((prev) => [created, ...prev]);
      setHeadline("");
      setBody("");
      setUrl("");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to add Feed item");
    } finally {
      setSubmitting(false);
    }
  };

  const handleUploadPdf = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!pdfFile) {
      setError("Please select a PDF file first.");
      return;
    }
    try {
      setSubmitting(true);
      setError(null);
      const formData = new FormData();
      formData.append("file", pdfFile);
      if (headline.trim()) formData.append("headline", headline.trim());
      formData.append("source", source.trim() || "uploaded-pdf");
      const created = await uploadPdfFeedItem(formData);
      setItems((prev) => [created, ...prev]);
      setHeadline("");
      setPdfFile(null);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "PDF upload failed");
    } finally {
      setSubmitting(false);
    }
  };

  const handleVerify = async (itemId: string) => {
    try {
      setBusyId(itemId);
      setError(null);
      const updated = await verifyFeedItem(itemId, "HDFCBANK.NS");
      setItems((prev) => prev.map((it) => (it.item_id === itemId ? updated : it)));
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Verification failed");
    } finally {
      setBusyId(null);
    }
  };

  const handleRerun = async (itemId: string) => {
    try {
      setBusyId(itemId);
      setError(null);
      const result = await rerunFeedItem(itemId, "HDFCBANK.NS");
      setRerun(result);
      setItems((prev) =>
        prev.map((it) => (it.item_id === itemId ? result.item : it))
      );
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Rerun failed");
    } finally {
      setBusyId(null);
    }
  };

  return (
    <section>
      <div className="page-header">
        <h1>Shock Lab / Feed</h1>
        <p>
          Add plain-text shocks or untrusted PDFs, inspect sanitization &amp;
          verification states, and rerun side-by-side Base vs IF TRUE Scenarios.
        </p>
      </div>

      {error && (
        <div className="card" style={{ marginBottom: "1rem", borderColor: "#ef4444" }}>
          <strong style={{ color: "#991b1b" }}>Error:</strong> {error}
        </div>
      )}

      <div className="grid">
        <div className="card">
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "0.75rem" }}>
            <h2 style={{ margin: 0 }}>Add Feed Item</h2>
            <div className="nav">
              <button
                type="button"
                className={`nav-btn ${mode === "text" ? "active" : ""}`}
                onClick={() => setMode("text")}
              >
                Plain Text
              </button>
              <button
                type="button"
                className={`nav-btn ${mode === "pdf" ? "active" : ""}`}
                onClick={() => setMode("pdf")}
              >
                PDF Upload
              </button>
            </div>
          </div>

          {mode === "text" ? (
            <form onSubmit={handleAddText} style={{ display: "grid", gap: "0.6rem" }}>
              <input
                type="text"
                placeholder="Headline (e.g. RBI surprise 50 bps rate hike)"
                value={headline}
                onChange={(e) => setHeadline(e.target.value)}
                required
                style={{ padding: "0.45rem", border: "1px solid var(--border)", borderRadius: "6px" }}
              />
              <textarea
                placeholder="Short body / shock description (scanned for prompt injections)"
                value={body}
                onChange={(e) => setBody(e.target.value)}
                rows={3}
                required
                style={{ padding: "0.45rem", border: "1px solid var(--border)", borderRadius: "6px" }}
              />
              <input
                type="text"
                placeholder="Source label (e.g. judge-scenario)"
                value={source}
                onChange={(e) => setSource(e.target.value)}
                style={{ padding: "0.45rem", border: "1px solid var(--border)", borderRadius: "6px" }}
              />
              <input
                type="url"
                placeholder="Optional URL (only https://rbi.org.in or https://nseindia.com fetched)"
                value={url}
                onChange={(e) => setUrl(e.target.value)}
                style={{ padding: "0.45rem", border: "1px solid var(--border)", borderRadius: "6px" }}
              />
              <button type="submit" className="nav-btn active" disabled={submitting}>
                {submitting ? "Adding..." : "Add Item"}
              </button>
            </form>
          ) : (
            <form onSubmit={handleUploadPdf} style={{ display: "grid", gap: "0.6rem" }}>
              <input
                type="text"
                placeholder="Optional Headline"
                value={headline}
                onChange={(e) => setHeadline(e.target.value)}
                style={{ padding: "0.45rem", border: "1px solid var(--border)", borderRadius: "6px" }}
              />
              <input
                type="file"
                accept=".pdf,application/pdf"
                onChange={(e) => setPdfFile(e.target.files?.[0] ?? null)}
              />
              <span className="muted">
                Offline pypdf extraction (max 5 MB, 25 pages; encrypted/image-only rejected).
              </span>
              <button type="submit" className="nav-btn active" disabled={submitting}>
                {submitting ? "Extracting..." : "Upload & Sanitize PDF"}
              </button>
            </form>
          )}
        </div>

        <div className="card">
          <h2>Preloaded Base Case (HDFCBANK.NS)</h2>
          {baseAnalysis ? (
            <ul className="status-list">
              <li className="status-item">
                <span>Base 20-Session Forecast</span>
                <strong>{baseAnalysis.forecast.label}</strong>
              </li>
              <li className="status-item">
                <span>Base Debate Status</span>
                <TrustBadge label={baseAnalysis.debate.status === "available" ? "SUPPORTED" : "unavailable"} />
              </li>
              <li className="status-item">
                <span>Base Thesis</span>
                <span className="muted">
                  {baseAnalysis.debate.judge?.balanced_thesis ?? baseAnalysis.debate.reason ?? "N/A"}
                </span>
              </li>
            </ul>
          ) : (
            <div className="empty-state">Preloading base company analysis...</div>
          )}
        </div>
      </div>

      {rerun && <SideBySideThesis rerun={rerun} />}

      <div className="card" style={{ marginTop: "1rem" }}>
        <h2>Feed Items ({items.length})</h2>
        {items.length === 0 ? (
          <div className="empty-state">
            No Feed items yet. Add a plain-text shock or upload a PDF above.
          </div>
        ) : (
          <ul className="status-list">
            {items.map((it) => (
              <li key={it.item_id} className="status-item" style={{ display: "block" }}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "0.5rem" }}>
                  <div>
                    <strong>{it.headline}</strong>{" "}
                    <span className="muted">
                      ({it.source} · {it.item_type.toUpperCase()} · {it.created_at_utc})
                    </span>
                  </div>
                  <div style={{ display: "flex", gap: "0.35rem", flexWrap: "wrap" }}>
                    <TrustBadge label={it.trust_label} />
                    <TrustBadge label={it.verification_status} />
                  </div>
                </div>
                <p style={{ margin: "0.35rem 0" }}>{it.body}</p>
                {it.sanitization.injection_detected && (
                  <details
                    className="empty-state"
                    style={{ padding: "0.55rem", marginBottom: "0.5rem", background: "#fef2f2", borderColor: "#fecaca" }}
                  >
                    <summary style={{ cursor: "pointer", fontWeight: 600, color: "#991b1b" }}>
                      Sanitization Audit: Removed {it.sanitization.removed_instructions.length} injection sentence(s) ({it.sanitization.matched_rules.join(", ")})
                    </summary>
                    <ul style={{ margin: "0.4rem 0 0 1.2rem", padding: 0 }}>
                      {it.sanitization.removed_instructions.map((rem, idx) => (
                        <li key={idx} className="muted">
                          <code>{rem.rule_matched}</code>: &ldquo;{rem.removed_text}&rdquo;
                        </li>
                      ))}
                    </ul>
                  </details>
                )}
                {it.verification_report && (
                  <div className="muted" style={{ marginBottom: "0.4rem" }}>
                    <strong>Verification:</strong> {it.verification_report.reason}
                  </div>
                )}
                <div style={{ display: "flex", gap: "0.5rem" }}>
                  <button
                    type="button"
                    className="nav-btn"
                    style={{ border: "1px solid var(--border)" }}
                    onClick={() => void handleVerify(it.item_id)}
                    disabled={busyId === it.item_id}
                  >
                    {busyId === it.item_id ? "Working..." : "Verify"}
                  </button>
                  <button
                    type="button"
                    className="nav-btn active"
                    onClick={() => void handleRerun(it.item_id)}
                    disabled={busyId === it.item_id}
                  >
                    {busyId === it.item_id ? "Running..." : "Re-run Live"}
                  </button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </div>
    </section>
  );
}
