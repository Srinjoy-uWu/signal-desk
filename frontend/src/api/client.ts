import type {
  CompanyAnalysisResponse,
  FeedItem,
  HealthResponse,
  InstrumentSnapshot,
  MarketOverviewResponse,
  PaperPortfolioResponse,
  PortfolioSimulatePayload,
  ShockRerunResponse,
  StatusResponse,
} from "../types/api";

async function fetchJson<T>(
  url: string,
  init?: RequestInit,
  timeoutMs = 45000
): Promise<T> {
  const timeoutController = new AbortController();
  let timedOut = false;
  const timer = window.setTimeout(() => {
    timedOut = true;
    timeoutController.abort();
  }, timeoutMs);

  const callerSignal = init?.signal;
  const onCallerAbort = () => timeoutController.abort();
  if (callerSignal) {
    if (callerSignal.aborted) timeoutController.abort();
    else callerSignal.addEventListener("abort", onCallerAbort, { once: true });
  }

  try {
    const res = await fetch(url, { ...init, signal: timeoutController.signal });
    if (!res.ok) {
      throw new Error(`HTTP ${res.status} from ${url}`);
    }
    return (await res.json()) as T;
  } catch (err: unknown) {
    if (timedOut) {
      throw new Error(`Request timed out after ${Math.round(timeoutMs / 1000)}s for ${url}`);
    }
    throw err;
  } finally {
    window.clearTimeout(timer);
    callerSignal?.removeEventListener("abort", onCallerAbort);
  }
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
  options?: { refresh?: boolean; signal?: AbortSignal }
): Promise<CompanyAnalysisResponse> {
  const qs = options?.refresh ? "?refresh=true" : "";
  return fetchJson<CompanyAnalysisResponse>(
    `/api/company/${encodeURIComponent(symbol)}/analysis${qs}`,
    { signal: options?.signal },
    60000
  );
}

export function getPaperPortfolio(
  refresh = false
): Promise<PaperPortfolioResponse> {
  const qs = refresh ? "?refresh=true" : "";
  return fetchJson<PaperPortfolioResponse>(`/api/portfolio${qs}`);
}

export function simulatePaperPortfolio(
  payload: PortfolioSimulatePayload
): Promise<PaperPortfolioResponse> {
  return fetchJson<PaperPortfolioResponse>("/api/portfolio/simulate", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export function listFeedItems(): Promise<FeedItem[]> {
  return fetchJson<FeedItem[]>("/api/feed");
}

export function createFeedItem(payload: {
  headline: string;
  body: string;
  source: string;
  url?: string;
}): Promise<FeedItem> {
  return fetchJson<FeedItem>("/api/feed", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export async function uploadPdfFeedItem(formData: FormData): Promise<FeedItem> {
  const res = await fetch("/api/feed/upload-pdf", {
    method: "POST",
    body: formData,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: `HTTP ${res.status}` }));
    throw new Error(err.detail ?? `HTTP ${res.status}`);
  }
  return res.json() as Promise<FeedItem>;
}

export function verifyFeedItem(
  itemId: string,
  symbol = "HDFCBANK.NS"
): Promise<FeedItem> {
  return fetchJson<FeedItem>(
    `/api/feed/${encodeURIComponent(itemId)}/verify?symbol=${encodeURIComponent(symbol)}`,
    { method: "POST" }
  );
}

export function rerunFeedItem(
  itemId: string,
  symbol = "HDFCBANK.NS"
): Promise<ShockRerunResponse> {
  return fetchJson<ShockRerunResponse>(
    `/api/feed/${encodeURIComponent(itemId)}/rerun`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ symbol }),
    }
  );
}
