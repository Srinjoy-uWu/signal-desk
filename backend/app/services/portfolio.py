"""Deterministic Python risk-managed paper portfolio engine (Stage 3)."""

from __future__ import annotations

from datetime import datetime, timezone
import math
from typing import Literal
from pydantic import BaseModel, Field

from backend.app.services.market_service import InstrumentSnapshot


SECTOR_MAP: dict[str, str] = {
    "HDFCBANK.NS": "Financials",
    "ICICIBANK.NS": "Financials",
    "SBIN.NS": "Financials",
    "BAJFINANCE.NS": "Financials",
    "AXISBANK.NS": "Financials",
    "RELIANCE.NS": "Energy & Telecom",
    "BHARTIARTL.NS": "Energy & Telecom",
    "INFY.NS": "Information Technology",
    "TCS.NS": "Information Technology",
    "HCLTECH.NS": "Information Technology",
    "LT.NS": "Industrials",
    "ITC.NS": "Consumer Staples",
    "HINDUNILVR.NS": "Consumer Staples",
    "SUNPHARMA.NS": "Healthcare & Pharma",
    "MARUTI.NS": "Automobiles",
}


class PortfolioConstraints(BaseModel):
    """Hard risk constraints enforced deterministically by Python."""

    max_single_position_weight: float = 0.25
    max_sector_weight: float = 0.35
    min_cash_weight: float = 0.15
    max_stress_loss_pct: float = 0.08


class PaperHolding(BaseModel):
    """Single paper-portfolio position."""

    symbol: str
    name: str
    sector: str
    weight: float
    paper_value_inr: float = 0.0
    annualised_volatility_pct: float | None = None
    latest_close: float | None = None
    observed_market_date: str | None = None
    freshness_status: str = "fresh"


class SectorExposure(BaseModel):
    """Aggregated sector exposure."""

    sector: str
    weight: float
    limit: float
    within_limit: bool
    symbols: list[str] = Field(default_factory=list)


class StressScenarioResult(BaseModel):
    """Result of one deterministic stress test."""

    name: str
    description: str
    estimated_loss_pct: float
    breaches_limit: bool


class StressScalingAudit(BaseModel):
    """Audit record of pre/post forced cash scaling when stress breaches limit."""

    triggered: bool
    scenario_name: str
    pre_stress_weights: dict[str, float] = Field(default_factory=dict)
    post_stress_weights: dict[str, float] = Field(default_factory=dict)
    pre_stress_cash_weight: float
    post_stress_cash_weight: float
    pre_stress_loss: float
    post_stress_loss: float
    notes: list[str] = Field(default_factory=list)


class PaperPortfolioResponse(BaseModel):
    """Complete Stage 3 paper portfolio response."""

    paper_only: bool = True
    disclaimer: str = (
        "Paper trading only — simulated research allocation. No brokerage integration, "
        "no credentials, and no real-money orders."
    )
    status: Literal["ready", "partial_data", "cash_only_unavailable"]
    sizing_method: str = "inverse_volatility_constrained"
    paper_capital_inr: float = 100000.0
    holdings: list[PaperHolding] = Field(default_factory=list)
    cash_weight: float
    cash_value_inr: float = 0.0
    sector_exposures: list[SectorExposure] = Field(default_factory=list)
    constraints: PortfolioConstraints
    constraints_valid: bool
    constraint_violations: list[str] = Field(default_factory=list)
    stress_scenarios: list[StressScenarioResult] = Field(default_factory=list)
    stress_audit: StressScalingAudit
    unavailable_symbols: list[str] = Field(default_factory=list)
    generated_at_utc: str


def _round_weights(weights: dict[str, float]) -> dict[str, float]:
    return {k: round(v, 4) for k, v in weights.items() if v > 0.0}


def validate_and_repair_allocation(
    raw_weights: dict[str, float],
    constraints: PortfolioConstraints,
    *,
    sector_map: dict[str, str] | None = None,
) -> tuple[dict[str, float], float, list[str]]:
    """Enforce single-name, sector (Financials), and min-cash limits deterministically."""
    smap = sector_map or SECTOR_MAP
    repairs: list[str] = []

    weights = {sym: max(0.0, float(w)) for sym, w in raw_weights.items()}

    # 1. Single-name cap
    for sym in list(weights):
        if weights[sym] > constraints.max_single_position_weight + 1e-9:
            repairs.append(
                f"Capped {sym} from {weights[sym]:.4f} to {constraints.max_single_position_weight:.4f}."
            )
            weights[sym] = constraints.max_single_position_weight

    # 2. Sector cap (HDFCBANK.NS + ICICIBANK.NS + SBIN.NS -> Financials)
    by_sector: dict[str, list[str]] = {}
    for sym in weights:
        sec = smap.get(sym, "Other")
        by_sector.setdefault(sec, []).append(sym)

    for sec, syms in by_sector.items():
        sec_sum = sum(weights[s] for s in syms)
        if sec_sum > constraints.max_sector_weight + 1e-9:
            scale = constraints.max_sector_weight / sec_sum
            for s in syms:
                weights[s] *= scale
            repairs.append(
                f"Scaled {sec} sector from {sec_sum:.4f} to {constraints.max_sector_weight:.4f}."
            )

    # 3. Minimum cash reserve
    max_equity = max(0.0, 1.0 - constraints.min_cash_weight)
    total_equity = sum(weights.values())
    if total_equity > max_equity + 1e-9:
        scale = max_equity / total_equity
        for s in weights:
            weights[s] *= scale
        repairs.append(
            f"Scaled total equity from {total_equity:.4f} to {max_equity:.4f} "
            f"to preserve min cash {constraints.min_cash_weight:.4f}."
        )

    cleaned = {s: round(w, 6) for s, w in weights.items() if w > 1e-6}
    cash = round(max(0.0, 1.0 - sum(cleaned.values())), 6)
    return cleaned, cash, repairs


