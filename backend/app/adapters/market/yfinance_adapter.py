"""Yahoo Finance market data adapter using yfinance."""

from __future__ import annotations

from datetime import datetime, time, timezone
import math
from zoneinfo import ZoneInfo
import yfinance as yf

from backend.app.adapters.market.base import (
    MarketBar,
    MarketDataProvider,
    MarketProviderError,
    MarketSeries,
)

IST = ZoneInfo("Asia/Kolkata")
NSE_CLOSE_CUTOFF = time(15, 35)

INSTRUMENT_NAMES: dict[str, str] = {
    "HDFCBANK.NS": "HDFC Bank Ltd",
    "ICICIBANK.NS": "ICICI Bank Ltd",
    "SBIN.NS": "State Bank of India",
    "RELIANCE.NS": "Reliance Industries Ltd",
    "INFY.NS": "Infosys Ltd",
    "TCS.NS": "Tata Consultancy Services Ltd",
    "LT.NS": "Larsen & Toubro Ltd",
    "ITC.NS": "ITC Ltd",
    "^NSEI": "NIFTY 50 Index",
    "^CNX100": "NIFTY 100 Index",
    "^NSEBANK": "NIFTY Bank Index",
}

INSTRUMENT_SECTORS: dict[str, str] = {
    "HDFCBANK.NS": "Financials",
    "ICICIBANK.NS": "Financials",
    "SBIN.NS": "Financials",
    "RELIANCE.NS": "Energy & Telecom",
    "INFY.NS": "Information Technology",
    "TCS.NS": "Information Technology",
    "LT.NS": "Industrials",
    "ITC.NS": "Consumer Staples",
}


def _safe_float(val: object) -> float | None:
    if val is None:
        return None
    try:
        num = float(val)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(num):
        return None
    return num


def parse_yfinance_history(
    df: object,
    *,
    symbol: str,
    currency: str = "INR",
    name: str | None = None,
    now_utc: datetime | None = None,
) -> MarketSeries:
    """Parse a yfinance history DataFrame into a validated MarketSeries of completed EOD bars."""
    if df is None or not hasattr(df, "empty") or df.empty:
        raise MarketProviderError(f"Empty history returned by yfinance for {symbol}")

    if "Close" not in df.columns:
        raise MarketProviderError(f"Malformed history missing Close column for {symbol}")

    now = now_utc or datetime.now(timezone.utc)
    now_ist = now.astimezone(IST)
    today_ist_str = now_ist.date().isoformat()
    drop_today_incomplete = now_ist.weekday() < 5 and now_ist.time() < NSE_CLOSE_CUTOFF

    bars: list[MarketBar] = []
    for idx, row in df.iterrows():
        try:
            date_str = idx.strftime("%Y-%m-%d")
        except Exception as exc:
            raise MarketProviderError(f"Malformed date index for {symbol}: {exc}") from exc

        if drop_today_incomplete and date_str == today_ist_str:
            continue

        close_val = _safe_float(row.get("Close"))
        if close_val is None or close_val <= 0:
            continue

        bars.append(
            MarketBar(
                date=date_str,
                open=_safe_float(row.get("Open")),
                high=_safe_float(row.get("High")),
                low=_safe_float(row.get("Low")),
                close=round(close_val, 4),
                volume=_safe_float(row.get("Volume")),
            )
        )

    bars.sort(key=lambda b: b.date)
    if not bars:
        raise MarketProviderError(
            f"No valid completed EOD close prices available for {symbol}"
        )

    return MarketSeries(
        provider="yfinance",
        symbol=symbol,
        name=name or INSTRUMENT_NAMES.get(symbol, symbol),
        currency=currency,
        interval="1d_eod",
        is_eod=True,
        retrieved_at_utc=now.isoformat(),
        observed_market_date=bars[-1].date,
        cache_status="miss",
        freshness_status="fresh",
        cache_timestamp_utc=now.isoformat(),
        is_fixture=False,
        fixture_label=None,
        bars=bars,
        error=None,
    )


class YFinanceMarketDataProvider:
    """Yahoo Finance implementation of MarketDataProvider."""

    provider_name = "yfinance"

    def fetch_daily_history(self, symbol: str, period: str = "2y") -> MarketSeries:
        try:
            ticker = yf.Ticker(symbol)
            df = ticker.history(period=period, interval="1d", auto_adjust=False)
            currency = "INR"
            name = INSTRUMENT_NAMES.get(symbol, symbol)
            try:
                fast_info = getattr(ticker, "fast_info", None)
                if fast_info and getattr(fast_info, "currency", None):
                    currency = str(fast_info.currency)
            except Exception:
                pass
            return parse_yfinance_history(
                df,
                symbol=symbol,
                currency=currency,
                name=name,
            )
        except MarketProviderError:
            raise
        except Exception as exc:
            raise MarketProviderError(f"yfinance request failed for {symbol}: {exc}") from exc
