"""Tests for watchlist verification and pool enrichment in radar.py.

Verification is the honesty core of the tool: a token only counts when
the coin id the API returns for its address matches the watchlist.
"""

import unittest

from narrativaradar import radar
from narrativaradar.models import Pool, TokenData
from narrativaradar.watchlist import WatchEntry


def entry(address, coin_id, narrative="Memecoins"):
    return WatchEntry(address=address, coin_id=coin_id, narrative=narrative)


class TestVerifyTokens(unittest.TestCase):
    def test_matching_coin_id_is_verified(self):
        entries = [entry("addr1", "dogwifcoin")]
        fetched = [
            TokenData(address="addr1", symbol="$WIF", coin_id="dogwifcoin",
                      price_usd=0.14, volume_h24_usd=1000.0)
        ]
        verified, exclusions = radar.verify_tokens(entries, fetched)
        self.assertEqual(len(verified), 1)
        self.assertEqual(exclusions, [])
        self.assertEqual(verified[0].narrative, "Memecoins")
        self.assertAlmostEqual(verified[0].volume_24h_usd, 1000.0)

    def test_mismatched_coin_id_is_excluded_with_reason(self):
        entries = [entry("addr1", "marinade-staked-sol")]
        fetched = [TokenData(address="addr1", symbol="mSOL", coin_id="msol")]
        verified, exclusions = radar.verify_tokens(entries, fetched)
        self.assertEqual(verified, [])
        self.assertEqual(len(exclusions), 1)
        self.assertEqual(exclusions[0]["expected_coin_id"], "marinade-staked-sol")
        self.assertEqual(exclusions[0]["actual_coin_id"], "msol")
        self.assertEqual(exclusions[0]["reason"], "coin id mismatch")

    def test_missing_token_is_excluded(self):
        entries = [entry("addr-gone", "stepn")]
        verified, exclusions = radar.verify_tokens(entries, [])
        self.assertEqual(verified, [])
        self.assertEqual(exclusions[0]["reason"], "token not returned by the API")
        self.assertIsNone(exclusions[0]["actual_coin_id"])


class FakeClient:
    def __init__(self, pools_by_token):
        self.pools_by_token = pools_by_token

    def get_token_pools(self, address):
        return self.pools_by_token.get(address, [])


class TestEnrichWithPools(unittest.TestCase):
    def test_top_base_pool_supplies_change_and_active_count(self):
        from narrativaradar.momentum import TokenMomentum

        token = TokenMomentum(coin_id="x", narrative="N", address="tok")
        pools = [
            # largest pool: token is base, reserve 50k, change +5
            Pool(address="p1", name="X / SOL", base_token_address="tok",
                 reserve_usd=50_000.0, price_change_h24_pct=5.0),
            # second pool: reserve 5k -> below the $10k active threshold
            Pool(address="p2", name="X / USDC", base_token_address="tok",
                 reserve_usd=5_000.0, price_change_h24_pct=9.0),
            # third pool: token is the quote token -> not a change source
            Pool(address="p3", name="Y / X", base_token_address="other",
                 reserve_usd=20_000.0, price_change_h24_pct=-3.0),
        ]
        failures = radar.enrich_with_pools(FakeClient({"tok": pools}), [token])
        self.assertEqual(failures, 0)
        self.assertEqual(token.active_pools, 2)  # p1 and p3 clear $10k
        self.assertEqual(token.top_pool_address, "p1")
        self.assertAlmostEqual(token.change_24h_pct, 5.0)

    def test_quote_only_token_has_no_change(self):
        from narrativaradar.momentum import TokenMomentum

        token = TokenMomentum(coin_id="usd-coin", narrative="N", address="usdc")
        pools = [
            Pool(address="p1", name="SOL / USDC", base_token_address="sol",
                 reserve_usd=99_000.0, price_change_h24_pct=-2.0),
        ]
        radar.enrich_with_pools(FakeClient({"usdc": pools}), [token])
        self.assertIsNone(token.change_24h_pct)
        self.assertIsNone(token.top_pool_address)
        self.assertEqual(token.active_pools, 1)


if __name__ == "__main__":
    unittest.main()
