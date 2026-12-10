"""Gemini model provider using google-genai generate_content and runtime discovery."""

from __future__ import annotations

import asyncio
import hashlib
import random
import re
import time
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


def compute_key_fingerprint(api_key: str | None) -> str:
    """Return a non-secret 12-char SHA-256 fingerprint for an API key."""
    cleaned = (api_key or "").strip()
    if not cleaned or cleaned == "your_gemini_api_key_here":
        return "unconfigured"
    return hashlib.sha256(cleaned.encode("utf-8")).hexdigest()[:12]


def select_flash_models_from_list(
    models: list[object],
    *,
    max_candidates: int = 6,
    model_override: str | None = None,
) -> list[str]:
    """Select up to max_candidates supported Gemini models ordered by key capability."""
    candidates: list[tuple[tuple[int, int, int, tuple[int, ...]], str]] = []

    for m in models:
        raw_name = getattr(m, "name", None) or ""
        model_id = raw_name.removeprefix("models/")
        lower = model_id.lower()

        if "gemini" not in lower:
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

        nums = tuple(int(x) for x in re.findall(r"\d+", lower))
        if not nums:
            continue

        major = nums[0]
        is_stable = 1 if ("preview" not in lower and "exp" not in lower) else 0
        if major >= 4:
            # Prefer 4.x general-purpose models (e.g. gemini-4-hydrogen, gemini-4-neon)
            tier_rank = 3
            sub_rank = 2 if "hydrogen" in lower else (1 if "neon" in lower else 0)
        elif "lite" in lower:
            tier_rank = 2
            sub_rank = 1
        elif "flash" in lower:
            tier_rank = 1
            sub_rank = 1
        elif "pro" in lower:
            tier_rank = 0
            sub_rank = 0
        else:
            continue

        candidates.append(((1 if major >= 4 else 0, tier_rank, is_stable, nums + (sub_rank,)), model_id))

    if any(item[0][3][0] >= 3 for item in candidates):
        candidates = [
            item
            for item in candidates
            if item[0][3][0] >= 3 and "2.5" not in item[1].lower()
        ]

    if not candidates:
        raise LLMUnavailableError(
            "No supported versioned Gemini model with generateContent found via runtime discovery."
        )

    candidates.sort(key=lambda item: item[0], reverse=True)
    seen: set[str] = set()
    ordered: list[str] = []

    if model_override and model_override.strip():
        ov = model_override.strip().removeprefix("models/")
        ordered.append(ov)
        seen.add(ov)

    for _, model_id in candidates:
        if model_id not in seen:
            seen.add(model_id)
            ordered.append(model_id)
            if len(ordered) >= max_candidates:
                break
    return ordered


def select_flash_model_from_list(models: list[object]) -> str:
    """Select the top supported, versioned Gemini model from google-genai models.list()."""
    return select_flash_models_from_list(models, max_candidates=1)[0]


class GeminiProvider:
    """Google GenAI SDK provider using generate_content only (no tools)."""

    provider_name = "gemini"

    def __init__(
        self,
        api_key: str | None,
        *,
        model_override: str | None = None,
        cooldown_seconds: float = 60.0,
    ) -> None:
        self._api_key: str | None = None
        self._key_fingerprint: str = "unconfigured"
        self._model_override = (model_override or "").strip() or None
        self._cooldown_seconds = cooldown_seconds
        self._client: genai.Client | None = None
        self._candidate_models: list[str] = []
        self._retired_models: set[str] = set()
        self._rate_limit_until: float = 0.0
        self.selected_model_id: str | None = None
        self.last_error: str | None = None
        self.refresh_api_key(api_key)

    def refresh_api_key(self, api_key: str | None) -> None:
        """Scope discovery and caches to the active API key fingerprint."""
        cleaned = (api_key or "").strip()
        if cleaned == "your_gemini_api_key_here":
            cleaned = ""
        new_key = cleaned or None
        new_fp = compute_key_fingerprint(new_key)
        if new_fp != self._key_fingerprint:
            self._api_key = new_key
            self._key_fingerprint = new_fp
            self._client = None
            self._candidate_models = []
            self._retired_models = set()
            self._rate_limit_until = 0.0
            self.selected_model_id = None
            self.last_error = None

    @property
    def key_fingerprint(self) -> str:
        return self._key_fingerprint

    @property
    def is_configured(self) -> bool:
        return self._api_key is not None

    @property
    def candidate_models(self) -> list[str]:
        return list(self._candidate_models)

    @property
    def recommended_concurrency(self) -> int:
        """Tier-adaptive concurrency: steps down to 1 on recent 429; 4 on higher-tier models."""
        if time.monotonic() < self._rate_limit_until:
            return 1
        model_lower = (self.selected_model_id or "").lower()
        if "gemini-4" in model_lower or "pro" in model_lower or "3.8-flash" in model_lower:
            return 4
        return 2

    def _get_client(self) -> genai.Client:
        if not self._api_key:
            raise LLMUnavailableError("GEMINI_API_KEY is not configured.")
        if self._client is None:
            self._client = genai.Client(api_key=self._api_key)
        return self._client

    def discover_models(self) -> list[str]:
        """Discover up to 6 supported Gemini models via client.models.list()."""
        if self._candidate_models:
            return list(self._candidate_models)
        client = self._get_client()
        try:
            models = list(client.models.list())
            ordered = select_flash_models_from_list(
                models,
                max_candidates=6,
                model_override=self._model_override,
            )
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
            if self._is_429_quota(exc):
                self._rate_limit_until = time.monotonic() + self._cooldown_seconds
                raise LLMQuotaError(msg) from exc
            raise LLMUnavailableError(msg) from exc

    def discover_model(self) -> str:
        """Discover and return the primary supported model."""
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
        """Call client.aio.models.generate_content with 404/429/503/Timeout fallback."""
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
            for attempt in range(3):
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
                        self._rate_limit_until = time.monotonic() + self._cooldown_seconds
                        break
                    if isinstance(exc, asyncio.TimeoutError):
                        break
                    if self._is_503_unavailable(exc):
                        if attempt < 2:
                            base_delay = 1.5 if attempt == 0 else 3.5
                            await asyncio.sleep(base_delay + random.uniform(0.0, 0.5))
                            continue
                        break
                    raise LLMUnavailableError(msg) from exc

        err_msg = f"All discovered Gemini models failed ({ordered_models}): {last_exc}"
        if saw_quota:
            raise LLMQuotaError(err_msg)
        raise LLMUnavailableError(err_msg)
