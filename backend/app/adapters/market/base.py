"""Provider-neutral market data interfaces and models."""

from __future__ import annotations

from typing import Literal, Protocol
from pydantic import BaseModel, Field


CacheStatus = Literal["hit", "miss", "stale", "unavailable"]
FreshnessStatus = Literal["fresh", "stale", "unavailable", "fixture"]


class MarketProviderError(RuntimeError):
    """Raised when a market data provider fails or returns unusable data."""


class MarketBar(BaseModel):
    """Single completed daily EOD price bar."""

    date: str
    open: float | None = None
    high: float | None = None
    low: float | None = None
    close: float
    volume: float | None = None


class MarketSeries(BaseModel):
    """Provider-neutral daily historical series with full provenance."""

    provider: str
    symbol: str
    name: str
    currency: str
    interval: str = "1d_eod"
    is_eod: bool = True
    retrieved_at_utc: str
    observed_market_date: str | None = None
    cache_status: CacheStatus = "miss"
    freshness_status: FreshnessStatus = "fresh"
    cache_timestamp_utc: str | None = None
    is_fixture: bool = False
    fixture_label: str | None = None
    bars: list[MarketBar] = Field(default_factory=list)
    error: str | None = None


class MarketDataProvider(Protocol):
    """Interface for all market data adapters."""

    provider_name: str

    def fetch_daily_history(self, symbol: str, period: str = "2y") -> MarketSeries:
        """Fetch completed daily EOD bars for the requested symbol."""
        ...
