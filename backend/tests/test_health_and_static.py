"""Stage 0 tests for health, status, config, and single-origin static serving."""

from pathlib import Path
from fastapi.testclient import TestClient

from backend.app.adapters.llm.gemini_provider import GeminiProvider
from backend.app.adapters.market.yfinance_adapter import YFinanceMarketDataProvider
from backend.app.api.analysis import get_debate_orchestrator
from backend.app.core.cache import MarketDataCache
from backend.app.main import create_app
from backend.app.services.agents import DebateCache, DebateOrchestrator
from backend.app.services.market_service import MarketService, get_market_service


def test_health_endpoint() -> None:
    app = create_app()
    client = TestClient(app)
    res = client.get("/api/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["service"] == "SIGNAL DESK"
    assert "timestamp" in body


def test_status_endpoint(tmp_path: Path) -> None:
    app = create_app()
    isolated_service = MarketService(
        YFinanceMarketDataProvider(),
        MarketDataCache(tmp_path / "empty-cache", ttl_seconds=900),
    )
    isolated_orchestrator = DebateOrchestrator(
        GeminiProvider(api_key=None),
        DebateCache(tmp_path / "empty-debate-cache", ttl_seconds=1800),
    )
    app.dependency_overrides[get_market_service] = lambda: isolated_service
    app.dependency_overrides[get_debate_orchestrator] = lambda: isolated_orchestrator
    client = TestClient(app)
    res = client.get("/api/status")
    assert res.status_code == 200
    body = res.json()
    assert body["paper_trading_only"] is True
    assert "paper trading only" in body["disclaimer"].lower()
    assert body["last_market_refresh"] is None
    assert body["key_configured"] is False
    assert body["key_fingerprint"] == "unconfigured"
    assert body["concurrency_limit"] >= 1
    assert isinstance(body["candidate_models"], list)
    assert len(body["providers"]) >= 3


def test_single_origin_spa_serving(tmp_path: Path) -> None:
    dist_dir = tmp_path / "dist"
    (dist_dir / "assets").mkdir(parents=True)
    (dist_dir / "index.html").write_text("<html><body>SIGNAL DESK</body></html>", encoding="utf-8")

    app = create_app(frontend_dist=dist_dir)
    client = TestClient(app)

    root_res = client.get("/")
    assert root_res.status_code == 200
    assert "SIGNAL DESK" in root_res.text

    route_res = client.get("/shock-lab")
    assert route_res.status_code == 200
    assert "SIGNAL DESK" in route_res.text

    api_res = client.get("/api/health")
    assert api_res.status_code == 200
    assert api_res.json()["status"] == "ok"
