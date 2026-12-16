# Polymarket combo quoting: one quoter's record, and Pinnacle as a check on its tennis prices (2026-12-16)

**Status:** exploratory. No orders were placed. All data comes from Polymarket's public data API (no key).

**Question:** a post on X claimed that the wallet `technician2`
(`0x26cf4a41eb49f0c560d32a2d2e4f45715e47c612`) makes $62k a month by quoting Polymarket parlays
("combos") through the request-for-quote feed. Is that true? Would pricing tennis legs from
Pinnacle have improved its results?

## How combos work (docs.polymarket.com/trading/combos)
- A requester asks for a price on 2–50 legs.
- Makers with the maker role on the quoter WebSocket have **400 ms** to quote.
- The best price fills; one request can be split across several makers.
- Makers pay no fee and get no rebate. Takers pay 0.05·p·(1−p).
- Tennis (ATP, WTA, ITF moneylines) can be legs.

## The wallet's record
Data: 95,681 combo fills, Jun – Dec 15 2026, plus the `v2/user-pnl` daily series. Monthly realized
combo P&L from Polymarket's own series:

| Month | P&L |
|---|---|
| Jun | +$45k |
| Jul | +$298k |
| Aug | −$29k |
| Sep | −$29k |
| Oct | +$426k |
| Nov | −$497k |
| Dec (to the 15th) | +$261k |

- Total +$475k on combos (leaderboard +$489k all-time on $45.6M volume).
- Since August: about +$130k over 4.5 months, with swings of ±$400k a month.
- About 600–900 fills a day.
- Combos priced from the trades/redeems (all tennis legs, 9.7k combos) made +2.7%. The other
  types were below 1%.

## Test: Pinnacle fair for the tennis legs
- **Leg matching:** each tennis leg was matched to an OddsPapi fixture through gamma
  `opticOddsFixtureId` (6,346 of 10,186 events), falling back to player names ±3 days.
- **Fair:** the Pinnacle fair (`v5_devig`, Pinnacle lam) at the last checkpoint before the fill.
- **Result:** 38,609 of 48,159 legs priced.
- **Most tennis combos had a leg already in play at the fill**, so the pre-match price store
  cannot price them. Only **1,085 of 9,163** all-tennis combos had every leg priced pre-match
  ($567k staked).

| Measure (1,085 combos) | Value |
|---|---|
| Their price vs Pinnacle fair, stake-weighted | **+1.75c per share in their favour** |
| Realized, stake-weighted | +0.1c per share; ROI +0.04% (95% −13.3%..+13.6%, by day) |
| Keeping only fills with Pinnacle edge ≥ 0 / ≥ 2c / ≥ 3c | −1.6% / +2.7% / +3.3% ROI; all ranges ±15–28 pts |
| Log loss of their price vs Pinnacle fair as a predictor | 0.560 vs 0.570 (difference −0.010, −0.021..+0.001) |
| Picked legs, win rate vs Pinnacle fair (8,651 unique legs) | +1.3c overall; t1h +0.6 ± 1.7, t6h +1.7 ± 1.6, t12h +2.9 ± 2.6 |

## What it means
- **The claim is roughly right as an average** (~$70k a month). It is front-loaded: Jun–Jul
  made +$343k, and the months since swing about breakeven-to-positive with very large variance.
- **Their pre-match tennis prices already sit about 1.75c inside Pinnacle fair.** Pinnacle did
  not pick out their winning fills: filtering by Pinnacle edge left ROI within noise, and their
  own prices predicted outcomes at least as well as Pinnacle.
- **Requesters pick legs that win a little more often than Pinnacle says**, most when
  Pinnacle's last checkpoint is old (6–12 h). That is adverse selection against the quoter.
  Fresh prices matter more than the source.
- **Not tested:** combos with in-play legs, which are most of their tennis volume. Pricing
  those needs live leg prices (Polymarket's own books are free and live). The test is also
  small (1,085 combos), so it cannot rule out an edge of a few cents.

**Next, if pursued:**
- Record live leg prices (Polymarket books plus our live Pinnacle pulls) at the time of each fill.
- Repeat the test on in-play combos.

Quoting itself needs the maker role and real orders, which is the user's decision.

## Files
`research_tests/polymarket/combos/`:
- `pull_activity.py`, `pull_combo_pos.py`: wallet history and combo positions with legs.
- `catalog.py`: combo market catalog.
- `tech_break.py`: P&L by month, tennis share and leg count.
- `tech_legs.py`, `tech_optic.py`, `tech_pin.py`, `tech_eval.py`: the Pinnacle test.

## Update: where the wallet's profit comes from (no Pinnacle)

**Data:**
- All 71,863 resolved combos ($27.8M staked, +$417k).
- Leg start times from gamma.
- A stratified sample of 980 combos with Polymarket's own last traded price for every leg
  before the fill (median 3 minutes old; `tech_legprice2.py`). `prices-history` keeps fine
  detail only for recent weeks, and combo leg ids differ from CLOB token ids, so leg prices come
  from each leg's trades.

**How it prices:**
- Its price matches Polymarket's own leg prices multiplied together, minus a margin. The median
  is **2.3c per share** (mean 5.4c; the mean is pulled up by stale last trades).
- Realized profit per share matched that margin: **+0.8c ± 1.2c** above it.
- No outside reference is needed for the part that works.

**Where it wins and loses (all combos; 95% ranges by day):**

| Slice | Staked | P&L | ROI |
|---|---|---|---|
| Tickets under $5k | $22.0M | +$789k | +3–4% in every size band, every range above 0 |
| Tickets over $5k (626) | $5.8M | −$372k | −6.4% (−14.2..+0.6) |
| Over $5k, from requesters with lifetime P&L above +$10k (98) | $1.16M | −$382k | −33% |
| 3-leg combos | $6.1M | +$265k | +4.3% (+1.2..+7.6) |
| 2-leg combos | $10.1M | −$44k | −0.4% |
| Every leg already live at the fill | $7.4M | +$13k | +0.2%; sample: realized 6.8c ± 2.5c below the margin charged |

**What it means:**
- The edge is a ~2c margin on small, mostly pre-match or part-live combos from losing retail
  wallets.
- Losses come from big tickets by winning wallets, and from all-live combos where last-trade
  leg prices are stale.
- A copy would quote small tickets, cap the size per ticket, and price live legs from the live
  order book.
- Caveat: requester skill is their lifetime P&L measured now, which includes these bets
  (look-ahead). The docs do not confirm that quoters see the requester's address.
