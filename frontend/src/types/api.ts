export interface HealthResponse {
  status: string;
  service: string;
  version: string;
  timestamp: string;
}

export interface ProviderStatus {
  name: string;
  status: string;
  detail: string;
}

export interface StatusResponse {
  service: string;
  version: string;
  environment: string;
  paper_trading_only: boolean;
  disclaimer: string;
  providers: ProviderStatus[];
  last_market_refresh: string | null;
  cache_age_seconds: number | null;
  known_limitations: string[];
}

export interface MarketBar {
  date: string;
  open: number | null;
  high: number | null;
  low: number | null;
  close: number;
  volume: number | null;
}

export interface QuantMetrics {
  symbol: string;
  latest_close: number | null;
  previous_close: number | null;
  daily_return_pct: number | null;
  cumulative_return_pct: number | null;
  annualised_volatility_pct: number | null;
  relative_performance_vs_benchmark_pct: number | null;
  benchmark_symbol: string | null;
  observation_count: number;
  aligned_observation_count: number;
  period_start_date: string | null;
  period_end_date: string | null;
  insufficient_history: boolean;
  formula_notes: string[];
}

export interface InstrumentSnapshot {
  provider: string;
  symbol: string;
  name: string;
  currency: string;
  interval: string;
  is_eod: boolean;
  retrieved_at_utc: string;
  observed_market_date: string | null;
  cache_status: string;
  freshness_status: string;
  cache_timestamp_utc: string | null;
  is_fixture: boolean;
  fixture_label: string | null;
  error: string | null;
  metrics: QuantMetrics;
  bars: MarketBar[];
}

export interface MarketOverviewResponse {
  benchmark_symbol: string;
  instruments: InstrumentSnapshot[];
  generated_at_utc: string;
}
