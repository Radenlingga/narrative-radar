"""Configuration loading.

Settings come from environment variables, optionally backed by a local
``.env`` file in the working directory (same format as ``.env.example``).
Real environment variables always win over the file. No third-party dotenv
library is needed: the file format is simple ``KEY=VALUE`` lines.
"""

from __future__ import annotations

import os
from dataclasses import dataclass


def _load_dotenv(path=".env"):
    """Load KEY=VALUE pairs from a .env file into os.environ if unset."""
    if not os.path.exists(path):
        return
    with open(path, "r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = value


def _get_int(name, default):
    raw = os.environ.get(name)
    if raw is None or raw == "":
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def _get_float(name, default):
    raw = os.environ.get(name)
    if raw is None or raw == "":
        return default
    try:
        return float(raw)
    except ValueError:
        return default


@dataclass
class Settings:
    """All runtime settings for NarrativeRadar."""

    coingecko_api_key: str = ""
    # Plan the key belongs to: "analyst" or "pro" keys call the Pro API
    # host, "demo" keys call the standard host. See coingecko_client.
    coingecko_api_plan: str = "analyst"
    # How many pages of top Solana pools (20 per page, ordered by 24h
    # volume) are scanned for the "outside the watchlist" discovery list.
    top_pool_pages: int = 2
    # How many of the largest watchlist tokens also get a daily-OHLCV
    # lookup (on their top pool) for the 7-day window. Each lookup is one
    # API call, so this bounds run cost.
    max_ohlcv_pools: int = 24
    # Directory the report files are written to.
    output_dir: str = "output"
    # Minimum seconds between two API requests. The public GeckoTerminal
    # API allows roughly 30 calls per minute per IP, so 2.1s is a safe
    # default without a key. A CoinGecko API key raises the limit a lot,
    # so the default drops to 0.25s when a key is configured.
    request_min_interval: float = 2.1

    @classmethod
    def from_env(cls, dotenv_path=".env"):
        _load_dotenv(dotenv_path)
        api_key = os.environ.get("COINGECKO_API_KEY", "").strip()
        default_interval = 0.25 if api_key else 2.1
        plan = (
            os.environ.get("COINGECKO_API_PLAN")
            or os.environ.get("COINGECKO_API_TIER")  # legacy alias
            or "analyst"
        )
        return cls(
            coingecko_api_key=api_key,
            coingecko_api_plan=plan.strip().lower(),
            top_pool_pages=_get_int("TOP_POOL_PAGES", 2),
            max_ohlcv_pools=_get_int("MAX_OHLCV_POOLS", 24),
            output_dir=os.environ.get("OUTPUT_DIR", "output"),
            request_min_interval=_get_float(
                "REQUEST_MIN_INTERVAL_SECONDS", default_interval
            ),
        )
