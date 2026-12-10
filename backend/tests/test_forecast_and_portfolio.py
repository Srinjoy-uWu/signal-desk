"""Deterministic Stage 3 tests for 20-session Forecast and Paper Portfolio Risk Engine.

Note: Synthetic price bars used below are TEST FIXTURES ONLY (not live market data).
"""

from datetime import date, timedelta
from fastapi.testclient import TestClient
import pytest

from backend.app.adapters.market.base import MarketBar
from backend.app.api.analysis import get_debate_orchestrator
from backend.app.main import create_app
from backend.app.services.agents import DebateCache, DebateOrchestrator
from backend.app.services.forecast import compute_forecast
from backend.app.services.market_service import InstrumentSnapshot, MarketService, get_market_service
from backend.app.services.portfolio import (
    PortfolioConstraints,
    build_paper_portfolio,
    check_constraints,
    validate_and_repair_allocation,
)
from backend.app.services.quant import QuantMetrics
from backend.app.core.cache import MarketDataCache


def _fixture_bars(n_days: int, daily_growth: float, start_price: float = 100.0) -> list[MarketBar]:
    """Generate deterministic synthetic EOD bars (TEST FIXTURE / NOT LIVE)."""
    bars: list[MarketBar] = []
    price = start_price
    d = date(2025, 1, 1)
    for _ in range(n_days):
        bars.append(MarketBar(date=d.isoformat(), close=round(price, 4)))
        price *= 1.0 + daily_growth
        d += timedelta(days=1)
    return bars


def _fixture_snapshot(symbol: str, sector_vol: float, close: float = 500.0) -> InstrumentSnapshot:
    return InstrumentSnapshot(
        provider="test_fixture",
        symbol=symbol,
        name=symbol,
        currency="INR",
        interval="1d_eod",
        is_eod=True,
        retrieved_at_utc="2026-12-09T12:00:00+00:00",
        observed_market_date="2026-12-09",
        cache_status="miss",
        freshness_status="fixture",
        cache_timestamp_utc=None,
        is_fixture=True,
        fixture_label="FIXTURE / NOT LIVE",
        error=None,
        metrics=QuantMetrics(
            symbol=symbol,
            latest_close=close,
            annualised_volatility_pct=sector_vol,
            observation_count=250,
        ),
        bars=_fixture_bars(250, 0.0005, start_price=close * 0.9),
    )


def test_forecast_exact_horizon_benchmark_and_non_overlapping_count() -> None:
    # 101 bars -> indices 0..100 -> 5 non-overlapping 20-session windows: [0->20, 20->40, 40->60, 60->80, 80->100]
    stock = _fixture_bars(101, daily_growth=0.002, start_price=100.0)
    bench = _fixture_bars(101, daily_growth=0.001, start_price=1000.0)

    res = compute_forecast(stock, bench, symbol="HDFCBANK.NS", benchmark_symbol="^NSEI")
    assert res.horizon_sessions == 20
    assert res.benchmark_symbol == "^NSEI"
    assert res.non_overlapping_sample_count == 5
    assert "probability to beat NIFTY 50 over 4 weeks (20 trading sessions)" in res.label
    assert res.brier_score is not None
    assert res.baseline_brier_score is not None
    assert res.python_owned is True


def test_forecast_short_history_is_provisional_with_limitations() -> None:
    stock = _fixture_bars(45, daily_growth=0.001)
    bench = _fixture_bars(45, daily_growth=0.0005)

    res = compute_forecast(stock, bench, symbol="HDFCBANK.NS")
    assert res.non_overlapping_sample_count == 2
    assert res.status == "provisional"
    assert any("provisional" in lim.lower() for lim in res.limitations)


