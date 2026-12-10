"""Deterministic Evidence Registry and EvidencePack builder (Stage 2)."""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import re
from typing import TYPE_CHECKING, Literal
from pydantic import BaseModel, Field

from backend.app.services.market_service import InstrumentSnapshot

if TYPE_CHECKING:
    from backend.app.services.news_service import NewsFetchResult


SourceCategory = Literal["market_data", "quant_metric", "news", "filing"]
TrustLabel = Literal["VERIFIED_MARKET_DATA", "UNTRUSTED_SANITIZED", "FIXTURE"]


class EvidenceSentence(BaseModel):
    """Single verifiable evidence sentence with deterministic ID and provenance."""

    evidence_id: str
    doc_id: str
    sentence_index: int
    original_text: str
    normalized_text: str
    title: str
    publisher: str
    canonical_url: str
    retrieved_at_utc: str
    observed_published_at: str | None = None
    source_category: SourceCategory
    trust_label: TrustLabel
    page_number: int | None = None


class EvidencePack(BaseModel):
    """Versioned, hash-addressed evidence pack for a company symbol."""

    symbol: str
    evidence_hash: str
    sentences: list[EvidenceSentence] = Field(default_factory=list)
    unavailable_feeds: list[str] = Field(default_factory=list)
    created_at_utc: str


def normalize_evidence_text(text: str) -> str:
    """Normalize whitespace for deterministic hashing and comparison."""
    return re.sub(r"\s+", " ", text.strip())


def split_sentences(text: str) -> list[str]:
    """Split prose into sentences while preserving decimals and ticker suffixes."""
    cleaned = normalize_evidence_text(text)
    if not cleaned:
        return []
    # Protect common abbreviations and decimal points / ticker suffixes
    protected = re.sub(r"\bLtd\.", "Ltd<DOT>", cleaned)
    protected = re.sub(r"\bInc\.", "Inc<DOT>", protected)
    protected = re.sub(r"(\d)\.(\d)", r"\1<DOT>\2", protected)
    protected = re.sub(r"\.NS\b", "<DOT>NS", protected)
    parts = re.split(r"(?<=[.!?।])\s+", protected)
    return [p.replace("<DOT>", ".").strip() for p in parts if p.strip()]


def register_document_sentences(
    *,
    doc_id: str,
    text: str,
    title: str,
    publisher: str,
    canonical_url: str,
    retrieved_at_utc: str,
    observed_published_at: str | None,
    source_category: SourceCategory,
    trust_label: TrustLabel,
    page_number: int | None = None,
) -> list[EvidenceSentence]:
    """Split a document into deterministic EV-<doc_id>#s<n> EvidenceSentence records."""
    sentences: list[EvidenceSentence] = []
    for idx, sent in enumerate(split_sentences(text), start=1):
        sentences.append(
            EvidenceSentence(
                evidence_id=f"EV-{doc_id}#s{idx}",
                doc_id=doc_id,
                sentence_index=idx,
                original_text=sent,
                normalized_text=normalize_evidence_text(sent).lower(),
                title=title,
                publisher=publisher,
                canonical_url=canonical_url,
                retrieved_at_utc=retrieved_at_utc,
                observed_published_at=observed_published_at,
                source_category=source_category,
                trust_label=trust_label,
                page_number=page_number,
            )
        )
    return sentences


