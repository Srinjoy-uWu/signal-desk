"""Deterministic unit tests for DebateOrchestrator, Gemini discovery, concurrency, cache & schemas."""

import asyncio
from datetime import datetime, timezone
import json
from pathlib import Path
from types import SimpleNamespace
from fastapi.testclient import TestClient
import pytest
from pydantic import ValidationError

from backend.app.adapters.llm.base import LLMQuotaError
from backend.app.adapters.llm.gemini_provider import (
    GeminiProvider,
    compute_key_fingerprint,
    select_flash_model_from_list,
    select_flash_models_from_list,
)
from backend.app.adapters.market.base import MarketBar, MarketSeries
from backend.app.api.analysis import get_debate_orchestrator
from backend.app.core.cache import MarketDataCache
from backend.app.main import create_app
from backend.app.services.agents import (
    AnalystArgument,
    ClaimItem,
    DebateCache,
    DebateOrchestrator,
    JudgeSynthesis,
)
from backend.app.services.evidence_registry import (
    EvidencePack,
    compute_evidence_hash,
    register_document_sentences,
)
from backend.app.services.market_service import MarketService, get_market_service


class MockModelProvider:
    """Mock ModelProvider tracking call count and peak concurrency."""

    provider_name = "mock_gemini"

    def __init__(
        self,
        *,
        configured: bool = True,
        model_id: str = "gemini-2.5-flash",
        delay: float = 0.03,
        raise_quota: bool = False,
    ) -> None:
        self.is_configured = configured
        self.selected_model_id = model_id if configured else None
        self.delay = delay
        self.raise_quota = raise_quota
        self.call_count = 0
        self.active_calls = 0
        self.max_active_calls = 0

    def discover_model(self) -> str:
        assert self.selected_model_id is not None
        return self.selected_model_id

    async def generate_structured(
        self,
        *,
        system_instruction: str,
        user_prompt: str,
        response_schema,
    ):
        self.call_count += 1
        self.active_calls += 1
        self.max_active_calls = max(self.max_active_calls, self.active_calls)
        try:
            await asyncio.sleep(self.delay)
            if self.raise_quota:
                raise LLMQuotaError("429 RESOURCE_EXHAUSTED: quota exceeded")

            if response_schema is AnalystArgument:
                if "BULL analyst" in user_prompt:
                    role = "bull"
                elif "BEAR analyst" in user_prompt:
                    role = "bear"
                else:
                    role = "quant"
                return AnalystArgument(
                    role=role,
                    stance_summary=f"{role} view grounded in EV-1#s1",
                    claims=[
                        ClaimItem(
                            text="HDFCBANK.NS closed at INR 866.50.",
                            evidence_ids=["EV-1#s1"],
                            claim_type="fact",
                        )
                    ],
                    key_risks=["News feed unavailable"],
                    assumptions=["EOD close only"],
                )

            return JudgeSynthesis(
                balanced_thesis="Balanced synthesis across Bull, Bear, and Quant.",
                bull_strengths=["Strong price provenance"],
                bear_strengths=["News feed missing"],
                quant_takeaways=["Volatility is 20.46%"],
                key_disagreements=["Trend interpretation"],
                risks=["Unavailable news/filings"],
                missing_evidence=["Live news and filings"],
                claims=[
                    ClaimItem(
                        text="HDFCBANK.NS closed at INR 866.50.",
                        evidence_ids=["EV-1#s1"],
                        claim_type="fact",
                    )
                ],
                plain_language_summary="Plain English summary for retail learners.",
                hindi_explanation="सरल हिंदी में सारांश: डेटा केवल अनुसंधान और शिक्षा के लिए है।",
            )
        finally:
            self.active_calls -= 1


def _make_pack() -> EvidencePack:
    now = datetime(2026, 12, 9, 12, 0, tzinfo=timezone.utc).isoformat()
    sents = register_document_sentences(
        doc_id="1",
        text="HDFCBANK.NS closed at INR 866.50 on 2026-12-09.",
        title="HDFCBANK.NS EOD",
        publisher="yfinance",
        canonical_url="https://finance.yahoo.com/quote/HDFCBANK.NS",
        retrieved_at_utc=now,
        observed_published_at="2026-12-09",
        source_category="market_data",
        trust_label="VERIFIED_MARKET_DATA",
    )
    unavailable = ["news: unavailable", "filings: unavailable"]
    return EvidencePack(
        symbol="HDFCBANK.NS",
        evidence_hash=compute_evidence_hash(sents, unavailable),
        sentences=sents,
        unavailable_feeds=unavailable,
        created_at_utc=now,
    )


