# NarrativeRadar

**A Solana narrative rotation tracker powered by the CoinGecko API.**

Markets do not move token by token; they move story by story. Money
rotates into memecoins, out of DePIN, back into liquid staking — and the
rotation is the story. NarrativeRadar measures that rotation once a day
and publishes it as a readable market story: a Markdown report, a
shareable HTML page, and a 60-second text recap written to be read aloud
or pasted into a newsletter.

Every number in the output comes from a live CoinGecko API response
fetched during the run, and every run also writes a snapshot JSON with
the full aggregates so any reader can recompute any figure.

Data by CoinGecko API.

## What it does

1. **Verified universe.** The radar tracks a curated watchlist of 30
   established Solana tokens grouped into 7 narratives (Core & Majors,
   Memecoins, AI & Agents, DePIN, DeFi/DEX & Oracles, Liquid Staking,
   Gaming & NFT). At run time each mint address is fetched from the
   CoinGecko API and the `coingecko_coin_id` the API returns must match
   the watchlist — a wrong or squatted address is excluded and the
   exclusion is recorded, never silently absorbed.
2. **Momentum, two windows.** Per narrative: volume-weighted 24h price
   change (from each token's largest pool), 7d price change (from daily
   OHLCV candles on that pool), 24h volume and volume share, breadth
   (share of tokens rising), active pool count (pools with ≥ $10K
   liquidity), and a 7d volume trend (newest day versus the token's own
   recent average). Token changes are clamped to ±100% before averaging
   so one thin pool cannot dominate a sector; raw values stay in the
   snapshot. Momentum score = 0.6 × 24h + 0.4 × 7d.
3. **The story.** A three-sentence summary, a narrative-by-narrative
   read, a top-tokens table, and a 60-second recap script.
4. **What changed.** Each run saves its snapshot; the next run compares
   narrative rankings against the previous snapshot and reports who took
   the top spot and who climbed or slipped. The first run says so
   plainly instead of inventing a comparison.
5. **The blind spot, on purpose.** A discovery scan lists established
   high-volume Solana pools (≥ 24h old, ≥ $25K liquidity) whose base
   token is *not* on the watchlist, classified by coin id where possible
   (this is how tokenized stocks showed up in testing). A radar that
   hides what it misses is not a radar.

## Quick start

```bash
git clone <this repo> && cd track-analytics
cp .env.example .env        # optionally add your CoinGecko API key
python run.py report
```

Outputs land in `output/`:

- `narrative-report-YYYYMMDD.md` — the full daily story in Markdown
- `narrative-report-YYYYMMDD.html` — the same story as one polished,
  self-contained, phone-readable page (open it, share it, no build step)
- `recap-YYYYMMDD.txt` — the 60-second recap script
- `snapshot-YYYYMMDD.json` — every aggregate, per-token values,
  exclusions, and the comparison block
- `output/history/` — timestamped snapshots used for the comparison

Without an API key the tool uses the public GeckoTerminal API (the
public face of the CoinGecko on-chain API) at a safe request interval; a
full run takes a few minutes. With an Analyst/Pro key it calls the
CoinGecko API directly and finishes much faster.

## Setup, step by step

1. Install Python 3.10 or newer. There are **no dependencies** — the
   project uses only the Python standard library.
2. Copy `.env.example` to `.env`.
3. (Recommended) Get a CoinGecko API key and set `COINGECKO_API_KEY` in
   `.env`. Hackathon builders receive a free Analyst key (500K calls,
   500 RPM, until 31 Dec 2026) via the claim form linked from the
   hackathon page. Set `COINGECKO_API_PLAN=analyst` for it (the
   default), `pro` for a Pro key, or `demo` for a demo key. Leave the
   key empty to run keyless against the public GeckoTerminal API.
4. Run `python run.py report`. Options: `--pages N` (discovery scan
   depth), `--max-ohlcv N` (how many tokens get 7d candle lookups),
   `--out DIR`, `--skip-7d` (24h-only report).
5. Optional: install as a package with `pip install -e .` and run
   `narrativaradar report`, or schedule the command daily with cron —
   the comparison section gets more valuable with every saved snapshot.

## How CoinGecko API is used

All market data comes from the CoinGecko API on-chain endpoints (or
their public GeckoTerminal face when no key is configured):

| Endpoint | What the radar takes from it |
|---|---|
| `GET /networks/solana/tokens/multi/{addresses}` | Token price, 24h volume, market cap — and `coingecko_coin_id`, the identity the watchlist verification is anchored on |
| `GET /networks/solana/tokens/{address}/pools` | Each token's pools by liquidity: the largest base-token pool supplies the 24h price change; pools ≥ $10K liquidity count as active pools |
| `GET /networks/solana/pools/{address}/ohlcv/day` | Daily candles for the 7d window: price change and volume trend per token |
| `GET /networks/solana/pools?sort=h24_volume_usd_desc` | The discovery scan for established pools outside the watchlist |

