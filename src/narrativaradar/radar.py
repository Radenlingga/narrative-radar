"""Orchestration: fetch, verify, aggregate, compare, render, write files.

One run of the radar:

1. Fetch market data for every watchlist token (tokens/multi, chunked)
   and verify each token's ``coingecko_coin_id`` against the watchlist.
   Mismatches are excluded from all aggregates and recorded.
2. For each verified token, fetch its pools: the largest pool where the
   token is the base token supplies its 24h price change, and pools with
   at least $10k of liquidity count as its active pools.
3. For the largest tokens (bounded by ``max_ohlcv_pools``), fetch daily
   OHLCV candles on the top pool for the 7-day window. A failed lookup
   is counted and skipped, never fatal.
4. Aggregate per-narrative momentum (see momentum.py for definitions).
5. Scan the highest-volume Solana pools for established pools (at least
   24 hours old, at least $25k liquidity) whose base token is NOT on the
   watchlist: the "outside the watchlist" list that keeps the radar
   honest about what it does not track.
6. Compare narrative rankings with the previous saved snapshot (see
   history.py), render the Markdown report, the HTML report, the
   60-second recap and a snapshot JSON, and write them all to the output
   directory. The snapshot makes every published number recomputable.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone

from . import history, momentum, report
from .momentum import TokenMomentum
from .taxonomy import narrative_of
from .watchlist import WATCHLIST

DISCOVERY_MIN_AGE_HOURS = 24.0
DISCOVERY_MIN_RESERVE_USD = 25_000.0
DISCOVERY_LIMIT = 10


def verify_tokens(entries, tokens):
    """Split fetched tokens into (verified TokenMomentum seeds, exclusions).

    A token is verified when the coin id the API returns for its address
    equals the coin id the watchlist expects for that address.
    """
    by_address = {t.address: t for t in tokens}
    verified = []
    exclusions = []
    for entry in entries:
        token = by_address.get(entry.address)
        if token is None:
            exclusions.append(
                {
                    "address": entry.address,
                    "expected_coin_id": entry.coin_id,
                    "actual_coin_id": None,
                    "reason": "token not returned by the API",
                }
            )
            continue
        if token.coin_id != entry.coin_id:
            exclusions.append(
                {
                    "address": entry.address,
                    "expected_coin_id": entry.coin_id,
                    "actual_coin_id": token.coin_id,
                    "reason": "coin id mismatch",
                }
            )
            continue
        verified.append(
            TokenMomentum(
                coin_id=entry.coin_id,
                narrative=entry.narrative,
                address=entry.address,
                symbol=token.symbol,
                name=token.name,
                price_usd=token.price_usd,
                volume_24h_usd=token.volume_h24_usd,
                market_cap_usd=token.market_cap_usd,
            )
        )
    return verified, exclusions


def enrich_with_pools(client, tokens):
    """Fill change_24h / active_pools / top pool from each token's pools.

    Returns the number of tokens whose pool lookup failed.
    """
    failures = 0
    for token in tokens:
        try:
            pools = client.get_token_pools(token.address)
        except Exception:
            failures += 1
            continue
        token.active_pools = sum(
            1
            for p in pools
            if (p.reserve_usd or 0.0) >= momentum.ACTIVE_POOL_MIN_RESERVE_USD
        )
        base_pools = [p for p in pools if p.base_token_address == token.address]
        if base_pools:
            top = base_pools[0]  # pools arrive ordered by liquidity
            token.top_pool_address = top.address
            token.top_pool_name = top.name
            token.change_24h_pct = top.price_change_h24_pct
    return failures


def fetch_windows(client, tokens, max_pools):
    """Fetch daily candles for the largest tokens' top pools."""
    targets = sorted(
        [t for t in tokens if t.top_pool_address],
        key=lambda t: t.volume_24h_usd or 0.0,
        reverse=True,
    )[:max_pools]
    failures = 0
    for token in targets:
        try:
            candles = client.get_pool_ohlcv_day(token.top_pool_address)
        except Exception:
            failures += 1
            continue
        token.windows = momentum.pool_windows(candles)
    return failures


def discover_outside_watchlist(client, pages, watchlist_coin_ids, now):
    """Established high-volume pools whose base token is not watchlisted."""
    found = []
    seen = set()
    for page in range(1, pages + 1):
        try:
            pools = client.get_top_pools(page=page)
        except Exception:
            break
        for pool in pools:
            if pool.address in seen:
                continue
            seen.add(pool.address)
            if pool.base_token_coin_id in watchlist_coin_ids:
                continue
            if pool.created_at is None:
                continue
            age_hours = (now - pool.created_at).total_seconds() / 3600.0
            if age_hours < DISCOVERY_MIN_AGE_HOURS:
                continue
            if (pool.reserve_usd or 0.0) < DISCOVERY_MIN_RESERVE_USD:
                continue
            found.append(
                {
                    "name": pool.name,
                    "symbol": pool.base_token_symbol,
                    "coin_id": pool.base_token_coin_id,
                    "narrative": narrative_of(pool.base_token_coin_id),
                    "volume_24h_usd": pool.volume_h24_usd,
                    "change_24h_pct": pool.price_change_h24_pct,
                    "reserve_usd": pool.reserve_usd,
                    "age_hours": round(age_hours, 1),
                }
            )
    found.sort(key=lambda d: d["volume_24h_usd"] or 0.0, reverse=True)
    return found[:DISCOVERY_LIMIT]


