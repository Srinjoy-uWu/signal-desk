"""Company analysis endpoint combining Stage 1 market data with Stage 2 debate & citations."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from backend.app.adapters.llm.gemini_provider import GeminiProvider
from backend.app.core.config import get_settings
from backend.app.services.agents import (
    DebateCache,
    DebateOrchestrator,
    DebateResult,
)
from backend.app.services.citations import CitationReport
from backend.app.services.evidence_registry import EvidencePack, build_evidence_pack
from backend.app.services.market_service import (
    InstrumentSnapshot,
    MarketService,
    get_market_service,
)

router = APIRouter(prefix="/api", tags=["analysis"])


class ForecastPlaceholder(BaseModel):
    """Honest Stage 3 placeholder for the 20-session forecast."""

    status: Literal["not_implemented_stage_3"] = "not_implemented_stage_3"
    target: str = "Probability to beat NIFTY 50 over 4 weeks (20 trading sessions)"
    note: str = "Forecast probability engine activates in Stage 3; no invented probability is shown."


class CompanyAnalysisResponse(BaseModel):
    """Full Stage 2 analysis response for GET /api/company/{symbol}/analysis."""

    symbol: str
    name: str
    market_snapshot: InstrumentSnapshot
    evidence_pack: EvidencePack
    debate: DebateResult
    citations: CitationReport
    cache_status: Literal["hit", "miss", "unavailable"]
    model_used: str | None = None
    forecast: ForecastPlaceholder = ForecastPlaceholder()


@lru_cache(maxsize=1)
def get_debate_orchestrator() -> DebateOrchestrator:
    """Singleton DebateOrchestrator configured from Settings."""
    settings = get_settings()
    return DebateOrchestrator(
        provider=GeminiProvider(api_key=settings.gemini_api_key),
        cache=DebateCache(
            cache_dir=settings.cache_dir,
            ttl_seconds=settings.gemini_cache_ttl_seconds,
        ),
        max_concurrency=settings.gemini_max_concurrency,
    )


@router.get("/company/{symbol}/analysis", response_model=CompanyAnalysisResponse)
async def get_company_analysis(
    symbol: str,
    refresh_market: bool = Query(default=False),
    market_service: MarketService = Depends(get_market_service),
    orchestrator: DebateOrchestrator = Depends(get_debate_orchestrator),
) -> CompanyAnalysisResponse:
    """Return Stage 1 market data, EvidencePack, Stage 2 Debate/Judge, and Citations."""
    if symbol not in market_service.instruments:
        raise HTTPException(
            status_code=404,
            detail=f"Symbol '{symbol}' is not in the universe: {list(market_service.instruments)}",
        )

    snapshot = market_service.get_instrument_snapshot(symbol, force_refresh=refresh_market)
    bench_snapshot = (
        market_service.get_instrument_snapshot(
            market_service.benchmark_symbol, force_refresh=False
        )
        if symbol != market_service.benchmark_symbol
        else None
    )

    pack = build_evidence_pack(snapshot, bench_snapshot)
    debate = await orchestrator.run_debate(pack)

    return CompanyAnalysisResponse(
        symbol=snapshot.symbol,
        name=snapshot.name,
        market_snapshot=snapshot,
        evidence_pack=pack,
        debate=debate,
        citations=debate.citations,
        cache_status=debate.cache_status,
        model_used=debate.model_used,
    )