def test_runtime_model_discovery_selects_versioned_flash() -> None:
    fake_models = [
        SimpleNamespace(name="models/gemini-flash-latest", supported_actions=["generateContent"]),
        SimpleNamespace(name="models/gemini-2.5-flash-tts", supported_actions=["generateContent"]),
        SimpleNamespace(name="models/gemini-2.0-flash", supported_actions=["generateContent"]),
        SimpleNamespace(name="models/gemini-2.5-flash", supported_actions=["generateContent"]),
        SimpleNamespace(name="models/gemini-2.5-pro", supported_actions=["generateContent"]),
    ]
    selected = select_flash_model_from_list(fake_models)
    assert selected == "gemini-2.5-flash"


@pytest.mark.anyio
async def test_debate_concurrency_capped_at_2_and_cache_hit(tmp_path: Path) -> None:
    provider = MockModelProvider(delay=0.04)
    cache = DebateCache(tmp_path / "debate-cache", ttl_seconds=1800)
    orch = DebateOrchestrator(provider, cache, max_concurrency=2)
    pack = _make_pack()

    res1 = await orch.run_debate(pack)
    assert res1.status == "available"
    assert res1.cache_status == "miss"
    assert provider.call_count == 4  # 3 analysts + 1 judge
    assert provider.max_active_calls <= 2
    assert len(res1.analysts) == 3
    assert res1.judge is not None
    assert res1.judge.plain_language_summary
    assert res1.judge.hindi_explanation
    assert res1.citations.supported_claim_count == 4

    # Second run with identical evidence_hash must hit cache with 0 extra LLM calls
    res2 = await orch.run_debate(pack)
    assert res2.cache_status == "hit"
    assert provider.call_count == 4


def test_adversarial_numeric_authority_rejected_by_schema() -> None:
    bad_analyst = json.dumps(
        {
            "role": "bull",
            "stance_summary": "Bullish",
            "claims": [],
            "key_risks": [],
            "assumptions": [],
            "forecast_probability": 0.92,
        }
    )
    with pytest.raises(ValidationError):
        AnalystArgument.model_validate_json(bad_analyst)

    bad_judge = json.dumps(
        {
            "balanced_thesis": "Balanced",
            "bull_strengths": [],
            "bear_strengths": [],
            "quant_takeaways": [],
            "key_disagreements": [],
            "risks": [],
            "missing_evidence": [],
            "claims": [],
            "plain_language_summary": "Simple",
            "hindi_explanation": "हिंदी",
            "portfolio_weight": 0.5,
        }
    )
    with pytest.raises(ValidationError):
        JudgeSynthesis.model_validate_json(bad_judge)


@pytest.mark.anyio
async def test_missing_key_and_quota_fallback(tmp_path: Path) -> None:
    pack = _make_pack()

    # Missing key -> explicit unavailable state, no fake thesis
    no_key_orch = DebateOrchestrator(
        MockModelProvider(configured=False),
        DebateCache(tmp_path / "c1"),
    )
    res_unavail = await no_key_orch.run_debate(pack)
    assert res_unavail.status == "unavailable"
    assert res_unavail.judge is None
    assert "not configured" in (res_unavail.reason or "").lower()

    # Quota error with no cache -> explicit unavailable state
    quota_orch = DebateOrchestrator(
        MockModelProvider(raise_quota=True),
        DebateCache(tmp_path / "c2"),
    )
    res_quota = await quota_orch.run_debate(pack)
    assert res_quota.status == "unavailable"
    assert "quota" in (res_quota.reason or "").lower()


def test_analysis_api_endpoint_with_mock_services(tmp_path: Path) -> None:
    class StubMarketProvider:
        provider_name = "yfinance"

        def fetch_daily_history(self, symbol: str, period: str = "2y") -> MarketSeries:
            now = datetime(2026, 12, 9, 12, 0, tzinfo=timezone.utc).isoformat()
            return MarketSeries(
                provider="yfinance",
                symbol=symbol,
                name=symbol,
                currency="INR",
                interval="1d_eod",
                is_eod=True,
                retrieved_at_utc=now,
                observed_market_date="2026-12-09",
                bars=[
                    MarketBar(date="2026-12-08", close=860.0),
                    MarketBar(date="2026-12-09", close=866.5),
                ],
            )

    market_svc = MarketService(
        StubMarketProvider(), MarketDataCache(tmp_path / "mcache")
    )
    debate_orch = DebateOrchestrator(
        MockModelProvider(delay=0.01),
        DebateCache(tmp_path / "dcache"),
    )

    app = create_app()
    app.dependency_overrides[get_market_service] = lambda: market_svc
    app.dependency_overrides[get_debate_orchestrator] = lambda: debate_orch
    client = TestClient(app)

    res = client.get("/api/company/HDFCBANK.NS/analysis")
    assert res.status_code == 200
    body = res.json()
    assert body["symbol"] == "HDFCBANK.NS"
    assert body["debate"]["status"] == "available"
    assert body["model_used"] == "gemini-2.5-flash"
    assert body["forecast"]["python_owned"] is True
    assert body["forecast"]["status"] == "unavailable"
    assert body["citations"]["supported_claim_count"] == 4

    # Normal second call hits cache
    res_hit = client.get("/api/company/HDFCBANK.NS/analysis")
    assert res_hit.status_code == 200
    assert res_hit.json()["cache_status"] == "hit"

    # ?refresh=true bypasses debate cache
    res_ref = client.get("/api/company/HDFCBANK.NS/analysis?refresh=true")
    assert res_ref.status_code == 200
    assert res_ref.json()["cache_status"] == "miss"


