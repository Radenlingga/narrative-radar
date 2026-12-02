"""Narrative taxonomy: which CoinGecko coin belongs to which Solana story.

Classification is deliberately boring and auditable:

- Every pool's base token arrives from the CoinGecko API with CoinGecko's
  own coin id (the ``coingecko_coin_id`` field of the token resource in
  the API response, for example ``dogwifcoin`` or ``jupiter-exchange-solana``).
- ``COIN_ID_TO_NARRATIVE`` below is a curated mapping from those coin ids
  to narrative names. It only lists well-known Solana ecosystem tokens
  whose sector is unambiguous.
- A token whose coin id is not listed is reported as ``Unclassified``.
  The radar never guesses a sector from a token's symbol or name, because
  symbols are trivially spoofed by copycat tokens; a coin id is assigned
  by CoinGecko to one specific asset.

The trade-off is coverage: new or obscure tokens land in Unclassified
until a human adds them here. The report always shows how much volume is
Unclassified, so the size of that blind spot is itself part of the story.
"""

from __future__ import annotations

CORE = "Core & Majors"
MEMES = "Memecoins"
AI = "AI & Agents"
DEPIN = "DePIN"
DEFI = "DeFi, DEX & Oracles"
LST = "Liquid Staking"
GAMING = "Gaming & NFT"
RWA = "Tokenized Stocks & RWA"
UNCLASSIFIED = "Unclassified"

# Display order and one-line descriptions used in the report.
NARRATIVES = {
    CORE: "SOL itself, dollar stablecoins and wrapped or bridged majors: the market's risk thermostat.",
    MEMES: "Memecoins: pure attention markets, first to pump and first to dump.",
    AI: "AI tokens and on-chain agent projects.",
    DEPIN: "Decentralised physical infrastructure: wireless, compute, mapping, storage.",
    DEFI: "DEX aggregators, exchanges, lending, oracles and NFT marketplaces.",
    LST: "Liquid staking tokens: yield-bearing SOL derivatives.",
    GAMING: "Games and NFT-linked tokens.",
    RWA: "Tokenized stocks and other real-world assets traded on Solana.",
    UNCLASSIFIED: "Tokens not yet in the curated taxonomy (see taxonomy.py).",
}

COIN_ID_TO_NARRATIVE = {
    # Core & Majors
    "wrapped-solana": CORE,
    "solana": CORE,
    "usd-coin": CORE,
    "tether": CORE,
    "paypal-usd": CORE,
    "global-dollar": CORE,
    "coinbase-wrapped-btc": CORE,
    "omnibridge-bridged-zcash-solana": CORE,
    "wormhole-bridged-hype": CORE,
    # Memecoins
    "dogwifcoin": MEMES,
    "bonk": MEMES,
    "popcat": MEMES,
    "fartcoin": MEMES,
    "pudgy-penguins": MEMES,
    "official-trump": MEMES,
    "book-of-meme": MEMES,
    "cat-in-a-dogs-world": MEMES,
    "moo-deng": MEMES,
    "peanut-the-squirrel": MEMES,
    "mother-iggy": MEMES,
    "ponke": MEMES,
    "myro": MEMES,
    "fwog": MEMES,
    "michi": MEMES,
    "gigachad-2": MEMES,
    # AI & Agents
    "goatseus-maximus": AI,
    "zerebro": AI,
    "ai16z": AI,
    "act-i-the-ai-prophecy": AI,
    "griffain": AI,
    "swarms": AI,
    # DePIN
    "helium": DEPIN,
    "helium-mobile": DEPIN,
    "render-token": DEPIN,
    "hivemapper": DEPIN,
    "io-net": DEPIN,
    "grass": DEPIN,
    "nosana": DEPIN,
    "shadow-token": DEPIN,
    # DeFi, DEX & Oracles
    "jupiter-exchange-solana": DEFI,
    "raydium": DEFI,
    "orca": DEFI,
    "drift-protocol": DEFI,
    "kamino": DEFI,
    "pyth-network": DEFI,
    "jito-governance-token": DEFI,
    "marinade": DEFI,
    "tensor": DEFI,
    "magic-eden": DEFI,
    "zeta": DEFI,
    "parcl": DEFI,
    # Liquid Staking
    "jito-staked-sol": LST,
    "marinade-staked-sol": LST,
    "msol": LST,
    "blazestake-staked-sol": LST,
    "solblaze": LST,
    "jupiter-staked-sol": LST,
    # Gaming & NFT
    "star-atlas": GAMING,
    "star-atlas-dao": GAMING,
    "aurory": GAMING,
    "stepn": GAMING,
    # Tokenized Stocks & RWA
    "berkshire-hathaway-xstock": RWA,
    "apple-xstock": RWA,
    "tesla-xstock": RWA,
    "nvidia-xstock": RWA,
    "sp500-xstock": RWA,
    "ondo-finance": RWA,
}


def narrative_of(coin_id):
    """Return the narrative for a CoinGecko coin id (Unclassified if new)."""
    if not coin_id:
        return UNCLASSIFIED
    return COIN_ID_TO_NARRATIVE.get(coin_id, UNCLASSIFIED)
