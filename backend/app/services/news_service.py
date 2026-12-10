"""Best-effort live news ingestion via yfinance with TTL cache and injection sanitization."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from functools import lru_cache
import logging
import time
from typing import Any, Callable, Literal
from pydantic import BaseModel, Field
import yfinance as yf

from backend.app.core.audit import AuditLog, get_audit_log
from backend.app.services.sanitization import sanitize_untrusted_text

logger = logging.getLogger(__name__)


class NewsItem(BaseModel):
    """Sanitized real news item retrieved from Yahoo Finance."""

    title: str
    summary: str = ""
    publisher: str = "Yahoo Finance"
    published_at: str | None = None
    url: str
    sanitized_text: str
    injection_detected: bool = False
    removed_rules: list[str] = Field(default_factory=list)


class NewsFetchResult(BaseModel):
    """Result of a live or cached news lookup for a ticker."""

    symbol: str
    items: list[NewsItem] = Field(default_factory=list)
    fetched_at_utc: str
    cache_status: Literal["hit", "miss", "unavailable"]
    error: str | None = None


def _format_publish_time(raw_val: Any) -> str | None:
    """Normalize ISO strings or epoch timestamps into ISO-8601 UTC strings."""
    if raw_val is None:
        return None
    if isinstance(raw_val, (int, float)):
        try:
            return datetime.fromtimestamp(float(raw_val), tz=timezone.utc).isoformat()
        except (OSError, OverflowError, ValueError):
            return None
    if isinstance(raw_val, str) and raw_val.strip():
        return raw_val.strip()
    return None


def _default_yfinance_news_fetcher(symbol: str, count: int) -> list[dict[str, Any]]:
    """Fetch raw news items from yfinance Ticker."""
    ticker = yf.Ticker(symbol)
    raw_items: Any = None
    if hasattr(ticker, "get_news"):
        try:
            raw_items = ticker.get_news(count=count)
        except TypeError:
            raw_items = ticker.get_news()
    if not raw_items:
        raw_items = getattr(ticker, "news", None)
    if not isinstance(raw_items, list):
        return []
    return [item for item in raw_items if isinstance(item, dict)][:count]


def parse_and_sanitize_news_items(
    raw_items: list[dict[str, Any]],
    *,
    symbol: str,
    max_items: int = 5,
    audit_log: AuditLog | None = None,
) -> list[NewsItem]:
    """Parse nested or flat yfinance news dicts and sanitize all text."""
    parsed: list[NewsItem] = []
    for raw in raw_items[:max_items]:
        if not isinstance(raw, dict):
            continue
        content = raw.get("content") if isinstance(raw.get("content"), dict) else {}

        raw_title = str(content.get("title") or raw.get("title") or "").strip()
        raw_summary = str(
            content.get("summary")
            or content.get("description")
            or raw.get("summary")
            or ""
        ).strip()
        if not raw_title and not raw_summary:
            continue

        provider_obj = content.get("provider")
        if isinstance(provider_obj, dict) and provider_obj.get("displayName"):
            publisher = str(provider_obj["displayName"]).strip()
        else:
            publisher = str(raw.get("publisher") or "Yahoo Finance").strip() or "Yahoo Finance"

        published_at = _format_publish_time(
            content.get("pubDate")
            or content.get("displayTime")
            or raw.get("providerPublishTime")
        )

        canonical_obj = content.get("canonicalUrl")
        click_obj = content.get("clickThroughUrl")
        raw_url = ""
        if isinstance(canonical_obj, dict) and canonical_obj.get("url"):
            raw_url = str(canonical_obj["url"]).strip()
        elif isinstance(click_obj, dict) and click_obj.get("url"):
            raw_url = str(click_obj["url"]).strip()
        elif raw.get("link"):
            raw_url = str(raw["link"]).strip()
        url = raw_url or f"https://finance.yahoo.com/quote/{symbol}/news"

        if raw_summary and raw_summary.lower() != raw_title.lower():
            combined_raw = f"{raw_title}. {raw_summary}"
        else:
            combined_raw = raw_title or raw_summary

        sanitized = sanitize_untrusted_text(
            combined_raw,
            source=f"yfinance_news:{symbol}",
            audit_log=audit_log,
        )
        if not sanitized.sanitized_text:
            continue

        safe_title = sanitized.sanitized_text if sanitized.injection_detected else raw_title
        safe_summary = "" if sanitized.injection_detected else raw_summary
        parsed.append(
            NewsItem(
                title=safe_title or sanitized.sanitized_text,
                summary=safe_summary,
                publisher=publisher,
                published_at=published_at,
                url=url,
                sanitized_text=sanitized.sanitized_text,
                injection_detected=sanitized.injection_detected,
                removed_rules=list(sanitized.matched_rules),
            )
        )
    return parsed


class NewsService:
    """In-memory TTL-cached live news service backed by yfinance."""

    def __init__(
        self,
        *,
        ttl_seconds: int = 900,
        timeout_seconds: float = 5.0,
        max_items: int = 5,
        fetcher: Callable[[str, int], list[dict[str, Any]]] | None = None,
        audit_log: AuditLog | None = None,
    ) -> None:
        self.ttl_seconds = ttl_seconds
        self.timeout_seconds = timeout_seconds
        self.max_items = max_items
        self._fetcher = fetcher or _default_yfinance_news_fetcher
        self._audit_log = audit_log
        self._cache: dict[str, tuple[float, NewsFetchResult]] = {}
        self.last_fetched_at: str | None = None
        self.last_error: str | None = None
        self.has_attempted: bool = False

    def _fetch_sync(self, symbol: str) -> NewsFetchResult:
        now_utc = datetime.now(timezone.utc).isoformat()
        raw_items = self._fetcher(symbol, self.max_items)
        items = parse_and_sanitize_news_items(
            raw_items,
            symbol=symbol,
            max_items=self.max_items,
            audit_log=self._audit_log or get_audit_log(),
        )
        return NewsFetchResult(
            symbol=symbol,
            items=items,
            fetched_at_utc=now_utc,
            cache_status="miss",
            error=None,
        )

    async def get_news_async(
        self, symbol: str, *, force_refresh: bool = False
    ) -> NewsFetchResult:
        """Fetch cached or live sanitized news headlines without blocking analysis."""
        now_mono = time.monotonic()
        if not force_refresh and symbol in self._cache:
            cached_at, cached_result = self._cache[symbol]
            if (now_mono - cached_at) < self.ttl_seconds:
                return cached_result.model_copy(update={"cache_status": "hit"})

        self.has_attempted = True
        try:
            result = await asyncio.wait_for(
                asyncio.to_thread(self._fetch_sync, symbol),
                timeout=self.timeout_seconds,
            )
            self._cache[symbol] = (now_mono, result)
            self.last_fetched_at = result.fetched_at_utc
            self.last_error = None
            return result
        except Exception as exc:
            err_msg = f"{type(exc).__name__}: {exc}"
            logger.warning("News fetch failed for %s: %s", symbol, err_msg)
            self.last_error = err_msg
            return NewsFetchResult(
                symbol=symbol,
                items=[],
                fetched_at_utc=datetime.now(timezone.utc).isoformat(),
                cache_status="unavailable",
                error=err_msg,
            )

    def status_summary(self) -> tuple[str, str]:
        """Return (status, detail) for /api/status."""
        cached_symbols = len(self._cache)
        total_headlines = sum(len(res.items) for _, res in self._cache.values())
        if not self.has_attempted:
            return (
                "configured",
                "yfinance news feed ready (fetches on company analysis).",
            )
        if self.last_error and cached_symbols == 0:
            return ("degraded", f"yfinance news unavailable: {self.last_error}")
        if self.last_error:
            return (
                "degraded",
                f"yfinance news degraded ({cached_symbols} tickers, {total_headlines} headlines cached; last error: {self.last_error}).",
            )
        return (
            "live",
            f"yfinance news connected ({cached_symbols} tickers cached, {total_headlines} headlines).",
        )


@lru_cache(maxsize=1)
def get_news_service() -> NewsService:
    """Singleton NewsService instance."""
    return NewsService()
