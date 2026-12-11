"""Health and system status endpoints."""

from datetime import datetime, timezone
from fastapi import APIRouter, Depends

from backend.app.api.analysis import get_debate_orchestrator
from backend.app.core.audit import get_audit_log
from backend.app.core.config import get_settings
from backend.app.models.schemas import HealthResponse, ProviderStatus, StatusResponse
from backend.app.services.agents import DebateOrchestrator
from backend.app.services.market_service import MarketService, get_market_service
from backend.app.services.news_service import NewsService, get_news_service

router = APIRouter(prefix="/api", tags=["system"])


@router.get("/health", response_model=HealthResponse)
def get_health() -> HealthResponse:
    """Return service liveness status."""
    settings = get_settings()
    return HealthResponse(
        status="ok",
        service=settings.app_name,
        version=settings.app_version,
        timestamp=datetime.now(timezone.utc).isoformat(),
    )


@router.get("/status", response_model=StatusResponse)
def get_status(
    market_service: MarketService = Depends(get_market_service),
    orchestrator: DebateOrchestrator = Depends(get_debate_orchestrator),
    news_service: NewsService = Depends(get_news_service),
) -> StatusResponse:
    """Return system, provider, and limitation status."""
    settings = get_settings()
    market_status, last_refresh, cache_age, market_detail = (
        market_service.get_cache_status_summary()
    )
    provider = orchestrator.provider
    provider_name = str(getattr(provider, "provider_name", "gemini"))
    model_id = provider.selected_model_id
    if not provider.is_configured:
        gemini_status = "not_configured"
        gemini_detail = "No LLM API key configured; LLM debate unavailable."
    elif model_id:
        gemini_status = "available"
        gemini_detail = (
            f"Runtime-discovered Flash model: {model_id}"
            if provider_name == "gemini"
            else f"{provider_name} active model: {model_id}"
        )
    else:
        gemini_status = "configured"
        gemini_detail = (
            getattr(provider, "last_error", None)
            or f"{provider_name} API key configured; model discovery runs on first analysis."
        )

    cache_stats = orchestrator.cache.stats()
    news_status, news_detail = news_service.status_summary()
    return StatusResponse(
        service=settings.app_name,
        version=settings.app_version,
        environment=settings.app_env,
        paper_trading_only=settings.paper_trading_only,
        disclaimer=(
            "Research and education prototype only. Paper trading only — "
            "no brokerage integration, no real-money orders, and not financial advice."
        ),
        providers=[
            ProviderStatus(
                name="market_data",
                status=market_status,
                detail=market_detail,
            ),
            ProviderStatus(
                name="gemini",
                status=gemini_status,
                detail=gemini_detail,
            ),
            ProviderStatus(
                name="news_filings",
                status=news_status,
                detail=f"{news_detail} Regulatory filings remain unavailable.",
            ),
        ],
        last_market_refresh=last_refresh,
        cache_age_seconds=cache_age,
        llm_provider=provider_name,
        llm_model=model_id,
        llm_model_id=model_id,
        active_model=model_id,
        candidate_models=list(getattr(provider, "candidate_models", [])),
        concurrency_limit=int(
            getattr(provider, "recommended_concurrency", orchestrator.max_concurrency)
        ),
        key_configured=provider.is_configured,
        key_fingerprint=str(getattr(provider, "key_fingerprint", "unconfigured")),
        analysis_cache_entries=cache_stats.get("cached_entries", 0),
        audit_stats=get_audit_log().stats(),
        known_limitations=[
            "Stage 4: EOD market data, Debate/Judge, 20-session Forecast, Paper Portfolio, and Shock Lab (text + PDF + SSRF guardrails) enabled.",
            "Live news headlines are fetched via yfinance (sanitized & cached); regulatory filings remain unavailable (no synthetic filings generated).",
            "Paper trading and educational research only.",
        ],
    )