def test_forecast_is_python_owned_and_unaffected_by_llm_output(tmp_path) -> None:
    class StubMarketProvider:
        provider_name = "test_fixture"

        def fetch_daily_history(self, symbol: str, period: str = "2y"):
            from backend.app.adapters.market.base import MarketSeries

            bars = _fixture_bars(260, 0.0015 if symbol != "^NSEI" else 0.001)
            return MarketSeries(
                provider="test_fixture",
                symbol=symbol,
                name=symbol,
                currency="INR",
                interval="1d_eod",
                is_eod=True,
                retrieved_at_utc="2026-12-09T12:00:00+00:00",
                observed_market_date=bars[-1].date,
                is_fixture=True,
                fixture_label="FIXTURE / NOT LIVE",
                bars=bars,
            )

    class UnconfiguredLLM:
        provider_name = "mock"
        is_configured = False
        selected_model_id = None

        def discover_model(self) -> str:
            return ""

        async def generate_structured(self, **kwargs):
            raise AssertionError("Should not run")

    svc = MarketService(StubMarketProvider(), MarketDataCache(tmp_path / "mcache"))
    orch = DebateOrchestrator(UnconfiguredLLM(), DebateCache(tmp_path / "dcache"))
    app = create_app()
    app.dependency_overrides[get_market_service] = lambda: svc
    app.dependency_overrides[get_debate_orchestrator] = lambda: orch
    client = TestClient(app)

    res = client.get("/api/company/HDFCBANK.NS/analysis")
    assert res.status_code == 200
    body = res.json()
    assert body["forecast"]["python_owned"] is True
    assert body["forecast"]["status"] == "calibrated"
    assert body["forecast"]["non_overlapping_sample_count"] == 12
    assert body["forecast"]["probability"] is not None


def test_financials_bucket_aggregation_and_constraints() -> None:
    snaps = [
        _fixture_snapshot("HDFCBANK.NS", sector_vol=15.0),
        _fixture_snapshot("ICICIBANK.NS", sector_vol=15.0),
        _fixture_snapshot("SBIN.NS", sector_vol=15.0),
        _fixture_snapshot("RELIANCE.NS", sector_vol=25.0),
        _fixture_snapshot("INFY.NS", sector_vol=25.0),
    ]
    constraints = PortfolioConstraints(
        max_single_position_weight=0.25,
        max_sector_weight=0.35,
        min_cash_weight=0.15,
        max_stress_loss_pct=0.20,  # high limit here so we test sector/position caps first
    )
    portfolio = build_paper_portfolio(snaps, constraints=constraints)

    assert portfolio.paper_only is True
    assert portfolio.constraints_valid is True
    assert portfolio.cash_weight >= 0.15 - 1e-4

    fin = next(s for s in portfolio.sector_exposures if s.sector == "Financials")
    assert set(fin.symbols) == {"HDFCBANK.NS", "ICICIBANK.NS", "SBIN.NS"}
    assert fin.weight <= 0.35 + 1e-4
    assert fin.within_limit is True
    assert all(h.weight <= 0.25 + 1e-4 for h in portfolio.holdings)


def test_expanded_financials_tickers_aggregate_under_35_pct_cap() -> None:
    snaps = [
        _fixture_snapshot("HDFCBANK.NS", sector_vol=15.0),
        _fixture_snapshot("BAJFINANCE.NS", sector_vol=15.0),
        _fixture_snapshot("AXISBANK.NS", sector_vol=15.0),
        _fixture_snapshot("SUNPHARMA.NS", sector_vol=22.0),
        _fixture_snapshot("MARUTI.NS", sector_vol=22.0),
    ]
    constraints = PortfolioConstraints(
        max_single_position_weight=0.25,
        max_sector_weight=0.35,
        min_cash_weight=0.15,
        max_stress_loss_pct=0.20,
    )
    portfolio = build_paper_portfolio(snaps, constraints=constraints)
    assert portfolio.constraints_valid is True
    fin = next(s for s in portfolio.sector_exposures if s.sector == "Financials")
    assert set(fin.symbols) == {"HDFCBANK.NS", "BAJFINANCE.NS", "AXISBANK.NS"}
    assert fin.weight <= 0.35 + 1e-4


def test_stress_breach_forces_cash_scaling_and_records_audit() -> None:
    # 85% equity with -10%/-15% shock will exceed max_stress_loss_pct=0.05 (5%)
    snaps = [
        _fixture_snapshot("HDFCBANK.NS", sector_vol=18.0),
        _fixture_snapshot("ICICIBANK.NS", sector_vol=19.0),
        _fixture_snapshot("RELIANCE.NS", sector_vol=20.0),
        _fixture_snapshot("INFY.NS", sector_vol=20.0),
        _fixture_snapshot("TCS.NS", sector_vol=18.0),
    ]
    constraints = PortfolioConstraints(
        max_single_position_weight=0.25,
        max_sector_weight=0.35,
        min_cash_weight=0.15,
        max_stress_loss_pct=0.05,  # strict 5% stress limit triggers forced cash scaling
    )
    portfolio = build_paper_portfolio(snaps, constraints=constraints)

    assert portfolio.constraints_valid is True
    assert portfolio.stress_audit.triggered is True
    assert portfolio.stress_audit.pre_stress_loss > 0.05
    assert portfolio.stress_audit.post_stress_loss <= 0.05 + 1e-4
    assert portfolio.stress_audit.post_stress_cash_weight > portfolio.stress_audit.pre_stress_cash_weight
    assert sum(portfolio.stress_audit.post_stress_weights.values()) < sum(
        portfolio.stress_audit.pre_stress_weights.values()
    )


