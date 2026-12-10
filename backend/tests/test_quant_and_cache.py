"""Unit tests for Python quant calculations, cache, stale fallback, and market APIs."""

from datetime import datetime, timedelta, timezone
from pathlib import Path
from fastapi.testclient import TestClient
import pytest

from backend.app.adapters.market.base import (
    MarketBar,
    MarketProviderError,
    MarketSeries,
)
from backend.app.core.cache import MarketDataCache
from backend.app.main import create_app
from backend.app.services.market_service import MarketService, get_market_service
from backend.app.services.quant import compute_quant_metrics


class FakeMarketProvider:
    provider_name = "fake_yfinance"

    def __init__(self, responses: dict[str, MarketSeries] | None = None, fail: bool = False) -> None:
        self.responses = responses or {}
        self.fail = fail
        self.calls: list[str] = []

    def fetch_daily_history(self, symbol: str, period: str = "2y") -> MarketSeries:
        self.calls.append(symbol)
        if self.fail:
            raise MarketProviderError(f"Network timeout for {symbol}")
        if symbol not in self.responses:
            raise MarketProviderError(f"No data for {symbol}")
        return self.responses[symbol]


def _make_series(symbol: str, closes: list[float], retrieved_at: datetime) -> MarketSeries:
    bars = [
        MarketBar(date=f"2026-11-{i + 1:02d}", close=c)
        for i, c in enumerate(closes)
    ]
    return MarketSeries(
        provider="yfinance",
        symbol=symbol,
        name=symbol,
        currency="INR",
        interval="1d_eod",
        is_eod=True,
        retrieved_at_utc=retrieved_at.isoformat(),
        observed_market_date=bars[-1].date,
        cache_status="miss",
        freshness_status="fresh",
        cache_timestamp_utc=retrieved_at.isoformat(),
        is_fixture=False,
        bars=bars,
    )


def test_quant_calculations_and_relative_performance() -> None:
    stock_bars = [
        MarketBar(date="2026-12-01", close=100.0),
        MarketBar(date="2026-12-02", close=110.0),
        MarketBar(date="2026-12-03", close=121.0),
    ]
    bench_bars = [
        MarketBar(date="2026-12-01", close=1000.0),
        MarketBar(date="2026-12-02", close=1050.0),
        MarketBar(date="2026-12-03", close=1100.0),
    ]
    m = compute_quant_metrics(
        stock_bars, symbol="HDFCBANK.NS", benchmark_bars=bench_bars, benchmark_symbol="^NSEI"
    )
    assert m.latest_close == 121.0
    assert m.previous_close == 110.0
    assert m.daily_return_pct == pytest.approx(10.0, abs=1e-4)
    assert m.cumulative_return_pct == pytest.approx(21.0, abs=1e-4)
    assert m.relative_performance_vs_benchmark_pct == pytest.approx(11.0, abs=1e-4)
    assert m.annualised_volatility_pct == pytest.approx(0.0, abs=1e-4)
    assert m.insufficient_history is True  # < 20 sessions


def test_quant_handles_empty_and_single_bar() -> None:
    empty = compute_quant_metrics([], symbol="HDFCBANK.NS")
    assert empty.insufficient_history is True
    assert empty.latest_close is None

    one = compute_quant_metrics([MarketBar(date="2026-12-01", close=100.0)], symbol="HDFCBANK.NS")
    assert one.insufficient_history is True
    assert one.latest_close == 100.0
    assert one.daily_return_pct is None


def test_cache_hit_expiry_and_stale_fallback(tmp_path: Path) -> None:
    now = datetime.now(timezone.utc)
    hdfc = _make_series("HDFCBANK.NS", [100.0, 102.0, 104.0], now)
    nifty = _make_series("^NSEI", [24000.0, 24100.0, 24200.0], now)

    provider = FakeMarketProvider({"HDFCBANK.NS": hdfc, "^NSEI": nifty})
    cache = MarketDataCache(tmp_path, ttl_seconds=600)
    svc = MarketService(provider, cache)

    # First call -> cache miss
    s1 = svc.get_series("HDFCBANK.NS")
    assert s1.cache_status == "miss"
    assert s1.freshness_status == "fresh"
    assert len(provider.calls) == 1

    # Second call -> cache hit (no extra provider call)
    s2 = svc.get_series("HDFCBANK.NS")
    assert s2.cache_status == "hit"
    assert s2.freshness_status == "fresh"
    assert len(provider.calls) == 1

    # Expire cache and simulate provider failure -> stale fallback
    old_ts = now - timedelta(seconds=1200)
    expired_hdfc = _make_series("HDFCBANK.NS", [100.0, 102.0, 104.0], old_ts)
    cache.put(expired_hdfc)
    provider.fail = True

    s3 = svc.get_series("HDFCBANK.NS")
    assert s3.cache_status == "stale"
    assert s3.freshness_status == "stale"
    assert s3.bars[-1].close == 104.0
    assert "stale" in (s3.error or "").lower()


