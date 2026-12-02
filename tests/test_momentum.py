"""Tests for the momentum maths, with hand-checked expectations.

Every expected number below is computed by hand in the test comments
from the fixture inputs, following the definitions in momentum.py:
volume-weighted averages, +/-100% clamp before averaging, breadth as the
share of tokens with a positive change, score = 0.6*24h + 0.4*7d.
"""

import unittest

from narrativaradar import momentum
from narrativaradar.models import DailyCandle
from narrativaradar.momentum import PoolWindows, TokenMomentum


def candle(ts, close, volume):
    return DailyCandle(
        timestamp=ts, open=close, high=close, low=close, close=close,
        volume_usd=volume,
    )


def token(coin_id, narrative, volume=0.0, change=None, pools=0, windows=None):
    return TokenMomentum(
        coin_id=coin_id,
        narrative=narrative,
        address=f"addr-{coin_id}",
        symbol=coin_id.upper(),
        volume_24h_usd=volume,
        change_24h_pct=change,
        active_pools=pools,
        windows=windows,
    )


class TestPoolWindows(unittest.TestCase):
    def test_change_from_first_to_last_close(self):
        # closes 100 -> 110 is +10%
        candles = [candle(1, 100.0, 500.0), candle(2, 110.0, 700.0)]
        windows = momentum.pool_windows(candles)
        self.assertAlmostEqual(windows.change_7d_pct, 10.0)
        self.assertAlmostEqual(windows.volume_7d_usd, 1200.0)
        # trend needs >= 3 candles
        self.assertIsNone(windows.volume_trend_7d_pct)

    def test_volume_trend_last_day_vs_previous_average(self):
        # previous days average (100+100)/2 = 100; last day 150 -> +50%
        candles = [
            candle(1, 100.0, 100.0),
            candle(2, 100.0, 100.0),
            candle(3, 100.0, 150.0),
        ]
        windows = momentum.pool_windows(candles)
        self.assertAlmostEqual(windows.volume_trend_7d_pct, 50.0)
        self.assertAlmostEqual(windows.volume_7d_usd, 350.0)

    def test_too_few_candles(self):
        self.assertIsNone(momentum.pool_windows([]))
        self.assertIsNone(momentum.pool_windows([candle(1, 100.0, 5.0)]))

    def test_zero_close_candles_ignored(self):
        candles = [candle(1, 0.0, 5.0), candle(2, 100.0, 5.0)]
        self.assertIsNone(momentum.pool_windows(candles))


class TestClamp(unittest.TestCase):
    def test_clamp_change(self):
        self.assertEqual(momentum.clamp_change(250.0), 100.0)
        self.assertEqual(momentum.clamp_change(-250.0), -100.0)
        self.assertEqual(momentum.clamp_change(5.0), 5.0)
        self.assertIsNone(momentum.clamp_change(None))


class TestAggregate(unittest.TestCase):
    def test_weighted_change_breadth_score(self):
        # Narrative A: T1 vol 300 chg +10 (7d +20, vol7 1000),
        #               T2 vol 100 chg -10 (no candles)
        # weighted 24h = (10*300 + -10*100) / 400 = 5.0
        # breadth = 1 of 2 positive = 50%
        # 7d = +20 (only T1 covered); score = 0.6*5 + 0.4*20 = 11.0
        t1 = token(
            "t1", "A", volume=300.0, change=10.0, pools=3,
            windows=PoolWindows(change_7d_pct=20.0, volume_7d_usd=1000.0,
                                volume_trend_7d_pct=10.0),
        )
        t2 = token("t2", "A", volume=100.0, change=-10.0, pools=2)
        summary = momentum.aggregate([t1, t2])
        (stats,) = summary.narratives
        self.assertAlmostEqual(stats.change_24h_pct, 5.0)
        self.assertAlmostEqual(stats.breadth_24h_pct, 50.0)
        self.assertAlmostEqual(stats.change_7d_pct, 20.0)
        self.assertAlmostEqual(stats.volume_7d_usd, 1000.0)
        self.assertAlmostEqual(stats.momentum_score, 11.0)
        self.assertFalse(stats.score_is_24h_only)
        self.assertEqual(stats.coverage_7d, 1)
        self.assertEqual(stats.active_pools, 5)
        self.assertEqual(stats.token_count, 2)
        self.assertAlmostEqual(summary.total_volume_24h_usd, 400.0)
        self.assertAlmostEqual(summary.volume_share_pct(stats), 100.0)

    def test_ranking_and_24h_only_score(self):
        strong = token("s", "Strong", volume=50.0, change=30.0)
        weak = token("w", "Weak", volume=50.0, change=-20.0)
        summary = momentum.aggregate([weak, strong])
        self.assertEqual(summary.hottest.narrative, "Strong")
        self.assertEqual(summary.coldest.narrative, "Weak")
        self.assertTrue(summary.hottest.score_is_24h_only)
        self.assertAlmostEqual(summary.hottest.momentum_score, 30.0)

    def test_extreme_change_is_clamped_in_aggregate(self):
        wild = token("wild", "Wild", volume=100.0, change=300.0)
        summary = momentum.aggregate([wild])
        self.assertAlmostEqual(summary.narratives[0].change_24h_pct, 100.0)
        self.assertAlmostEqual(summary.change_24h_pct, 100.0)
        # the raw value stays on the token itself
        self.assertEqual(wild.change_24h_pct, 300.0)

    def test_missing_change_excluded_not_zeroed(self):
        known = token("k", "N", volume=100.0, change=10.0)
        unknown = token("u", "N", volume=900.0, change=None)
        summary = momentum.aggregate([known, unknown])
        stats = summary.narratives[0]
        self.assertAlmostEqual(stats.change_24h_pct, 10.0)
        self.assertAlmostEqual(stats.breadth_24h_pct, 100.0)
        # volume still counts both tokens
        self.assertAlmostEqual(stats.volume_24h_usd, 1000.0)

    def test_market_change_is_weighted_across_narratives(self):
        # (10*300 + -10*100 + -20*50) / 450 = 1000/450 = 2.222...
        tokens = [
            token("t1", "A", volume=300.0, change=10.0),
            token("t2", "A", volume=100.0, change=-10.0),
            token("t3", "B", volume=50.0, change=-20.0),
        ]
        summary = momentum.aggregate(tokens)
        self.assertAlmostEqual(summary.change_24h_pct, 1000.0 / 450.0)
        self.assertEqual(summary.token_count, 3)


if __name__ == "__main__":
    unittest.main()
