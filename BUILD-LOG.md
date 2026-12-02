# BUILD-LOG — NarrativeRadar

Built 2026-12-02 for the Superteam Long Tail hackathon, track
"Analytics, Data & Media". This log records what was built, what the
live API taught us during the build, the design changes that followed,
and exactly what was verified. No GitHub repo was created, nothing was
submitted, and no video was made — code, tests, docs, and verified live
runs only.

## Final shape

- Python standard library only, package `src/narrativaradar/`, entry
  points `run.py` / `narrativaradar report`.
- Universe: curated watchlist of 30 established Solana tokens in 7
  narratives, each verified at run time against the `coingecko_coin_id`
  the CoinGecko API returns for its mint address.
- Per narrative: volume-weighted 24h change, 7d change from daily
  OHLCV, 24h volume and share, breadth, active pool count, 7d volume
  trend, momentum score (0.6 × 24h + 0.4 × 7d, token changes clamped to
  ±100% before averaging).
- Outputs per run: Markdown report, polished single-page HTML report,
  60-second recap text, snapshot JSON; snapshots also archived to
  `output/history/` for run-over-run comparison.
- Plus a discovery scan: established high-volume pools outside the
  watchlist, classified by coin id.

## Design pivot, driven by live data (recorded honestly)

The first prototype used "top Solana pools by 24h volume" as the
universe. A live run showed why that fails for narrative tracking:
83.7% of volume fell into Unclassified and the market "change" printed
+360%, because the top of the volume table was dominated by hours-old
memecoin launches with no CoinGecko coin id and 24h changes up to
+3,705%. Filtering that universe by pool age (≥ 24h) and liquidity
(≥ $25K) left only 16 pools, mostly SOL/stable pairs — still not a
narrative universe.

The design therefore changed to a curated, coin-id-verified watchlist
(how real sector indices work), with the filtered top-pools scan kept
as the discovery section that reports the radar's own blind spot. In
the verification runs that scan correctly surfaced a tokenized-stock
pool (BRK.Bx, Berkshire Hathaway xStock) that the watchlist does not
track — the mechanism working as intended.

## Verified live runs

Both runs used the user's CoinGecko Analyst key, loaded into the
process environment only from outside the project. The key was never
printed, never written into any project file, and the project ships
only `.env.example` with a placeholder.

### Run 1 — 2026-12-02 ±15:1x UTC (first full run of the final design)

- 28 of 31 watchlist tokens verified; 7 narratives ranked; 0 pool and
  0 candle lookup failures; total tracked 24h volume $3.15B.
- 3 exclusions, all recorded in the snapshot: `marinade-staked-sol`
  (API returns coin id `msol`), `blazestake-staked-sol` (API returns
  `solblaze`), and one gaming entry whose address the API did not
  return at all.
- Comparison section took the first-run path: "First snapshot…"
  (no previous snapshot existed).
- Fixes applied from this evidence: the two coin-id slugs in the
  watchlist were corrected to the ids the API itself returns, the same
  ids were added to the taxonomy, and the unresolvable gaming entry
  was removed from the watchlist.

### Run 2 — 2026-12-02 15:33 UTC (verification run, files in docs/examples/)

- 30 of 30 watchlist tokens verified, 0 exclusions, 0 lookup failures.
- Comparison section fully exercised against run 1's snapshot:
  headline "AI & Agents slipped 3 place(s) since the previous snapshot;
  the top spot is unchanged", with per-narrative rank/score deltas
  (e.g. AI & Agents ▼ 3 to #5, score +2.2 → -1.7 after Liquid Staking
  gained its two corrected constituents).
- Recap, Markdown, HTML and snapshot all generated from the same run;
  the recap is reproduced verbatim in docs/sample-output.md.
- Observed and accepted: AI & Agents had no 7d candle coverage in
  run 2 (its tokens' top pools returned too few usable candles), so
  its score is starred as 24h-only — the designed degradation, visible
  in the output rather than hidden.
- A full run takes roughly two minutes with an API key (about 95 API
  calls: 2 multi-token, 30 pool lists, up to 24 candle lookups, 2
  discovery pages, plus retries). Keyless runs against the public
  GeckoTerminal API use a 2.1s request interval and take longer.

## Strengthening pass ("perkuat lagi, perbagus")

Requested while the build was in progress; all three items are in the
final project and covered above or below:

1. **Polished shareable HTML story.** `report.render_html` produces a
   single self-contained page (inline CSS, no external assets, no
   scripts): summary cards, story and comparison sections, momentum
   table with bars, discovery section, methodology footer. It carries
   a viewport meta and a small-screen media query so it reads cleanly
   on a phone, and "Data by CoinGecko API" appears in the header area
   and the footer. The sample in docs/examples/ is the live run's page,
   unedited.
2. **Comparison versus the previous snapshot.** `history.py` archives
   every snapshot with a timestamped filename and compares narrative
   ranks and scores run-over-run: top-spot changes, biggest mover, and
   per-narrative deltas in both the Markdown/HTML story and one line of
   the recap. First-run behaviour is an explicit "First snapshot" note.
   Verified live in run 2 (see above) and by unit tests with
   hand-checked rank arithmetic.
3. **Extra test coverage for grouping and momentum.** Beyond parser and
   client tests, the suite includes: taxonomy/watchlist agreement
   invariants (every watchlist coin id must classify to its own
   narrative via the taxonomy), hand-computed weighted averages,
   breadth, 7d change and volume-trend expectations with the arithmetic
   written out in comments, clamp behaviour, exclusion paths in
   verification (mismatch, missing token, quote-only token), and
   comparison rank maths. Final suite: **55 tests, all passing**
   (`PYTHONPATH=src python3 -m unittest discover -s tests`), fully
   offline, using trimmed fixtures captured from the real API.

## Limitations confirmed during verification

- Core & Majors dominates volume share (98.6%) because token-level
  volume for SOL/stablecoins counts all of their pools; documented in
  the README and sample-output notes.
- Gaming & NFT has one verified constituent (Star Atlas); constituent
  counts are printed everywhere so this is visible, not hidden.
- Narrative rankings between runs minutes apart can move when scores
  are close; the comparison reports this faithfully.
- Without a key the tool still works via the public GeckoTerminal API,
  just slower (request interval 2.1s); this path shares the exact same
  endpoints and parsers but was not re-run end-to-end for this log
  because the keyed runs already exercise the full pipeline.

## Key handling

The CoinGecko Analyst key used for verification lives outside this
project (in the sibling PoolScout project's `.env`, mode 0600). It was
loaded into the verification processes' environment only. A final grep
of this project tree for the key value and for `CG-` style key patterns
was run before delivery: no matches; the only credential-shaped string
in the tree is the placeholder in `.env.example`.
