"""Deterministic Python quantitative calculations for Stage 1."""

from __future__ import annotations

import math
from pydantic import BaseModel, Field

from backend.app.adapters.market.base import MarketBar


TRADING_DAYS_PER_YEAR = 252


class QuantMetrics(BaseModel):
    """Deterministic Python-computed market metrics."""

    symbol: str
    latest_close: float | None = None
    previous_close: float | None = None
    daily_return_pct: float | None = None
    cumulative_return_pct: float | None = None
    annualised_volatility_pct: float | None = None
    relative_performance_vs_benchmark_pct: float | None = None
    benchmark_symbol: str | None = None
    observation_count: int = 0
    aligned_observation_count: int = 0
    period_start_date: str | None = None
    period_end_date: str | None = None
    insufficient_history: bool = False
    formula_notes: list[str] = Field(default_factory=list)


def compute_daily_returns(closes: list[float]) -> list[float]:
    """Compute simple daily percentage returns from ordered positive closes."""
    returns: list[float] = []
    for prev, curr in zip(closes, closes[1:]):
        if prev > 0 and curr > 0 and math.isfinite(prev) and math.isfinite(curr):
            returns.append((curr - prev) / prev)
    return returns


def compute_quant_metrics(
    bars: list[MarketBar],
    *,
    symbol: str,
    benchmark_bars: list[MarketBar] | None = None,
    benchmark_symbol: str | None = "^NSEI",
) -> QuantMetrics:
    """Compute returns, annualised volatility, and relative performance vs benchmark."""
    valid_bars = [b for b in bars if b.close > 0 and math.isfinite(b.close)]
    n = len(valid_bars)
    if n == 0:
        return QuantMetrics(
            symbol=symbol,
            benchmark_symbol=benchmark_symbol,
            observation_count=0,
            insufficient_history=True,
            formula_notes=["No valid EOD observations available."],
        )

    closes = [b.close for b in valid_bars]
    latest_close = round(closes[-1], 4)
    previous_close = round(closes[-2], 4) if n >= 2 else None
    period_start = valid_bars[0].date
    period_end = valid_bars[-1].date

    notes = [
        "Daily return: (Close_t / Close_{t-1}) - 1",
        "Cumulative return: (Close_end / Close_start) - 1 over observed EOD bars",
        "Annualised volatility: sample std(daily returns, ddof=1) * sqrt(252)",
    ]

    if n < 2:
        return QuantMetrics(
            symbol=symbol,
            latest_close=latest_close,
            previous_close=previous_close,
            observation_count=n,
            period_start_date=period_start,
            period_end_date=period_end,
            insufficient_history=True,
            benchmark_symbol=benchmark_symbol,
            formula_notes=notes + ["Insufficient history (< 2 bars) for returns/volatility."],
        )

    daily_ret = round(((closes[-1] / closes[-2]) - 1.0) * 100.0, 4)
    cum_ret = round(((closes[-1] / closes[0]) - 1.0) * 100.0, 4)

    returns = compute_daily_returns(closes)
    ann_vol: float | None = None
    insufficient = n < 20
    if len(returns) >= 2:
        mean_r = sum(returns) / len(returns)
        var_r = sum((r - mean_r) ** 2 for r in returns) / (len(returns) - 1)
        ann_vol = round(math.sqrt(var_r) * math.sqrt(TRADING_DAYS_PER_YEAR) * 100.0, 4)
    else:
        insufficient = True

    rel_perf: float | None = None
    aligned_count = 0
    if benchmark_bars and symbol != benchmark_symbol:
        bench_map = {
            b.date: b.close
            for b in benchmark_bars
            if b.close > 0 and math.isfinite(b.close)
        }
        common_dates = [b.date for b in valid_bars if b.date in bench_map]
        aligned_count = len(common_dates)
        if aligned_count >= 2:
            stock_map = {b.date: b.close for b in valid_bars}
            s_start = stock_map[common_dates[0]]
            s_end = stock_map[common_dates[-1]]
            b_start = bench_map[common_dates[0]]
            b_end = bench_map[common_dates[-1]]
            stock_cum = (s_end / s_start) - 1.0
            bench_cum = (b_end / b_start) - 1.0
            rel_perf = round((stock_cum - bench_cum) * 100.0, 4)
            notes.append(
                f"Relative performance vs {benchmark_symbol}: "
                "stock cumulative return minus benchmark cumulative return over aligned dates."
            )
    elif symbol == benchmark_symbol:
        rel_perf = 0.0
        aligned_count = n

    if insufficient:
        notes.append("Limited sample (< 20 trading sessions); volatility is provisional.")

    return QuantMetrics(
        symbol=symbol,
        latest_close=latest_close,
        previous_close=previous_close,
        daily_return_pct=daily_ret,
        cumulative_return_pct=cum_ret,
        annualised_volatility_pct=ann_vol,
        relative_performance_vs_benchmark_pct=rel_perf,
        benchmark_symbol=benchmark_symbol,
        observation_count=n,
        aligned_observation_count=aligned_count,
        period_start_date=period_start,
        period_end_date=period_end,
        insufficient_history=insufficient,
        formula_notes=notes,
    )
