"""Momentum maths: turn watchlist tokens into per-narrative numbers.

Definitions (kept simple on purpose, and repeated in the report so any
reader can recompute them from the snapshot JSON the tool also writes):

- The universe is the curated watchlist (see watchlist.py). Every token
  is verified against the CoinGecko API's own coin id before it counts.
- A token's 24h price change is the 24h price change of its largest pool
  in which it is the base token, from the CoinGecko on-chain API. (The
  token endpoint reports price and volume but no 24h change, so the top
  pool is the honest source.) A token's 24h volume is its token-level
  24h volume across all of its pools.
- An "active pool" is a pool of the token with at least
  ``ACTIVE_POOL_MIN_RESERVE_USD`` of liquidity, counted over the first
  page of the token's pools (the 20 largest by liquidity).
- 24h change of a narrative = volume-weighted average of its tokens' 24h
  changes, weighted by token 24h volume. Tokens missing a value are
  excluded from that average, never treated as zero.
- Winsorisation: each token's change is clamped to +/-100% before it
  enters an aggregate. Established tokens can still print extreme moves
  on thin pools; without the clamp one pool could dominate a whole
  sector average. Raw values are kept in the snapshot; only aggregates
  are clamped, and the report says so.
- 7d change of one token = (newest daily close / oldest daily close - 1)
  on its largest pool's daily OHLCV candles. Needs at least 2 candles.
- 7d volume trend of one token = newest day's pool volume versus the
  average of the preceding days in the window, in percent. Needs at
  least 3 candles. It answers "is today busier than this token's own
  recent normal?".
- 7d narrative figures are volume-weighted averages / sums over tokens
  that have candles. ``coverage_7d`` records how many of the narrative's
  tokens that is, so partial coverage is never hidden.
- Momentum score = 0.6 * 24h change + 0.4 * 7d change (percentage points,
  both clamped). When a narrative has no 7d coverage, the score is its
  24h change and ``score_is_24h_only`` is set, so the ranking stays honest.
"""

from __future__ import annotations

from dataclasses import dataclass, field

ACTIVE_POOL_MIN_RESERVE_USD = 10_000.0
CHANGE_CLAMP_PCT = 100.0


def clamp_change(value):
    """Clamp a percent change to +/-CHANGE_CLAMP_PCT (None passes through)."""
    if value is None:
        return None
    return max(-CHANGE_CLAMP_PCT, min(CHANGE_CLAMP_PCT, value))


def _weighted_mean(pairs):
    """Volume-weighted mean of (value, weight) pairs; None if no data."""
    total_weight = 0.0
    total = 0.0
    for value, weight in pairs:
        if value is None or weight is None or weight <= 0:
            continue
        total += value * weight
        total_weight += weight
    if total_weight == 0:
        return None
    return total / total_weight


@dataclass
class PoolWindows:
    """The 7-day window figures derived from one pool's daily candles."""

    change_7d_pct: float | None = None
    volume_7d_usd: float | None = None
    volume_trend_7d_pct: float | None = None


def pool_windows(candles):
    """Compute 7-day figures for one pool from its candles (oldest first).

    Returns None when there are fewer than 2 usable candles.
    """
    usable = [c for c in candles if c.close is not None and c.close > 0]
    if len(usable) < 2:
        return None
    oldest, newest = usable[0], usable[-1]
    change = (newest.close / oldest.close - 1.0) * 100.0

    volumes = [c.volume_usd for c in usable if c.volume_usd is not None]
    volume_7d = sum(volumes) if volumes else None

    trend = None
    if len(usable) >= 3:
        last_volume = usable[-1].volume_usd
        previous = [
            c.volume_usd for c in usable[:-1] if c.volume_usd is not None
        ]
        if last_volume is not None and previous:
            baseline = sum(previous) / len(previous)
            if baseline > 0:
                trend = (last_volume / baseline - 1.0) * 100.0
    return PoolWindows(
        change_7d_pct=change, volume_7d_usd=volume_7d, volume_trend_7d_pct=trend
    )


@dataclass
class TokenMomentum:
    """Everything the radar knows about one verified watchlist token."""

    coin_id: str
    narrative: str
    address: str
    symbol: str = ""
    name: str = ""
    price_usd: float | None = None
    volume_24h_usd: float | None = None
    market_cap_usd: float | None = None
    change_24h_pct: float | None = None  # raw, from the token's top pool
    active_pools: int = 0
    top_pool_address: str | None = None
    top_pool_name: str = ""
    windows: PoolWindows | None = None

    @property
    def change_7d_pct(self):
        return self.windows.change_7d_pct if self.windows else None

    @property
    def volume_trend_7d_pct(self):
        return self.windows.volume_trend_7d_pct if self.windows else None


