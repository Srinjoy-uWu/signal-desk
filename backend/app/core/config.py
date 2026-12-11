"""Central configuration for SIGNAL DESK."""

from pathlib import Path
import tempfile
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables or optional .env file."""

    app_name: str = "SIGNAL DESK"
    app_version: str = "0.1.0"
    app_env: str = "development"
    log_level: str = "INFO"
    gemini_api_key: str | None = None
    gemini_model_override: str | None = None
    # Universal multi-provider LLM overrides (optional; auto-detects if unset)
    llm_provider: str = "auto"
    llm_api_key: str | None = None
    llm_model: str | None = None
    llm_base_url: str | None = None
    openai_api_key: str | None = None
    anthropic_api_key: str | None = None
    groq_api_key: str | None = None
    openrouter_api_key: str | None = None
    deepseek_api_key: str | None = None
    xai_api_key: str | None = None
    mistral_api_key: str | None = None
    together_api_key: str | None = None
    cache_dir: str = str(Path(tempfile.gettempdir()) / "signal-desk-cache")

    # Non-negotiable operational & risk defaults
    llm_max_concurrency: int = 2
    gemini_max_concurrency: int = 2
    gemini_cache_ttl_seconds: int = 1800
    paper_trading_only: bool = True
    allowed_url_hosts: tuple[str, ...] = ("rbi.org.in", "nseindia.com")

    # Market data defaults (Stage 1)
    market_cache_ttl_seconds: int = 900
    market_history_period: str = "2y"
    benchmark_symbol: str = "^NSEI"
    initial_instruments: tuple[str, ...] = ("HDFCBANK.NS", "^NSEI")
    index_symbols: tuple[str, ...] = (
        "^NSEI",
        "^BSESN",
        "^NSEBANK",
        "^CNXIT",
        "^CNXPHARMA",
    )
    portfolio_watchlist: tuple[str, ...] = (
        "HDFCBANK.NS",
        "ICICIBANK.NS",
        "SBIN.NS",
        "RELIANCE.NS",
        "INFY.NS",
        "TCS.NS",
        "LT.NS",
        "ITC.NS",
    )
    watchlist_symbols: tuple[str, ...] = (
        "HDFCBANK.NS",
        "ICICIBANK.NS",
        "SBIN.NS",
        "RELIANCE.NS",
        "INFY.NS",
        "TCS.NS",
        "LT.NS",
        "ITC.NS",
        "BHARTIARTL.NS",
        "BAJFINANCE.NS",
        "HCLTECH.NS",
        "HINDUNILVR.NS",
        "SUNPHARMA.NS",
        "MARUTI.NS",
        "AXISBANK.NS",
    )

    # Risk-managed paper portfolio constraints (Stage 3)
    max_single_position_weight: float = 0.25
    max_sector_weight: float = 0.35
    min_cash_weight: float = 0.15
    max_stress_loss_pct: float = 0.08

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


def get_settings() -> Settings:
    """Return a Settings instance."""
    return Settings()