The client (`src/narrativaradar/coingecko_client.py`) is dependency-free
and built for free-tier reality: minimum request interval, retries with
exponential backoff honouring `Retry-After`, gzip handling, and a short
in-memory cache. Analyst/Pro keys go to the Pro API host with the
`x-cg-pro-api-key` header; demo keys use the standard host.

## How Solana is used

Solana is the market being measured — every data point above is a
Solana mint address, a Solana liquidity pool, or a Solana pool's candle
history, read live from the CoinGecko on-chain API's Solana network.
The watchlist constituents are Solana-native or Solana-issued tokens
(SOL, JitoSOL, mSOL, WIF, BONK, JUP, PYTH, RENDER, HNT and peers), the
active-pool counts describe Solana DEX liquidity, and the discovery scan
watches Solana pool creation and volume. No Solana program deployment
is required for a read-only analytics product; the integration is the
live on-chain data itself.

## Sample output and screenshots

All screenshots below come from one real live run on 2026-12-02
(15:33 UTC) against the CoinGecko API — no mock data.

![The shareable HTML daily story page: headline cards, today's story, what changed, the narrative momentum table, and the blind-spot scan](docs/images/report-page.png)

*The product's face: the self-contained HTML page each run publishes
(`narrative-report-20261202.html`). One page, no build step, readable
on a phone.*

![Terminal view of the narrative momentum ranking for the 2026-12-02 run](docs/images/terminal-ranking.png)

*The same run's momentum ranking: all 7 narratives scored
(0.6 × 24h + 0.4 × 7d), with 24h volume, volume share, verified token
counts and active pools.*

![Terminal view of the 60-second recap and the day-over-day ranking changes](docs/images/terminal-recap.png)

*The 60-second recap script, verbatim, plus the run-over-run
comparison against the previous snapshot: who climbed, who slipped,
who held.*

- [`docs/sample-output.md`](docs/sample-output.md) — the same live run
  with the verbatim recap, the momentum table, and honest reading
  notes.
- [`docs/examples/`](docs/examples/) — the complete files from that
  run: the Markdown report, the HTML page shown above, the recap text,
  and the snapshot JSON behind every number.

## Running the tests

```bash
PYTHONPATH=src python3 -m unittest discover -s tests
```

55 tests, all offline: parsers run against trimmed fixtures captured
from the real API, and the grouping, momentum maths, verification and
comparison logic are checked against hand-computed expectations (the
arithmetic is written out in the test comments).

## Configuration reference

| Variable | Default | Meaning |
|---|---|---|
| `COINGECKO_API_KEY` | empty | CoinGecko API key; empty = public GeckoTerminal API |
| `COINGECKO_API_PLAN` | `analyst` | `analyst`/`pro` → Pro API host; `demo` → standard host |
| `TOP_POOL_PAGES` | 2 | Pages of top pools scanned for the discovery list |
| `MAX_OHLCV_POOLS` | 24 | Max tokens receiving a 7d candle lookup per run |
| `REQUEST_MIN_INTERVAL_SECONDS` | 0.25 with key, 2.1 without | Minimum seconds between API requests |
| `OUTPUT_DIR` | `output` | Where reports, snapshots and history are written |

## Project structure

```
run.py                     convenience entry point
pyproject.toml             package metadata (no dependencies)
src/narrativaradar/
  cli.py                   command-line interface
  config.py                .env / environment settings
  coingecko_client.py      CoinGecko on-chain API client (stdlib only)
  models.py                parsers for tokens, pools, candles
  taxonomy.py              coin id -> narrative mapping (curated)
  watchlist.py             the tracked universe, with expected coin ids
  momentum.py              aggregation maths (definitions in the docstring)
  history.py               snapshot history + run-over-run comparison
  radar.py                 orchestration: fetch, verify, aggregate, write
  report.py                Markdown / HTML / recap renderers
tests/                     unittest suite + captured API fixtures
docs/                      sample output and the full example run
```

## Limitations and honest notes

- **The watchlist is the product's opinion.** Narrative figures describe
  the 30 tracked tokens, not the whole Solana market. The discovery
  section and the recorded exclusions exist to keep that visible.
- **Core & Majors volume is plumbing.** Token-level volume for SOL and
  stablecoins counts every pool they touch (98.6% share in the sample
  run). Momentum ranking, not volume share, is the headline for a reason.
- **A narrative can be one token.** Gaming & NFT currently has a single
  verified constituent; the report prints constituent counts everywhere
  so a thin narrative is never dressed up as a broad one.
- **7d coverage can be partial.** If a token's top pool has too few
  daily candles, its narrative's 7d figure covers fewer tokens and the
  coverage count says how many. A narrative with no coverage gets a
  starred, 24h-only score.
- **Pool-reported 24h changes can be extreme** on thin pools; the ±100%
  clamp applies to aggregates only, and the snapshot keeps raw values.
- Runs are point-in-time: two runs minutes apart can rank differently
  when scores are close, which the comparison section will faithfully
  (and sometimes noisily) report.

## License

MIT. Data by CoinGecko API.
