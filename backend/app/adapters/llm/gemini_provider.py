"""Gemini model provider using google-genai generate_content and runtime discovery."""

from __future__ import annotations

import re
from typing import TypeVar
from google import genai
from google.genai import types
from pydantic import BaseModel, ValidationError

from backend.app.adapters.llm.base import (
    LLMQuotaError,
    LLMResponseError,
    LLMUnavailableError,
)

T = TypeVar("T", bound=BaseModel)


def _strip_additional_properties(schema: object) -> object:
    """Recursively remove additionalProperties so Gemini Schema proto accepts it."""
    if isinstance(schema, dict):
        return {
            k: _strip_additional_properties(v)
            for k, v in schema.items()
            if k != "additionalProperties"
        }
    if isinstance(schema, list):
        return [_strip_additional_properties(item) for item in schema]
    return schema

_DISALLOWED_MODEL_KEYWORDS = (
    "latest",
    "tts",
    "image",
    "audio",
    "embedding",
    "aqa",
    "imagen",
    "veo",
    "robotics",
    "computer-use",
)


def select_flash_model_from_list(models: list[object]) -> str:
    """Select a supported, versioned Flash model from google-genai models.list()."""
    candidates: list[tuple[tuple[int, ...], str]] = []

    for m in models:
        raw_name = getattr(m, "name", None) or ""
        model_id = raw_name.removeprefix("models/")
        lower = model_id.lower()

        if "flash" not in lower:
            continue
        if any(bad in lower for bad in _DISALLOWED_MODEL_KEYWORDS):
            continue

        actions = (
            getattr(m, "supported_actions", None)
            or getattr(m, "supported_generation_methods", None)
            or []
        )
        if actions and not any("generatecontent" in str(a).lower() for a in actions):
            continue

        # Prefer explicit versioned flash models (e.g., gemini-2.5-flash, gemini-2.0-flash)
        nums = tuple(int(x) for x in re.findall(r"\d+", lower))
        if not nums:
            continue
        # Deprioritize -lite/-exp/-preview slightly relative to main versioned flash of same gen
        penalty = 0 if ("lite" not in lower and "preview" not in lower and "exp" not in lower) else -1
        candidates.append((nums + (penalty,), model_id))

    if not candidates:
        raise LLMUnavailableError(
            "No supported versioned Flash model with generateContent found via runtime discovery."
        )

    candidates.sort(key=lambda item: item[0], reverse=True)
    return candidates[0][1]


class GeminiProvider:
    """Google GenAI SDK provider using generate_content only (no tools)."""

    provider_name = "gemini"

    def __init__(self, api_key: str | None) -> None:
        cleaned = (api_key or "").strip()
        if cleaned == "your_gemini_api_key_here":
            cleaned = ""
        self._api_key = cleaned or None
        self._client: genai.Client | None = None
        self.selected_model_id: str | None = None
        self.last_error: str | None = None

    @property
    def is_configured(self) -> bool:
        return self._api_key is not None

    def _get_client(self) -> genai.Client:
        if not self._api_key:
            raise LLMUnavailableError("GEMINI_API_KEY is not configured.")
        if self._client is None:
            self._client = genai.Client(api_key=self._api_key)
        return self._client

    def discover_model(self) -> str:
        """Discover a supported Flash model via client.models.list()."""
        if self.selected_model_id:
            return self.selected_model_id
        client = self._get_client()
        try:
            models = list(client.models.list())
            model_id = select_flash_model_from_list(models)
            self.selected_model_id = model_id
            self.last_error = None
            return model_id
        except LLMUnavailableError as exc:
            self.last_error = str(exc)
            raise
        except Exception as exc:
            msg = f"Gemini model discovery failed: {exc}"
            self.last_error = msg
            if "429" in str(exc) or "quota" in str(exc).lower() or "resource_exhausted" in str(exc).lower():
                raise LLMQuotaError(msg) from exc
            raise LLMUnavailableError(msg) from exc

    async def generate_structured(
        self,
        *,
        system_instruction: str,
        user_prompt: str,
        response_schema: type[T],
    ) -> T:
        """Call client.aio.models.generate_content with strict JSON schema output."""
        model_id = self.discover_model()
        client = self._get_client()
        cleaned_schema = _strip_additional_properties(response_schema.model_json_schema())
        try:
            response = await client.aio.models.generate_content(
                model=model_id,
                contents=user_prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    response_mime_type="application/json",
                    response_schema=cleaned_schema,
                    temperature=0.2,
                ),
            )
        except Exception as exc:
            msg = f"Gemini generate_content failed ({model_id}): {exc}"
            self.last_error = msg
            lower = str(exc).lower()
            if "429" in lower or "quota" in lower or "resource_exhausted" in lower or "rate" in lower:
                raise LLMQuotaError(msg) from exc
            raise LLMUnavailableError(msg) from exc

        raw_text = getattr(response, "text", None)
        if not raw_text:
            raise LLMResponseError(f"Gemini ({model_id}) returned an empty response.")

        try:
            return response_schema.model_validate_json(raw_text)
        except ValidationError as exc:
            raise LLMResponseError(
                f"Gemini ({model_id}) output failed strict schema validation: {exc}"
            ) from exc
