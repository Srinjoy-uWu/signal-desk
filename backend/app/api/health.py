"""Health and system status endpoints."""

from datetime import datetime, timezone
from fastapi import APIRouter, Depends

from backend.app.core.config import get_settings
from backend.app.models.schemas import HealthResponse, ProviderStatus, StatusResponse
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
) -> StatusResponse:
    """Return system, provider, and limitation status."""
    settings = get_settings()
    gemini_configured = bool(
        settings.gemini_api_key
        and settings.gemini_api_key != "your_gemini_api_key_here"
    )
    market_status, last_refresh, cache_age, market_detail = (
        market_service.get_cache_status_summary()
    )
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
                status="configured" if gemini_configured else "not_configured",
                detail=(
                    "API key present; runtime model discovery enabled in Stage 2."
                    if gemini_configured
                    else "GEMINI_API_KEY not set; model calls disabled in Stage 1."
                ),
            ),
            ProviderStatus(
                name="news_filings",
                status="unavailable",
                detail="Best-effort news/filings feed not yet connected.",
            ),
        ],
        last_market_refresh=last_refresh,
        cache_age_seconds=cache_age,
        known_limitations=[
            "Stage 1: EOD market data (yfinance) and deterministic Python quant only; no live intraday feed.",
            "News, filings, Debate/Judge, Forecast probability, Portfolio, and Shock Lab are not yet enabled.",
            "Paper trading and educational research only.",
        ],
    )
