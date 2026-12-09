"""Deterministic Python 20-trading-session probabilistic forecast engine (Stage 3)."""

from __future__ import annotations

import math
from typing import Literal
from pydantic import BaseModel, Field

from backend.app.adapters.market.base import MarketBar

FORECAST_HORIZON_SESSIONS = 20
BASELINE_PROBABILITY = 0.50
PRIOR_STRENGTH = 10.0
MIN_CALIBRATED_WINDOWS = 12  # ~1 year of non-overlapping 20-session windows


class ForecastResult(BaseModel):
    """Python-owned probabilistic forecast (never set or mutated by LLMs)."""

    symbol: str
    benchmark_symbol: str = "^NSEI"
    horizon_sessions: int = FORECAST_HORIZON_SESSIONS
    status: Literal["calibrated", "provisional", "unavailable"]
    probability: float | None = None
    probability_pct: float | None = None
    label: str
    target_definition: str = (
        "Stock forward 20-trading-session total return exceeding NIFTY 50 (^NSEI) "
        "forward 20-trading-session total return."
    )
    non_overlapping_sample_count: int = 0
    empirical_beat_rate: float | None = None
    baseline_probability: float = BASELINE_PROBABILITY
    brier_score: float | None = None
    baseline_brier_score: float | None = None
    model_notes: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    python_owned: bool = True


def _clamp(val: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, val))


