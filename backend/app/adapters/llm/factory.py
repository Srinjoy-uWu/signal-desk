"""Universal LLM provider factory with key-prefix auto-detection."""

from __future__ import annotations

from backend.app.adapters.llm.anthropic_provider import AnthropicProvider
from backend.app.adapters.llm.base import ModelProvider
from backend.app.adapters.llm.gemini_provider import GeminiProvider
from backend.app.adapters.llm.openai_compatible_provider import OpenAICompatibleProvider
from backend.app.core.config import Settings

PROVIDER_DEFAULTS: dict[str, tuple[str, str]] = {
    "openai": ("https://api.openai.com/v1", "gpt-4o-mini"),
    "anthropic": ("https://api.anthropic.com/v1", "claude-3-5-sonnet-latest"),
    "groq": ("https://api.groq.com/openai/v1", "llama-3.3-70b-versatile"),
    "openrouter": ("https://openrouter.ai/api/v1", "openai/gpt-4o-mini"),
    "deepseek": ("https://api.deepseek.com", "deepseek-chat"),
    "xai": ("https://api.x.ai/v1", "grok-2-latest"),
    "mistral": ("https://api.mistral.ai/v1", "mistral-small-latest"),
    "together": (
        "https://api.together.xyz/v1",
        "meta-llama/Meta-Llama-3.1-70B-Instruct-Turbo",
    ),
    "ollama": ("http://localhost:11434/v1", "llama3.1"),
    "openai_compatible": ("http://localhost:11434/v1", "gpt-4o-mini"),
}

_PROVIDER_KEY_ATTRS: tuple[tuple[str, str], ...] = (
    ("gemini", "gemini_api_key"),
    ("openai", "openai_api_key"),
    ("anthropic", "anthropic_api_key"),
    ("groq", "groq_api_key"),
    ("openrouter", "openrouter_api_key"),
    ("deepseek", "deepseek_api_key"),
    ("xai", "xai_api_key"),
    ("mistral", "mistral_api_key"),
    ("together", "together_api_key"),
)


def detect_provider_from_key(api_key: str) -> str:
    """Infer provider name from a universal LLM_API_KEY prefix."""
    key = api_key.strip()
    if key.startswith("AIza"):
        return "gemini"
    if key.startswith("sk-ant-"):
        return "anthropic"
    if key.startswith("gsk_"):
        return "groq"
    if key.startswith("sk-or-"):
        return "openrouter"
    if key.startswith("xai-"):
        return "xai"
    if key.startswith("sk-"):
        return "openai"
    return "openai_compatible"


def _resolve_provider_and_key(settings: Settings) -> tuple[str, str | None]:
    requested = (settings.llm_provider or "auto").strip().lower()
    universal_key = (
        settings.llm_api_key.strip()
        if settings.llm_api_key and settings.llm_api_key.strip()
        else None
    )

    if requested == "auto":
        if universal_key:
            return detect_provider_from_key(universal_key), universal_key

        for provider_name, attr in _PROVIDER_KEY_ATTRS:
            val = getattr(settings, attr, None)
            if isinstance(val, str) and val.strip():
                return provider_name, val.strip()

        if settings.llm_base_url and settings.llm_base_url.strip():
            return "openai_compatible", None
        return "gemini", None

    # Explicit provider override
    if universal_key:
        return requested, universal_key

    key_map = dict(_PROVIDER_KEY_ATTRS)
    attr = key_map.get(requested)
    if attr:
        val = getattr(settings, attr, None)
        if isinstance(val, str) and val.strip():
            return requested, val.strip()

    return requested, None


def get_llm_provider(settings: Settings) -> ModelProvider:
    """Resolve and instantiate the active LLM ModelProvider from Settings."""
    provider, api_key = _resolve_provider_and_key(settings)
    model_override = (
        settings.llm_model.strip()
        if settings.llm_model and settings.llm_model.strip()
        else None
    )
    base_url_override = (
        settings.llm_base_url.strip()
        if settings.llm_base_url and settings.llm_base_url.strip()
        else None
    )

    if provider == "gemini":
        return GeminiProvider(
            api_key=api_key,
            model_override=model_override or settings.gemini_model_override,
        )

    default_base_url, default_model = PROVIDER_DEFAULTS.get(
        provider, PROVIDER_DEFAULTS["openai_compatible"]
    )
    resolved_base_url = base_url_override or default_base_url
    resolved_model = model_override or default_model

    if provider == "anthropic":
        return AnthropicProvider(
            api_key=api_key,
            model_id=resolved_model,
            base_url=resolved_base_url,
        )

    allow_no_key = provider == "ollama" or (
        provider == "openai_compatible" and bool(base_url_override)
    )
    return OpenAICompatibleProvider(
        api_key=api_key,
        base_url=resolved_base_url,
        model_id=resolved_model,
        provider_name=provider,
        allow_no_key=allow_no_key,
    )
