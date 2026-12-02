"""Tests for the API response parsers, using real captured fixtures.

The fixtures are trimmed copies of live CoinGecko API responses captured
on 2026-12-02 (public market data only, no credentials). Expectations
below were checked by hand against those payloads.
"""

import json
import os
import unittest

from narrativaradar import models

FIXTURES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures")

WIF = "EKpQGSJtjMFqKZ9KQanSqYXRcF8fBopzLHYxdM65zcjm"


def load_fixture(name):
    with open(os.path.join(FIXTURES, name), "r", encoding="utf-8") as handle:
        return json.load(handle)


class TestParseTokens(unittest.TestCase):
    def test_multi_tokens_fields(self):
        tokens = models.parse_tokens(load_fixture("tokens_multi.json"))
        self.assertEqual(len(tokens), 3)
        by_symbol = {t.symbol: t for t in tokens}
        wif = by_symbol["$WIF"]
        self.assertEqual(wif.address, WIF)
        self.assertEqual(wif.coin_id, "dogwifcoin")
        self.assertIsNotNone(wif.price_usd)
        self.assertGreater(wif.price_usd, 0)
        self.assertIsNotNone(wif.volume_h24_usd)
        self.assertEqual(by_symbol["Bonk"].coin_id, "bonk")
        self.assertEqual(by_symbol["JUP"].coin_id, "jupiter-exchange-solana")

    def test_missing_fields_become_none(self):
        payload = {"data": [{"attributes": {"address": "abc", "symbol": "X"}}]}
        (token,) = models.parse_tokens(payload)
        self.assertIsNone(token.price_usd)
        self.assertIsNone(token.volume_h24_usd)
        self.assertIsNone(token.coin_id)


class TestParsePools(unittest.TestCase):
    def test_token_pools_fields(self):
        pools = models.parse_pools(load_fixture("token_pools_wif.json"))
        self.assertEqual(len(pools), 3)
        first = pools[0]
        self.assertEqual(first.base_token_address, WIF)
        self.assertEqual(first.base_token_coin_id, "dogwifcoin")
        self.assertIsNotNone(first.reserve_usd)
        self.assertIsNotNone(first.volume_h24_usd)
        self.assertIsNotNone(first.created_at)
        self.assertEqual(first.created_at.year, 2023)

    def test_top_pools_fields(self):
        pools = models.parse_pools(load_fixture("top_pools_solana.json"))
        self.assertEqual(len(pools), 3)
        for pool in pools:
            self.assertTrue(pool.address)
            self.assertIsNotNone(pool.volume_h24_usd)


class TestParseOhlcv(unittest.TestCase):
    def test_candles_sorted_oldest_first(self):
        candles = models.parse_ohlcv(load_fixture("ohlcv_wif_pool.json"))
        self.assertEqual(len(candles), 8)
        timestamps = [c.timestamp for c in candles]
        self.assertEqual(timestamps, sorted(timestamps))
        for candle in candles:
            self.assertIsNotNone(candle.close)
            self.assertGreater(candle.close, 0)
            self.assertIsNotNone(candle.volume_usd)

    def test_bad_rows_skipped(self):
        payload = {
            "data": {
                "attributes": {
                    "ohlcv_list": [
                        [1700000000, "1", "2", "0.5", "1.5", "100"],
                        ["bad-row"],
                        [1699913600, "1", "2", "0.5", "1.2", "90"],
                    ]
                }
            }
        }
        candles = models.parse_ohlcv(payload)
        self.assertEqual(len(candles), 2)
        self.assertEqual(candles[0].timestamp, 1699913600)
        self.assertAlmostEqual(candles[1].close, 1.5)


if __name__ == "__main__":
    unittest.main()
