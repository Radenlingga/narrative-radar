"""Tests for snapshot history and the run-over-run comparison.

Rank expectations are hand-checked: previous ranks come from the order
of narratives in the fake snapshot (snapshots store them ranked), and
places moved = rank_before - rank_now.
"""

import json
import os
import tempfile
import unittest

from narrativaradar import history
from narrativaradar.momentum import MarketSummary, NarrativeStats


def make_summary(order_with_scores):
    summary = MarketSummary()
    summary.narratives = [
        NarrativeStats(narrative=name, momentum_score=score)
        for name, score in order_with_scores
    ]
    return summary


def make_snapshot(order_with_scores, generated_at="2026-12-01T00:00:00+00:00"):
    return {
        "generated_at": generated_at,
        "narratives": [
            {"narrative": name, "momentum_score": score}
            for name, score in order_with_scores
        ],
    }


class TestBuildComparison(unittest.TestCase):
    def test_first_run_has_no_comparison(self):
        summary = make_summary([("A", 5.0)])
        self.assertIsNone(history.build_comparison(None, summary))
        self.assertIsNone(history.build_comparison({}, summary))

    def test_new_leader_headline(self):
        # Before: A #1 (5.0), B #2 (3.0), C #3 (1.0)
        # Now:    B #1 (6.0), A #2 (4.0), C #3 (1.0)
        previous = make_snapshot([("A", 5.0), ("B", 3.0), ("C", 1.0)])
        summary = make_summary([("B", 6.0), ("A", 4.0), ("C", 1.0)])
        comparison = history.build_comparison(previous, summary)
        self.assertEqual(
            comparison["headline"],
            "B took the top spot from A since the previous snapshot.",
        )
        rows = {r["narrative"]: r for r in comparison["rows"]}
        self.assertEqual(rows["B"]["rank_before"], 2)
        self.assertEqual(rows["B"]["rank_now"], 1)
        self.assertEqual(rows["B"]["places"], 1)
        self.assertEqual(rows["A"]["places"], -1)
        self.assertEqual(rows["C"]["places"], 0)

    def test_biggest_mover_headline_when_top_unchanged(self):
        # Before: A #1, B #2, C #3. Now: A #1, C #2, B #3.
        previous = make_snapshot([("A", 5.0), ("B", 3.0), ("C", 1.0)])
        summary = make_summary([("A", 6.0), ("C", 2.0), ("B", 0.5)])
        comparison = history.build_comparison(previous, summary)
        self.assertIn("C climbed 1 place(s)", comparison["headline"])
        self.assertIn("top spot is unchanged", comparison["headline"])

    def test_unchanged_ranking_headline(self):
        previous = make_snapshot([("A", 5.0), ("B", 3.0)])
        summary = make_summary([("A", 7.0), ("B", 2.0)])
        comparison = history.build_comparison(previous, summary)
        self.assertEqual(
            comparison["headline"],
            "The narrative ranking is unchanged since the previous snapshot.",
        )

    def test_narrative_new_to_ranking(self):
        previous = make_snapshot([("A", 5.0)])
        summary = make_summary([("A", 6.0), ("New", 1.0)])
        comparison = history.build_comparison(previous, summary)
        rows = {r["narrative"]: r for r in comparison["rows"]}
        self.assertIsNone(rows["New"]["rank_before"])
        self.assertIsNone(rows["New"]["places"])


class TestLoadPreviousSnapshot(unittest.TestCase):
    def test_returns_newest_earlier_snapshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            history_dir = os.path.join(tmp, "history")
            os.makedirs(history_dir)
            older = make_snapshot([("A", 1.0)], "2026-11-30T00:00:00+00:00")
            newer = make_snapshot([("A", 2.0)], "2026-12-01T00:00:00+00:00")
            for name, snap in [
                ("snapshot-20261130-100000.json", older),
                ("snapshot-20261201-100000.json", newer),
            ]:
                with open(os.path.join(history_dir, name), "w") as handle:
                    json.dump(snap, handle)
            loaded = history.load_previous_snapshot(tmp)
            self.assertEqual(loaded["generated_at"], "2026-12-01T00:00:00+00:00")

    def test_empty_history_returns_none(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertIsNone(history.load_previous_snapshot(tmp))

    def test_corrupt_snapshot_skipped(self):
        with tempfile.TemporaryDirectory() as tmp:
            history_dir = os.path.join(tmp, "history")
            os.makedirs(history_dir)
            with open(
                os.path.join(history_dir, "snapshot-20261201-100000.json"), "w"
            ) as handle:
                handle.write("{not json")
            good = make_snapshot([("A", 1.0)])
            with open(
                os.path.join(history_dir, "snapshot-20261130-100000.json"), "w"
            ) as handle:
                json.dump(good, handle)
            loaded = history.load_previous_snapshot(tmp)
            self.assertIsNotNone(loaded)


if __name__ == "__main__":
    unittest.main()
