"""Deterministic unit tests for EvidenceRegistry, citations, numeric & directional checks."""

from datetime import datetime, timezone

from backend.app.services.citations import (
    extract_normalized_numbers,
    validate_claims,
)
from backend.app.services.evidence_registry import (
    EvidencePack,
    compute_evidence_hash,
    register_document_sentences,
    split_sentences,
)
from backend.app.services.market_service import InstrumentSnapshot
from backend.app.services.quant import QuantMetrics
from backend.app.services.evidence_registry import build_evidence_pack


def _sample_pack() -> EvidencePack:
    now = datetime(2026, 12, 9, 12, 0, tzinfo=timezone.utc).isoformat()
    sentences = register_document_sentences(
        doc_id="10",
        text=(
            "HDFC Bank rose 3.40% on strong volume of 1,250 shares. "
            "Net profit declined 2.1% year over year."
        ),
        title="Sample Market Note",
        publisher="yfinance",
        canonical_url="https://finance.yahoo.com/quote/HDFCBANK.NS",
        retrieved_at_utc=now,
        observed_published_at="2026-12-09",
        source_category="market_data",
        trust_label="VERIFIED_MARKET_DATA",
        page_number=None,
    )
    unavailable = ["news: unavailable", "filings: unavailable"]
    return EvidencePack(
        symbol="HDFCBANK.NS",
        evidence_hash=compute_evidence_hash(sentences, unavailable),
        sentences=sentences,
        unavailable_feeds=unavailable,
        created_at_utc=now,
    )


def test_deterministic_sentence_splitting_and_evidence_ids() -> None:
    text = "HDFCBANK.NS closed at INR 866.50 on 2026-12-09. Volatility was 20.46%."
    parts = split_sentences(text)
    assert len(parts) == 2
    assert "866.50" in parts[0]

    pack = _sample_pack()
    assert [s.evidence_id for s in pack.sentences] == ["EV-10#s1", "EV-10#s2"]
    assert pack.sentences[0].page_number is None


def test_build_evidence_pack_from_stage1_snapshot() -> None:
    snap = InstrumentSnapshot(
        provider="yfinance",
        symbol="HDFCBANK.NS",
        name="HDFC Bank Ltd",
        currency="INR",
        interval="1d_eod",
        is_eod=True,
        retrieved_at_utc="2026-12-09T17:00:00+00:00",
        observed_market_date="2026-12-09",
        cache_status="hit",
        freshness_status="fresh",
        cache_timestamp_utc="2026-12-09T17:00:00+00:00",
        is_fixture=False,
        fixture_label=None,
        error=None,
        metrics=QuantMetrics(
            symbol="HDFCBANK.NS",
            latest_close=866.5,
            previous_close=870.9,
            daily_return_pct=-0.5052,
            cumulative_return_pct=-7.3262,
            annualised_volatility_pct=20.4634,
            relative_performance_vs_benchmark_pct=-12.7868,
            benchmark_symbol="^NSEI",
            observation_count=496,
            aligned_observation_count=495,
            period_start_date="2024-12-09",
            period_end_date="2026-12-09",
            insufficient_history=False,
        ),
        bars=[],
    )
    pack1 = build_evidence_pack(snap)
    pack2 = build_evidence_pack(snap)
    assert pack1.evidence_hash == pack2.evidence_hash
    assert len(pack1.sentences) >= 4
    assert any("news: unavailable" in u for u in pack1.unavailable_feeds)


def test_unknown_citation_id_marked_unsupported() -> None:
    pack = _sample_pack()
    report = validate_claims(
        [("bull", "HDFC Bank gained 3.4%.", "fact", ["EV-999#s1"])],
        pack,
    )
    assert report.supported_claim_count == 0
    assert report.unsupported_claim_count == 1
    assert report.traces[0].status == "UNSUPPORTED"
    assert report.traces[0].unknown_ids == ["EV-999#s1"]


def test_numeric_token_normalization_and_mismatch() -> None:
    assert [v for _, v in extract_normalized_numbers("3.4% and 1,250.0")] == [3.4, 1250.0]

    pack = _sample_pack()
    report = validate_claims(
        [
            # 3.4% matches 3.40% and 1250 matches 1,250
            ("bull", "HDFC Bank rose 3.4% on 1250 shares.", "fact", ["EV-10#s1"]),
            # 9.9% does NOT match 3.40%
            ("bear", "HDFC Bank rose 9.9%.", "fact", ["EV-10#s1"]),
        ],
        pack,
    )
    assert report.supported_claim_count == 2
    assert report.traces[0].mechanical_warnings == []
    assert report.numeric_mismatch_count == 1
    assert any("Numeric mismatch" in w for w in report.traces[1].mechanical_warnings)


def test_directional_mismatch_flagged() -> None:
    pack = _sample_pack()
    report = validate_claims(
        [
            # Source EV-10#s2 says "declined 2.1%", claim says "rose 2.1%"
            ("bull", "Net profit rose 2.1%.", "fact", ["EV-10#s2"]),
        ],
        pack,
    )
    assert report.direction_mismatch_count == 1
    assert any("Directional mismatch" in w for w in report.traces[0].mechanical_warnings)
