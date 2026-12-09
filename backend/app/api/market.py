"""Market data API endpoints for Stage 1."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query

from backend.app.services.market_service import (
    InstrumentSnapshot,
    MarketOverviewResponse,
    MarketService,
    get_market_service,
)

router = APIRouter(prefix="/api", tags=["market"])


@router.get("/companies", response_model=MarketOverviewResponse)
def get_companies_overview(
    refresh: bool = Query(default=False),
    service: MarketService = Depends(get_market_service),
) -> MarketOverviewResponse:
    """Return market overview, provenance, and deterministic quant metrics."""
    return service.get_overview(force_refresh=refresh)


@router.get("/company/{symbol}/market", response_model=InstrumentSnapshot)
def get_company_market(
    symbol: str,
    refresh: bool = Query(default=False),
    service: MarketService = Depends(get_market_service),
) -> InstrumentSnapshot:
    """Return historical EOD bars, provenance, and quant metrics for one instrument."""
    if symbol not in service.instruments:
        raise HTTPException(
            status_code=404,
            detail=f"Symbol '{symbol}' is not in the Stage 1 universe: {list(service.instruments)}",
        )
    return service.get_instrument_snapshot(symbol, force_refresh=refresh)


@router.post("/market/refresh", response_model=MarketOverviewResponse)
def refresh_market_data(
    service: MarketService = Depends(get_market_service),
) -> MarketOverviewResponse:
    """Force refresh of all Stage 1 instruments from the market provider."""
    return service.get_overview(force_refresh=True)