def compute_forecast(
    stock_bars: list[MarketBar],
    benchmark_bars: list[MarketBar] | None,
    *,
    symbol: str,
    benchmark_symbol: str = "^NSEI",
) -> ForecastResult:
    """Compute a regularised, non-overlapping 20-session beat-NIFTY probability."""
    if symbol == benchmark_symbol:
        return ForecastResult(
            symbol=symbol,
            benchmark_symbol=benchmark_symbol,
            status="unavailable",
            label=f"N/A — {symbol} is the benchmark index itself.",
            limitations=[
                "Benchmark index cannot be forecast against itself."
            ],
        )

    if not stock_bars or not benchmark_bars:
        return ForecastResult(
            symbol=symbol,
            benchmark_symbol=benchmark_symbol,
            status="unavailable",
            label="Forecast unavailable — missing stock or NIFTY 50 EOD history.",
            limitations=[
                "Insufficient or unavailable historical EOD data for stock or ^NSEI."
            ],
        )

    bench_map = {
        b.date: b.close
        for b in benchmark_bars
        if b.close > 0 and math.isfinite(b.close)
    }
    aligned: list[tuple[str, float, float]] = [
        (b.date, b.close, bench_map[b.date])
        for b in stock_bars
        if b.date in bench_map and b.close > 0 and math.isfinite(b.close)
    ]

    if len(aligned) <= FORECAST_HORIZON_SESSIONS:
        return ForecastResult(
            symbol=symbol,
            benchmark_symbol=benchmark_symbol,
            status="unavailable",
            non_overlapping_sample_count=0,
            label=(
                f"Forecast unavailable — need > {FORECAST_HORIZON_SESSIONS} aligned EOD "
                f"sessions (have {len(aligned)})."
            ),
            limitations=[
                f"Only {len(aligned)} aligned sessions available; minimum {FORECAST_HORIZON_SESSIONS + 1} required for 1 forward window."
            ],
        )

    # Non-overlapping 20-trading-session forward windows
    outcomes: list[int] = []
    window_features: list[float] = []
    idx = 0
    while idx + FORECAST_HORIZON_SESSIONS < len(aligned):
        _, s_start, b_start = aligned[idx]
        _, s_end, b_end = aligned[idx + FORECAST_HORIZON_SESSIONS]
        s_fwd = (s_end / s_start) - 1.0
        b_fwd = (b_end / b_start) - 1.0
        outcomes.append(1 if s_fwd > b_fwd else 0)

        if idx >= FORECAST_HORIZON_SESSIONS:
            _, s_prev, b_prev = aligned[idx - FORECAST_HORIZON_SESSIONS]
            rel_mom = ((s_start / s_prev) - 1.0) - ((b_start / b_prev) - 1.0)
        else:
            rel_mom = 0.0
        window_features.append(rel_mom)
        idx += FORECAST_HORIZON_SESSIONS

    n_windows = len(outcomes)
    wins = sum(outcomes)
    empirical_rate = wins / n_windows
    shrunk_rate = (wins + PRIOR_STRENGTH * BASELINE_PROBABILITY) / (
        n_windows + PRIOR_STRENGTH
    )

    # Latest trailing 20-session relative momentum tilt (bounded & regularised)
    _, s_now, b_now = aligned[-1]
    _, s_lag, b_lag = aligned[-1 - FORECAST_HORIZON_SESSIONS]
    latest_rel_mom = ((s_now / s_lag) - 1.0) - ((b_now / b_lag) - 1.0)
    mom_tilt = math.tanh(latest_rel_mom * 3.0) * 0.12

    prob = round(_clamp(shrunk_rate + mom_tilt, 0.15, 0.85), 4)
    prob_pct = round(prob * 100.0, 1)

    # Chronological expanding out-of-sample Brier score over non-overlapping windows
    brier: float | None = None
    base_brier: float | None = None
    if n_windows >= 5:
        sq_errors: list[float] = []
        base_errors: list[float] = []
        for k in range(1, n_windows):
            prior_wins = sum(outcomes[:k])
            prior_shrunk = (prior_wins + PRIOR_STRENGTH * BASELINE_PROBABILITY) / (
                k + PRIOR_STRENGTH
            )
            p_k = _clamp(
                prior_shrunk + math.tanh(window_features[k] * 3.0) * 0.12,
                0.15,
                0.85,
            )
            y_k = float(outcomes[k])
            sq_errors.append((p_k - y_k) ** 2)
            base_errors.append((BASELINE_PROBABILITY - y_k) ** 2)
        brier = round(sum(sq_errors) / len(sq_errors), 4)
        base_brier = round(sum(base_errors) / len(base_errors), 4)

    status: Literal["calibrated", "provisional"] = (
        "calibrated" if n_windows >= MIN_CALIBRATED_WINDOWS else "provisional"
    )
    limitations = [
        f"Non-overlapping 20-session sample count is {n_windows} (overlapping windows are excluded to avoid inflated confidence).",
        "Historical EOD close-to-close return model only; does not incorporate intraday liquidity or unscheduled shocks.",
        "Educational research prototype only — not investment advice.",
    ]
    if status == "provisional":
        limitations.insert(
            0,
            f"Provisional estimate: only {n_windows} non-overlapping 20-session windows available "
            f"(target >= {MIN_CALIBRATED_WINDOWS} for calibrated status).",
        )

    return ForecastResult(
        symbol=symbol,
        benchmark_symbol=benchmark_symbol,
        horizon_sessions=FORECAST_HORIZON_SESSIONS,
        status=status,
        probability=prob,
        probability_pct=prob_pct,
        label=f"{prob_pct:.1f}% probability to beat NIFTY 50 over 4 weeks (20 trading sessions)",
        non_overlapping_sample_count=n_windows,
        empirical_beat_rate=round(empirical_rate, 4),
        baseline_probability=BASELINE_PROBABILITY,
        brier_score=brier,
        baseline_brier_score=base_brier,
        model_notes=[
            f"Shrunk empirical beat rate ({wins}/{n_windows} wins, prior_strength={PRIOR_STRENGTH} at 50% baseline) = {shrunk_rate:.4f}.",
            f"Trailing 20-session relative momentum vs {benchmark_symbol} = {latest_rel_mom * 100:.2f}% (bounded tilt = {mom_tilt * 100:+.2f}%).",
            "Computed deterministically in Python; LLMs cannot alter forecast probabilities.",
        ],
        limitations=limitations,
    )
