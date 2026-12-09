export function PortfolioPage() {
  return (
    <section>
      <div className="page-header">
        <h1>Paper Portfolio</h1>
        <p>
          Deterministic Python paper-trading allocation, sector constraints, and
          stress-loss controls.
        </p>
      </div>

      <div className="card">
        <h2>Holdings &amp; Constraints (Empty State)</h2>
        <div className="empty-state">
          No paper holdings or stress scenarios computed yet (Stage 0 skeleton).
          In Stage 3, Python enforces single-name caps, aggregated{" "}
          <code>Financials</code> sector limits, minimum cash reserves, and
          automatic scale-down to cash on stress breaches.
        </div>
      </div>
    </section>
  );
}
