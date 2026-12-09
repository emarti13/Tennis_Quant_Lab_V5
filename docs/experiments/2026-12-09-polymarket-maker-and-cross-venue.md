# Polymarket and Kalshi: resting orders, Pinnacle and Kalshi as references, following big bets (2026-12-09)

**Status:** exploratory. Matches starting **Sep 1 – Sep 30** were used to design every rule
("design"). Matches starting **Oct 1 – Oct 31** were held back ("holdout") and checked **once**, for
the one rule picked from the design results. Nothing after Nov 1 was read for these tests.

## Update (same day): all history, scored by tournament instead of by month

The Sep/Oct split below is superseded. Every test was rerun on all the history we hold, and scored
by **grouped cross-validation over tournaments** (key = tour, league, ISO week):
- 5 folds × 20 random assignments of tournaments to folds.
- In each split, the best version is picked on 4 folds and scored on the 5th.
- For each version we also report a 95% range resampled by tournament, and the share of
  tournaments where it made money.

Coverage: 16,882 Polymarket matches, Nov 2025 – Dec 9 2026 (`cv_rows_stream.py`).
- **A and D** use all of it.
- **B1** needs Pinnacle checkpoints linked through `opticOddsFixtureId`: Jul 6 – Dec 8 2026,
  368 tournaments.
- **C** needs Kalshi 1-minute candles: Sep 1 – Nov 4 2026, 189 tournaments.

| Test | Versions | Tournaments | Pick-on-4 / score-on-1 (mean of 20 splits) | Range over splits | Versions with range above 0 |
|---|---|---|---|---|---|
| A, underdog resting bid plus exit (P&L) | 120 | 1,260 | −2.93c | −4.42..−1.39 | 0 |
| B1, bid below Pinnacle fair (CLV) | 75 | 368 | **+1.97c** | **+1.32..+2.09** | **17 of 70** |
| B1, bid below Pinnacle fair (P&L) | 75 | 368 | +3.43c | −4.70..+5.97 | 0 |
| C, take Polymarket below the Kalshi mid (P&L) | 48 | 189 | +5.60c | +0.62..+6.09 | 0 |
| D, follow big bets (P&L) | 36 | 1,310 | −0.96c | −2.06..−0.11 | 0 |

By chance, about 2.5% of versions would show a range above zero (about 2 of 70).

**B1 CLV holds up.** The out-of-sample result was positive in all 20 splits, and the same version
was picked 95% of the time. Best versions (CLV in cents, tournament-clustered range, share of
tournaments positive):

| Version | Bets | Tournaments | CLV | Range | Tournaments positive |
|---|---|---|---|---|---|
| Challenger, 5c below fair, from 1h | 140 | 88 | +2.09 | +1.22..+2.92 | 78% |
| ATP, 3c, 1h | 104 | 46 | +1.72 | +1.30..+2.17 | 80% |
| Challenger, 3c, 1h | 361 | 147 | +1.11 | +0.59..+1.59 | 70% |
| All tours, 2c, 1h | 1,357 | 323 | +0.59 | +0.36..+0.80 | 70% |

- **B1 P&L** points the same way: Challenger 5c/1h is +5.97c (−1.77..+13.63; 61% of tournaments
  positive). It is too few bets to prove.
- **C P&L:** Challenger pre-match 2c is +6.09c (−0.81..+13.20). It is limited by the two months
  of Kalshi candles.
- **A and D** have no version better than about zero anywhere in the history.

**Next:** a forward paper test of B1 (Challenger and ATP, 3–5c below the Pinnacle fair, resting
from T−1h), scored on CLV first. It needs a Pinnacle price at T−1h at fetch time, which is what
`pull_live_prices.py` stores.

**Data:**
- **Polymarket:** every trade on every ATP and WTA match-winner market starting Sep 1 or later
  (`research_tests/polymarket/scan.py`, public APIs, no key). In Sep–Oct that is 4,345 matches and
  2.3M fills. Challengers sit inside Polymarket's ATP series.
- **Kalshi:** 1-minute best bid/ask candles from the market-raw releases.
- **Pinnacle:** price checkpoints from the price store (open, T-24/12/6/1 h, close), de-vigged with
  `v5_devig` (Pinnacle lam).
- **Linking the venues:** Polymarket to OddsPapi fixtures through `opticOddsFixtureId` (3,206
  matches with Pinnacle prices; 3,904 with Kalshi candles).

**Fees:**
- **Polymarket tennis:** `sports_fees_v3`, taker only, rate 0.05, exponent 1, maker rebate 15%.
  The taker fee is taken as 0.05·p·(1−p), with 0.05·min(p, 1−p) as a check; the exact formula is
  not yet confirmed. Maker rebates are ignored (conservative).
- **Kalshi:** as before.

**Fills (conservative):**
- **Resting bid:** fills only on a real trade where a taker sold **strictly below** our price.
- **Resting ask:** fills only on a taker buy strictly above our price.
- **Taker entry:** at the price of a real taker trade on that side.

