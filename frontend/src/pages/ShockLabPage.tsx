export function ShockLabPage() {
  return (
    <section>
      <div className="page-header">
        <h1>Shock Lab / Feed</h1>
        <p>
          Judge-added Feed items, sanitisation/verification states, and
          side-by-side Base vs Scenario thesis comparison.
        </p>
      </div>

      <div className="grid">
        <div className="card">
          <h2>Feed Entry &amp; Verification (Empty State)</h2>
          <div className="empty-state">
            Feed entry and Re-run controls will be enabled in Stage 4. All
            third-party text is treated as untrusted data and scanned for
            prompt injections before entering the Evidence Registry.
          </div>
        </div>

        <div className="card">
          <h2>Base vs Scenario Thesis (Empty State)</h2>
          <div className="empty-state">
            No active scenario. Base thesis and Scenario thesis will render side
            by side without mutating Base forecasts on unverified allegations.
          </div>
        </div>
      </div>
    </section>
  );
}
