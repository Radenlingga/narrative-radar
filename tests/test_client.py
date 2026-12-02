"""Tests for the CoinGecko client: endpoint selection, chunking, retries.

Network access is replaced with a fake ``urlopen`` so the tests are fast
and deterministic. The fake replays a real captured fixture payload.
"""

import io
import json
import os
import unittest
import urllib.error
from unittest import mock

from narrativaradar import coingecko_client
from narrativaradar.coingecko_client import CoinGeckoClient
from test_parsing import load_fixture


class FakeResponse:
    headers = {}

    def __init__(self, payload):
        self._body = json.dumps(payload).encode("utf-8")

    def read(self):
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def make_client(**kwargs):
    kwargs.setdefault("min_interval", 0)
    kwargs.setdefault("sleeper", lambda seconds: None)
    return CoinGeckoClient(**kwargs)


class TestEndpointSelection(unittest.TestCase):
    def test_no_key_uses_public_geckoterminal(self):
        client = make_client()
        self.assertEqual(client.base_url, coingecko_client.PUBLIC_BASE_URL)

    def test_demo_key_uses_coingecko_api(self):
        client = make_client(api_key="CG-TEST", plan="demo")
        self.assertEqual(client.base_url, coingecko_client.DEMO_BASE_URL)

    def test_analyst_key_uses_pro_api(self):
        client = make_client(api_key="CG-TEST", plan="analyst")
        self.assertEqual(client.base_url, coingecko_client.PRO_BASE_URL)

    def test_pro_key_uses_pro_api(self):
        client = make_client(api_key="CG-TEST", plan="pro")
        self.assertEqual(client.base_url, coingecko_client.PRO_BASE_URL)


class TestTokensMulti(unittest.TestCase):
    def test_single_chunk_under_30(self):
        payload = load_fixture("tokens_multi.json")
        calls = []

        def fake_urlopen(request, timeout=None):
            calls.append(request.full_url)
            return FakeResponse(payload)

        client = make_client()
        with mock.patch.object(
            coingecko_client.urllib.request, "urlopen", fake_urlopen
        ):
            tokens = client.get_tokens_multi(["a", "b", "c"])
        self.assertEqual(len(calls), 1)
        self.assertIn("/tokens/multi/a,b,c", calls[0])
        self.assertEqual(len(tokens), 3)

    def test_chunking_over_30(self):
        payload = {"data": []}
        calls = []

        def fake_urlopen(request, timeout=None):
            calls.append(request.full_url)
            return FakeResponse(payload)

        client = make_client()
        addresses = [f"addr{i}" for i in range(31)]
        with mock.patch.object(
            coingecko_client.urllib.request, "urlopen", fake_urlopen
        ):
            client.get_tokens_multi(addresses)
        self.assertEqual(len(calls), 2)
        self.assertIn("addr29", calls[0])
        self.assertNotIn("addr30", calls[0])
        self.assertIn("addr30", calls[1])


class TestRetry(unittest.TestCase):
    def test_retries_on_429_then_succeeds(self):
        payload = load_fixture("tokens_multi.json")
        calls = []

        def fake_urlopen(request, timeout=None):
            calls.append(request.full_url)
            if len(calls) == 1:
                raise urllib.error.HTTPError(
                    request.full_url, 429, "Too Many Requests", None, None
                )
            return FakeResponse(payload)

        client = make_client(max_retries=3)
        with mock.patch.object(
            coingecko_client.urllib.request, "urlopen", fake_urlopen
        ):
            tokens = client.get_tokens_multi(["x"])
        self.assertEqual(len(tokens), 3)
        self.assertEqual(len(calls), 2)

    def test_non_retryable_status_raises(self):
        def fake_urlopen(request, timeout=None):
            raise urllib.error.HTTPError(
                request.full_url, 404, "Not Found", None, None
            )

        client = make_client(max_retries=3)
        with mock.patch.object(
            coingecko_client.urllib.request, "urlopen", fake_urlopen
        ):
            with self.assertRaises(coingecko_client.ApiError):
                client.get_tokens_multi(["x"])


if __name__ == "__main__":
    unittest.main()
