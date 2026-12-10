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
  audit_stats: Record<string, number>;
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
  asset_type?: "equity" | "index";
  sector?: string | null;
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
  forecast: ForecastResult | null;
  recent_closes?: number[];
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
  claim_hi?: string;
  evidence_ids: string[];
  claim_type: "fact" | "analysis";
}

export interface AnalystArgument {
  role: "bull" | "bear" | "quant";
  stance_summary: string;
  summary_hi?: string;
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

export interface ForecastResult {
  symbol: string;
  benchmark_symbol: string;
  horizon_sessions: number;
  status: "calibrated" | "provisional" | "unavailable";
  probability: number | null;
  probability_pct: number | null;
  label: string;
  target_definition: string;
  non_overlapping_sample_count: number;
  empirical_beat_rate: number | null;
  baseline_probability: number;
  brier_score: number | null;
  baseline_brier_score: number | null;
  model_notes: string[];
  limitations: string[];
  python_owned: boolean;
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
  forecast: ForecastResult;
}

export interface PortfolioConstraints {
  max_single_position_weight: number;
  max_sector_weight: number;
  min_cash_weight: number;
  max_stress_loss_pct: number;
}

export interface PaperHolding {
  symbol: string;
  name: string;
  sector: string;
  weight: number;
  paper_value_inr?: number;
  annualised_volatility_pct: number | null;
  latest_close: number | null;
  observed_market_date: string | null;
  freshness_status: string;
}

export interface SectorExposure {
  sector: string;
  weight: number;
  limit: number;
  within_limit: boolean;
  symbols: string[];
}

export interface StressScenarioResult {
  name: string;
  description: string;
  estimated_loss_pct: number;
  breaches_limit: boolean;
}

export interface StressScalingAudit {
  triggered: boolean;
  scenario_name: string;
  pre_stress_weights: Record<string, number>;
  post_stress_weights: Record<string, number>;
  pre_stress_cash_weight: number;
  post_stress_cash_weight: number;
  pre_stress_loss: number;
  post_stress_loss: number;
  notes: string[];
}

export interface PaperPortfolioResponse {
  paper_only: boolean;
  disclaimer: string;
  status: "ready" | "partial_data" | "cash_only_unavailable";
  sizing_method: string;
  paper_capital_inr?: number;
  holdings: PaperHolding[];
  cash_weight: number;
  cash_value_inr?: number;
  sector_exposures: SectorExposure[];
  constraints: PortfolioConstraints;
  constraints_valid: boolean;
  constraint_violations: string[];
  stress_scenarios: StressScenarioResult[];
  stress_audit: StressScalingAudit;
  unavailable_symbols: string[];
  generated_at_utc: string;
}

export interface PortfolioSimulatePayload {
  symbols: string[];
  paper_capital_inr: number;
  max_single_position_weight: number;
  max_sector_weight: number;
  min_cash_weight: number;
  max_stress_loss_pct: number;
}

export interface RemovedInstruction {
  removed_text: string;
  rule_matched: string;
}

export interface SanitizationResult {
  raw_text: string;
  normalized_text: string;
  sanitized_text: string;
  trust_label: string;
  injection_detected: boolean;
  removed_instructions: RemovedInstruction[];
  matched_rules: string[];
}

export interface VerificationReport {
  status: "VERIFIED" | "CORROBORATED" | "UNVERIFIED" | "UNABLE_TO_CHECK";
  reason: string;
  sources_searched: string[];
  fetches_attempted: string[];
  unavailable_feeds: string[];
  supporting_evidence: string[];
  contradicting_evidence: string[];
  checked_at_utc: string;
}

export interface FeedItem {
  item_id: string;
  item_type: "text" | "pdf";
  headline: string;
  body: string;
  source: string;
  url: string | null;
  category: string;
  trust_label: string;
  verification_status: "VERIFIED" | "CORROBORATED" | "UNVERIFIED" | "UNABLE_TO_CHECK";
  sanitization: SanitizationResult;
  pdf_filename: string | null;
  pdf_page_count: number | null;
  pdf_evidence_sentences: EvidenceSentence[];
  verification_report: VerificationReport | null;
  created_at_utc: string;
}

export interface ScenarioOverlay {
  overlay_label: string;
  base_probability_pct: number | null;
  scenario_delta_pct: number;
  scenario_probability_pct: number | null;
  direction: "negative" | "positive" | "neutral";
  affected_scope: string;
  rationale: string;
}

export interface ShockRerunResponse {
  item: FeedItem;
  base_case: {
    symbol: string;
    forecast: ForecastResult;
    debate: DebateResult;
  };
  scenario_case: {
    symbol: string;
    scenario_badge: string;
    verification_status: string;
    conditional_prefix: string;
    affected_sectors_and_companies: string[];
    direction_of_impact: string;
    assumptions_and_uncertainty: string[];
    overlay: ScenarioOverlay;
    scenario_summary_en: string;
    scenario_summary_hi: string;
    judge_scenario: JudgeSynthesis | null;
    portfolio_constraints_valid: boolean;
    portfolio_cash_weight: number;
    portfolio_revalidation_notes: string[];
  };
  analyst_cache_reused: boolean;
  sources_searched: string[];
  rerun_at_utc: string;
}
