import { useEffect, useState } from "react";
import { getHealth, getStatus } from "./api/client";
import { DisclaimerBanner } from "./components/DisclaimerBanner";
import { LogoIcon } from "./components/LogoIcon";
import { CompanyPage } from "./pages/CompanyPage";
import { OverviewPage } from "./pages/OverviewPage";
import { PortfolioPage } from "./pages/PortfolioPage";
import { ShockLabPage } from "./pages/ShockLabPage";
import { StatusPage } from "./pages/StatusPage";
import type { HealthResponse, StatusResponse } from "./types/api";

type RouteKey = "overview" | "company" | "portfolio" | "shock-lab" | "status";

const QUICK_JUMP_SYMBOLS: { symbol: string; label: string }[] = [
  { symbol: "HDFCBANK.NS", label: "HDFCBANK.NS — HDFC Bank" },
  { symbol: "ICICIBANK.NS", label: "ICICIBANK.NS — ICICI Bank" },
  { symbol: "SBIN.NS", label: "SBIN.NS — State Bank of India" },
  { symbol: "RELIANCE.NS", label: "RELIANCE.NS — Reliance Industries" },
  { symbol: "INFY.NS", label: "INFY.NS — Infosys" },
  { symbol: "TCS.NS", label: "TCS.NS — TCS" },
  { symbol: "LT.NS", label: "LT.NS — Larsen & Toubro" },
  { symbol: "ITC.NS", label: "ITC.NS — ITC Ltd" },
  { symbol: "BHARTIARTL.NS", label: "BHARTIARTL.NS — Bharti Airtel" },
  { symbol: "BAJFINANCE.NS", label: "BAJFINANCE.NS — Bajaj Finance" },
  { symbol: "HCLTECH.NS", label: "HCLTECH.NS — HCL Technologies" },
  { symbol: "HINDUNILVR.NS", label: "HINDUNILVR.NS — Hindustan Unilever" },
  { symbol: "SUNPHARMA.NS", label: "SUNPHARMA.NS — Sun Pharma" },
  { symbol: "MARUTI.NS", label: "MARUTI.NS — Maruti Suzuki" },
  { symbol: "AXISBANK.NS", label: "AXISBANK.NS — Axis Bank" },
  { symbol: "^NSEI", label: "^NSEI — NIFTY 50" },
  { symbol: "^BSESN", label: "^BSESN — BSE SENSEX" },
  { symbol: "^NSEBANK", label: "^NSEBANK — NIFTY Bank" },
  { symbol: "^CNXIT", label: "^CNXIT — NIFTY IT" },
  { symbol: "^CNXPHARMA", label: "^CNXPHARMA — NIFTY Pharma" },
];

const ROUTES: { key: RouteKey; label: string; path: string }[] = [
  { key: "overview", label: "Overview", path: "/" },
  { key: "company", label: "Company", path: "/company" },
  { key: "portfolio", label: "Portfolio", path: "/portfolio" },
  { key: "shock-lab", label: "Shock Lab / Feed", path: "/shock-lab" },
  { key: "status", label: "Status", path: "/status" },
];

function NavIcon({ route }: { route: RouteKey }) {
  const props = {
    width: 16,
    height: 16,
    viewBox: "0 0 24 24",
    fill: "none",
    stroke: "currentColor",
    strokeWidth: 2,
    strokeLinecap: "round" as const,
    strokeLinejoin: "round" as const,
  };
  if (route === "overview") {
    return (
      <svg {...props}>
        <rect x="3" y="3" width="7" height="7" rx="1" />
        <rect x="14" y="3" width="7" height="7" rx="1" />
        <rect x="3" y="14" width="7" height="7" rx="1" />
        <rect x="14" y="14" width="7" height="7" rx="1" />
      </svg>
    );
  }
  if (route === "company") {
    return (
      <svg {...props}>
        <polyline points="22 7 13.5 15.5 8.5 10.5 2 17" />
        <polyline points="16 7 22 7 22 13" />
      </svg>
    );
  }
  if (route === "portfolio") {
    return (
      <svg {...props}>
        <path d="M21.21 15.89A10 10 0 1 1 8 2.83" />
        <path d="M22 12A10 10 0 0 0 12 2v10z" />
      </svg>
    );
  }
  if (route === "shock-lab") {
    return (
      <svg {...props}>
        <polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2" />
      </svg>
    );
  }
  return (
    <svg {...props}>
      <polyline points="22 12 18 12 15 21 9 3 6 12 2 12" />
    </svg>
  );
}

