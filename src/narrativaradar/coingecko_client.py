"""HTTP client for the CoinGecko on-chain API.

NarrativeRadar reads all of its market data from CoinGecko:

- With an API key (``COINGECKO_API_KEY`` set), requests go to the CoinGecko
  API on-chain endpoints. Analyst and Pro plan keys use the Pro API host
  ``https://pro-api.coingecko.com/api/v3/onchain`` with the
  ``x-cg-pro-api-key`` header; demo keys use
  ``https://api.coingecko.com/api/v3/onchain`` with ``x-cg-demo-api-key``.
  The plan is chosen with ``COINGECKO_API_PLAN`` (default ``analyst``).
- Without a key, requests go to the public GeckoTerminal API
  (``https://api.geckoterminal.com/api/v2``), which serves the same
  on-chain data model without authentication at a lower rate limit.

Both variants expose identical paths, for example
``/networks/solana/pools``. The client adds three protections that the
free tiers need: a minimum interval between requests, retries with
exponential backoff on HTTP 429 and 5xx (honouring ``Retry-After``), and a
short in-memory cache so repeated lookups do not burn quota. Only the
Python standard library is used.
"""

from __future__ import annotations

import gzip
import http.client
import json
import time
import urllib.error
import urllib.parse
import urllib.request

from . import models

PUBLIC_BASE_URL = "https://api.geckoterminal.com/api/v2"
DEMO_BASE_URL = "https://api.coingecko.com/api/v3/onchain"
PRO_BASE_URL = "https://pro-api.coingecko.com/api/v3/onchain"
USER_AGENT = "NarrativeRadar/0.1 (CoinGecko API hackathon project)"
RETRYABLE_STATUS = {429, 500, 502, 503, 504}


class ApiError(Exception):
    """Raised when an API request fails after all retries."""

    def __init__(self, message, status=None):
        super().__init__(message)
        self.status = status


class CoinGeckoClient:
    """Small, dependency-free client for the CoinGecko on-chain API."""

    def __init__(
        self,
        api_key="",
        plan="analyst",
        min_interval=2.1,
        cache_ttl=300,
        max_retries=5,
        timeout=30,
        base_url=None,
        sleeper=time.sleep,
        clock=time.monotonic,
    ):
        if base_url is not None:
            self.base_url = base_url
            self._headers = {}
        elif api_key and plan in ("analyst", "pro"):
            self.base_url = PRO_BASE_URL
            self._headers = {"x-cg-pro-api-key": api_key}
        elif api_key:
            self.base_url = DEMO_BASE_URL
            self._headers = {"x-cg-demo-api-key": api_key}
        else:
            self.base_url = PUBLIC_BASE_URL
            self._headers = {}
        self.min_interval = min_interval
        self.cache_ttl = cache_ttl
        self.max_retries = max_retries
        self.timeout = timeout
        self._sleeper = sleeper
        self._clock = clock
        self._last_request_at = None
        self._cache = {}  # url -> (expires_at, payload)

    # -- low level ---------------------------------------------------------

    def _throttle(self):
        """Wait until the minimum interval since the last request passed."""
        if self._last_request_at is None:
            return
        elapsed = self._clock() - self._last_request_at
        wait = self.min_interval - elapsed
        if wait > 0:
            self._sleeper(wait)

    def _request_json(self, url):
        """GET a URL and return parsed JSON, with caching and retries."""
        cached = self._cache.get(url)
        if cached and cached[0] > self._clock():
            return cached[1]

        last_error = None
        for attempt in range(self.max_retries + 1):
            self._throttle()
            request = urllib.request.Request(
                url,
                headers={
                    "Accept": "application/json",
                    "Accept-Encoding": "gzip",
                    "User-Agent": USER_AGENT,
                }
                | self._headers,
            )
            self._last_request_at = self._clock()
            try:
                with urllib.request.urlopen(request, timeout=self.timeout) as resp:
                    body = resp.read()
                    headers = getattr(resp, "headers", None)
                    encoding = headers.get("Content-Encoding") if headers else None
                    if encoding and "gzip" in encoding:
                        body = gzip.decompress(body)
                    payload = json.loads(body.decode("utf-8"))
                self._cache[url] = (self._clock() + self.cache_ttl, payload)
                return payload
            except urllib.error.HTTPError as exc:
                last_error = exc
                if exc.code not in RETRYABLE_STATUS or attempt == self.max_retries:
                    raise ApiError(
                        f"GET {url} failed with HTTP {exc.code}", status=exc.code
                    ) from exc
                retry_after = exc.headers.get("Retry-After") if exc.headers else None
                self._sleeper(self._backoff(attempt, retry_after))
            except (
                urllib.error.URLError,
                TimeoutError,
                http.client.HTTPException,  # includes IncompleteRead
                json.JSONDecodeError,
            ) as exc:
                last_error = exc
                if attempt == self.max_retries:
                    raise ApiError(f"GET {url} failed: {exc}") from exc
                self._sleeper(self._backoff(attempt, None))
        raise ApiError(f"GET {url} failed: {last_error}")  # pragma: no cover

    def _backoff(self, attempt, retry_after):
        """Seconds to wait before the next retry attempt."""
        if retry_after:
            try:
                return min(float(retry_after), 60.0)
            except ValueError:
                pass
        return min(2.0**attempt * 1.5, 30.0)

    def _get(self, path, params=None):
        url = self.base_url + path
        if params:
            url += "?" + urllib.parse.urlencode(params)
        return self._request_json(url)

    # -- CoinGecko on-chain endpoints --------------------------------------

    def get_top_pools(self, network="solana", page=1):
        """Highest 24h-volume pools on a network, largest first."""
        payload = self._get(
            f"/networks/{network}/pools",
            params={
                "sort": "h24_volume_usd_desc",
                "include": "base_token,quote_token,dex",
                "page": page,
            },
        )
        return models.parse_pools(payload)

    def get_tokens_multi(self, addresses, network="solana"):
        """Market data for up to 30 tokens in one call, order preserved.

        The API accepts at most 30 addresses per request; longer lists are
        fetched in chunks and concatenated.
        """
        tokens = []
        for start in range(0, len(addresses), 30):
            chunk = addresses[start : start + 30]
            payload = self._get(
                f"/networks/{network}/tokens/multi/{','.join(chunk)}"
            )
            tokens.extend(models.parse_tokens(payload))
        return tokens

    def get_token_pools(self, token_address, network="solana"):
        """Pools for one token, ordered by liquidity (highest first)."""
        payload = self._get(
            f"/networks/{network}/tokens/{token_address}/pools",
            params={"include": "base_token,quote_token,dex"},
        )
        return models.parse_pools(payload)

    def get_pool_ohlcv_day(self, pool_address, network="solana", days=8):
        """Daily OHLCV candles for one pool, oldest first.

        ``days=8`` returns up to eight daily candles: the current day plus
        seven completed days, which is what the 7-day window maths needs.
        """
        payload = self._get(
            f"/networks/{network}/pools/{pool_address}/ohlcv/day",
            params={"aggregate": 1, "limit": days, "currency": "usd"},
        )
        return models.parse_ohlcv(payload)
