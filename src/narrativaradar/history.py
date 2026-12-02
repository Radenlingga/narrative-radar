"""Snapshot history and run-over-run comparison.

Every run saves its snapshot JSON twice: once as the dated output file
and once into a ``history/`` folder next to it. Before rendering, the
radar loads the most recent *earlier* snapshot from that folder and
compares narrative rankings, so the story can say what changed since
last time ("Memecoins took the top spot from DeFi, DEX & Oracles").

The comparison is purely descriptive: ranks and momentum scores from two
snapshot files, nothing else. On the first ever run there is no earlier
snapshot and the comparison is None; the report then prints a plain
"first snapshot" line instead of inventing a change.
"""

from __future__ import annotations

import glob
import json
import os


def load_previous_snapshot(output_dir, current_filename=None):
    """Return the newest earlier snapshot dict in output_dir/history.

    History files are timestamped (``snapshot-YYYYMMDD-HHMMSS.json``) and
    the current run's snapshot is only saved after the comparison is
    computed, so the newest history file is always an earlier run.
    ``current_filename``, when given, is excluded defensively. Returns
    None when no earlier snapshot exists or none can be parsed.
    """
    history_dir = os.path.join(output_dir, "history")
    candidates = sorted(glob.glob(os.path.join(history_dir, "snapshot-*.json")))
    for path in reversed(candidates):
        if os.path.basename(path) == current_filename:
            continue
        try:
            with open(path, "r", encoding="utf-8") as handle:
                snapshot = json.load(handle)
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(snapshot, dict) and snapshot.get("narratives"):
            return snapshot
    return None


def save_to_history(output_dir, filename, content):
    """Copy a snapshot into the history folder. Returns the history path."""
    history_dir = os.path.join(output_dir, "history")
    os.makedirs(history_dir, exist_ok=True)
    path = os.path.join(history_dir, filename)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(content)
    return path


def _ranks(snapshot):
    """Map narrative name -> (rank, momentum_score), rank starting at 1.

    Snapshots store narratives already ranked by momentum score, so the
    rank is the position among narratives that have a score.
    """
    ranks = {}
    rank = 0
    for entry in snapshot.get("narratives") or []:
        if entry.get("momentum_score") is None:
            continue
        rank += 1
        ranks[entry.get("narrative")] = (rank, entry.get("momentum_score"))
    return ranks


def build_comparison(previous, summary):
    """Compare a previous snapshot dict with the current MarketSummary.

    Returns None when the previous snapshot has no usable rankings.
    Otherwise returns a dict with the previous run's timestamp, one row
    per current narrative (rank now, rank before, movement in places,
    score before), and a one-line headline describing the biggest story:
    a change at the top, or the largest rank mover.
    """
    if not previous:
        return None
    prev_ranks = _ranks(previous)
    if not prev_ranks:
        return None

    rows = []
    current_rank = 0
    for stats in summary.narratives:
        if stats.momentum_score is None:
            continue
        current_rank += 1
        before = prev_ranks.get(stats.narrative)
        rows.append(
            {
                "narrative": stats.narrative,
                "rank_now": current_rank,
                "rank_before": before[0] if before else None,
                "score_now": stats.momentum_score,
                "score_before": before[1] if before else None,
                "places": (before[0] - current_rank) if before else None,
            }
        )
    if not rows:
        return None

    headline = None
    top_now = rows[0]
    if top_now["rank_before"] not in (None, 1):
        previous_top = next(
            (name for name, (rank, _) in prev_ranks.items() if rank == 1),
            None,
        )
        if previous_top:
            headline = (
                f"{top_now['narrative']} took the top spot from "
                f"{previous_top} since the previous snapshot."
            )
    if headline is None:
        movers = [r for r in rows if r["places"]]
        if movers:
            biggest = max(movers, key=lambda r: abs(r["places"]))
            direction = "climbed" if biggest["places"] > 0 else "slipped"
            headline = (
                f"{biggest['narrative']} {direction} {abs(biggest['places'])} "
                f"place(s) since the previous snapshot; the top spot is "
                f"unchanged."
            )
        else:
            headline = "The narrative ranking is unchanged since the previous snapshot."

    return {
        "previous_generated_at": previous.get("generated_at"),
        "rows": rows,
        "headline": headline,
    }
