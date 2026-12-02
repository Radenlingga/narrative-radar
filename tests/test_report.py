"""Tests for the three renderers: Markdown, HTML, and the recap.

Checks the contract the hackathon cares about: attribution is present,
the comparison section degrades gracefully on the first run, the HTML is
a single phone-readable page, and the recap stays near 60 seconds of
speech (roughly 130-190 words).
"""

import unittest
from datetime import datetime, timezone

from narrativaradar import momentum, report
from narrativaradar.momentum import PoolWindows, TokenMomentum

NOW = datetime(2026, 12, 2, 15, 0, tzinfo=timezone.utc)
NOTE = "Universe: test note."


def sample_summary():
    tokens = [
        TokenMomentum(
            coin_id="a", narrative="Memecoins", address="addr-a", symbol="AAA",
            price_usd=1.0, volume_24h_usd=300_000.0, change_24h_pct=10.0,
            active_pools=4,
            windows=PoolWindows(change_7d_pct=20.0, volume_7d_usd=900_000.0,
                                volume_trend_7d_pct=5.0),
        ),
        TokenMomentum(
            coin_id="b", narrative="DePIN", address="addr-b", symbol="BBB",
            price_usd=2.0, volume_24h_usd=100_000.0, change_24h_pct=-5.0,
            active_pools=2,
        ),
    ]
    return momentum.aggregate(tokens)


class TestMarkdown(unittest.TestCase):
    def test_contains_attribution_story_and_tables(self):
        text = report.render_markdown(sample_summary(), NOW, NOTE)
        self.assertIn("Data by CoinGecko API", text)
        self.assertIn("Memecoins", text)
        self.assertIn("Narrative momentum", text)
        self.assertIn("How to read this", text)

    def test_first_run_comparison_is_graceful(self):
        text = report.render_markdown(sample_summary(), NOW, NOTE, comparison=None)
        self.assertIn("First snapshot", text)

    def test_comparison_headline_shown(self):
        comparison = {
            "previous_generated_at": "2026-12-01T00:00:00+00:00",
            "headline": "Memecoins took the top spot from DePIN since the previous snapshot.",
            "rows": [],
        }
        text = report.render_markdown(
            sample_summary(), NOW, NOTE, comparison=comparison
        )
        self.assertIn("took the top spot", text)
        self.assertNotIn("First snapshot", text)

    def test_discovery_section_rendered(self):
        discovery = [
            {
                "name": "BRK.Bx / SOL", "symbol": "BRK.Bx", "coin_id": "x",
                "narrative": "Tokenized Stocks & RWA",
                "volume_24h_usd": 1_000_000.0, "change_24h_pct": -40.0,
                "reserve_usd": 56_000.0, "age_hours": 2084.0,
            }
        ]
        text = report.render_markdown(
            sample_summary(), NOW, NOTE, discovery=discovery
        )
        self.assertIn("outside the watchlist", text)
        self.assertIn("BRK.Bx / SOL", text)


class TestHtml(unittest.TestCase):
    def test_single_page_phone_readable_with_attribution(self):
        page = report.render_html(sample_summary(), NOW, NOTE)
        self.assertIn('<meta name="viewport"', page)
        self.assertGreaterEqual(page.count("Data by CoinGecko API"), 2)
        self.assertIn("Memecoins", page)
        self.assertIn("Leading narrative", page)
        self.assertNotIn("http://", page.replace("http://www.w3.org", ""))
        self.assertNotIn("<script", page)

    def test_html_escapes_token_names(self):
        summary = sample_summary()
        summary.narratives[0].narrative = "<b>Bad</b>"
        page = report.render_html(summary, NOW, NOTE)
        self.assertIn("&lt;b&gt;Bad&lt;/b&gt;", page)
        self.assertNotIn("<b>Bad</b>", page)


class TestRecap(unittest.TestCase):
    def test_recap_length_and_attribution(self):
        text = report.render_recap(sample_summary(), NOW)
        words = len(text.split())
        self.assertGreaterEqual(words, 80)
        self.assertLessEqual(words, 220)
        self.assertIn("Data by CoinGecko API", text)
        self.assertIn("Memecoins", text)

    def test_recap_includes_comparison_headline(self):
        comparison = {
            "previous_generated_at": "2026-12-01T00:00:00+00:00",
            "headline": "DePIN climbed 1 place(s) since the previous snapshot; the top spot is unchanged.",
            "rows": [],
        }
        text = report.render_recap(sample_summary(), NOW, comparison=comparison)
        self.assertIn("DePIN climbed 1 place(s)", text)


class TestFormatting(unittest.TestCase):
    def test_fmt_usd(self):
        self.assertEqual(report.fmt_usd(1_240_000), "$1.24M")
        self.assertEqual(report.fmt_usd(312_500), "$312.5K")
        self.assertEqual(report.fmt_usd(940), "$940")
        self.assertEqual(report.fmt_usd(2_500_000_000), "$2.50B")
        self.assertEqual(report.fmt_usd(None), "—")

    def test_fmt_pct(self):
        self.assertEqual(report.fmt_pct(4.25), "+4.2%")
        self.assertEqual(report.fmt_pct(-1.3), "-1.3%")
        self.assertEqual(report.fmt_pct(None), "—")


if __name__ == "__main__":
    unittest.main()
