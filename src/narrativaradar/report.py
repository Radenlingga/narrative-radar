"""Report rendering: Markdown, HTML, and the 60-second recap.

Every number rendered here comes from the MarketSummary built out of live
CoinGecko API responses at run time; the renderers contain no market data
of their own. Every output carries the "Data by CoinGecko API"
attribution required by the hackathon rules.

The HTML version is a single self-contained page (inline CSS, no external
assets) designed to be shared as-is: it reads cleanly on a phone, leads
with the story, and shows the attribution in the header and the footer.
"""

from __future__ import annotations

import html

from .taxonomy import NARRATIVES

ATTRIBUTION = "Data by CoinGecko API"


def fmt_usd(value):
    """Compact USD: $1.24M, $312.5K, $940, or an em dash when unknown."""
    if value is None:
        return "—"
    sign = "-" if value < 0 else ""
    value = abs(value)
    if value >= 1_000_000_000:
        return f"{sign}${value / 1_000_000_000:.2f}B"
    if value >= 1_000_000:
        return f"{sign}${value / 1_000_000:.2f}M"
    if value >= 1_000:
        return f"{sign}${value / 1_000:.1f}K"
    return f"{sign}${value:,.0f}"


def fmt_pct(value, digits=1):
    """Signed percent: +4.2%, -1.3%, or an em dash when unknown."""
    if value is None:
        return "—"
    return f"{value:+.{digits}f}%"


def fmt_share(value):
    if value is None:
        return "—"
    return f"{value:.1f}%"


def _direction_word(change):
    if change is None:
        return "flat (no data)"
    if change > 1:
        return "rising"
    if change < -1:
        return "falling"
    return "flat"


def _story_lines(summary):
    """The three-sentence story the whole report hangs on."""
    lines = []
    hot, cold = summary.hottest, summary.coldest
    if hot is not None:
        lines.append(
            f"{hot.narrative} leads today's rotation with a momentum score of "
            f"{hot.momentum_score:+.1f} (24h {fmt_pct(hot.change_24h_pct)}, "
            f"7d {fmt_pct(hot.change_7d_pct)}) on {fmt_usd(hot.volume_24h_usd)} "
            f"of 24h volume."
        )
    if cold is not None and cold is not hot:
        lines.append(
            f"{cold.narrative} is the weakest narrative, at "
            f"{fmt_pct(cold.change_24h_pct)} over 24h on "
            f"{fmt_usd(cold.volume_24h_usd)} of volume."
        )
    lines.append(
        f"Across the {summary.token_count} verified watchlist tokens, "
        f"24h volume totals {fmt_usd(summary.total_volume_24h_usd)} and the "
        f"volume-weighted 24h move is {fmt_pct(summary.change_24h_pct)}."
    )
    return lines


def _comparison_lines(comparison):
    """Human lines for the versus-previous-snapshot section."""
    if comparison is None:
        return [
            "First snapshot: this is the first run saved by this tool, so "
            "there is no previous ranking to compare against yet. Run it "
            "again tomorrow and this section will show how the rotation moved."
        ]
    previous_at = (comparison.get("previous_generated_at") or "")[:10]
    lines = [f"Compared with the previous snapshot ({previous_at}):"]
    lines.append(comparison["headline"])
    for row in comparison["rows"]:
        if row["rank_before"] is None:
            lines.append(
                f"- {row['narrative']}: now #{row['rank_now']} "
                f"(not ranked in the previous snapshot)."
            )
        elif row["places"] == 0:
            lines.append(
                f"- {row['narrative']}: holds #{row['rank_now']} "
                f"(score {row['score_before']:+.1f} → {row['score_now']:+.1f})."
            )
        else:
            arrow = "▲" if row["places"] > 0 else "▼"
            lines.append(
                f"- {row['narrative']}: {arrow} {abs(row['places'])} to "
                f"#{row['rank_now']} (was #{row['rank_before']}, score "
                f"{row['score_before']:+.1f} → {row['score_now']:+.1f})."
            )
    return lines


