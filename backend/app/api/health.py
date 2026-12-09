"""Health and system status endpoints."""

from datetime import datetime, timezone
from fastapi import APIRouter, Depends

from backend.app.api.analysis import get_debate_orchestrator
from backend.app.core.config import get_settings
from backend.app.models.schemas import HealthResponse, ProviderStatus, StatusResponse
from backend.app.services.agents import DebateOrchestrator
from backend.app.services.market_service import MarketService, get_market_service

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
) -> StatusResponse:
    """Return system, provider, and limitation status."""
    settings = get_settings()
    market_status, last_refresh, cache_age, market_detail = (
        market_service.get_cache_status_summary()
    )
    provider = orchestrator.provider
    model_id = provider.selected_model_id
    if not provider.is_configured:
        gemini_status = "not_configured"
        gemini_detail = "GEMINI_API_KEY not set; LLM debate unavailable."
    elif model_id:
        gemini_status = "available"
        gemini_detail = f"Runtime-discovered Flash model: {model_id}"
    else:
        gemini_status = "configured"
        gemini_detail = (
            getattr(provider, "last_error", None)
            or "GEMINI_API_KEY configured; model discovery runs on first analysis."
        )

    cache_stats = orchestrator.cache.stats()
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
                status="unavailable",
                detail="Best-effort news/filings feed not yet connected.",
            ),
        ],
        last_market_refresh=last_refresh,
        cache_age_seconds=cache_age,
        llm_model_id=model_id,
        analysis_cache_entries=cache_stats.get("cached_entries", 0),
        known_limitations=[
            "Stage 2: EOD market data (yfinance), Python quant, EvidencePack citations, and Bull/Bear/Quant + Judge (EN/HI) enabled.",
            "News, regulatory filings, Forecast probability (Stage 3), Paper Portfolio (Stage 3), and Shock Lab (Stage 4) are not yet enabled.",
            "Paper trading and educational research only.",
        ],
    )