def compute_evidence_hash(
    sentences: list[EvidenceSentence], unavailable_feeds: list[str]
) -> str:
    """Compute a deterministic SHA-256 hash over normalized evidence sentences."""
    payload = {
        "sentences": [
            {
                "id": s.evidence_id,
                "text": s.normalized_text,
                "trust": s.trust_label,
                "page": s.page_number,
            }
            for s in sentences
        ],
        "unavailable_feeds": sorted(unavailable_feeds),
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def build_evidence_pack(
    snapshot: InstrumentSnapshot,
    benchmark_snapshot: InstrumentSnapshot | None = None,
    news_result: NewsFetchResult | None = None,
) -> EvidencePack:
    """Deterministically build an EvidencePack from Stage 1 market provenance, Python quant, and live news."""
    trust: TrustLabel = "FIXTURE" if snapshot.is_fixture else "VERIFIED_MARKET_DATA"
    sentences: list[EvidenceSentence] = []
    unavailable_feeds = [
        "filings: unavailable (best-effort regulatory filings adapter not connected)",
    ]
    if news_result is None:
        unavailable_feeds.insert(
            0,
            "news: unavailable (best-effort news adapter not connected; no synthetic news generated)",
        )
    elif news_result.error:
        unavailable_feeds.insert(
            0,
            f"news: unavailable ({news_result.error})",
        )
    elif not news_result.items:
        unavailable_feeds.insert(
            0,
            "news: No recent news headlines were returned by Yahoo Finance for this ticker.",
        )

    if snapshot.freshness_status == "unavailable" or snapshot.metrics.latest_close is None:
        unavailable_feeds.append(
            f"market_data:{snapshot.symbol}: unavailable ({snapshot.error or 'no EOD data'})"
        )
    else:
        m = snapshot.metrics
        market_text = (
            f"{snapshot.name} ({snapshot.symbol}) closed at {snapshot.currency} {m.latest_close:.2f} "
            f"on observed market date {snapshot.observed_market_date} based on completed daily EOD data "
            f"from {snapshot.provider}."
        )
        if m.previous_close is not None:
            market_text += (
                f" The previous completed EOD close was {snapshot.currency} {m.previous_close:.2f}."
            )
        if snapshot.freshness_status == "stale":
            market_text += (
                f" Market data freshness is marked stale (cache status: {snapshot.cache_status})."
            )

        sentences.extend(
            register_document_sentences(
                doc_id="1",
                text=market_text,
                title=f"{snapshot.symbol} EOD Market Data ({snapshot.observed_market_date})",
                publisher=snapshot.provider,
                canonical_url=f"https://finance.yahoo.com/quote/{snapshot.symbol}",
                retrieved_at_utc=snapshot.retrieved_at_utc,
                observed_published_at=snapshot.observed_market_date,
                source_category="market_data",
                trust_label=trust,
            )
        )

        quant_parts: list[str] = []
        if m.daily_return_pct is not None:
            direction = "gained" if m.daily_return_pct >= 0 else "fell"
            quant_parts.append(
                f"On the latest session, {snapshot.symbol} {direction} {abs(m.daily_return_pct):.4f}% "
                f"(daily return {m.daily_return_pct:.4f}%)."
            )
        if m.cumulative_return_pct is not None and m.period_start_date and m.period_end_date:
            cum_dir = "rose" if m.cumulative_return_pct >= 0 else "declined"
            quant_parts.append(
                f"Over {m.observation_count} completed EOD sessions from {m.period_start_date} to "
                f"{m.period_end_date}, {snapshot.symbol} {cum_dir} cumulatively by {m.cumulative_return_pct:.4f}%."
            )
        if m.annualised_volatility_pct is not None:
            quant_parts.append(
                f"Annualised realised volatility for {snapshot.symbol} is {m.annualised_volatility_pct:.4f}%."
            )
        if m.relative_performance_vs_benchmark_pct is not None and m.benchmark_symbol:
            rel_dir = (
                "outperformed" if m.relative_performance_vs_benchmark_pct >= 0 else "underperformed"
            )
            quant_parts.append(
                f"Relative to benchmark {m.benchmark_symbol}, {snapshot.symbol} {rel_dir} by "
                f"{m.relative_performance_vs_benchmark_pct:.4f}% over {m.aligned_observation_count} aligned sessions."
            )

        if quant_parts:
            sentences.extend(
                register_document_sentences(
                    doc_id="2",
                    text=" ".join(quant_parts),
                    title=f"{snapshot.symbol} Deterministic Python Quant Metrics",
                    publisher="signal-desk-python-quant",
                    canonical_url=f"internal://quant/{snapshot.symbol}",
                    retrieved_at_utc=snapshot.retrieved_at_utc,
                    observed_published_at=snapshot.observed_market_date,
                    source_category="quant_metric",
                    trust_label=trust,
                )
            )

    if (
        benchmark_snapshot is not None
        and benchmark_snapshot.symbol != snapshot.symbol
        and benchmark_snapshot.metrics.latest_close is not None
    ):
        bm = benchmark_snapshot.metrics
        bm_trust: TrustLabel = (
            "FIXTURE" if benchmark_snapshot.is_fixture else "VERIFIED_MARKET_DATA"
        )
        bm_text = (
            f"Benchmark {benchmark_snapshot.name} ({benchmark_snapshot.symbol}) closed at "
            f"{bm.latest_close:.2f} on {benchmark_snapshot.observed_market_date}."
        )
        if bm.cumulative_return_pct is not None and bm.annualised_volatility_pct is not None:
            bm_dir = "rose" if bm.cumulative_return_pct >= 0 else "fell"
            bm_text += (
                f" Over {bm.observation_count} EOD sessions, {benchmark_snapshot.symbol} {bm_dir} "
                f"{bm.cumulative_return_pct:.4f}% with annualised volatility {bm.annualised_volatility_pct:.4f}%."
            )
        sentences.extend(
            register_document_sentences(
                doc_id="3",
                text=bm_text,
                title=f"{benchmark_snapshot.symbol} Benchmark Context",
                publisher=benchmark_snapshot.provider,
                canonical_url=f"https://finance.yahoo.com/quote/{benchmark_snapshot.symbol}",
                retrieved_at_utc=benchmark_snapshot.retrieved_at_utc,
                observed_published_at=benchmark_snapshot.observed_market_date,
                source_category="market_data",
                trust_label=bm_trust,
            )
        )

    if news_result is not None and news_result.items:
        for idx, item in enumerate(news_result.items, start=1):
            sentences.extend(
                register_document_sentences(
                    doc_id=f"news-{idx}",
                    text=item.sanitized_text,
                    title=item.title,
                    publisher=item.publisher,
                    canonical_url=item.url,
                    retrieved_at_utc=news_result.fetched_at_utc,
                    observed_published_at=item.published_at,
                    source_category="news",
                    trust_label="UNTRUSTED_SANITIZED",
                )
            )

    return EvidencePack(
        symbol=snapshot.symbol,
        evidence_hash=compute_evidence_hash(sentences, unavailable_feeds),
        sentences=sentences,
        unavailable_feeds=unavailable_feeds,
        created_at_utc=datetime.now(timezone.utc).isoformat(),
    )