def snapshot_dict(summary, generated_at, universe_note, extras):
    """Machine-readable record of everything the report publishes."""
    narratives = []
    for stats in summary.narratives:
        narratives.append(
            {
                "narrative": stats.narrative,
                "token_count": stats.token_count,
                "volume_24h_usd": stats.volume_24h_usd,
                "change_24h_pct": stats.change_24h_pct,
                "breadth_24h_pct": stats.breadth_24h_pct,
                "active_pools": stats.active_pools,
                "change_7d_pct": stats.change_7d_pct,
                "volume_7d_usd": stats.volume_7d_usd,
                "volume_trend_7d_pct": stats.volume_trend_7d_pct,
                "coverage_7d_tokens": stats.coverage_7d,
                "momentum_score": stats.momentum_score,
                "score_is_24h_only": stats.score_is_24h_only,
                "volume_share_pct": summary.volume_share_pct(stats),
                "tokens": [
                    {
                        "coin_id": t.coin_id,
                        "symbol": t.symbol,
                        "address": t.address,
                        "price_usd": t.price_usd,
                        "volume_24h_usd": t.volume_24h_usd,
                        "market_cap_usd": t.market_cap_usd,
                        "change_24h_pct": t.change_24h_pct,
                        "change_7d_pct": t.change_7d_pct,
                        "active_pools": t.active_pools,
                        "top_pool": t.top_pool_name,
                    }
                    for t in stats.tokens
                ],
            }
        )
    return {
        "generated_at": generated_at.isoformat(),
        "universe": universe_note,
        "attribution": report.ATTRIBUTION,
        "token_count": summary.token_count,
        "total_volume_24h_usd": summary.total_volume_24h_usd,
        "change_24h_pct": summary.change_24h_pct,
        "total_active_pools": summary.total_active_pools,
        "narratives": narratives,
        "exclusions": extras["exclusions"],
        "pool_lookup_failures": extras["pool_failures"],
        "candle_lookup_failures": extras["candle_failures"],
        "outside_watchlist": extras["discovery"],
        "comparison": extras["comparison"],
    }


def run_radar(client, settings, include_7d=True, now=None):
    """Run one radar pass and write all outputs. Returns a result dict."""
    now = now or datetime.now(timezone.utc)
    entries = list(WATCHLIST)
    fetched = client.get_tokens_multi([e.address for e in entries])
    tokens, exclusions = verify_tokens(entries, fetched)
    pool_failures = enrich_with_pools(client, tokens)
    candle_failures = 0
    if include_7d:
        candle_failures = fetch_windows(client, tokens, settings.max_ohlcv_pools)
    summary = momentum.aggregate(tokens)
    discovery = discover_outside_watchlist(
        client,
        settings.top_pool_pages,
        {e.coin_id for e in entries},
        now,
    )

    universe_note = (
        f"Universe: a curated watchlist of {len(entries)} established Solana "
        f"tokens in {len({e.narrative for e in entries})} narratives; "
        f"{summary.token_count} passed coin-id verification against the "
        f"CoinGecko API this run."
    )
    date_tag = now.strftime("%Y%m%d")
    snapshot_name = f"snapshot-{date_tag}.json"
    history_name = f"snapshot-{now.strftime('%Y%m%d-%H%M%S')}.json"

    os.makedirs(settings.output_dir, exist_ok=True)
    previous = history.load_previous_snapshot(settings.output_dir, history_name)
    comparison = history.build_comparison(previous, summary)

    extras = {
        "exclusions": exclusions,
        "pool_failures": pool_failures,
        "candle_failures": candle_failures,
        "discovery": discovery,
        "comparison": comparison,
    }
    snapshot = snapshot_dict(summary, now, universe_note, extras)
    snapshot_text = json.dumps(snapshot, indent=2)

    outputs = {
        "markdown": (
            f"narrative-report-{date_tag}.md",
            report.render_markdown(summary, now, universe_note, comparison, discovery),
        ),
        "html": (
            f"narrative-report-{date_tag}.html",
            report.render_html(summary, now, universe_note, comparison, discovery),
        ),
        "recap": (
            f"recap-{date_tag}.txt",
            report.render_recap(summary, now, comparison),
        ),
        "snapshot": (snapshot_name, snapshot_text),
    }
    paths = {}
    for kind, (filename, content) in outputs.items():
        path = os.path.join(settings.output_dir, filename)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(content)
        paths[kind] = path
    history.save_to_history(settings.output_dir, history_name, snapshot_text)

    return {
        "summary": summary,
        "paths": paths,
        "exclusions": exclusions,
        "pool_failures": pool_failures,
        "candle_failures": candle_failures,
        "discovery": discovery,
        "comparison": comparison,
        "recap": outputs["recap"][1],
        "generated_at": now,
    }
