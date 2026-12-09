"""Lightweight regenerable disk+memory cache for market data."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import re

from backend.app.adapters.market.base import MarketSeries


def _safe_key(symbol: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]", "_", symbol)


class MarketDataCache:
    """TTL-aware cache with stale-data fallback for real MarketSeries."""

    def __init__(self, cache_dir: str | Path, ttl_seconds: int = 900) -> None:
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.ttl_seconds = ttl_seconds
        self._memory: dict[str, MarketSeries] = {}

    def _path_for(self, symbol: str) -> Path:
        return self.cache_dir / f"market_{_safe_key(symbol)}.json"

    def get(
        self, symbol: str, *, now_utc: datetime | None = None
    ) -> tuple[MarketSeries | None, bool, int | None]:
        """Return (series, is_fresh, age_seconds). Never returns fixture data."""
        series = self._memory.get(symbol)
        if series is None:
            path = self._path_for(symbol)
            if path.is_file():
                try:
                    raw = json.loads(path.read_text(encoding="utf-8"))
                    series = MarketSeries.model_validate(raw)
                    self._memory[symbol] = series
                except Exception:
                    series = None

        if series is None or series.is_fixture:
            return None, False, None

        now = now_utc or datetime.now(timezone.utc)
        ts_str = series.cache_timestamp_utc or series.retrieved_at_utc
        try:
            cached_dt = datetime.fromisoformat(ts_str)
            if cached_dt.tzinfo is None:
                cached_dt = cached_dt.replace(tzinfo=timezone.utc)
            age_seconds = max(0, int((now - cached_dt).total_seconds()))
        except Exception:
            age_seconds = self.ttl_seconds + 1

        is_fresh = age_seconds < self.ttl_seconds
        return series, is_fresh, age_seconds

    def put(self, series: MarketSeries) -> None:
        """Persist a real (non-fixture) MarketSeries to memory and disk."""
        if series.is_fixture or not series.bars:
            return
        self._memory[series.symbol] = series
        path = self._path_for(series.symbol)
        path.write_text(series.model_dump_json(), encoding="utf-8")