@pytest.mark.anyio
async def test_gemini_503_retries_and_falls_back_to_next_discovered_model(monkeypatch) -> None:
    async def _no_sleep(_sec: float) -> None:
        return None

    monkeypatch.setattr("backend.app.adapters.llm.gemini_provider.asyncio.sleep", _no_sleep)

    fake_models = [
        SimpleNamespace(name="models/gemini-3.8-flash", supported_actions=["generateContent"]),
        SimpleNamespace(name="models/gemini-3.6-flash", supported_actions=["generateContent"]),
    ]
    assert select_flash_models_from_list(fake_models) == [
        "gemini-3.8-flash",
        "gemini-3.6-flash",
    ]

    calls: list[str] = []

    async def _fake_generate_content(*, model: str, contents: str, config):
        calls.append(model)
        if model == "gemini-3.8-flash":
            raise RuntimeError("503 UNAVAILABLE: high demand")
        payload = AnalystArgument(
            role="bull",
            stance_summary="Fallback succeeded",
            claims=[],
            key_risks=[],
            assumptions=[],
        ).model_dump_json()
        return SimpleNamespace(text=payload)

    fake_client = SimpleNamespace(
        models=SimpleNamespace(list=lambda: fake_models),
        aio=SimpleNamespace(models=SimpleNamespace(generate_content=_fake_generate_content)),
    )

    provider = GeminiProvider(api_key="dummy-test-key-not-real")
    provider._client = fake_client

    res = await provider.generate_structured(
        system_instruction="test",
        user_prompt="test",
        response_schema=AnalystArgument,
    )
    assert res.stance_summary == "Fallback succeeded"
    assert provider.selected_model_id == "gemini-3.6-flash"
    # 3 attempts on gemini-3.8-flash (initial + 2 retries) + 1 success on gemini-3.6-flash
    assert calls == ["gemini-3.8-flash", "gemini-3.8-flash", "gemini-3.8-flash", "gemini-3.6-flash"]


@pytest.mark.anyio
async def test_gemini_429_falls_back_to_next_discovered_model() -> None:
    fake_models = [
        SimpleNamespace(name="models/gemini-3.8-flash", supported_actions=["generateContent"]),
        SimpleNamespace(name="models/gemini-3.5-flash-lite", supported_actions=["generateContent"]),
        SimpleNamespace(name="models/gemini-3.1-flash-lite", supported_actions=["generateContent"]),
        SimpleNamespace(name="models/gemini-2.5-flash-lite", supported_actions=["generateContent"]),
    ]
    # 3.x Flash-Lite models are preferred first, and legacy 2.5 is excluded when 3.x exists
    assert select_flash_models_from_list(fake_models) == [
        "gemini-3.5-flash-lite",
        "gemini-3.1-flash-lite",
        "gemini-3.8-flash",
    ]

    calls: list[str] = []

    async def _fake_generate_content(*, model: str, contents: str, config):
        calls.append(model)
        if model == "gemini-3.5-flash-lite":
            raise RuntimeError("429 RESOURCE_EXHAUSTED: Free tier limit exceeded")
        payload = AnalystArgument(
            role="quant",
            stance_summary="429 fallback succeeded",
            claims=[],
            key_risks=[],
            assumptions=[],
        ).model_dump_json()
        return SimpleNamespace(text=payload)

    fake_client = SimpleNamespace(
        models=SimpleNamespace(list=lambda: fake_models),
        aio=SimpleNamespace(models=SimpleNamespace(generate_content=_fake_generate_content)),
    )

    provider = GeminiProvider(api_key="dummy-test-key-not-real")
    provider._client = fake_client

    res = await provider.generate_structured(
        system_instruction="test",
        user_prompt="test",
        response_schema=AnalystArgument,
    )
    assert res.stance_summary == "429 fallback succeeded"
    assert provider.selected_model_id == "gemini-3.1-flash-lite"
    # Immediate fallback on 429 without retry on the same exhausted model
    assert calls == ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite"]