def test_provider_unavailable_without_cache_returns_explicit_unavailable(tmp_path: Path) -> None:
    provider = FakeMarketProvider(fail=True)
    cache = MarketDataCache(tmp_path, ttl_seconds=600)
    svc = MarketService(provider, cache)

    s = svc.get_series("HDFCBANK.NS")
    assert s.cache_status == "unavailable"
    assert s.freshness_status == "unavailable"
    assert s.bars == []
    assert "Network timeout" in (s.error or "")


def test_fixture_never_cached_as_live_and_explicitly_labelled(tmp_path: Path) -> None:
    now = datetime.now(timezone.utc)
    fixture = _make_series("HDFCBANK.NS", [100.0, 101.0], now).model_copy(
        update={"is_fixture": True, "fixture_label": "FIXTURE / NOT LIVE", "freshness_status": "fixture"}
    )
    cache = MarketDataCache(tmp_path, ttl_seconds=600)
    cache.put(fixture)
    cached, _, _ = cache.get("HDFCBANK.NS")
    assert cached is None
    assert fixture.fixture_label == "FIXTURE / NOT LIVE"


def test_market_api_endpoints_with_mock_service(tmp_path: Path) -> None:
    now = datetime.now(timezone.utc)
    hdfc = _make_series("HDFCBANK.NS", [100.0, 105.0, 110.0], now)
    nifty = _make_series("^NSEI", [20000.0, 20200.0, 20400.0], now)
    provider = FakeMarketProvider({"HDFCBANK.NS": hdfc, "^NSEI": nifty})
    svc = MarketService(provider, MarketDataCache(tmp_path, ttl_seconds=600))

    app = create_app()
    app.dependency_overrides[get_market_service] = lambda: svc
    client = TestClient(app)

    overview_res = client.get("/api/companies")
    assert overview_res.status_code == 200
    data = overview_res.json()
    assert len(data["instruments"]) == 2
    assert data["instruments"][0]["symbol"] == "HDFCBANK.NS"
    assert data["instruments"][0]["metrics"]["latest_close"] == 110.0

    single_res = client.get("/api/company/HDFCBANK.NS/market")
    assert single_res.status_code == 200
    assert single_res.json()["cache_status"] == "hit"

    missing_res = client.get("/api/company/UNKNOWN.NS/market")
    assert missing_res.status_code == 404

    refresh_res = client.post("/api/market/refresh")
    assert refresh_res.status_code == 200
    assert refresh_res.json()["instruments"][0]["cache_status"] == "miss"

    status_res = client.get("/api/status")
    assert status_res.status_code == 200
    assert status_res.json()["last_market_refresh"] is not None
    mkt_provider = [p for p in status_res.json()["providers"] if p["name"] == "market_data"][0]
    assert mkt_provider["status"] == "healthy"


def test_recent_closes_capped_at_30_and_healthy_partial_cache(tmp_path: Path) -> None:
    now = datetime.now(timezone.utc)
    hdfc = _make_series("HDFCBANK.NS", [float(100 + i) for i in range(45)], now)
    nifty = _make_series("^NSEI", [float(20000 + i) for i in range(45)], now)
    provider = FakeMarketProvider({"HDFCBANK.NS": hdfc, "^NSEI": nifty})
    svc = MarketService(
        provider,
        MarketDataCache(tmp_path, ttl_seconds=600),
        instruments=("HDFCBANK.NS", "ICICIBANK.NS", "^NSEI"),
    )

    snap = svc.get_instrument_snapshot("HDFCBANK.NS")
    assert len(snap.recent_closes) == 30
    assert snap.recent_closes[0] == 115.0
    assert snap.recent_closes[-1] == 144.0

    # 2 fresh cached, 0 stale, 1 uncached -> status must be "healthy" (not "stale")
    status, _, _, detail = svc.get_cache_status_summary()
    assert status == "healthy"
    assert "2/3 fresh" in detail