**Ranges:** 95%, resampling bets or matches.

## Tests and results (design period unless marked)

| Test | Settings tried | Best design cell | Reading |
|---|---|---|---|
| **A:** rest a bid on the pre-match underdog (20–40c, 0–5c below the market, placed 6 h / 2 h / 30 min before), take-profit ask at 40c / +10 / +15 / +20c or hold | 120 | +1.7c (−10.6, +16.4); typical −1 to −3c | No edge. When the bid fills, the underdog wins **less** often than the price paid (sellers who fill us know a little more). |
| **B1:** Polymarket, rest bids on both players below Pinnacle's fair (0–5c), from 24 / 6 / 1 h | 75 (×tiers) | P&L about 0 ± 3c. CLV vs Pinnacle's close is positive for wider bids late (Challenger 5c from 6 h: +1.6c, range +0.3 to +2.8). Marked at Polymarket's own last price before the start: negative almost everywhere. | No edge at settlement. The two benchmarks disagree. |
| **B2:** Polymarket, take when a real taker price is ≥ e below Pinnacle's fair at T-6h / T-1h / close | 12 | close, e = 2c: +4.1c (−4.5, +12.2), n = 103; Challenger +9.1c (−1.8, +19.8), n = 58 | Gaps only appear in the last minutes, and Pinnacle's close is not available live for free. |
| **B3:** Kalshi, quote both sides around Pinnacle's fair (h 1–5c), fills from Kalshi trades | 32 | Challenger, held: +0.5 to +3.3c, all ranges include 0; marked ≈ 0 | No better than quoting around Kalshi's own mid. That setting (Challenger, 5c) looked positive in the Oct 19 backtest but **lost in the live paper run**: −4.7c marked, Oct 19 – Dec 4, 137 matches. Backtested fills are optimistic. |
| **C:** buy on Polymarket when a real taker price is ≥ e below Kalshi's mid (Kalshi spread ≤ 3c, candle ≤ 2 min old), first signal per match and side | 35 | **pre-match, e = 2c: +5.3c (−1.8, +11.9), n = 129; Challenger +12.3c (+2.9, +22.1), n = 58**. In play: −1 to −2c (1-minute Kalshi candles are too stale in play). | Picked for the holdout. |
| **C, holdout (Oct), once** | 1 | **+0.2c (−7.5, +7.9), n = 129; Challenger +0.1c (−10.6, +10.5), n = 60.** With the min(p, 1−p) fee: −3.5c. | **Did not hold.** The September result was noise. |
| **D:** after a big bet (≥ $2k / $5k / $20k), buy the same player 1 / 5 / 15 min later as a taker, or rest a bid 2c / 5c below their price | 36 | 2k pre, 2c dip: +0.7c (−2.4, +3.8) | A cheaper later entry **is** almost always available: 94% of $2k+ pre-match bets traded 2c lower afterwards, 86% traded 5c lower. But following big bets is break-even on average, so entering cheaper brings it to about 0, not above. |

**Total cells tried: about 390.** At 95% ranges, about 20 would look "significant" by chance alone.
That is why a design-period winner is not a result until a holdout or forward test confirms it. The
one design winner taken to the holdout (C) did not survive.

## What it means

- **On historical data,** none of these rules has an edge that survives an out-of-sample check.
  Losses are small: most cells are within ±3c of zero. These markets are close to fair, not
  exploitable by simple resting or following rules.
- **The user's observation is right:** prices swing, and better entries after a big bet are
  available almost every time. A cheaper entry alone does not create an edge, because the bets being
  followed have no average edge.
- **The live paper run is the only test that has told the truth about market making.** The backtest
  said +1.6c and live paper said −4.7c. Anything promising must go to live paper before it counts.
- **Where an edge could still be, and why these data cannot show it:**
  1. **Cross-venue lag at seconds, not minutes.** C needs second-level Kalshi and Polymarket
     quotes, logged live (both are public).
  2. **In play, priced off the score point by point** (`research_kit.inplay`) on Polymarket's deep
     in-play books. Polymarket's history has no point-by-point scores; the server's Kalshi live-score
     log (10 s) has them, from Nov 19.
  3. **Wallet-filtered following** (only wallets with a point-in-time record), live.

  All three need the server running and are forward tests by design.

## Files

- `research_tests/polymarket/`:
  - collection: `scan.py`, `ids.py`;
  - big-bet tables: `analyse.py`;
  - tests: `maker_underdog.py` (A), `pm_pinnacle.py` (B1), `pm_take.py` (B2),
    `kalshi_making_pinnacle.py` (B3; paths point to a local checkout), `pm_vs_kalshi.py` (C),
    `follow.py` (D);
  - result tables: `A_results.csv`, `B_pm_results.csv`.
- Raw Polymarket trades are not in git (about 100 MB compressed). `scan.py` re-pulls them.
