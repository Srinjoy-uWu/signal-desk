"""Provider-neutral LLM interface (no tool execution)."""

from __future__ import annotations

import hashlib
import re
from typing import Protocol, TypeVar
from pydantic import BaseModel, ValidationError

T = TypeVar("T", bound=BaseModel)

_CODE_FENCE_RE = re.compile(r"^```(?:json)?\s*(.*?)\s*```$", re.DOTALL | re.IGNORECASE)


def compute_key_fingerprint(api_key: str | None) -> str:
    """Return a non-secret short SHA-256 fingerprint for an API key."""
    if not api_key or not api_key.strip():
        return "unconfigured"
    return hashlib.sha256(api_key.strip().encode("utf-8")).hexdigest()[:10]


def extract_json_and_validate(
    raw_text: str,
    response_schema: type[T],
    provider_label: str,
) -> T:
    """Strip markdown code fences if present and validate JSON against response_schema."""
    text = (raw_text or "").strip()
    if not text:
        raise LLMResponseError(f"{provider_label} returned an empty response.")

    fence_match = _CODE_FENCE_RE.match(text)
    if fence_match:
        text = fence_match.group(1).strip()

    try:
        return response_schema.model_validate_json(text)
    except ValidationError as first_exc:
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end > start:
            candidate = text[start : end + 1]
            try:
                return response_schema.model_validate_json(candidate)
            except ValidationError:
                pass
        raise LLMResponseError(
            f"{provider_label} output failed strict schema validation: {first_exc}"
        ) from first_exc


class LLMUnavailableError(RuntimeError):
    """Raised when the LLM provider is unconfigured, unreachable, or has no supported model."""


class LLMQuotaError(LLMUnavailableError):
    """Raised when the LLM provider rejects a request due to quota or rate limits."""


class LLMResponseError(RuntimeError):
    """Raised when the LLM returns invalid or schema-violating output."""


class ModelProvider(Protocol):
    """Interface for structured text generation without tool execution."""

    provider_name: str
    is_configured: bool
    selected_model_id: str | None

    def discover_model(self) -> str:
        """Discover and return a supported model ID at runtime."""
        ...

    async def generate_structured(
        self,
        *,
        system_instruction: str,
        user_prompt: str,
        response_schema: type[T],
    ) -> T:
        """Generate structured JSON validated against response_schema."""
        ...
