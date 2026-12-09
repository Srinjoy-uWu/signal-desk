import { useEffect, useState } from "react";
import { getHealth, getStatus } from "./api/client";
import { DisclaimerBanner } from "./components/DisclaimerBanner";
import { CompanyPage } from "./pages/CompanyPage";
import { OverviewPage } from "./pages/OverviewPage";
import { PortfolioPage } from "./pages/PortfolioPage";
import { ShockLabPage } from "./pages/ShockLabPage";
import { StatusPage } from "./pages/StatusPage";
import type { HealthResponse, StatusResponse } from "./types/api";

type RouteKey = "overview" | "company" | "portfolio" | "shock-lab" | "status";

const ROUTES: { key: RouteKey; label: string; path: string }[] = [
  { key: "overview", label: "Overview", path: "/" },
  { key: "company", label: "Company", path: "/company" },
  { key: "portfolio", label: "Portfolio", path: "/portfolio" },
  { key: "shock-lab", label: "Shock Lab / Feed", path: "/shock-lab" },
  { key: "status", label: "Status", path: "/status" },
];

function routeFromPath(pathname: string): RouteKey {
  const match = ROUTES.find((r) => r.path === pathname);
  return match ? match.key : "overview";
}

export function App() {
  const [route, setRoute] = useState<RouteKey>(() =>
    routeFromPath(window.location.pathname)
  );
  const [selectedSymbol, setSelectedSymbol] = useState<string>("HDFCBANK.NS");
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [status, setStatus] = useState<StatusResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const onPopState = () => setRoute(routeFromPath(window.location.pathname));
    window.addEventListener("popstate", onPopState);
    return () => window.removeEventListener("popstate", onPopState);
  }, []);

  useEffect(() => {
    Promise.all([getHealth(), getStatus()])
      .then(([h, s]) => {
        setHealth(h);
        setStatus(s);
        setError(null);
      })
      .catch((err: unknown) => {
        setError(err instanceof Error ? err.message : "Unknown error");
      });
  }, []);

  const navigate = (r: (typeof ROUTES)[number]) => {
    if (window.location.pathname !== r.path) {
      window.history.pushState({}, "", r.path);
    }
    setRoute(r.key);
  };

  return (
    <div>
      <DisclaimerBanner />
      <header className="topbar">
        <div className="brand">
          <span className="brand-title">SIGNAL DESK</span>
          <span className="brand-sub">AI Research Desk (Paper Only)</span>
        </div>
        <nav className="nav" aria-label="Primary">
          {ROUTES.map((r) => (
            <button
              key={r.key}
              type="button"
              className={`nav-btn ${route === r.key ? "active" : ""}`}
              onClick={() => navigate(r)}
            >
              {r.label}
            </button>
          ))}
        </nav>
      </header>

      <main className="container">
        {route === "overview" && (
          <OverviewPage
            status={status}
            error={error}
            onSelectCompany={(sym) => {
              setSelectedSymbol(sym);
              navigate(ROUTES[1]);
            }}
            onOpenPortfolio={() => navigate(ROUTES[2])}
          />
        )}
        {route === "company" && (
          <CompanyPage
            selectedSymbol={selectedSymbol}
            onChangeSymbol={setSelectedSymbol}
          />
        )}
        {route === "portfolio" && <PortfolioPage />}
        {route === "shock-lab" && <ShockLabPage />}
        {route === "status" && (
          <StatusPage health={health} status={status} error={error} />
        )}
      </main>
    </div>
  );
}
export default App;