function routeFromPath(pathname: string): RouteKey {
  const match = ROUTES.find((r) => r.path === pathname);
  return match ? match.key : "overview";
}

export function App() {
  const [route, setRoute] = useState<RouteKey>(() =>
    routeFromPath(window.location.pathname)
  );
  const [theme, setTheme] = useState<"dark" | "light">(() => {
    const saved = localStorage.getItem("signal-desk-theme");
    return saved === "light" ? "light" : "dark";
  });
  const [selectedSymbol, setSelectedSymbol] = useState<string>("HDFCBANK.NS");
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [status, setStatus] = useState<StatusResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
    localStorage.setItem("signal-desk-theme", theme);
  }, [theme]);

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
      <div className="app-shell">
        <aside className="sidebar">
          <div>
            <div className="brand-lockup">
              <LogoIcon size={32} />
              <div>
                <span className="brand-title">SIGNAL DESK</span>
                <span className="brand-sub">AI Research Terminal</span>
              </div>
            </div>

            <nav className="sidebar-nav" aria-label="Primary">
              {ROUTES.map((r) => (
                <button
                  key={r.key}
                  type="button"
                  className={`nav-btn ${route === r.key ? "active" : ""}`}
                  onClick={() => navigate(r)}
                >
                  <NavIcon route={r.key} />
                  <span>{r.label}</span>
                </button>
              ))}
            </nav>
          </div>

          <div className="sidebar-footer">
            <div>
              <span className="live-dot" />
              <span>{health ? "API Online" : "Connecting..."}</span>
            </div>
            <div>Paper Trading Only · NSE EOD</div>
          </div>
        </aside>

        <div className="main-area">
          <header className="topbar">
            <div className="mobile-brand-lockup">
              <LogoIcon size={24} />
              <span className="brand-title">SIGNAL DESK</span>
            </div>
            <div className="topbar-jump">
              <label htmlFor="global-ticker-jump" className="muted" style={{ whiteSpace: "nowrap" }}>
                Quick Jump:
              </label>
              <select
                id="global-ticker-jump"
                aria-label="Jump to NSE stock or index"
                value={selectedSymbol}
                onChange={(e) => {
                  setSelectedSymbol(e.target.value);
                  navigate(ROUTES[1]);
                }}
                style={{ width: "100%" }}
              >
                {QUICK_JUMP_SYMBOLS.map((item) => (
                  <option key={item.symbol} value={item.symbol}>
                    {item.label}
                  </option>
                ))}
              </select>
            </div>
            <div style={{ display: "flex", alignItems: "center", gap: "0.5rem", flexWrap: "wrap" }}>
              {status?.llm_model_id && (
                <span className="badge mono">{status.llm_model_id}</span>
              )}
              <span className="badge badge-ok">Python Numeric Authority</span>
              <button
                type="button"
                className="chip-btn"
                aria-label={theme === "dark" ? "Switch to light mode" : "Switch to dark mode"}
                onClick={() => setTheme((prev) => (prev === "dark" ? "light" : "dark"))}
                title={theme === "dark" ? "Switch to light mode" : "Switch to dark mode"}
              >
                {theme === "dark" ? (
                  <>
                    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                      <circle cx="12" cy="12" r="5" />
                      <line x1="12" y1="1" x2="12" y2="3" />
                      <line x1="12" y1="21" x2="12" y2="23" />
                      <line x1="4.22" y1="4.22" x2="5.64" y2="5.64" />
                      <line x1="18.36" y1="18.36" x2="19.78" y2="19.78" />
                      <line x1="1" y1="12" x2="3" y2="12" />
                      <line x1="21" y1="12" x2="23" y2="12" />
                      <line x1="4.22" y1="19.78" x2="5.64" y2="18.36" />
                      <line x1="18.36" y1="5.64" x2="19.78" y2="4.22" />
                    </svg>
                    <span>Light</span>
                  </>
                ) : (
                  <>
                    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                      <path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z" />
                    </svg>
                    <span>Dark</span>
                  </>
                )}
              </button>
            </div>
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
      </div>
    </div>
  );
}

export default App;
