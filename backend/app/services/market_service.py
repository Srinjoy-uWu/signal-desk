"""Market data orchestration service combining provider, cache, and Python quant."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from functools import lru_cache
import logging
from typing import Literal
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

from backend.app.adapters.market.base import (
    MarketBar,
    MarketDataProvider,
    MarketProviderError,
    MarketSeries,
)
from backend.app.adapters.market.yfinance_adapter import (
    INSTRUMENT_NAMES,
    INSTRUMENT_SECTORS,
    YFinanceMarketDataProvider,
)
from backend.app.core.cache import MarketDataCache
from backend.app.core.config import get_settings
from backend.app.services.forecast import ForecastResult, compute_forecast
from backend.app.services.quant import QuantMetrics, compute_quant_metrics


class InstrumentSnapshot(BaseModel):
    """Combined provenance, deterministic metrics, and historical bars for an instrument."""

    provider: str
    symbol: str
    name: str
    asset_type: Literal["equity", "index"] = "equity"
    sector: str | None = None
    currency: str
    interval: str
    is_eod: bool
    retrieved_at_utc: str
    observed_market_date: str | None
    cache_status: str
    freshness_status: str
    cache_timestamp_utc: str | None
    is_fixture: bool
    fixture_label: str | None
    error: str | None
    metrics: QuantMetrics
    forecast: ForecastResult | None = None
    recent_closes: list[float] = Field(default_factory=list)
    bars: list[MarketBar] = Field(default_factory=list)


class MarketOverviewResponse(BaseModel):
    """Market overview across initial instruments."""

    benchmark_symbol: str
    instruments: list[InstrumentSnapshot]
    generated_at_utc: str


class MarketService:
    """Service coordinating market provider, TTL/stale cache, and Python quant."""

    def __init__(
        self,
        provider: MarketDataProvider,
        cache: MarketDataCache,
        *,
        period: str = "2y",
        benchmark_symbol: str = "^NSEI",
        instruments: tuple[str, ...] = ("HDFCBANK.NS", "^NSEI"),
    ) -> None:
        self.provider = provider
        self.cache = cache
        self.period = period
        self.benchmark_symbol = benchmark_symbol
        self.instruments = instruments

    def get_series(self, symbol: str, *, force_refresh: bool = False) -> MarketSeries:
        """Fetch MarketSeries with TTL caching and stale-data fallback."""
        cached, is_fresh, _ = self.cache.get(symbol)
        if not force_refresh and cached is not None and is_fresh:
            return cached.model_copy(
                update={"cache_status": "hit", "freshness_status": "fresh", "error": None}
            )

        try:
            series = self.provider.fetch_daily_history(symbol, period=self.period)
            self.cache.put(series)
            return series
        except MarketProviderError as exc:
            if cached is not None:
                return cached.model_copy(
                    update={
                        "cache_status": "stale",
                        "freshness_status": "stale",
                        "error": f"Provider unavailable; serving stale cached real data ({exc})",
                    }
                )
            return MarketSeries(
                provider=self.provider.provider_name,
                symbol=symbol,
                name=INSTRUMENT_NAMES.get(symbol, symbol),
                currency="INR",
                interval="1d_eod",
                is_eod=True,
                retrieved_at_utc=datetime.now(timezone.utc).isoformat(),
                observed_market_date=None,
                cache_status="unavailable",
                freshness_status="unavailable",
                cache_timestamp_utc=None,
                is_fixture=False,
                fixture_label=None,
                bars=[],
                error=str(exc),
            )

    def _build_snapshot(
        self, series: MarketSeries, bench_bars: list[MarketBar] | None
    ) -> InstrumentSnapshot:
        """Build InstrumentSnapshot with Python quant metrics and 20-session forecast."""
        metrics = compute_quant_metrics(
            series.bars,
            symbol=series.symbol,
            benchmark_bars=bench_bars,
            benchmark_symbol=self.benchmark_symbol,
        )
        forecast = compute_forecast(
            series.bars,
            bench_bars,
            symbol=series.symbol,
            benchmark_symbol=self.benchmark_symbol,
        )
        asset_type: Literal["equity", "index"] = (
            "index" if series.symbol.startswith("^") else "equity"
        )
        sector = None if asset_type == "index" else INSTRUMENT_SECTORS.get(series.symbol)
        return InstrumentSnapshot(
            provider=series.provider,
            symbol=series.symbol,
            name=series.name,
            asset_type=asset_type,
            sector=sector,
            currency=series.currency,
            interval=series.interval,
            is_eod=series.is_eod,
            retrieved_at_utc=series.retrieved_at_utc,
            observed_market_date=series.observed_market_date,
            cache_status=series.cache_status,
            freshness_status=series.freshness_status,
            cache_timestamp_utc=series.cache_timestamp_utc,
            is_fixture=series.is_fixture,
            fixture_label=series.fixture_label,
            error=series.error,
            metrics=metrics,
            forecast=forecast,
            recent_closes=[b.close for b in series.bars[-30:]],
            bars=series.bars,
        )

    def get_instrument_snapshot(
        self, symbol: str, *, force_refresh: bool = False
    ) -> InstrumentSnapshot:
        """Return full provenance, Python quant metrics, and bars for one symbol."""
        series = self.get_series(symbol, force_refresh=force_refresh)
        bench_bars: list[MarketBar] | None = None
        if symbol != self.benchmark_symbol and series.bars:
            bench_series = self.get_series(
                self.benchmark_symbol, force_refresh=force_refresh
            )
            if bench_series.bars:
                bench_bars = bench_series.bars
        return self._build_snapshot(series, bench_bars)

    async def get_many_snapshots_async(
        self,
        symbols: tuple[str, ...] | list[str],
        *,
        force_refresh: bool = False,
        max_workers: int = 4,
    ) -> list[InstrumentSnapshot]:
        """Fetch multiple instruments using batched yf.download when available."""
        all_needed = list(dict.fromkeys([self.benchmark_symbol, *symbols]))
        series_map: dict[str, MarketSeries] = {}
        to_fetch: list[str] = []

        for sym in all_needed:
            cached, is_fresh, _ = self.cache.get(sym)
            if not force_refresh and cached is not None and is_fresh:
                series_map[sym] = cached.model_copy(
                    update={"cache_status": "hit", "freshness_status": "fresh", "error": None}
                )
            else:
                to_fetch.append(sym)

        if to_fetch and hasattr(self.provider, "fetch_many_eod") and len(to_fetch) > 1:
            try:
                batched = await asyncio.to_thread(
                    self.provider.fetch_many_eod, to_fetch, self.period
                )
                for sym, s in batched.items():
                    self.cache.put(s)
                    series_map[sym] = s
            except Exception as exc:
                logger.warning("Batched fetch_many_eod failed, falling back per-symbol: %s", exc)

        remaining = [sym for sym in all_needed if sym not in series_map]
        if remaining:
            semaphore = asyncio.Semaphore(max_workers)

            async def _fetch_missing(sym: str) -> tuple[str, MarketSeries]:
                async with semaphore:
                    s = await asyncio.to_thread(
                        self.get_series, sym, force_refresh=force_refresh
                    )
                return sym, s

            for sym, s in await asyncio.gather(*(_fetch_missing(s) for s in remaining)):
                series_map[sym] = s

        bench_series = series_map.get(self.benchmark_symbol)
        bench_bars = bench_series.bars if (bench_series and bench_series.bars) else None

        return [
            self._build_snapshot(
                series_map[sym],
                None if sym == self.benchmark_symbol else (bench_bars if series_map[sym].bars else None),
            )
            for sym in symbols
        ]

    async def get_overview_async(
        self, *, force_refresh: bool = False
    ) -> MarketOverviewResponse:
        """Return overview snapshots concurrently for all configured instruments."""
        snapshots = await self.get_many_snapshots_async(
            self.instruments, force_refresh=force_refresh, max_workers=4
        )
        return MarketOverviewResponse(
            benchmark_symbol=self.benchmark_symbol,
            instruments=snapshots,
            generated_at_utc=datetime.now(timezone.utc).isoformat(),
        )

    def get_overview(self, *, force_refresh: bool = False) -> MarketOverviewResponse:
        """Return overview snapshots for all configured initial instruments."""
        bench_series = self.get_series(
            self.benchmark_symbol, force_refresh=force_refresh
        )
        snapshots: list[InstrumentSnapshot] = []
        for sym in self.instruments:
            if sym == self.benchmark_symbol:
                series = bench_series
                bench_bars = None
            else:
                series = self.get_series(sym, force_refresh=force_refresh)
                bench_bars = bench_series.bars if bench_series.bars else None
            snapshots.append(self._build_snapshot(series, bench_bars))
        return MarketOverviewResponse(
            benchmark_symbol=self.benchmark_symbol,
            instruments=snapshots,
            generated_at_utc=datetime.now(timezone.utc).isoformat(),
        )

    def get_cache_status_summary(self) -> tuple[str, str | None, int | None, str]:
        """Inspect cache without issuing network calls for /api/status."""
        latest_ts: str | None = None
        min_age: int | None = None
        fresh_count = 0
        stale_count = 0

        for sym in self.instruments:
            cached, is_fresh, age = self.cache.get(sym)
            if cached is not None:
                if is_fresh:
                    fresh_count += 1
                else:
                    stale_count += 1
                if latest_ts is None or cached.retrieved_at_utc > latest_ts:
                    latest_ts = cached.retrieved_at_utc
                if age is not None and (min_age is None or age < min_age):
                    min_age = age

        if fresh_count > 0 and stale_count == 0:
            return (
                "healthy",
                latest_ts,
                min_age,
                f"yfinance EOD cache healthy ({fresh_count}/{len(self.instruments)} fresh).",
            )
        if fresh_count + stale_count > 0:
            return (
                "stale",
                latest_ts,
                min_age,
                f"Cached EOD data present ({fresh_count} fresh, {stale_count} stale).",
            )
        return (
            "ready",
            None,
            None,
            "yfinance adapter ready; no cached dataset loaded yet.",
        )


@lru_cache(maxsize=1)
def get_market_service() -> MarketService:
    """Default singleton MarketService configured from Settings."""
    settings = get_settings()
    return MarketService(
        provider=YFinanceMarketDataProvider(),
        cache=MarketDataCache(
            cache_dir=settings.cache_dir,
            ttl_seconds=settings.market_cache_ttl_seconds,
        ),
        period=settings.market_history_period,
        benchmark_symbol=settings.benchmark_symbol,
        instruments=settings.watchlist_symbols + settings.index_symbols,
    )
