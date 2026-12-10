"""FastAPI entry point for SIGNAL DESK with single-origin static SPA serving."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
import logging
import os
from pathlib import Path
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend.app.api.analysis import router as analysis_router
from backend.app.api.feed import router as feed_router
from backend.app.api.health import router as health_router
from backend.app.api.market import router as market_router
from backend.app.api.portfolio import router as portfolio_router
from backend.app.core.config import get_settings
from backend.app.services.market_service import get_market_service

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
FRONTEND_DIST = PROJECT_ROOT / "frontend" / "dist"


def create_app(
    frontend_dist: Path | None = None,
    *,
    enable_warmup: bool = False,
) -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()

    @asynccontextmanager
    async def _lifespan(_app: FastAPI):
        warmup_task: asyncio.Task[None] | None = None
        if enable_warmup and not os.environ.get("PYTEST_CURRENT_TEST"):
            async def _warmup() -> None:
                try:
                    svc = get_market_service()
                    await svc.get_many_snapshots_async(
                        settings.watchlist_symbols + settings.index_symbols,
                        force_refresh=False,
                        max_workers=4,
                    )
                except Exception as exc:
                    logger.warning("Background market warmup skipped: %s", exc)

            warmup_task = asyncio.create_task(_warmup())
        try:
            yield
        finally:
            if warmup_task is not None and not warmup_task.done():
                warmup_task.cancel()

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description="Research and education AI desk prototype (paper trading only).",
        lifespan=_lifespan,
    )
    app.include_router(health_router)
    app.include_router(market_router)
    app.include_router(analysis_router)
    app.include_router(portfolio_router)
    app.include_router(feed_router)

    dist_dir = frontend_dist if frontend_dist is not None else FRONTEND_DIST
    assets_dir = dist_dir / "assets"
    if assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_spa(full_path: str):
        """Serve built React SPA for non-API routes when frontend/dist exists."""
        if full_path.startswith("api/"):
            return {"detail": "Not Found"}
        index_file = dist_dir / "index.html"
        if index_file.is_file():
            return FileResponse(index_file)
        return {
            "service": settings.app_name,
            "message": "Frontend build not found. Run 'npm run build' in frontend/ or use Vite dev server.",
        }

    return app


app = create_app(enable_warmup=True)
