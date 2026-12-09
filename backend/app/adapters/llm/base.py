"""Provider-neutral LLM interface (no tool execution)."""

from __future__ import annotations

from typing import Protocol, TypeVar
from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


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