def render_markdown(summary, generated_at, universe_note, comparison=None, discovery=None):
    """Render the daily market story as a Markdown document."""
    date_str = generated_at.strftime("%Y-%m-%d")
    lines = [
        f"# Solana Narrative Radar — {date_str}",
        "",
        f"Generated {generated_at.strftime('%Y-%m-%d %H:%M UTC')} from live "
        f"CoinGecko API data. {universe_note}",
        "",
        "## Today's story",
        "",
    ]
    lines += [f"- {line}" for line in _story_lines(summary)]
    lines += ["", "## What changed since the last snapshot", ""]
    lines += _comparison_lines(comparison)
    lines += [
        "",
        "## Narrative momentum",
        "",
        "| Narrative | Momentum | 24h change | 7d change | 24h volume | Volume share | Tokens | Active pools | Breadth 24h | 7d volume trend |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for stats in summary.narratives:
        score = (
            "—"
            if stats.momentum_score is None
            else f"{stats.momentum_score:+.1f}" + ("*" if stats.score_is_24h_only else "")
        )
        lines.append(
            "| {name} | {score} | {c24} | {c7} | {vol} | {share} | {tokens} | {pools} | {breadth} | {trend} |".format(
                name=stats.narrative,
                score=score,
                c24=fmt_pct(stats.change_24h_pct),
                c7=fmt_pct(stats.change_7d_pct),
                vol=fmt_usd(stats.volume_24h_usd),
                share=fmt_share(summary.volume_share_pct(stats)),
                tokens=stats.token_count,
                pools=stats.active_pools,
                breadth=fmt_share(stats.breadth_24h_pct),
                trend=fmt_pct(stats.volume_trend_7d_pct),
            )
        )
    lines += [
        "",
        "\\* Momentum score is 0.6 × 24h change + 0.4 × 7d change. A starred "
        "score had no 7d candle coverage and is the 24h change alone.",
        "",
        "## Narrative by narrative",
        "",
    ]
    for stats in summary.narratives:
        top = stats.top_token
        top_text = ""
        if top is not None:
            top_text = (
                f" Most traded constituent: {top.symbol} "
                f"({fmt_usd(top.volume_24h_usd)} 24h volume, "
                f"{fmt_pct(top.change_24h_pct)})."
            )
        lines.append(
            f"### {stats.narrative}\n\n"
            f"{NARRATIVES.get(stats.narrative, '')} "
            f"Momentum is {_direction_word(stats.change_24h_pct)} over 24h "
            f"({fmt_pct(stats.change_24h_pct)}) across {stats.token_count} "
            f"verified tokens and {stats.active_pools} active pools; 7d "
            f"coverage covers {stats.coverage_7d} of those tokens.{top_text}\n"
        )
    lines += [
        "## Top tokens in the universe",
        "",
        "| Token | Narrative | Price | 24h change | 7d change | 24h volume | Active pools |",
        "|---|---|---|---|---|---|---|",
    ]
    all_tokens = [t for s in summary.narratives for t in s.tokens]
    all_tokens.sort(key=lambda t: t.volume_24h_usd or 0.0, reverse=True)
    for token in all_tokens[:15]:
        lines.append(
            "| {sym} | {narr} | {price} | {chg} | {chg7} | {vol} | {pools} |".format(
                sym=token.symbol or token.coin_id,
                narr=token.narrative,
                price=fmt_usd(token.price_usd),
                chg=fmt_pct(token.change_24h_pct),
                chg7=fmt_pct(token.change_7d_pct),
                vol=fmt_usd(token.volume_24h_usd),
                pools=token.active_pools,
            )
        )
    if discovery:
        lines += [
            "",
            "## Also trading heavily, outside the watchlist",
            "",
            "Established pools (at least 24 hours old, at least $25K of "
            "liquidity) among Solana's highest-volume pools whose base token "
            "is not on the watchlist. This is the radar's blind spot, shown "
            "on purpose:",
            "",
            "| Pool | Classified as | 24h change | 24h volume | Liquidity | Pool age |",
            "|---|---|---|---|---|---|",
        ]
        for item in discovery:
            lines.append(
                "| {name} | {narr} | {chg} | {vol} | {liq} | {age} |".format(
                    name=item["name"] or item["symbol"] or "?",
                    narr=item["narrative"],
                    chg=fmt_pct(item["change_24h_pct"]),
                    vol=fmt_usd(item["volume_24h_usd"]),
                    liq=fmt_usd(item["reserve_usd"]),
                    age=f"{item['age_hours'] / 24:.1f}d",
                )
            )
    lines += [
        "",
        "## How to read this",
        "",
        "- The universe is a curated watchlist of established Solana tokens. "
        "Every token is verified at run time: the coin id the CoinGecko API "
        "returns for its mint address must match the watchlist, or the token "
        "is excluded and the exclusion is recorded in the snapshot JSON.",
        "- A token's 24h change is the 24h price change of its largest pool "
        "where it is the base token; its 24h volume is token-level volume "
        "across all pools. An active pool has at least $10K of liquidity "
        "(counted over the token's 20 largest pools).",
        "- Narrative changes are volume-weighted averages of token changes, "
        "with each token's change clamped to ±100% before averaging so one "
        "thin pool cannot dominate a sector. Raw values are in the snapshot.",
        "- 7d change comes from daily OHLCV candles on each token's largest "
        "pool (newest close versus oldest close in the window). 7d volume "
        "trend compares the newest day's pool volume with the average of "
        "the preceding days in the window.",
        "",
        f"_{ATTRIBUTION}. Generated by NarrativeRadar._",
        "",
    ]
    return "\n".join(lines)


def render_recap(summary, generated_at, comparison=None):
    """A ~60-second spoken-style recap (roughly 150 words)."""
    date_str = generated_at.strftime("%A %d %B %Y")
    hot, cold = summary.hottest, summary.coldest
    parts = [
        f"Solana narrative radar for {date_str}.",
        f"Across {summary.token_count} established Solana tokens on the "
        f"watchlist, traders moved {fmt_usd(summary.total_volume_24h_usd)} "
        f"in the last 24 hours, and the market as a whole is "
        f"{_direction_word(summary.change_24h_pct)} at "
        f"{fmt_pct(summary.change_24h_pct)}.",
    ]
    if hot is not None:
        parts.append(
            f"The strongest story is {hot.narrative}: "
            f"{fmt_pct(hot.change_24h_pct)} in 24 hours and "
            f"{fmt_pct(hot.change_7d_pct)} across the week, on "
            f"{fmt_usd(hot.volume_24h_usd)} of volume, which is "
            f"{fmt_share(summary.volume_share_pct(hot))} of everything traded."
        )
    if comparison is not None:
        parts.append(comparison["headline"])
    movers = [
        s
        for s in summary.narratives
        if s is not hot and s is not cold and s.change_24h_pct is not None
    ]
    movers.sort(key=lambda s: abs(s.change_24h_pct or 0.0), reverse=True)
    for stats in movers[:2]:
        parts.append(
            f"{stats.narrative} is {_direction_word(stats.change_24h_pct)} at "
            f"{fmt_pct(stats.change_24h_pct)}, with a 7-day volume trend of "
            f"{fmt_pct(stats.volume_trend_7d_pct)}."
        )
    if cold is not None and cold is not hot:
        parts.append(
            f"The laggard is {cold.narrative} at "
            f"{fmt_pct(cold.change_24h_pct)}: money is rotating away from it "
            f"for now."
        )
    parts.append(
        "That is the rotation in one minute. Numbers are live from the "
        "CoinGecko API at the time of recording."
    )
    parts.append(ATTRIBUTION + ".")
    return " ".join(parts) + "\n"


_HTML_CSS = """
:root { color-scheme: light; }
* { box-sizing: border-box; }
body { font-family: system-ui, -apple-system, "Segoe UI", sans-serif; margin: 0; background: #f6f7f9; color: #191c1e; }
.wrap { max-width: 920px; margin: 0 auto; padding: 20px 16px 40px; }
header.top { display: flex; justify-content: space-between; align-items: baseline; gap: 12px; flex-wrap: wrap; }
h1 { font-size: 1.55rem; margin: 0.2em 0; }
h2 { font-size: 1.12rem; margin: 1.6em 0 0.5em; }
.sub { color: #5b6470; font-size: 0.92rem; }
.attribution { font-weight: 600; color: #0b6e4f; font-size: 0.9rem; white-space: nowrap; }
.cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 10px; margin: 14px 0; }
.card { background: #fff; border: 1px solid #e2e6ea; border-radius: 12px; padding: 12px 14px; }
.card .label { font-size: 0.78rem; text-transform: uppercase; letter-spacing: 0.04em; color: #5b6470; }
.card .value { font-size: 1.3rem; font-weight: 700; margin-top: 2px; }
.story { background: #fff; border: 1px solid #e2e6ea; border-radius: 12px; padding: 6px 18px; }
.story li { margin: 0.45em 0; line-height: 1.45; }
.tablewrap { overflow-x: auto; background: #fff; border: 1px solid #e2e6ea; border-radius: 12px; }
table { border-collapse: collapse; width: 100%; min-width: 640px; }
th, td { padding: 0.55rem 0.7rem; text-align: left; font-size: 0.93rem; border-bottom: 1px solid #eef1f4; white-space: nowrap; }
th { color: #5b6470; font-weight: 600; }
tr:last-child td { border-bottom: none; }
.pos { color: #0b6e4f; font-weight: 600; }
.neg { color: #b3372f; font-weight: 600; }
.bar { background: #eef1f4; border-radius: 4px; height: 9px; width: 110px; }
.bar > div { height: 9px; border-radius: 4px; }
footer { margin-top: 2rem; color: #5b6470; font-size: 0.85rem; line-height: 1.5; }
@media (max-width: 560px) { h1 { font-size: 1.3rem; } .bar { width: 64px; } }
"""


def _pct_cell(value):
    if value is None:
        return "<td>—</td>"
    cls = "pos" if value >= 0 else "neg"
    return f'<td class="{cls}">{fmt_pct(value)}</td>'


def render_html(summary, generated_at, universe_note, comparison=None, discovery=None):
    """Render the daily market story as one polished, shareable HTML page."""
    date_str = generated_at.strftime("%Y-%m-%d")
    max_abs_score = max(
        (abs(s.momentum_score or 0.0) for s in summary.narratives),
        default=0.0,
    ) or 1.0

    rows = []
    for stats in summary.narratives:
        score = stats.momentum_score
        width = 0 if score is None else abs(score) / max_abs_score * 100
        color = "#0b6e4f" if (score or 0) >= 0 else "#b3372f"
        bar = (
            f'<div class="bar"><div style="background:{color};'
            f'width:{width:.0f}%"></div></div>'
        )
        score_text = "—" if score is None else f"{score:+.1f}"
        if stats.score_is_24h_only and score is not None:
            score_text += "*"
        rows.append(
            "<tr>"
            f"<td><strong>{html.escape(stats.narrative)}</strong></td>"
            f"<td>{score_text}</td>"
            f"<td>{bar}</td>"
            + _pct_cell(stats.change_24h_pct)
            + _pct_cell(stats.change_7d_pct)
            + f"<td>{fmt_usd(stats.volume_24h_usd)}</td>"
            f"<td>{fmt_share(summary.volume_share_pct(stats))}</td>"
            f"<td>{stats.token_count}</td>"
            f"<td>{stats.active_pools}</td>"
            "</tr>"
        )

    story = "".join(
        f"<li>{html.escape(line)}</li>" for line in _story_lines(summary)
    )
    comparison_html = "".join(
        f"<li>{html.escape(line.lstrip('- '))}</li>"
        for line in _comparison_lines(comparison)
    )
    hot = summary.hottest
    hot_value = html.escape(hot.narrative) if hot else "—"

    discovery_html = ""
    if discovery:
        drows = "".join(
            "<tr>"
            f"<td>{html.escape(item['name'] or item['symbol'] or '?')}</td>"
            f"<td>{html.escape(item['narrative'])}</td>"
            + _pct_cell(item["change_24h_pct"])
            + f"<td>{fmt_usd(item['volume_24h_usd'])}</td>"
            f"<td>{fmt_usd(item['reserve_usd'])}</td>"
            f"<td>{item['age_hours'] / 24:.1f}d</td>"
            "</tr>"
            for item in discovery
        )
        discovery_html = f"""
<h2>Also trading heavily, outside the watchlist</h2>
<p class="sub">Established pools (at least 24 hours old, at least $25K of liquidity) among Solana's highest-volume pools whose base token is not on the watchlist. This is the radar's blind spot, shown on purpose.</p>
<div class="tablewrap"><table>
<tr><th>Pool</th><th>Classified as</th><th>24h change</th><th>24h volume</th><th>Liquidity</th><th>Pool age</th></tr>
{drows}
</table></div>"""

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Solana Narrative Radar — {date_str}</title>
<style>{_HTML_CSS}</style>
</head>
<body>
<div class="wrap">
<header class="top">
<h1>Solana Narrative Radar</h1>
<span class="attribution">{ATTRIBUTION}</span>
</header>
<p class="sub">{date_str} · Generated {generated_at.strftime('%H:%M UTC')} from live CoinGecko API data. {html.escape(universe_note)}</p>
<div class="cards">
<div class="card"><div class="label">Leading narrative</div><div class="value">{hot_value}</div></div>
<div class="card"><div class="label">24h volume tracked</div><div class="value">{fmt_usd(summary.total_volume_24h_usd)}</div></div>
<div class="card"><div class="label">Market 24h move</div><div class="value">{fmt_pct(summary.change_24h_pct)}</div></div>
<div class="card"><div class="label">Active pools</div><div class="value">{summary.total_active_pools}</div></div>
</div>
<h2>Today's story</h2>
<div class="story"><ul>{story}</ul></div>
<h2>What changed since the last snapshot</h2>
<div class="story"><ul>{comparison_html}</ul></div>
<h2>Narrative momentum</h2>
<div class="tablewrap"><table>
<tr><th>Narrative</th><th>Momentum</th><th></th><th>24h</th><th>7d</th><th>24h volume</th><th>Share</th><th>Tokens</th><th>Active pools</th></tr>
{''.join(rows)}
</table></div>
{discovery_html}
<footer>
Momentum score = 0.6 × 24h change + 0.4 × 7d change; a starred score had no 7d candle coverage and is the 24h change alone. Token changes are clamped to ±100% before averaging; raw values are in the snapshot JSON published with this report. Narratives come from a curated watchlist verified against CoinGecko coin ids at run time.<br>
{ATTRIBUTION}. Generated by NarrativeRadar.
</footer>
</div>
</body>
</html>
"""