def check_constraints(
    weights: dict[str, float],
    cash_weight: float,
    constraints: PortfolioConstraints,
    *,
    sector_map: dict[str, str] | None = None,
) -> list[str]:
    """Return a list of any remaining constraint violations."""
    smap = sector_map or SECTOR_MAP
    violations: list[str] = []

    for sym, w in weights.items():
        if w > constraints.max_single_position_weight + 1e-4:
            violations.append(
                f"{sym} weight {w:.4f} exceeds max_single_position_weight {constraints.max_single_position_weight:.4f}"
            )

    sector_totals: dict[str, float] = {}
    for sym, w in weights.items():
        sec = smap.get(sym, "Other")
        sector_totals[sec] = sector_totals.get(sec, 0.0) + w
    for sec, tot in sector_totals.items():
        if tot > constraints.max_sector_weight + 1e-4:
            violations.append(
                f"{sec} sector weight {tot:.4f} exceeds max_sector_weight {constraints.max_sector_weight:.4f}"
            )

    if cash_weight < constraints.min_cash_weight - 1e-4:
        violations.append(
            f"Cash weight {cash_weight:.4f} below min_cash_weight {constraints.min_cash_weight:.4f}"
        )

    total = sum(weights.values()) + cash_weight
    if abs(total - 1.0) > 1e-3:
        violations.append(f"Total portfolio weight {total:.4f} != 1.0")

    return violations


def evaluate_stress_scenarios(
    weights: dict[str, float],
    constraints: PortfolioConstraints,
    *,
    sector_map: dict[str, str] | None = None,
) -> tuple[list[StressScenarioResult], str, float]:
    """Compute portfolio loss under defined deterministic stress scenarios."""
    smap = sector_map or SECTOR_MAP

    scenarios = [
        (
            "Broad Market -10% Shock",
            "Uniform -10% equity drawdown across all holdings (cash unaffected).",
            {sym: 0.10 for sym in weights},
        ),
        (
            "Financials -15% / Market -7% Shock",
            "Severe -15% shock to Financials bucket and -7% shock to non-Financials.",
            {
                sym: (0.15 if smap.get(sym, "Other") == "Financials" else 0.07)
                for sym in weights
            },
        ),
    ]

    results: list[StressScenarioResult] = []
    worst_name = scenarios[0][0]
    worst_loss = 0.0

    for name, desc, shocks in scenarios:
        loss = sum(weights[sym] * shocks[sym] for sym in weights)
        loss_r = round(loss, 6)
        results.append(
            StressScenarioResult(
                name=name,
                description=desc,
                estimated_loss_pct=round(loss_r * 100.0, 2),
                breaches_limit=loss_r > constraints.max_stress_loss_pct + 1e-9,
            )
        )
        if loss_r >= worst_loss:
            worst_loss = loss_r
            worst_name = name

    return results, worst_name, worst_loss


