"""Paper portfolio API endpoint (Stage 3)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from backend.app.core.config import get_settings
from backend.app.services.market_service import MarketService, get_market_service
from backend.app.services.portfolio import (
    PaperPortfolioResponse,
    PortfolioConstraints,
    build_paper_portfolio,
)

router = APIRouter(prefix="/api", tags=["portfolio"])


@router.get("/portfolio", response_model=PaperPortfolioResponse)
async def get_paper_portfolio(
    refresh: bool = Query(default=False),
    market_service: MarketService = Depends(get_market_service),
) -> PaperPortfolioResponse:
    """Return deterministic, risk-managed paper portfolio allocation and stress audit."""
    settings = get_settings()
    constraints = PortfolioConstraints(
        max_single_position_weight=settings.max_single_position_weight,
        max_sector_weight=settings.max_sector_weight,
        min_cash_weight=settings.min_cash_weight,
        max_stress_loss_pct=settings.max_stress_loss_pct,
    )
    snapshots = await market_service.get_many_snapshots_async(
        settings.portfolio_watchlist,
        force_refresh=refresh,
        max_workers=4,
    )
    return build_paper_portfolio(snapshots, constraints=constraints)
