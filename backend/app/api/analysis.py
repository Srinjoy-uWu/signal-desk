"""Company analysis endpoint combining Stage 1 market data, Stage 2 debate, and Stage 3 forecast."""

from __future__ import annotations

import asyncio
from functools import lru_cache
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from backend.app.adapters.llm.gemini_provider import GeminiProvider
from backend.app.adapters.market.yfinance_adapter import INSTRUMENT_NAMES
from backend.app.core.config import get_settings
from backend.app.services.agents import (
    DebateCache,
    DebateOrchestrator,
    DebateResult,
)
from backend.app.services.citations import CitationReport
from backend.app.services.evidence_registry import EvidencePack, build_evidence_pack
from backend.app.services.forecast import ForecastResult, compute_forecast
from backend.app.services.market_service import (
    InstrumentSnapshot,
    MarketService,
    get_market_service,
)
from backend.app.services.news_service import NewsService, get_news_service

router = APIRouter(prefix="/api", tags=["analysis"])


class CompanyAnalysisResponse(BaseModel):
    """Full Stage 3 analysis response for GET /api/company/{symbol}/analysis."""

    symbol: str
    name: str
    market_snapshot: InstrumentSnapshot
    evidence_pack: EvidencePack
    debate: DebateResult
    citations: CitationReport
    cache_status: Literal["hit", "miss", "unavailable"]
    model_used: str | None = None
    forecast: ForecastResult


@lru_cache(maxsize=1)
def get_debate_orchestrator() -> DebateOrchestrator:
    """Singleton DebateOrchestrator configured from Settings."""
    settings = get_settings()
    return DebateOrchestrator(
        provider=GeminiProvider(
            api_key=settings.gemini_api_key,
            model_override=settings.gemini_model_override,
        ),
        cache=DebateCache(
            cache_dir=settings.cache_dir,
            ttl_seconds=settings.gemini_cache_ttl_seconds,
        ),
        max_concurrency=settings.gemini_max_concurrency,
    )


@router.get("/company/{symbol}/analysis", response_model=CompanyAnalysisResponse)
async def get_company_analysis(
    symbol: str,
    refresh: bool = Query(default=False),
    refresh_market: bool = Query(default=False),
    market_service: MarketService = Depends(get_market_service),
    orchestrator: DebateOrchestrator = Depends(get_debate_orchestrator),
    news_service: NewsService = Depends(get_news_service),
) -> CompanyAnalysisResponse:
    """Return Stage 1 market data, EvidencePack, Stage 2 Debate/Judge, and Stage 3 Forecast."""
    if symbol not in INSTRUMENT_NAMES and symbol not in market_service.instruments:
        raise HTTPException(
            status_code=404,
            detail=f"Symbol '{symbol}' is not in the universe: {list(INSTRUMENT_NAMES)}",
        )

    force_market = refresh or refresh_market
    symbols = (
        [symbol, market_service.benchmark_symbol]
        if symbol != market_service.benchmark_symbol
        else [symbol]
    )
    snaps, news_result = await asyncio.gather(
        market_service.get_many_snapshots_async(
            symbols, force_refresh=force_market, max_workers=2
        ),
        news_service.get_news_async(symbol, force_refresh=refresh),
    )
    snapshot = snaps[0]
    bench_snapshot = snaps[1] if len(snaps) > 1 else None

    pack = build_evidence_pack(snapshot, bench_snapshot, news_result=news_result)
    debate = await orchestrator.run_debate(pack, force_refresh=refresh)
    forecast = snapshot.forecast or compute_forecast(
        snapshot.bars,
        bench_snapshot.bars if bench_snapshot else None,
        symbol=snapshot.symbol,
        benchmark_symbol=market_service.benchmark_symbol,
    )

    return CompanyAnalysisResponse(
        symbol=snapshot.symbol,
        name=snapshot.name,
        market_snapshot=snapshot,
        evidence_pack=pack,
        debate=debate,
        citations=debate.citations,
        cache_status=debate.cache_status,
        model_used=debate.model_used,
        forecast=forecast,
    )
