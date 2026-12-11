"""OpenAI-compatible LLM provider supporting OpenAI, Groq, OpenRouter, DeepSeek, xAI, Mistral, Together, Ollama, and custom endpoints."""

from __future__ import annotations

import asyncio
import json
import random
import time
from typing import Any, TypeVar
import httpx
from pydantic import BaseModel

from backend.app.adapters.llm.base import (
    LLMQuotaError,
    LLMResponseError,
    LLMUnavailableError,
    compute_key_fingerprint,
    extract_json_and_validate,
)

T = TypeVar("T", bound=BaseModel)


class OpenAICompatibleProvider:
    """Async chat-completions adapter for OpenAI-compatible HTTP endpoints."""

    def __init__(
        self,
        *,
        api_key: str | None,
        base_url: str,
        model_id: str,
        provider_name: str = "openai_compatible",
        allow_no_key: bool = False,
        timeout_seconds: float = 25.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._api_key = api_key.strip() if api_key and api_key.strip() else None
        self._base_url = base_url.rstrip("/")
        self._model_id = model_id
        self.provider_name = provider_name
        self._allow_no_key = allow_no_key
        self._timeout_seconds = timeout_seconds
        self._transport = transport
        self.is_configured = bool(self._api_key) or self._allow_no_key
        self.selected_model_id: str | None = self._model_id if self.is_configured else None
        self.last_error: str | None = None
        self._rate_limit_until: float = 0.0
        self._cooldown_seconds: float = 60.0

    @property
    def key_fingerprint(self) -> str:
        """Non-secret short fingerprint of the active API key."""
        if self._allow_no_key and not self._api_key:
            return "local-nokey"
        return compute_key_fingerprint(self._api_key)

    @property
    def candidate_models(self) -> list[str]:
        return [self._model_id] if self.is_configured else []

    @property
    def recommended_concurrency(self) -> int:
        if time.monotonic() < self._rate_limit_until:
            return 1
        return 2

    def discover_model(self) -> str:
        if not self.is_configured:
            raise LLMUnavailableError(f"{self.provider_name} API key is not configured.")
        self.selected_model_id = self._model_id
        return self._model_id

    async def generate_structured(
        self,
        *,
        system_instruction: str,
        user_prompt: str,
        response_schema: type[T],
    ) -> T:
        if not self.is_configured:
            raise LLMUnavailableError(f"{self.provider_name} API key is not configured.")

        schema_json = json.dumps(response_schema.model_json_schema(), ensure_ascii=False)
        full_system = (
            f"{system_instruction}\n\n"
            "Return ONLY a single valid JSON object strictly matching this JSON Schema "
            "(no markdown, no extra keys):\n"
            f"{schema_json}"
        )

        headers: dict[str, str] = {"Content-Type": "application/json"}
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"

        url = f"{self._base_url}/chat/completions"
        use_response_format = True
        last_exc: Exception | None = None
        saw_quota = False

        client_kwargs: dict[str, Any] = {"timeout": self._timeout_seconds}
        if self._transport is not None:
            client_kwargs["transport"] = self._transport

        async with httpx.AsyncClient(**client_kwargs) as client:
            for attempt in range(3):
                payload: dict[str, Any] = {
                    "model": self._model_id,
                    "messages": [
                        {"role": "system", "content": full_system},
                        {"role": "user", "content": user_prompt},
                    ],
                    "temperature": 0.2,
                }
                if use_response_format:
                    payload["response_format"] = {"type": "json_object"}

                try:
                    resp = await client.post(url, headers=headers, json=payload)
                    if resp.status_code in (400, 422) and use_response_format:
                        body_lower = resp.text.lower()
                        if "response_format" in body_lower or "json_object" in body_lower:
                            use_response_format = False
                            payload.pop("response_format", None)
                            resp = await client.post(url, headers=headers, json=payload)

                    if resp.status_code == 429:
                        saw_quota = True
                        self._rate_limit_until = time.monotonic() + self._cooldown_seconds
                        last_exc = LLMQuotaError(
                            f"{self.provider_name} ({self._model_id}) returned HTTP 429."
                        )
                        if attempt < 2:
                            base_delay = 1.5 if attempt == 0 else 3.5
                            await asyncio.sleep(base_delay + random.uniform(0.0, 0.5))
                            continue
                        break

                    if resp.status_code in (502, 503, 504):
                        last_exc = LLMUnavailableError(
                            f"{self.provider_name} ({self._model_id}) returned HTTP {resp.status_code}."
                        )
                        if attempt < 2:
                            base_delay = 1.5 if attempt == 0 else 3.5
                            await asyncio.sleep(base_delay + random.uniform(0.0, 0.5))
                            continue
                        break

                    if resp.status_code >= 400:
                        msg = f"{self.provider_name} ({self._model_id}) HTTP {resp.status_code}: {resp.text[:300]}"
                        self.last_error = msg
                        raise LLMUnavailableError(msg)

                    data = resp.json()
                    choices = data.get("choices") or []
                    if not choices:
                        raise LLMResponseError(
                            f"{self.provider_name} ({self._model_id}) returned no choices."
                        )
                    content = (choices[0].get("message") or {}).get("content") or ""
                    parsed = extract_json_and_validate(
                        content,
                        response_schema,
                        f"{self.provider_name} ({self._model_id})",
                    )
                    self.selected_model_id = self._model_id
                    self.last_error = None
                    return parsed

                except (LLMResponseError, LLMUnavailableError):
                    raise
                except (httpx.TimeoutException, httpx.TransportError) as exc:
                    last_exc = exc
                    if attempt < 2:
                        base_delay = 1.5 if attempt == 0 else 3.5
                        await asyncio.sleep(base_delay + random.uniform(0.0, 0.5))
                        continue
                    break
                except Exception as exc:
                    msg = f"{self.provider_name} ({self._model_id}) error: {exc}"
                    self.last_error = msg
                    raise LLMUnavailableError(msg) from exc

        err_msg = f"{self.provider_name} ({self._model_id}) failed: {last_exc}"
        self.last_error = err_msg
        if saw_quota:
            raise LLMQuotaError(err_msg)
        raise LLMUnavailableError(err_msg)
