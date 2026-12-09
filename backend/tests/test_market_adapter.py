"""Unit tests for yfinance parsing, NaN/malformed handling, and provenance."""

from datetime import datetime, timezone
import math
import pandas as pd
import pytest

from backend.app.adapters.market.base import MarketProviderError
from backend.app.adapters.market.yfinance_adapter import parse_yfinance_history


def test_parse_valid_yfinance_history() -> None:
    idx = pd.to_datetime(["2026-12-07", "2026-12-08"])
    df = pd.DataFrame(
        {
            "Open": [1700.0, 1710.0],
            "High": [1720.0, 1730.0],
            "Low": [1695.0, 1705.0],
            "Close": [1712.5, 1725.0],
            "Volume": [1000000, 1200000],
        },
        index=idx,
    )
    now = datetime(2026, 12, 8, 12, 0, tzinfo=timezone.utc)  # 17:30 IST (after close)
    series = parse_yfinance_history(df, symbol="HDFCBANK.NS", currency="INR", now_utc=now)

    assert series.provider == "yfinance"
    assert series.symbol == "HDFCBANK.NS"
    assert series.currency == "INR"
    assert series.interval == "1d_eod"
    assert series.is_eod is True
    assert series.is_fixture is False
    assert series.observed_market_date == "2026-12-08"
    assert len(series.bars) == 2
    assert series.bars[-1].close == 1725.0


def test_parse_empty_dataframe_raises() -> None:
    with pytest.raises(MarketProviderError, match="Empty history"):
        parse_yfinance_history(pd.DataFrame(), symbol="HDFCBANK.NS")


def test_parse_malformed_missing_close_raises() -> None:
    idx = pd.to_datetime(["2026-12-08"])
    df = pd.DataFrame({"Open": [100.0]}, index=idx)
    with pytest.raises(MarketProviderError, match="missing Close"):
        parse_yfinance_history(df, symbol="HDFCBANK.NS")


def test_parse_filters_nan_and_invalid_closes() -> None:
    idx = pd.to_datetime(["2026-12-04", "2026-12-07", "2026-12-08", "2026-12-09"])
    df = pd.DataFrame(
        {
            "Close": [1700.0, float("nan"), -5.0, 1720.0],
            "Volume": [100, 200, 300, 400],
        },
        index=idx,
    )
    now = datetime(2026, 12, 9, 12, 0, tzinfo=timezone.utc)  # 17:30 IST
    series = parse_yfinance_history(df, symbol="HDFCBANK.NS", now_utc=now)
    assert [b.date for b in series.bars] == ["2026-12-04", "2026-12-09"]
    assert all(math.isfinite(b.close) for b in series.bars)


def test_parse_drops_incomplete_intraday_candle_before_nse_close() -> None:
    idx = pd.to_datetime(["2026-12-08", "2026-12-09"])
    df = pd.DataFrame({"Close": [1710.0, 1730.0]}, index=idx)
    # 06:00 UTC = 11:30 IST (market open, incomplete candle on Wednesday)
    now = datetime(2026, 12, 9, 6, 0, tzinfo=timezone.utc)
    series = parse_yfinance_history(df, symbol="HDFCBANK.NS", now_utc=now)
    assert series.observed_market_date == "2026-12-08"
    assert len(series.bars) == 1
