"""Market data API endpoints for Stage 1."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query

from backend.app.adapters.market.yfinance_adapter import INSTRUMENT_NAMES
from backend.app.services.market_service import (
    InstrumentSnapshot,
    MarketOverviewResponse,
    MarketService,
    get_market_service,
)

router = APIRouter(prefix="/api", tags=["market"])


@router.get("/companies", response_model=MarketOverviewResponse)
async def get_companies_overview(
    refresh: bool = Query(default=False),
    service: MarketService = Depends(get_market_service),
) -> MarketOverviewResponse:
    """Return market overview, provenance, and deterministic quant metrics."""
    return await service.get_overview_async(force_refresh=refresh)


@router.get("/company/{symbol}/market", response_model=InstrumentSnapshot)
def get_company_market(
    symbol: str,
    refresh: bool = Query(default=False),
    service: MarketService = Depends(get_market_service),
) -> InstrumentSnapshot:
    """Return historical EOD bars, provenance, and quant metrics for one instrument."""
    if symbol not in INSTRUMENT_NAMES and symbol not in service.instruments:
        raise HTTPException(
            status_code=404,
            detail=f"Symbol '{symbol}' is not in the supported universe: {list(INSTRUMENT_NAMES)}",
        )
    return service.get_instrument_snapshot(symbol, force_refresh=refresh)


@router.post("/market/refresh", response_model=MarketOverviewResponse)
async def refresh_market_data(
    service: MarketService = Depends(get_market_service),
) -> MarketOverviewResponse:
    """Force refresh of all configured instruments from the market provider."""
    return await service.get_overview_async(force_refresh=True)
