# Sample output

Real output from a live run on **2026-12-02 15:33 UTC** against the
CoinGecko API (Analyst key). Full files from this run are in
[`docs/examples/`](examples/): the Markdown report, the HTML report, the
recap text, and the snapshot JSON with every number the report publishes.
Nothing below is edited except this framing text.

Run summary: 30 of 30 watchlist tokens passed coin-id verification,
7 narratives ranked, 0 pool lookups and 0 candle lookups failed, and the
comparison section compared against the previous run's snapshot saved
earlier the same day.

## The 60-second recap (verbatim)

> Solana narrative radar for Wednesday 02 December 2026. Across 30 established Solana tokens on the watchlist, traders moved $3.15B in the last 24 hours, and the market as a whole is falling at -1.8%. The strongest story is Gaming & NFT: +5.7% in 24 hours and +6.4% across the week, on $39.5K of volume, which is 0.0% of everything traded. AI & Agents slipped 3 place(s) since the previous snapshot; the top spot is unchanged. Memecoins is falling at -10.8%, with a 7-day volume trend of +106.3%. Liquid Staking is falling at -1.7%, with a 7-day volume trend of -38.7%. The laggard is DePIN at -4.4%: money is rotating away from it for now. That is the rotation in one minute. Numbers are live from the CoinGecko API at the time of recording. Data by CoinGecko API.

## Narrative momentum table (from the same run)

| Narrative | Momentum | 24h change | 7d change | 24h volume | Tokens | Active pools |
|---|---|---|---|---|---|---|
| Gaming & NFT | +6.0 | +5.7% | +6.4% | $39.5K | 1 | 3 |
| DeFi, DEX & Oracles | +1.8 | -0.7% | +5.5% | $8.64M | 6 | 75 |
| Liquid Staking | -0.1 | -1.7% | +2.4% | $9.73M | 4 | 52 |
| Core & Majors | -0.3 | -1.7% | +1.7% | $3.10B | 5 | 87 |
| AI & Agents | -1.7* | -1.7% | — | $40.2K | 2 | 11 |
| Memecoins | -8.7 | -10.8% | -5.5% | $24.07M | 8 | 62 |
| DePIN | -8.7 | -4.4% | -15.2% | $229.0K | 4 | 13 |

\* No 7d candle coverage this run, so the score is the 24h change alone.

## What changed since the last snapshot (from the same run)

- Gaming & NFT: holds #1 (score +5.8 → +6.0).
- DeFi, DEX & Oracles: ▲ 1 to #2 (was #3, score +1.2 → +1.8).
- Liquid Staking: ▲ 1 to #3 (was #4, score -0.4 → -0.1).
- Core & Majors: ▲ 1 to #4 (was #5, score -0.5 → -0.3).
- AI & Agents: ▼ 3 to #5 (was #2, score +2.2 → -1.7).
- Memecoins: holds #6 (score -6.3 → -8.7).
- DePIN: holds #7 (score -9.2 → -8.7).

## Also trading heavily, outside the watchlist (from the same run)

- ANT / USDC — classified Unclassified, $13.5M 24h volume in the earlier run.
- BRK.Bx / SOL — classified Tokenized Stocks & RWA (a Berkshire Hathaway
  xStock), $11.7M 24h volume, -40.1% in the earlier run.

## Reading the numbers honestly

- Core & Majors shows $3.10B of "volume" because token-level 24h volume
  for SOL and the dollar stablecoins counts every pool they trade in,
  including against each other. Its 98.6% volume share is real but it is
  plumbing, not speculation; the momentum ranking exists precisely so a
  small, fast narrative is not hidden by that plumbing.
- Gaming & NFT leads on one verified constituent (Star Atlas) with only
  $39.5K of volume. The report prints the volume and the share next to
  the ranking so the reader can discount it themselves.
- In the first live run, 3 of 31 watchlist entries failed verification
  (two used outdated coin-id slugs, one address was not returned by the
  API). The slugs were corrected from what the API itself returned and
  the dead entry was removed; the second run verified 30 of 30. The
  exclusion mechanism is doing its job, and exclusions are always
  recorded in the snapshot.

Data by CoinGecko API.