@dataclass
class NarrativeStats:
    """Aggregated momentum for one narrative."""

    narrative: str
    tokens: list = field(default_factory=list)  # TokenMomentum
    volume_24h_usd: float = 0.0
    change_24h_pct: float | None = None
    breadth_24h_pct: float | None = None  # share of tokens with change > 0
    active_pools: int = 0
    change_7d_pct: float | None = None
    volume_7d_usd: float | None = None
    volume_trend_7d_pct: float | None = None
    coverage_7d: int = 0  # tokens with usable candles
    momentum_score: float | None = None
    score_is_24h_only: bool = False

    @property
    def token_count(self):
        return len(self.tokens)

    @property
    def top_token(self):
        if not self.tokens:
            return None
        return max(self.tokens, key=lambda t: t.volume_24h_usd or 0.0)


@dataclass
class MarketSummary:
    """Whole-universe figures for the report header."""

    token_count: int = 0
    total_volume_24h_usd: float = 0.0
    change_24h_pct: float | None = None
    total_active_pools: int = 0
    narratives: list = field(default_factory=list)  # NarrativeStats, ranked

    @property
    def hottest(self):
        ranked = [n for n in self.narratives if n.momentum_score is not None]
        return ranked[0] if ranked else None

    @property
    def coldest(self):
        ranked = [n for n in self.narratives if n.momentum_score is not None]
        return ranked[-1] if ranked else None

    def volume_share_pct(self, stats):
        if self.total_volume_24h_usd <= 0:
            return None
        return stats.volume_24h_usd / self.total_volume_24h_usd * 100.0


def aggregate(tokens):
    """Aggregate verified TokenMomentum objects into a MarketSummary."""
    grouped = {}
    for token in tokens:
        grouped.setdefault(token.narrative, []).append(token)

    stats_list = []
    for narrative, members in grouped.items():
        stats = NarrativeStats(narrative=narrative, tokens=list(members))
        stats.volume_24h_usd = sum(t.volume_24h_usd or 0.0 for t in members)
        stats.change_24h_pct = _weighted_mean(
            [
                (clamp_change(t.change_24h_pct), t.volume_24h_usd)
                for t in members
            ]
        )
        changes = [t.change_24h_pct for t in members if t.change_24h_pct is not None]
        if changes:
            stats.breadth_24h_pct = (
                sum(1 for c in changes if c > 0) / len(changes) * 100.0
            )
        stats.active_pools = sum(t.active_pools for t in members)
        covered = [t for t in members if t.windows is not None]
        stats.coverage_7d = len(covered)
        if covered:
            stats.change_7d_pct = _weighted_mean(
                [
                    (clamp_change(t.change_7d_pct), t.windows.volume_7d_usd)
                    for t in covered
                ]
            )
            stats.volume_trend_7d_pct = _weighted_mean(
                [
                    (t.volume_trend_7d_pct, t.windows.volume_7d_usd)
                    for t in covered
                ]
            )
            volumes_7d = [t.windows.volume_7d_usd for t in covered]
            if any(v is not None for v in volumes_7d):
                stats.volume_7d_usd = sum(v or 0.0 for v in volumes_7d)
        if stats.change_24h_pct is not None and stats.change_7d_pct is not None:
            stats.momentum_score = (
                0.6 * stats.change_24h_pct + 0.4 * stats.change_7d_pct
            )
        elif stats.change_24h_pct is not None:
            stats.momentum_score = stats.change_24h_pct
            stats.score_is_24h_only = True
        stats_list.append(stats)

    # Rank by momentum score, strongest first; scoreless narratives last.
    stats_list.sort(
        key=lambda s: (s.momentum_score is None, -(s.momentum_score or 0.0))
    )

    return MarketSummary(
        token_count=len(tokens),
        total_volume_24h_usd=sum(t.volume_24h_usd or 0.0 for t in tokens),
        change_24h_pct=_weighted_mean(
            [(clamp_change(t.change_24h_pct), t.volume_24h_usd) for t in tokens]
        ),
        total_active_pools=sum(t.active_pools for t in tokens),
        narratives=stats_list,
    )
