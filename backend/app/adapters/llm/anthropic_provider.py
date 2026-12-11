"""Anthropic Claude Messages API provider using httpx."""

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


class AnthropicProvider:
    """Async Messages API adapter for Anthropic Claude models."""

    provider_name = "anthropic"

    def __init__(
        self,
        *,
        api_key: str | None,
        model_id: str = "claude-3-5-sonnet-latest",
        base_url: str = "https://api.anthropic.com/v1",
        timeout_seconds: float = 25.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._api_key = api_key.strip() if api_key and api_key.strip() else None
        self._model_id = model_id
        self._base_url = base_url.rstrip("/")
        self._timeout_seconds = timeout_seconds
        self._transport = transport
        self.is_configured = bool(self._api_key)
        self.selected_model_id: str | None = self._model_id if self.is_configured else None
        self.last_error: str | None = None
        self._rate_limit_until: float = 0.0
        self._cooldown_seconds: float = 60.0

    @property
    def key_fingerprint(self) -> str:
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
            raise LLMUnavailableError("ANTHROPIC_API_KEY is not configured.")
        self.selected_model_id = self._model_id
        return self._model_id

    async def generate_structured(
        self,
        *,
        system_instruction: str,
        user_prompt: str,
        response_schema: type[T],
    ) -> T:
        if not self.is_configured or not self._api_key:
            raise LLMUnavailableError("ANTHROPIC_API_KEY is not configured.")

        schema_json = json.dumps(response_schema.model_json_schema(), ensure_ascii=False)
        full_system = (
            f"{system_instruction}\n\n"
            "Return ONLY a single valid JSON object strictly matching this JSON Schema "
            "(no markdown fences, no commentary, no extra keys):\n"
            f"{schema_json}"
        )

        headers = {
            "x-api-key": self._api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }
        payload = {
            "model": self._model_id,
            "max_tokens": 2048,
            "temperature": 0.2,
            "system": full_system,
            "messages": [{"role": "user", "content": user_prompt}],
        }
        url = f"{self._base_url}/messages"

        client_kwargs: dict[str, Any] = {"timeout": self._timeout_seconds}
        if self._transport is not None:
            client_kwargs["transport"] = self._transport

        last_exc: Exception | None = None
        saw_quota = False

        async with httpx.AsyncClient(**client_kwargs) as client:
            for attempt in range(3):
                try:
                    resp = await client.post(url, headers=headers, json=payload)
                    if resp.status_code == 429:
                        saw_quota = True
                        self._rate_limit_until = time.monotonic() + self._cooldown_seconds
                        last_exc = LLMQuotaError(
                            f"Anthropic ({self._model_id}) returned HTTP 429."
                        )
                        if attempt < 2:
                            base_delay = 1.5 if attempt == 0 else 3.5
                            await asyncio.sleep(base_delay + random.uniform(0.0, 0.5))
                            continue
                        break

                    if resp.status_code in (503, 529):
                        last_exc = LLMUnavailableError(
                            f"Anthropic ({self._model_id}) returned HTTP {resp.status_code}."
                        )
                        if attempt < 2:
                            base_delay = 1.5 if attempt == 0 else 3.5
                            await asyncio.sleep(base_delay + random.uniform(0.0, 0.5))
                            continue
                        break

                    if resp.status_code >= 400:
                        msg = f"Anthropic ({self._model_id}) HTTP {resp.status_code}: {resp.text[:300]}"
                        self.last_error = msg
                        raise LLMUnavailableError(msg)

                    data = resp.json()
                    blocks = data.get("content") or []
                    text_parts = [
                        b.get("text", "")
                        for b in blocks
                        if isinstance(b, dict) and b.get("type") == "text"
                    ]
                    raw_text = "\n".join(p for p in text_parts if p).strip()
                    if not raw_text:
                        raise LLMResponseError(
                            f"Anthropic ({self._model_id}) returned empty content."
                        )
                    parsed = extract_json_and_validate(
                        raw_text,
                        response_schema,
                        f"Anthropic ({self._model_id})",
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
                    msg = f"Anthropic ({self._model_id}) error: {exc}"
                    self.last_error = msg
                    raise LLMUnavailableError(msg) from exc

        err_msg = f"Anthropic ({self._model_id}) failed: {last_exc}"
        self.last_error = err_msg
        if saw_quota:
            raise LLMQuotaError(err_msg)
        raise LLMUnavailableError(err_msg)