def build_paper_portfolio(
    snapshots: list[InstrumentSnapshot],
    constraints: PortfolioConstraints | None = None,
    *,
    paper_capital_inr: float = 100000.0,
    sector_map: dict[str, str] | None = None,
) -> PaperPortfolioResponse:
    """Build a risk-managed paper portfolio from available real EOD snapshots."""
    cfg = constraints or PortfolioConstraints()
    smap = sector_map or SECTOR_MAP

    usable: list[InstrumentSnapshot] = []
    unavailable: list[str] = []
    for snap in snapshots:
        vol = snap.metrics.annualised_volatility_pct
        if (
            snap.freshness_status != "unavailable"
            and snap.metrics.latest_close is not None
            and vol is not None
            and vol > 0.0
        ):
            usable.append(snap)
        else:
            unavailable.append(snap.symbol)

    now_utc = datetime.now(timezone.utc).isoformat()
    if not usable:
        empty_audit = StressScalingAudit(
            triggered=False,
            scenario_name="N/A",
            pre_stress_weights={},
            post_stress_weights={},
            pre_stress_cash_weight=1.0,
            post_stress_cash_weight=1.0,
            pre_stress_loss=0.0,
            post_stress_loss=0.0,
            notes=["No valid market snapshots available; holding 100% paper CASH."],
        )
        return PaperPortfolioResponse(
            status="cash_only_unavailable",
            paper_capital_inr=round(paper_capital_inr, 2),
            holdings=[],
            cash_weight=1.0,
            cash_value_inr=round(paper_capital_inr, 2),
            sector_exposures=[],
            constraints=cfg,
            constraints_valid=True,
            stress_scenarios=[],
            stress_audit=empty_audit,
            unavailable_symbols=unavailable,
            generated_at_utc=now_utc,
        )

    # Initial inverse-volatility sizing scaled to (1 - min_cash_weight)
    inv_vols = {s.symbol: 1.0 / max(s.metrics.annualised_volatility_pct or 1.0, 1.0) for s in usable}
    total_inv = sum(inv_vols.values())
    target_equity = max(0.0, 1.0 - cfg.min_cash_weight)
    raw_weights = {sym: (iv / total_inv) * target_equity for sym, iv in inv_vols.items()}

    repaired_weights, pre_cash, repair_notes = validate_and_repair_allocation(
        raw_weights, cfg, sector_map=smap
    )
    _, worst_name, pre_loss = evaluate_stress_scenarios(
        repaired_weights, cfg, sector_map=smap
    )

    triggered = False
    post_weights = dict(repaired_weights)
    post_cash = pre_cash
    post_loss = pre_loss
    audit_notes = list(repair_notes)

    if pre_loss > cfg.max_stress_loss_pct + 1e-9:
        triggered = True
        scale = (cfg.max_stress_loss_pct * 0.999) / pre_loss
        scaled_raw = {sym: w * scale for sym, w in repaired_weights.items()}
        post_weights, post_cash, extra_repairs = validate_and_repair_allocation(
            scaled_raw, cfg, sector_map=smap
        )
        audit_notes.extend(extra_repairs)
        audit_notes.append(
            f"Stress loss {pre_loss * 100:.2f}% exceeded limit {cfg.max_stress_loss_pct * 100:.2f}% "
            f"under '{worst_name}'; scaled risky positions by {scale:.4f} into CASH."
        )

    final_scenarios, _, post_loss = evaluate_stress_scenarios(
        post_weights, cfg, sector_map=smap
    )
    violations = check_constraints(post_weights, post_cash, cfg, sector_map=smap)

    snap_map = {s.symbol: s for s in usable}
    holdings = []
    for sym, w in sorted(post_weights.items(), key=lambda x: x[1], reverse=True):
        w_trunc = math.floor(w * 10000.0 + 1e-9) / 10000.0
        holdings.append(
            PaperHolding(
                symbol=sym,
                name=snap_map[sym].name,
                sector=smap.get(sym, "Other"),
                weight=w_trunc,
                paper_value_inr=round(w_trunc * paper_capital_inr, 2),
                annualised_volatility_pct=snap_map[sym].metrics.annualised_volatility_pct,
                latest_close=snap_map[sym].metrics.latest_close,
                observed_market_date=snap_map[sym].observed_market_date,
                freshness_status=snap_map[sym].freshness_status,
            )
        )
    post_cash = round(max(0.0, 1.0 - sum(h.weight for h in holdings)), 4)
    cash_val = round(post_cash * paper_capital_inr, 2)

    sec_buckets: dict[str, list[str]] = {}
    sec_weights: dict[str, float] = {}
    for h in holdings:
        sec_buckets.setdefault(h.sector, []).append(h.symbol)
        sec_weights[h.sector] = round(sec_weights.get(h.sector, 0.0) + h.weight, 4)

    sector_exposures = [
        SectorExposure(
            sector=sec,
            weight=round(w, 4),
            limit=cfg.max_sector_weight,
            within_limit=w <= cfg.max_sector_weight + 1e-4,
            symbols=sec_buckets[sec],
        )
        for sec, w in sorted(sec_weights.items(), key=lambda x: x[1], reverse=True)
    ]

    audit = StressScalingAudit(
        triggered=triggered,
        scenario_name=worst_name,
        pre_stress_weights=_round_weights(repaired_weights),
        post_stress_weights=_round_weights(post_weights),
        pre_stress_cash_weight=round(pre_cash, 4),
        post_stress_cash_weight=round(post_cash, 4),
        pre_stress_loss=round(pre_loss, 4),
        post_stress_loss=round(post_loss, 4),
        notes=audit_notes,
    )

    return PaperPortfolioResponse(
        status="partial_data" if unavailable else "ready",
        paper_capital_inr=round(paper_capital_inr, 2),
        holdings=holdings,
        cash_weight=round(post_cash, 4),
        cash_value_inr=cash_val,
        sector_exposures=sector_exposures,
        constraints=cfg,
        constraints_valid=len(violations) == 0,
        constraint_violations=violations,
        stress_scenarios=final_scenarios,
        stress_audit=audit,
        unavailable_symbols=unavailable,
        generated_at_utc=now_utc,
    )
