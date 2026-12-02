"""The tracked universe: a curated watchlist of established Solana tokens.

Narrative indices are constituent lists, and this is ours. Each entry is a
Solana mint address, the CoinGecko coin id that address is expected to
resolve to, and the narrative the token belongs to.

The expected coin id is not decoration: at run time the radar fetches each
address from the CoinGecko API and compares the ``coingecko_coin_id`` the
API itself returns against this list. A mismatch (wrong address, a token
that was re-issued, a copycat squatting a famous symbol) excludes the
token from every aggregate and is recorded in the run's snapshot as an
exclusion, with the coin id the API actually returned. Classification is
therefore anchored in CoinGecko's own token identity, never in symbols.

The list favours tokens whose sector is unambiguous and whose Solana mint
is long-lived. It is deliberately small: a narrative figure computed from
five verified constituents is worth more than one computed from fifty
guesses. Adding a token means adding one line here plus its coin id in
taxonomy.py when it should also be recognised in pool discovery.
"""

from __future__ import annotations

from dataclasses import dataclass

from . import taxonomy


@dataclass(frozen=True)
class WatchEntry:
    address: str
    coin_id: str
    narrative: str


def _e(address, coin_id, narrative):
    return WatchEntry(address=address, coin_id=coin_id, narrative=narrative)


WATCHLIST = [
    # Core & Majors
    _e("So11111111111111111111111111111111111111112", "wrapped-solana", taxonomy.CORE),
    _e("EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v", "usd-coin", taxonomy.CORE),
    _e("Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB", "tether", taxonomy.CORE),
    _e("2b1kV6DkPAnxd5ixfnxCpjxmKwqjjaYmCZfHsFu24GXo", "paypal-usd", taxonomy.CORE),
    _e("cbbtcf3aa214zXHbiAZQwf4122FBYbraNdFqgw4iMij", "coinbase-wrapped-btc", taxonomy.CORE),
    # Memecoins
    _e("EKpQGSJtjMFqKZ9KQanSqYXRcF8fBopzLHYxdM65zcjm", "dogwifcoin", taxonomy.MEMES),
    _e("DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263", "bonk", taxonomy.MEMES),
    _e("7GCihgDB8fe6KNjn2MYtkzZcRjQy3t9GHdC8uHYmW2hr", "popcat", taxonomy.MEMES),
    _e("2zMMhcVQEXDtdE6vsFS7S7D5oUodfJHE8vd1gnBouauv", "pudgy-penguins", taxonomy.MEMES),
    _e("9BB6NFEcjBCtnNLFko2FqVQBq8HHM13kCyYcdQbgpump", "fartcoin", taxonomy.MEMES),
    _e("6p6xgHyF7AeE6TZkSmFsko444wqoP15icUSqi2jfGiPN", "official-trump", taxonomy.MEMES),
    _e("ukHH6c7mMyiWCf1b9pnWe25TSpkDDt3H5pQZgZ74J82", "book-of-meme", taxonomy.MEMES),
    _e("MEW1gQWJ3nEXg2qgERiKu7FAFj79PHvQVREQUzScPP5", "cat-in-a-dogs-world", taxonomy.MEMES),
    # AI & Agents
    _e("CzLSujWBLFsSjncfkh59rUFqvafWcY5tzedWJSuypump", "goatseus-maximus", taxonomy.AI),
    _e("HeLp6NuQkmYB4pYWo2zYs22mESHXPQYzXbB8n4V98jwC", "ai16z", taxonomy.AI),
    # DePIN
    _e("hntyVP6YFm1Hg25TN9WGLqM12b8TQmcknKrdu1oxWux", "helium", taxonomy.DEPIN),
    _e("mb1eu7TzEc71KxDpsmsKoucSSuuoGLv1drys1oP2jh6", "helium-mobile", taxonomy.DEPIN),
    _e("rndrizKT3MK1iimdxRdWabcF7Zg7AR5T4nud4EkHBof", "render-token", taxonomy.DEPIN),
    _e("4vMsoUT2BWatFweudnQM1xedRLfJgJ7hswhcpz4xgBTy", "hivemapper", taxonomy.DEPIN),
    # DeFi, DEX & Oracles
    _e("JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN", "jupiter-exchange-solana", taxonomy.DEFI),
    _e("jtojtomepa8beP8AuQc6eXt5FriJwfFMwQx2v2f9mCL", "jito-governance-token", taxonomy.DEFI),
    _e("HZ1JovNiVvGrGNiiYvEozEVgZ58xaU3RKwX8eACQBCt3", "pyth-network", taxonomy.DEFI),
    _e("4k3Dyjzvzp8eMZWUXbBCjEvwSkkk59S5iCNLY3QrkX6R", "raydium", taxonomy.DEFI),
    _e("orcaEKTdK7LKz57vaAYr9QeNsVEPfiu6QeMU1kektZE", "orca", taxonomy.DEFI),
    _e("MNDEFzGvMt87ueuHvVU9VcTqsAP5b3fTGPsHuuPA5ey", "marinade", taxonomy.DEFI),
    # Liquid Staking
    _e("J1toso1uCk3RLmjorhTtrVwY9HJ7X8V9yYac6Y7kGCPn", "jito-staked-sol", taxonomy.LST),
    _e("mSoLzYCxHdYgdzU16g5QSh3i5K3z3KZK7ytfqcJm7So", "msol", taxonomy.LST),
    _e("BLZEEuZUBVqFhj8adcCFPJvPVCiCyVmh3hkJMrU8KuJA", "solblaze", taxonomy.LST),
    _e("jupSoLaHXQiZZTSfEWMTRRgpnyFm8f6sZdosWBjx93v", "jupiter-staked-sol", taxonomy.LST),
    # Gaming & NFT
    _e("ATLASXmbPQxBUYbxPsV97usA3fPQYEqzQBUHgiFCUsXx", "star-atlas", taxonomy.GAMING),
]


def entries_by_narrative():
    """Watchlist entries grouped by narrative, in watchlist order."""
    grouped = {}
    for entry in WATCHLIST:
        grouped.setdefault(entry.narrative, []).append(entry)
    return grouped
