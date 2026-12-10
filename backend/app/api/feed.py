"""Shock Lab / Feed API routes (Stage 4)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel

from backend.app.api.analysis import get_debate_orchestrator
from backend.app.services.agents import DebateOrchestrator
from backend.app.services.market_service import MarketService, get_market_service
from backend.app.services.news_service import NewsService, get_news_service
from backend.app.services.pdf_extractor import PDFExtractionError
from backend.app.services.shock_lab import (
    FeedItem,
    ShockLabService,
    ShockRerunResponse,
    get_shock_lab_service,
)

router = APIRouter(prefix="/api/feed", tags=["shock-lab"])


class CreateFeedItemRequest(BaseModel):
    """Plain-text / optional URL Feed item payload."""

    headline: str
    body: str
    source: str = "judge-supplied"
    url: str | None = None


class RerunRequest(BaseModel):
    """Optional target symbol for Shock Lab rerun."""

    symbol: str = "HDFCBANK.NS"


@router.get("", response_model=list[FeedItem])
def list_feed_items(
    service: ShockLabService = Depends(get_shock_lab_service),
) -> list[FeedItem]:
    """List all Feed items with trust badges, verification state, and sanitization logs."""
    return service.list_items()


@router.post("", response_model=FeedItem)
def create_feed_item(
    payload: CreateFeedItemRequest,
    service: ShockLabService = Depends(get_shock_lab_service),
) -> FeedItem:
    """Add a plain-text Feed item (initially UNVERIFIED and UNTRUSTED_SANITIZED)."""
    if not payload.headline.strip() or not payload.body.strip():
        raise HTTPException(
            status_code=400, detail="Both headline and body are required."
        )
    return service.add_text_item(
        headline=payload.headline,
        body=payload.body,
        source=payload.source,
        url=payload.url,
    )


@router.post("/upload-pdf", response_model=FeedItem)
async def upload_pdf_feed_item(
    file: UploadFile = File(...),
    headline: str | None = Form(default=None),
    source: str = Form(default="uploaded-pdf"),
    service: ShockLabService = Depends(get_shock_lab_service),
) -> FeedItem:
    """Extract offline PDF text with page provenance, sanitize, and register UNVERIFIED."""
    filename = file.filename or "document.pdf"
    data = await file.read()
    try:
        return service.add_pdf_item(
            data=data,
            filename=filename,
            headline=headline,
            source=source,
        )
    except PDFExtractionError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/{item_id}/verify", response_model=FeedItem)
def verify_feed_item(
    item_id: str,
    symbol: str = "HDFCBANK.NS",
    service: ShockLabService = Depends(get_shock_lab_service),
    market_service: MarketService = Depends(get_market_service),
) -> FeedItem:
    """Verify a Feed item against allowlisted sources and Stage 1 market data."""
    if service.get_item(item_id) is None:
        raise HTTPException(status_code=404, detail=f"Feed item '{item_id}' not found.")
    return service.verify_feed_item(
        item_id, market_service=market_service, symbol=symbol
    )


@router.post("/{item_id}/rerun", response_model=ShockRerunResponse)
async def rerun_feed_item(
    item_id: str,
    payload: RerunRequest | None = None,
    service: ShockLabService = Depends(get_shock_lab_service),
    market_service: MarketService = Depends(get_market_service),
    orchestrator: DebateOrchestrator = Depends(get_debate_orchestrator),
    news_service: NewsService = Depends(get_news_service),
) -> ShockRerunResponse:
    """Run side-by-side Base vs Scenario rerun reusing cached Base analyst outputs."""
    if service.get_item(item_id) is None:
        raise HTTPException(status_code=404, detail=f"Feed item '{item_id}' not found.")
    target_symbol = payload.symbol if payload else "HDFCBANK.NS"
    return await service.rerun_with_feed_item(
        item_id,
        symbol=target_symbol,
        market_service=market_service,
        orchestrator=orchestrator,
        news_service=news_service,
    )
