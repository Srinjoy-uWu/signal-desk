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
  llm_model_id: string | null;
  analysis_cache_entries: number;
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

export interface EvidenceSentence {
  evidence_id: string;
  doc_id: string;
  sentence_index: number;
  original_text: string;
  normalized_text: string;
  title: string;
  publisher: string;
  canonical_url: string;
  retrieved_at_utc: string;
  observed_published_at: string | null;
  source_category: string;
  trust_label: string;
  page_number: number | null;
}

export interface EvidencePack {
  symbol: string;
  evidence_hash: string;
  sentences: EvidenceSentence[];
  unavailable_feeds: string[];
  created_at_utc: string;
}

export interface ClaimItem {
  text: string;
  evidence_ids: string[];
  claim_type: "fact" | "analysis";
}

export interface AnalystArgument {
  role: "bull" | "bear" | "quant";
  stance_summary: string;
  claims: ClaimItem[];
  key_risks: string[];
  assumptions: string[];
}

export interface JudgeSynthesis {
  balanced_thesis: string;
  bull_strengths: string[];
  bear_strengths: string[];
  quant_takeaways: string[];
  key_disagreements: string[];
  risks: string[];
  missing_evidence: string[];
  claims: ClaimItem[];
  plain_language_summary: string;
  hindi_explanation: string;
}

export interface ResolvedCitation {
  claim_text: string;
  claim_type: "fact" | "analysis";
  author_role: string;
  evidence_ids: string[];
  status: "SUPPORTED" | "UNSUPPORTED";
  resolved_sources: EvidenceSentence[];
  unknown_ids: string[];
  mechanical_warnings: string[];
  guardrail_label: string;
}

export interface CitationReport {
  guardrail_label: string;
  guardrail_note: string;
  supported_claim_count: number;
  unsupported_claim_count: number;
  numeric_mismatch_count: number;
  direction_mismatch_count: number;
  traces: ResolvedCitation[];
}

export interface DebateResult {
  status: "available" | "unavailable";
  reason: string | null;
  cache_status: "hit" | "miss" | "unavailable";
  model_used: string | null;
  generated_at_utc: string | null;
  evidence_hash: string;
  analysts: AnalystArgument[];
  judge: JudgeSynthesis | null;
  citations: CitationReport;
}

export interface ForecastPlaceholder {
  status: string;
  target: string;
  note: string;
}

export interface CompanyAnalysisResponse {
  symbol: string;
  name: string;
  market_snapshot: InstrumentSnapshot;
  evidence_pack: EvidencePack;
  debate: DebateResult;
  citations: CitationReport;
  cache_status: "hit" | "miss" | "unavailable";
  model_used: string | null;
  forecast: ForecastPlaceholder;
}
