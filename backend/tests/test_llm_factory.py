"""Unit tests for universal multi-provider LLM factory, OpenAI-compatible, and Anthropic adapters."""

from __future__ import annotations

import asyncio
import json
import httpx
import pytest

from backend.app.adapters.llm.anthropic_provider import AnthropicProvider
from backend.app.adapters.llm.factory import detect_provider_from_key, get_llm_provider
from backend.app.adapters.llm.gemini_provider import GeminiProvider
from backend.app.adapters.llm.openai_compatible_provider import OpenAICompatibleProvider
from backend.app.core.config import Settings
from backend.app.services.agents import AnalystArgument, ClaimItem


def test_default_gemini_key_routes_to_gemini_provider() -> None:
    settings = Settings(gemini_api_key="AIzaDummyGeminiKey123", _env_file=None)
    provider = get_llm_provider(settings)
    assert isinstance(provider, GeminiProvider)
    assert provider.provider_name == "gemini"
    assert provider.is_configured is True


@pytest.mark.parametrize(
    ("key", "expected_provider"),
    [
        ("AIzaTestKey123", "gemini"),
        ("sk-ant-api03-test", "anthropic"),
        ("gsk_test_groq_key", "groq"),
        ("sk-or-v1-openrouter", "openrouter"),
        ("xai-test-grok-key", "xai"),
        ("sk-proj-openai-key", "openai"),
    ],
)
def test_key_prefix_auto_detection_and_factory(key: str, expected_provider: str) -> None:
    assert detect_provider_from_key(key) == expected_provider
    settings = Settings(llm_api_key=key, _env_file=None)
    provider = get_llm_provider(settings)
    assert provider.provider_name == expected_provider
    assert provider.is_configured is True
    assert key not in provider.key_fingerprint


def test_explicit_provider_base_url_and_ollama_no_key() -> None:
    settings = Settings(
        llm_provider="ollama",
        llm_base_url="http://localhost:11434/v1",
        llm_model="qwen2.5:14b",
        _env_file=None,
    )
    provider = get_llm_provider(settings)
    assert isinstance(provider, OpenAICompatibleProvider)
    assert provider.provider_name == "ollama"
    assert provider.is_configured is True
    assert provider.selected_model_id == "qwen2.5:14b"


def test_openai_compatible_json_extraction_and_response_format_fallback() -> None:
    calls: list[dict] = []
    sample_json = AnalystArgument(
        role="bull",
        stance_summary="Constructive case based on EOD momentum.",
        summary_hi="EOD गति के आधार पर सकारात्मक दृष्टिकोण।",
        claims=[
            ClaimItem(
                text="HDFCBANK.NS gained 1.2% on latest session.",
                claim_hi="नवीनतम सत्र में HDFCBANK.NS 1.2% बढ़ा।",
                evidence_ids=["EV-1#s1"],
                claim_type="fact",
            )
        ],
        key_risks=["Volatility"],
        assumptions=["EOD"],
    ).model_dump_json()

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        calls.append(body)
        if "response_format" in body:
            return httpx.Response(
                400,
                json={"error": {"message": "response_format json_object not supported"}},
            )
        return httpx.Response(
            200,
            json={
                "choices": [
                    {"message": {"content": f"```json\n{sample_json}\n```"}}
                ]
            },
        )

    provider = OpenAICompatibleProvider(
        api_key="gsk_test",
        base_url="https://api.groq.com/openai/v1",
        model_id="llama-3.3-70b-versatile",
        provider_name="groq",
        transport=httpx.MockTransport(handler),
    )

    res = asyncio.run(
        provider.generate_structured(
            system_instruction="test",
            user_prompt="test",
            response_schema=AnalystArgument,
        )
    )
    assert res.role == "bull"
    assert res.claims[0].evidence_ids == ["EV-1#s1"]
    assert len(calls) == 2
    assert "response_format" in calls[0]
    assert "response_format" not in calls[1]


def test_anthropic_provider_json_parsing_and_529_retry(monkeypatch) -> None:
    async def _no_sleep(_sec: float) -> None:
        return None

    monkeypatch.setattr(
        "backend.app.adapters.llm.anthropic_provider.asyncio.sleep", _no_sleep
    )

    attempts = {"count": 0}
    sample_json = AnalystArgument(
        role="quant",
        stance_summary="Quant metrics remain neutral.",
        claims=[],
        key_risks=[],
        assumptions=[],
    ).model_dump_json()

    def handler(request: httpx.Request) -> httpx.Response:
        attempts["count"] += 1
        assert request.headers.get("x-api-key") == "sk-ant-test"
        assert request.headers.get("anthropic-version") == "2023-06-01"
        if attempts["count"] == 1:
            return httpx.Response(529, json={"error": "overloaded"})
        return httpx.Response(
            200,
            json={"content": [{"type": "text", "text": sample_json}]},
        )

    provider = AnthropicProvider(
        api_key="sk-ant-test",
        model_id="claude-3-5-sonnet-latest",
        transport=httpx.MockTransport(handler),
    )
    res = asyncio.run(
        provider.generate_structured(
            system_instruction="test",
            user_prompt="test",
            response_schema=AnalystArgument,
        )
    )
    assert res.role == "quant"
    assert attempts["count"] == 2
