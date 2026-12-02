"""Data models and parsers for CoinGecko / GeckoTerminal API responses.

The CoinGecko on-chain API (and its public face, the GeckoTerminal API)
returns JSON:API-style payloads: a ``data`` array of resource objects with
``attributes`` and ``relationships``, plus an optional ``included`` array
with related resources (tokens, DEXes). This module converts those payloads
into plain dataclasses so the rest of the code never touches raw JSON.

Every numeric field in the API arrives as a string or null, so all parsing
goes through the ``_to_float`` / ``_to_int`` helpers and yields ``None``
when the API did not provide a value. Downstream code treats ``None`` as
"unknown", never as zero.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone


def _to_float(value):
    """Convert an API numeric string to float, or None when absent/bad."""
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _to_int(value):
    """Convert an API numeric value to int, or None when absent/bad."""
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        try:
            return int(float(value))
        except (TypeError, ValueError):
            return None


def _parse_time(value):
    """Parse an ISO-8601 timestamp such as 2026-12-01T21:17:31Z to datetime."""
    if not value:
        return None
    try:
        return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(
            tzinfo=timezone.utc
        )
    except (TypeError, ValueError):
        return None


def _strip_network(resource_id):
    """Turn a JSON:API id like 'solana_<address>' into '<address>'."""
    if not resource_id:
        return None
    return resource_id.split("_", 1)[-1]


@dataclass
class TokenData:
    """Market data for one token, from the tokens/multi endpoint."""

    address: str
    name: str = ""
    symbol: str = ""
    coin_id: str | None = None
    price_usd: float | None = None
    volume_h24_usd: float | None = None
    market_cap_usd: float | None = None
    fdv_usd: float | None = None


def parse_tokens(payload):
    """Parse a tokens or tokens/multi payload into TokenData objects."""
    tokens = []
    for item in payload.get("data") or []:
        attrs = item.get("attributes") or {}
        volume = attrs.get("volume_usd") or {}
        tokens.append(
            TokenData(
                address=attrs.get("address")
                or _strip_network(item.get("id"))
                or "",
                name=attrs.get("name") or "",
                symbol=attrs.get("symbol") or "",
                coin_id=attrs.get("coingecko_coin_id"),
                price_usd=_to_float(attrs.get("price_usd")),
                volume_h24_usd=_to_float(volume.get("h24")),
                market_cap_usd=_to_float(attrs.get("market_cap_usd")),
                fdv_usd=_to_float(attrs.get("fdv_usd")),
            )
        )
    return tokens


@dataclass
class Pool:
    """One Solana liquidity pool with the market data the radar needs."""

    address: str
    name: str = ""
    dex_id: str | None = None
    created_at: datetime | None = None
    base_token_address: str | None = None
    base_token_symbol: str | None = None
    base_token_name: str | None = None
    # CoinGecko's own coin id for the base token, taken from the API's
    # `included` block. This is the key the narrative taxonomy matches on,
    # so classification is anchored in CoinGecko's token identity rather
    # than in easily spoofed symbols.
    base_token_coin_id: str | None = None
    quote_token_symbol: str | None = None
    reserve_usd: float | None = None
    volume_h24_usd: float | None = None
    price_change_h24_pct: float | None = None
    buys_h24: int | None = None
    sells_h24: int | None = None

    @property
    def geckoterminal_url(self):
        return f"https://www.geckoterminal.com/solana/pools/{self.address}"


@dataclass
class DailyCandle:
    """One daily OHLCV candle for a pool (USD), oldest-to-newest order."""

    timestamp: int  # unix seconds, start of the UTC day
    open: float | None = None
    high: float | None = None
    low: float | None = None
    close: float | None = None
    volume_usd: float | None = None

    @property
    def day(self):
        return datetime.fromtimestamp(self.timestamp, tz=timezone.utc).strftime(
            "%Y-%m-%d"
        )


def _included_index(payload):
    """Map JSON:API resource id -> attributes for the `included` block."""
    index = {}
    for item in payload.get("included") or []:
        if item.get("id"):
            index[item["id"]] = item.get("attributes") or {}
    return index


def parse_pools(payload):
    """Parse a pools payload (JSON:API) into a list of Pool objects."""
    included = _included_index(payload)
    pools = []
    for item in payload.get("data") or []:
        attrs = item.get("attributes") or {}
        rels = item.get("relationships") or {}

        def rel_attrs(kind):
            rel_id = ((rels.get(kind) or {}).get("data") or {}).get("id")
            return rel_id, included.get(rel_id, {})

        base_id, base = rel_attrs("base_token")
        _, quote = rel_attrs("quote_token")
        _, dex = rel_attrs("dex")

        volume = attrs.get("volume_usd") or {}
        changes = attrs.get("price_change_percentage") or {}
        txs = (attrs.get("transactions") or {}).get("h24") or {}

        pools.append(
            Pool(
                address=attrs.get("address") or _strip_network(item.get("id")) or "",
                name=attrs.get("name") or "",
                dex_id=dex.get("identifier"),
                created_at=_parse_time(attrs.get("pool_created_at")),
                base_token_address=base.get("address")
                or _strip_network(base_id),
                base_token_symbol=base.get("symbol"),
                base_token_name=base.get("name"),
                base_token_coin_id=base.get("coingecko_coin_id"),
                quote_token_symbol=quote.get("symbol"),
                reserve_usd=_to_float(attrs.get("reserve_in_usd")),
                volume_h24_usd=_to_float(volume.get("h24")),
                price_change_h24_pct=_to_float(changes.get("h24")),
                buys_h24=_to_int(txs.get("buys")),
                sells_h24=_to_int(txs.get("sells")),
            )
        )
    return pools


def parse_ohlcv(payload):
    """Parse a pool OHLCV payload into DailyCandles, oldest first.

    The API returns rows newest-first as
    ``[timestamp, open, high, low, close, volume]``; this parser sorts
    them ascending so window maths reads left-to-right in time.
    """
    rows = (
        ((payload.get("data") or {}).get("attributes") or {}).get("ohlcv_list")
        or []
    )
    candles = []
    for row in rows:
        if not isinstance(row, (list, tuple)) or len(row) < 6:
            continue
        ts = _to_int(row[0])
        if ts is None:
            continue
        candles.append(
            DailyCandle(
                timestamp=ts,
                open=_to_float(row[1]),
                high=_to_float(row[2]),
                low=_to_float(row[3]),
                close=_to_float(row[4]),
                volume_usd=_to_float(row[5]),
            )
        )
    candles.sort(key=lambda c: c.timestamp)
    return candles
