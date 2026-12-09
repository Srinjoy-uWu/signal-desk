import type {
  CompanyAnalysisResponse,
  HealthResponse,
  InstrumentSnapshot,
  MarketOverviewResponse,
  PaperPortfolioResponse,
  StatusResponse,
} from "../types/api";

async function fetchJson<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, init);
  if (!res.ok) {
    throw new Error(`HTTP ${res.status} from ${url}`);
  }
  return res.json() as Promise<T>;
}

export function getHealth(): Promise<HealthResponse> {
  return fetchJson<HealthResponse>("/api/health");
}

export function getStatus(): Promise<StatusResponse> {
  return fetchJson<StatusResponse>("/api/status");
}

export function getCompaniesOverview(
  refresh = false
): Promise<MarketOverviewResponse> {
  const qs = refresh ? "?refresh=true" : "";
  return fetchJson<MarketOverviewResponse>(`/api/companies${qs}`);
}

export function getCompanyMarket(
  symbol: string,
  refresh = false
): Promise<InstrumentSnapshot> {
  const qs = refresh ? "?refresh=true" : "";
  return fetchJson<InstrumentSnapshot>(
    `/api/company/${encodeURIComponent(symbol)}/market${qs}`
  );
}

export function refreshMarketData(): Promise<MarketOverviewResponse> {
  return fetchJson<MarketOverviewResponse>("/api/market/refresh", {
    method: "POST",
  });
}

export function getCompanyAnalysis(
  symbol: string,
  refreshMarket = false
): Promise<CompanyAnalysisResponse> {
  const qs = refreshMarket ? "?refresh_market=true" : "";
  return fetchJson<CompanyAnalysisResponse>(
    `/api/company/${encodeURIComponent(symbol)}/analysis${qs}`
  );
}

export function getPaperPortfolio(
  refresh = false
): Promise<PaperPortfolioResponse> {
  const qs = refresh ? "?refresh=true" : "";
  return fetchJson<PaperPortfolioResponse>(`/api/portfolio${qs}`);
}
