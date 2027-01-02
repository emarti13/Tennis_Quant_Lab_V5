# Registered forward tests

Rule: `docs/superpowers/specs/2026-11-01-rolling-forward-test-amendment.md` (approved 2026-11-01).
Each idea is written down here before it is tested. Only fixtures that start after the
registration commit count. A registration is never edited (a changed rule is a new row with
its own date). Every result is listed, failures included, so that a pass is read against how
many ideas were tried.

| Registered | Idea | File | Window ends | Result |
|---|---|---|---|---|
| 2026-10-19 | Near-even favourites (Pinnacle −167 to −125) win less often than priced | `docs/experiments/2026-10-19-preregistered-near-even-favourites.md` (branch `research/favourite-band-preregistration`) | as stated in the file | open |
| 2026-10-20 | In-play calibration | `docs/experiments/2026-10-20-inplay-calibration.md` (branch `research/kalshi-making-sim`) | as stated in the file | open |
| 2026-11-03 | Back the favourite when a Kalshi tennis long shot's YES bid is 20¢ or less (6 h to 60 min before the start), after the taker fee | `docs/registrations/2026-11-03-kalshi-longshot-favourite.md` (tracked daily by the server: `market_history/kalshi/registrations/` on `data/vm-logs`) | 300 settled matches or 2027-01-31 | running |
| 2026-11-03 | Season end: after Oct 20, back the opponent of an ATP player ranked 31-90 (Kalshi, after the taker fee) | `docs/registrations/2026-11-03-season-end-motivation.md` (tracked daily by the server: `market_history/kalshi/registrations/` on `data/vm-logs`) | 300 settled matches or 2027-12-31 | running |
| 2026-11-04 | Blend of body/schedule signals, bet at the Kalshi opening quote; scored on CLV against the Kalshi close, after the taker fee | `docs/registrations/2026-11-04-kalshi-blend-at-open.md` (tracked daily by the server: `market_history/kalshi/registrations/` on `data/vm-logs`) | 300 bets or 2027-10-31 | running |
| 2026-11-18 | In play on Kalshi: fade a 70-90c favourite priced 3+ points above the score-based fair price; WTA: buy the receiver when a player serves for the match, and buy the breaker after a failed serve-out (after the taker fee) | `docs/registrations/2026-11-18-inplay-rules.md` (tracked daily by the server: `market_history/kalshi/registrations/` on `data/vm-logs`) | 300 decisions each, or 2027-06-30 (fade) / 2027-12-31 (WTA rules) | running |
| 2026-11-19 | In-play market maker on Kalshi (Challenger, WTA 125): 1c inside the market on both sides, only on calm points; filled only by real trades | `docs/registrations/2026-11-19-inplay-maker.md` (tracked daily by the server: `market_history/kalshi/registrations/` on `data/vm-logs`) | 300 matches with a fill, or 2027-06-30 | running |
| 2026-11-21 | Order-book wall on Kalshi tennis (all logged markets): back the side a dominant resting order holds, within 3c of the wall, 60+ min before the start; scored on CLV against the Kalshi close | `docs/registrations/2026-11-21-orderbook-wall.md` (tracked daily by the server: `market_history/kalshi/registrations/` on `data/vm-logs`) | 300 bets or 2027-06-30 | running |
| 2027-01-02 | Standalone winner model (results only, no odds) beats the leak-free Elo on log loss | `docs/registrations/2027-01-02-standalone-winner-model.md` (branch `research/winner-model`) | 1,000 matches or 2027-03-31 | running |

New registrations: `docs/registrations/YYYY-MM-DD-<name>.md` (hypothesis and the decision it
would change; segment, prices, venue, timing, fees; metric, pass rule, minimum sample; planned
end; the code commit that will score it). The result goes in `YYYY-MM-DD-<name>-result.md`.