def test_validate_and_repair_allocation_preserves_limits_on_rerun() -> None:
    raw = {
        "HDFCBANK.NS": 0.40,
        "ICICIBANK.NS": 0.30,
        "SBIN.NS": 0.20,
        "RELIANCE.NS": 0.20,
    }
    constraints = PortfolioConstraints(
        max_single_position_weight=0.25,
        max_sector_weight=0.35,
        min_cash_weight=0.15,
        max_stress_loss_pct=0.08,
    )
    repaired, cash, repairs = validate_and_repair_allocation(raw, constraints)
    assert len(repairs) >= 2
    assert check_constraints(repaired, cash, constraints) == []
    assert repaired["HDFCBANK.NS"] + repaired["ICICIBANK.NS"] + repaired["SBIN.NS"] <= 0.35 + 1e-4
    assert cash >= 0.15 - 1e-4


def test_portfolio_simulate_endpoint_enforces_custom_limits(tmp_path) -> None:
    class StubMarketProvider:
        provider_name = "test_fixture"

        def fetch_daily_history(self, symbol: str, period: str = "2y"):
            from backend.app.adapters.market.base import MarketSeries

            bars = _fixture_bars(60, 0.001, start_price=400.0)
            # Add slight oscillation so volatility > 0
            for idx, b in enumerate(bars):
                b.close = round(b.close * (1.0 + (0.012 if idx % 2 == 0 else -0.008)), 4)
            return MarketSeries(
                provider="test_fixture",
                symbol=symbol,
                name=symbol,
                currency="INR",
                interval="1d_eod",
                is_eod=True,
                retrieved_at_utc="2026-12-09T12:00:00+00:00",
                observed_market_date=bars[-1].date,
                is_fixture=True,
                fixture_label="FIXTURE / NOT LIVE",
                bars=bars,
            )

    svc = MarketService(StubMarketProvider(), MarketDataCache(tmp_path / "mcache"))
    app = create_app()
    app.dependency_overrides[get_market_service] = lambda: svc
    client = TestClient(app)

    res = client.post(
        "/api/portfolio/simulate",
        json={
            "symbols": ["HDFCBANK.NS", "ICICIBANK.NS", "SBIN.NS", "TCS.NS"],
            "paper_capital_inr": 250000.0,
            "max_single_position_weight": 0.25,
            "max_sector_weight": 0.35,
            "min_cash_weight": 0.15,
            "max_stress_loss_pct": 0.05,
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["paper_only"] is True
    assert body["paper_capital_inr"] == 250000.0
    assert body["constraints_valid"] is True
    assert body["stress_audit"]["triggered"] is True
    assert body["stress_audit"]["post_stress_loss"] <= 0.05 + 1e-4
    fin = next(s for s in body["sector_exposures"] if s["sector"] == "Financials")
    assert fin["weight"] <= 0.35 + 1e-4
    assert sum(h["paper_value_inr"] for h in body["holdings"]) + body["cash_value_inr"] == pytest.approx(250000.0, abs=5.0)

    # Unsupported symbol -> HTTP 400
    bad_sym = client.post(
        "/api/portfolio/simulate",
        json={"symbols": ["INVALID.NS"]},
    )
    assert bad_sym.status_code == 400

    # Empty symbols or out-of-range constraint -> HTTP 422
    bad_empty = client.post("/api/portfolio/simulate", json={"symbols": []})
    assert bad_empty.status_code == 422
    bad_limit = client.post(
        "/api/portfolio/simulate",
        json={"symbols": ["HDFCBANK.NS"], "max_sector_weight": 0.95},
    )
    assert bad_limit.status_code == 422
