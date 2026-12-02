"""Tests for narrative grouping: the taxonomy and the watchlist.

The key invariant: grouping is anchored in CoinGecko coin ids, and the
watchlist and the taxonomy agree with each other, so a token classified
in the watchlist is classified the same way when it shows up in pool
discovery.
"""

import unittest

from narrativaradar import taxonomy
from narrativaradar.watchlist import WATCHLIST, entries_by_narrative


class TestTaxonomy(unittest.TestCase):
    def test_known_coin_ids(self):
        self.assertEqual(taxonomy.narrative_of("dogwifcoin"), taxonomy.MEMES)
        self.assertEqual(taxonomy.narrative_of("wrapped-solana"), taxonomy.CORE)
        self.assertEqual(taxonomy.narrative_of("jito-staked-sol"), taxonomy.LST)
        self.assertEqual(
            taxonomy.narrative_of("jupiter-exchange-solana"), taxonomy.DEFI
        )
        self.assertEqual(taxonomy.narrative_of("render-token"), taxonomy.DEPIN)
        self.assertEqual(
            taxonomy.narrative_of("berkshire-hathaway-xstock"), taxonomy.RWA
        )

    def test_unknown_and_missing_ids_are_unclassified(self):
        self.assertEqual(
            taxonomy.narrative_of("some-brand-new-token"), taxonomy.UNCLASSIFIED
        )
        self.assertEqual(taxonomy.narrative_of(None), taxonomy.UNCLASSIFIED)
        self.assertEqual(taxonomy.narrative_of(""), taxonomy.UNCLASSIFIED)

    def test_every_taxonomy_target_is_a_known_narrative(self):
        for coin_id, narrative in taxonomy.COIN_ID_TO_NARRATIVE.items():
            self.assertIn(narrative, taxonomy.NARRATIVES, coin_id)


class TestWatchlist(unittest.TestCase):
    def test_addresses_unique(self):
        addresses = [e.address for e in WATCHLIST]
        self.assertEqual(len(addresses), len(set(addresses)))

    def test_coin_ids_unique(self):
        coin_ids = [e.coin_id for e in WATCHLIST]
        self.assertEqual(len(coin_ids), len(set(coin_ids)))

    def test_watchlist_agrees_with_taxonomy(self):
        for entry in WATCHLIST:
            self.assertEqual(
                taxonomy.narrative_of(entry.coin_id),
                entry.narrative,
                f"{entry.coin_id} grouped inconsistently",
            )

    def test_every_entry_has_address_and_narrative(self):
        for entry in WATCHLIST:
            self.assertGreaterEqual(len(entry.address), 32)
            self.assertIn(entry.narrative, taxonomy.NARRATIVES)

    def test_grouping_covers_multiple_narratives(self):
        grouped = entries_by_narrative()
        self.assertGreaterEqual(len(grouped), 6)
        for narrative, entries in grouped.items():
            self.assertGreaterEqual(len(entries), 1, narrative)


if __name__ == "__main__":
    unittest.main()
