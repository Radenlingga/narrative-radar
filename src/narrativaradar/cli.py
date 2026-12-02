"""Command-line interface for NarrativeRadar.

Usage:
    narrativaradar report [--pages N] [--max-ohlcv N] [--out DIR] [--skip-7d]

The report command fetches live data from the CoinGecko API, writes the
Markdown report, HTML report, recap text and snapshot JSON to the output
directory, and prints the 60-second recap plus the file paths.
"""

from __future__ import annotations

import argparse
import sys

from .coingecko_client import ApiError, CoinGeckoClient
from .config import Settings
from .radar import run_radar


def _build_client(settings):
    return CoinGeckoClient(
        api_key=settings.coingecko_api_key,
        plan=settings.coingecko_api_plan,
        min_interval=settings.request_min_interval,
    )


def cmd_report(args):
    settings = Settings.from_env()
    if args.pages is not None:
        settings.top_pool_pages = args.pages
    if args.max_ohlcv is not None:
        settings.max_ohlcv_pools = args.max_ohlcv
    if args.out is not None:
        settings.output_dir = args.out
    client = _build_client(settings)
    try:
        result = run_radar(client, settings, include_7d=not args.skip_7d)
    except ApiError as exc:
        print(f"NarrativeRadar: API request failed: {exc}", file=sys.stderr)
        return 1
    summary = result["summary"]
    print(result["recap"])
    print(
        f"Universe: {summary.token_count} verified tokens, "
        f"{len(summary.narratives)} narratives, "
        f"24h volume {summary.total_volume_24h_usd:,.0f} USD."
    )
    if result["exclusions"]:
        print(
            f"Note: {len(result['exclusions'])} watchlist token(s) failed "
            "coin-id verification and were excluded (see the snapshot)."
        )
    if result["candle_failures"]:
        print(
            f"Note: {result['candle_failures']} candle lookups failed and "
            "were skipped (7d coverage is partial; see the snapshot)."
        )
    if result["comparison"] is None:
        print("Note: first snapshot, no previous run to compare against.")
    else:
        print("Change since last snapshot: " + result["comparison"]["headline"])
    for kind, path in result["paths"].items():
        print(f"{kind}: {path}")
    return 0


def build_parser():
    parser = argparse.ArgumentParser(
        prog="narrativaradar",
        description=(
            "NarrativeRadar: Solana narrative rotation tracker powered by "
            "the CoinGecko API. Data by CoinGecko API."
        ),
    )
    sub = parser.add_subparsers(dest="command")
    report_parser = sub.add_parser(
        "report", help="Fetch live data and write today's narrative report."
    )
    report_parser.add_argument(
        "--pages",
        type=int,
        default=None,
        help="Pages of top pools to fetch (20 per page). Default from config.",
    )
    report_parser.add_argument(
        "--max-ohlcv",
        type=int,
        default=None,
        help="Max pools to fetch daily candles for. Default from config.",
    )
    report_parser.add_argument(
        "--out",
        default=None,
        help="Output directory. Default from config (output/).",
    )
    report_parser.add_argument(
        "--skip-7d",
        action="store_true",
        help="Skip candle lookups; publish a 24h-only report.",
    )
    report_parser.set_defaults(func=cmd_report)
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "func", None):
        parser.print_help()
        return 2
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
