"""Structured in-memory audit log for Stage 4 security and rerun events."""

from __future__ import annotations

from datetime import datetime, timezone
from functools import lru_cache
from typing import Any, Literal
from uuid import uuid4
from pydantic import BaseModel, Field


AuditEventType = Literal[
    "sanitization",
    "verification",
    "shock_rerun",
    "portfolio_revalidation",
]


class AuditEvent(BaseModel):
    """Single immutable audit record."""

    event_id: str
    event_type: AuditEventType
    timestamp_utc: str
    source: str
    summary: str
    details: dict[str, Any] = Field(default_factory=dict)


class AuditLog:
    """In-memory structured audit log."""

    def __init__(self) -> None:
        self._events: list[AuditEvent] = []

    def record(
        self,
        *,
        event_type: AuditEventType,
        source: str,
        summary: str,
        details: dict[str, Any] | None = None,
    ) -> AuditEvent:
        event = AuditEvent(
            event_id=f"AUD-{uuid4().hex[:10]}",
            event_type=event_type,
            timestamp_utc=datetime.now(timezone.utc).isoformat(),
            source=source,
            summary=summary,
            details=details or {},
        )
        self._events.append(event)
        return event

    def list_events(
        self, event_type: AuditEventType | None = None, *, limit: int = 100
    ) -> list[AuditEvent]:
        items = self._events
        if event_type is not None:
            items = [e for e in items if e.event_type == event_type]
        return list(reversed(items[-limit:]))

    def stats(self) -> dict[str, int]:
        counts: dict[str, int] = {
            "total": len(self._events),
            "sanitization": 0,
            "verification": 0,
            "shock_rerun": 0,
            "portfolio_revalidation": 0,
        }
        for e in self._events:
            counts[e.event_type] = counts.get(e.event_type, 0) + 1
        return counts


@lru_cache(maxsize=1)
def get_audit_log() -> AuditLog:
    """Return singleton AuditLog instance."""
    return AuditLog()
