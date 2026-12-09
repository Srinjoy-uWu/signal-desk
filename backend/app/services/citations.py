"""Citation resolver and mechanical numeric/direction guardrails (Stage 2)."""

from __future__ import annotations

import math
import re
from typing import Literal
from pydantic import BaseModel, Field

from backend.app.services.evidence_registry import EvidencePack, EvidenceSentence


POSITIVE_WORDS = frozenset(
    {
        "rose",
        "risen",
        "rise",
        "rising",
        "increased",
        "increase",
        "increasing",
        "gained",
        "gain",
        "gaining",
        "outperformed",
        "outperform",
        "beat",
        "higher",
        "positive",
        "up",
    }
)

NEGATIVE_WORDS = frozenset(
    {
        "fell",
        "fallen",
        "fall",
        "falling",
        "decreased",
        "decrease",
        "decreasing",
        "declined",
        "decline",
        "declining",
        "dropped",
        "drop",
        "dropping",
        "underperformed",
        "underperform",
        "lagged",
        "lower",
        "negative",
        "down",
    }
)

_NUMBER_RE = re.compile(
    r"(?<![A-Za-z0-9#])([+-]?\d{1,3}(?:,\d{3})+(?:\.\d+)?|[+-]?\d+(?:\.\d+)?)(?![\d,])(%?)"
)
_EVIDENCE_TAG_RE = re.compile(r"EV-[A-Za-z0-9_-]+#s\d+")
_WORD_RE = re.compile(r"[a-z]+")


class ResolvedCitation(BaseModel):
    """Resolved trace for a single claim produced by an analyst or Judge."""

    claim_text: str
    claim_type: Literal["fact", "analysis"] = "fact"
    author_role: str
    evidence_ids: list[str] = Field(default_factory=list)
    status: Literal["SUPPORTED", "UNSUPPORTED"]
    resolved_sources: list[EvidenceSentence] = Field(default_factory=list)
    unknown_ids: list[str] = Field(default_factory=list)
    mechanical_warnings: list[str] = Field(default_factory=list)
    guardrail_label: str = "mechanical_guardrail"


class CitationReport(BaseModel):
    """Aggregated citation and mechanical consistency report."""

    guardrail_label: str = "mechanical_guardrail"
    guardrail_note: str = (
        "Mechanical numeric-token and directional checks are heuristic guardrails, "
        "not semantic entailment."
    )
    supported_claim_count: int = 0
    unsupported_claim_count: int = 0
    numeric_mismatch_count: int = 0
    direction_mismatch_count: int = 0
    traces: list[ResolvedCitation] = Field(default_factory=list)


def extract_normalized_numbers(text: str) -> list[tuple[str, float]]:
    """Extract numeric tokens and normalize formats (e.g., 3.4% == 3.40%, 1,250.0 == 1250)."""
    cleaned = _EVIDENCE_TAG_RE.sub(" ", text)
    results: list[tuple[str, float]] = []
    for raw_num, pct in _NUMBER_RE.findall(cleaned):
        try:
            val = float(raw_num.replace(",", ""))
        except ValueError:
            continue
        if math.isfinite(val):
            results.append((f"{raw_num}{pct}", val))
    return results


def _numbers_match(claim_val: float, source_vals: list[float]) -> bool:
    """Check if claim_val matches any source value (including abs/rounding tolerance)."""
    for src in source_vals:
        if math.isclose(claim_val, src, rel_tol=0.0, abs_tol=0.015):
            return True
        if math.isclose(abs(claim_val), abs(src), rel_tol=0.0, abs_tol=0.015):
            return True
    return False


def _detect_polarity(text: str) -> set[str]:
    words = set(_WORD_RE.findall(text.lower()))
    pol: set[str] = set()
    if words & POSITIVE_WORDS:
        pol.add("pos")
    if words & NEGATIVE_WORDS:
        pol.add("neg")
    return pol


def resolve_claim(
    *,
    claim_text: str,
    claim_type: Literal["fact", "analysis"],
    author_role: str,
    evidence_ids: list[str],
    evidence_map: dict[str, EvidenceSentence],
) -> ResolvedCitation:
    """Resolve one claim's evidence IDs and run mechanical numeric/direction checks."""
    resolved: list[EvidenceSentence] = []
    unknown: list[str] = []
    seen: set[str] = set()

    for ev_id in evidence_ids:
        if ev_id in seen:
            continue
        seen.add(ev_id)
        if ev_id in evidence_map:
            resolved.append(evidence_map[ev_id])
        else:
            unknown.append(ev_id)

    is_supported = bool(resolved) and not unknown
    status: Literal["SUPPORTED", "UNSUPPORTED"] = (
        "SUPPORTED" if is_supported else "UNSUPPORTED"
    )
    warnings: list[str] = []

    if unknown:
        warnings.append(
            f"Unknown evidence ID(s): {', '.join(unknown)} (marked UNSUPPORTED)."
        )
    elif not resolved and claim_type == "fact":
        warnings.append("Factual claim has no evidence IDs (marked UNSUPPORTED).")

    if resolved:
        combined_source = " ".join(s.original_text for s in resolved)
        source_nums = [v for _, v in extract_normalized_numbers(combined_source)]
        claim_nums = extract_normalized_numbers(claim_text)
        if claim_type == "fact" and claim_nums:
            mismatched = [
                raw for raw, val in claim_nums if not _numbers_match(val, source_nums)
            ]
            if mismatched:
                warnings.append(
                    f"Numeric mismatch (mechanical_guardrail): {', '.join(mismatched)} "
                    "not matched in cited sentence(s)."
                )

        claim_pol = _detect_polarity(claim_text)
        source_pol = _detect_polarity(combined_source)
        if len(claim_pol) == 1 and len(source_pol) == 1 and claim_pol != source_pol:
            warnings.append(
                "Directional mismatch (mechanical_guardrail): claim direction conflicts "
                "with cited sentence(s)."
            )

    return ResolvedCitation(
        claim_text=claim_text,
        claim_type=claim_type,
        author_role=author_role,
        evidence_ids=evidence_ids,
        status=status,
        resolved_sources=resolved,
        unknown_ids=unknown,
        mechanical_warnings=warnings,
    )


def validate_claims(
    claims: list[tuple[str, str, Literal["fact", "analysis"], list[str]]],
    pack: EvidencePack,
) -> CitationReport:
    """Resolve and validate a list of (author_role, claim_text, claim_type, evidence_ids)."""
    evidence_map = {s.evidence_id: s for s in pack.sentences}
    traces: list[ResolvedCitation] = []
    supported = 0
    unsupported = 0
    num_mismatches = 0
    dir_mismatches = 0

    for role, text, ctype, ev_ids in claims:
        trace = resolve_claim(
            claim_text=text,
            claim_type=ctype,
            author_role=role,
            evidence_ids=ev_ids,
            evidence_map=evidence_map,
        )
        traces.append(trace)
        if trace.status == "SUPPORTED":
            supported += 1
        else:
            unsupported += 1
        for w in trace.mechanical_warnings:
            if w.startswith("Numeric mismatch"):
                num_mismatches += 1
            elif w.startswith("Directional mismatch"):
                dir_mismatches += 1

    return CitationReport(
        supported_claim_count=supported,
        unsupported_claim_count=unsupported,
        numeric_mismatch_count=num_mismatches,
        direction_mismatch_count=dir_mismatches,
        traces=traces,
    )
