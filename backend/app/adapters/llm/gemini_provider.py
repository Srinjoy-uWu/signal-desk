"""Gemini model provider using google-genai generate_content and runtime discovery."""

from __future__ import annotations

import asyncio
import random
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


def select_flash_models_from_list(
    models: list[object], *, max_candidates: int = 6
) -> list[str]:
    """Select up to max_candidates supported Flash-Lite (preferred) and Flash models."""
    candidates: list[tuple[tuple[int, int, tuple[int, ...]], str]] = []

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

        # Prefer explicit versioned models; prefer flash-lite first for higher Free Tier RPD quota
        nums = tuple(int(x) for x in re.findall(r"\d+", lower))
        if not nums:
            continue
        is_lite = 1 if "lite" in lower else 0
        is_stable = 1 if ("preview" not in lower and "exp" not in lower) else 0
        candidates.append(((is_lite, is_stable, nums), model_id))

    if any(item[0][2][0] >= 3 for item in candidates):
        candidates = [
            item
            for item in candidates
            if item[0][2][0] >= 3 and "2.5" not in item[1].lower()
        ]

    if not candidates:
        raise LLMUnavailableError(
            "No supported versioned Flash model with generateContent found via runtime discovery."
        )

    candidates.sort(key=lambda item: item[0], reverse=True)
    seen: set[str] = set()
    ordered: list[str] = []
    for _, model_id in candidates:
        if model_id not in seen:
            seen.add(model_id)
            ordered.append(model_id)
            if len(ordered) >= max_candidates:
                break
    return ordered


def select_flash_model_from_list(models: list[object]) -> str:
    """Select the top supported, versioned Flash model from google-genai models.list()."""
    return select_flash_models_from_list(models, max_candidates=1)[0]


class GeminiProvider:
    """Google GenAI SDK provider using generate_content only (no tools)."""

    provider_name = "gemini"

    def __init__(self, api_key: str | None) -> None:
        cleaned = (api_key or "").strip()
        if cleaned == "your_gemini_api_key_here":
            cleaned = ""
        self._api_key = cleaned or None
        self._client: genai.Client | None = None
        self._candidate_models: list[str] = []
        self._retired_models: set[str] = set()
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

    def discover_models(self) -> list[str]:
        """Discover up to 6 supported Flash-Lite/Flash models via client.models.list()."""
        if self._candidate_models:
            return list(self._candidate_models)
        client = self._get_client()
        try:
            models = list(client.models.list())
            ordered = select_flash_models_from_list(models, max_candidates=6)
            self._candidate_models = ordered
            self.selected_model_id = ordered[0]
            self.last_error = None
            return list(ordered)
        except LLMUnavailableError as exc:
            self.last_error = str(exc)
            raise
        except Exception as exc:
            msg = f"Gemini model discovery failed: {exc}"
            self.last_error = msg
            if "429" in str(exc) or "quota" in str(exc).lower() or "resource_exhausted" in str(exc).lower():
                raise LLMQuotaError(msg) from exc
            raise LLMUnavailableError(msg) from exc

    def discover_model(self) -> str:
        """Discover and return the primary supported Flash model."""
        if self.selected_model_id:
            return self.selected_model_id
        return self.discover_models()[0]

    @staticmethod
    def _is_503_unavailable(exc: Exception) -> bool:
        if isinstance(exc, asyncio.TimeoutError):
            return True
        text = str(exc).lower()
        return "503" in text or "unavailable" in text or "high demand" in text or "timed out" in text

    @staticmethod
    def _is_429_quota(exc: Exception) -> bool:
        text = str(exc).lower()
        return "429" in text or "quota" in text or "resource_exhausted" in text

    @staticmethod
    def _is_404_not_found(exc: Exception) -> bool:
        text = str(exc).lower()
        return "404" in text or "not_found" in text or "no longer available" in text

    async def generate_structured(
        self,
        *,
        system_instruction: str,
        user_prompt: str,
        response_schema: type[T],
    ) -> T:
        """Call client.aio.models.generate_content with 404/429/503 fallback across discovered models."""
        candidates = [
            m for m in self.discover_models() if m not in self._retired_models
        ]
        if self.selected_model_id and self.selected_model_id in candidates:
            ordered_models = [self.selected_model_id] + [
                m for m in candidates if m != self.selected_model_id
            ]
        else:
            ordered_models = candidates

        client = self._get_client()
        cleaned_schema = _strip_additional_properties(response_schema.model_json_schema())
        last_exc: Exception | None = None
        saw_quota = False

        for model_id in ordered_models:
            for attempt in range(2):
                try:
                    response = await asyncio.wait_for(
                        client.aio.models.generate_content(
                            model=model_id,
                            contents=user_prompt,
                            config=types.GenerateContentConfig(
                                system_instruction=system_instruction,
                                response_mime_type="application/json",
                                response_schema=cleaned_schema,
                                temperature=0.2,
                            ),
                        ),
                        timeout=12.0,
                    )
                    raw_text = getattr(response, "text", None)
                    if not raw_text:
                        raise LLMResponseError(
                            f"Gemini ({model_id}) returned an empty response."
                        )
                    try:
                        parsed = response_schema.model_validate_json(raw_text)
                    except ValidationError as exc:
                        raise LLMResponseError(
                            f"Gemini ({model_id}) output failed strict schema validation: {exc}"
                        ) from exc

                    self.selected_model_id = model_id
                    self.last_error = None
                    return parsed
                except LLMResponseError:
                    raise
                except Exception as exc:
                    last_exc = exc
                    msg = f"Gemini generate_content failed ({model_id}): {exc}"
                    self.last_error = msg
                    if self._is_404_not_found(exc):
                        self._retired_models.add(model_id)
                        if self.selected_model_id == model_id:
                            self.selected_model_id = None
                        break
                    if self._is_429_quota(exc):
                        saw_quota = True
                        break
                    if isinstance(exc, asyncio.TimeoutError):
                        break
                    if self._is_503_unavailable(exc):
                        if attempt == 0:
                            await asyncio.sleep(0.5)
                            continue
                        break
                    raise LLMUnavailableError(msg) from exc

        err_msg = f"All discovered Gemini Flash models failed ({ordered_models}): {last_exc}"
        if saw_quota:
            raise LLMQuotaError(err_msg)
        raise LLMUnavailableError(err_msg)