@pytest.mark.anyio
async def test_gemini_404_retires_model_and_falls_back_to_next_candidate() -> None:
    fake_models = [
        SimpleNamespace(name="models/gemini-3.5-flash-lite", supported_actions=["generateContent"]),
        SimpleNamespace(name="models/gemini-3.1-flash-lite", supported_actions=["generateContent"]),
    ]
    calls: list[str] = []

    async def _fake_generate_content(*, model: str, contents: str, config):
        calls.append(model)
        if model == "gemini-3.5-flash-lite":
            raise RuntimeError("404 NOT_FOUND: model is no longer available")
        payload = AnalystArgument(
            role="bear",
            stance_summary="404 fallback succeeded",
            claims=[],
            key_risks=[],
            assumptions=[],
        ).model_dump_json()
        return SimpleNamespace(text=payload)

    fake_client = SimpleNamespace(
        models=SimpleNamespace(list=lambda: fake_models),
        aio=SimpleNamespace(models=SimpleNamespace(generate_content=_fake_generate_content)),
    )

    provider = GeminiProvider(api_key="dummy-test-key-not-real")
    provider._client = fake_client

    res1 = await provider.generate_structured(
        system_instruction="test",
        user_prompt="test",
        response_schema=AnalystArgument,
    )
    assert res1.stance_summary == "404 fallback succeeded"
    assert provider.selected_model_id == "gemini-3.1-flash-lite"

    # Second call must skip the retired 404 model directly
    res2 = await provider.generate_structured(
        system_instruction="test",
        user_prompt="test",
        response_schema=AnalystArgument,
    )
    assert res2.stance_summary == "404 fallback succeeded"
    assert calls == [
        "gemini-3.5-flash-lite",
        "gemini-3.1-flash-lite",
        "gemini-3.1-flash-lite",
    ]


def test_key_fingerprint_scoping_and_no_secret_leak() -> None:
    secret_a = "AIzaTestSecretKeyAlpha123456"
    secret_b = "AIzaTestSecretKeyBeta789012"
    fp_a = compute_key_fingerprint(secret_a)
    fp_b = compute_key_fingerprint(secret_b)
    assert fp_a != fp_b
    assert secret_a not in fp_a
    assert secret_b not in fp_b

    provider = GeminiProvider(api_key=secret_a)
    provider._candidate_models = ["gemini-3.5-flash-lite"]
    provider._retired_models.add("gemini-3.5-flash-lite")
    provider.selected_model_id = "gemini-3.5-flash-lite"

    # Swapping API key resets discovery and retired models
    provider.refresh_api_key(secret_b)
    assert provider.key_fingerprint == fp_b
    assert provider.candidate_models == []
    assert provider.selected_model_id is None


@pytest.mark.anyio
async def test_higher_tier_ranking_override_timeout_and_429_concurrency_stepdown() -> None:
    fake_models = [
        SimpleNamespace(name="models/gemini-4-hydrogen", supported_actions=["generateContent"]),
        SimpleNamespace(name="models/gemini-4-neon", supported_actions=["generateContent"]),
        SimpleNamespace(name="models/gemini-3.5-flash-lite", supported_actions=["generateContent"]),
        SimpleNamespace(name="models/gemini-3.1-pro-preview", supported_actions=["generateContent"]),
    ]
    ranked = select_flash_models_from_list(fake_models)
    assert ranked[0] == "gemini-4-hydrogen"
    assert ranked[1] == "gemini-4-neon"
    assert "gemini-3.5-flash-lite" in ranked

    # Override pins model first while keeping fallback chain
    overridden = select_flash_models_from_list(fake_models, model_override="gemini-3.1-pro-preview")
    assert overridden[0] == "gemini-3.1-pro-preview"

    calls: list[str] = []

    async def _fake_gen(*, model: str, contents: str, config):
        calls.append(model)
        if model == "gemini-4-hydrogen":
            raise asyncio.TimeoutError("Request timed out")
        if model == "gemini-4-neon":
            raise RuntimeError("429 RESOURCE_EXHAUSTED: rate limit")
        payload = AnalystArgument(
            role="bull",
            stance_summary="Recovered on flash-lite",
            claims=[],
            key_risks=[],
            assumptions=[],
        ).model_dump_json()
        return SimpleNamespace(text=payload)

    provider = GeminiProvider(api_key="dummy-key-tier-test")
    provider._client = SimpleNamespace(
        models=SimpleNamespace(list=lambda: fake_models),
        aio=SimpleNamespace(models=SimpleNamespace(generate_content=_fake_gen)),
    )
    provider.discover_models()
    assert provider.recommended_concurrency == 4

    res = await provider.generate_structured(
        system_instruction="test",
        user_prompt="test",
        response_schema=AnalystArgument,
    )
    assert res.stance_summary == "Recovered on flash-lite"
    assert provider.selected_model_id == "gemini-3.5-flash-lite"
    # 429 cooldown steps concurrency down to 1
    assert provider.recommended_concurrency == 1
    assert calls == ["gemini-4-hydrogen", "gemini-4-neon", "gemini-3.5-flash-lite"]
