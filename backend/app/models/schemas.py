"""Typed API response schemas for Stage 0."""

from pydantic import BaseModel


class HealthResponse(BaseModel):
    """Health check response."""

    status: str
    service: str
    version: str
    timestamp: str


class ProviderStatus(BaseModel):
    """Status of an external or internal provider."""

    name: str
    status: str
    detail: str


class StatusResponse(BaseModel):
    """System status response."""

    service: str
    version: str
    environment: str
    paper_trading_only: bool
    disclaimer: str
    providers: list[ProviderStatus]
    last_market_refresh: str | None
    cache_age_seconds: int | None
    llm_provider: str = "gemini"
    llm_model: str | None = None
    llm_model_id: str | None = None
    active_model: str | None = None
    candidate_models: list[str] = []
    concurrency_limit: int = 2
    key_configured: bool = False
    key_fingerprint: str = "unconfigured"
    analysis_cache_entries: int = 0
    audit_stats: dict[str, int] = {}
    known_limitations: list[str]
