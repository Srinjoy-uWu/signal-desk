"""Paper portfolio API endpoints (Stage 3 + Interactive Customizer)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from backend.app.core.config import get_settings
from backend.app.services.market_service import MarketService, get_market_service
from backend.app.services.portfolio import (
    PaperPortfolioResponse,
    PortfolioConstraints,
    build_paper_portfolio,
)

router = APIRouter(prefix="/api", tags=["portfolio"])


class PortfolioSimulateRequest(BaseModel):
    """Custom paper portfolio simulation parameters (all enforced in Python)."""

    symbols: list[str] = Field(min_length=1)
    paper_capital_inr: float = Field(default=100000.0, gt=0.0)
    max_single_position_weight: float = Field(default=0.25, ge=0.10, le=0.50)
    max_sector_weight: float = Field(default=0.35, ge=0.15, le=0.60)
    min_cash_weight: float = Field(default=0.15, ge=0.05, le=0.50)
    max_stress_loss_pct: float = Field(default=0.08, ge=0.03, le=0.20)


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


@router.post("/portfolio/simulate", response_model=PaperPortfolioResponse)
async def simulate_paper_portfolio(
    payload: PortfolioSimulateRequest,
    market_service: MarketService = Depends(get_market_service),
) -> PaperPortfolioResponse:
    """Simulate a custom paper-portfolio subset and risk constraints deterministically."""
    settings = get_settings()
    allowed = set(settings.portfolio_watchlist)
    deduped = list(dict.fromkeys(payload.symbols))
    invalid = [s for s in deduped if s not in allowed]
    if invalid:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported symbol(s): {invalid}. Allowed watchlist: {list(settings.portfolio_watchlist)}",
        )

    constraints = PortfolioConstraints(
        max_single_position_weight=payload.max_single_position_weight,
        max_sector_weight=payload.max_sector_weight,
        min_cash_weight=payload.min_cash_weight,
        max_stress_loss_pct=payload.max_stress_loss_pct,
    )
    snapshots = await market_service.get_many_snapshots_async(
        deduped,
        force_refresh=False,
        max_workers=4,
    )
    return build_paper_portfolio(
        snapshots,
        constraints=constraints,
        paper_capital_inr=payload.paper_capital_inr,
    )
