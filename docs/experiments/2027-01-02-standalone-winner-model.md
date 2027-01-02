# Standalone winner model: results-only logistic beats Elo and matches Pinnacle's pick rate (2027-01-02)

Spec: `docs/superpowers/specs/2027-01-02-standalone-winner-model-design.md`. Code:
`v5_winner_features.py`, `v5_winner_model.py`; output `docs/experiments/data/winner_model.json`.

## Method

- Data: TennisMyLife files the repo reads (`.v5_history_cache` 2010-2026 plus
  `v5_results_ready`), 207,430 priced matches. No odds anywhere.
- Features: 196 per match from the research feature table (`research_tests/features`, research/kit):
  Elo and its history, recent form, serve/return points (opponent-adjusted), luck and variance,
  style, surface experience, schedule (workload, layoffs, matches and minutes this event), age,
  home country, rank and ranking points, entry type, head-to-head, context. The ported table is
  identical to the research build (max difference 0.0) and its Elo matches `v5_baseline_elo` exactly.
  `a_entry_Q_through` is left out (it exists for player a only).
- Model: L2 logistic trained on both sides of every match, prediction = average of both sides, so
  swapping the players gives exactly 1 − p. C chosen on 2022 (grid 0.003, 0.03, 0.3 → 0.3); one
  calibration slope (0.91) fitted on 2022.
- Baseline: the Elo logit recalibrated on 2012-2021.
- Scored on matches where both players have 18+ rated matches.

## Results (log loss, lower is better; paired 95% interval)

| Period | n | Model | Elo | Model − Elo | Picked, model | Picked, Elo |
|---|---|---|---|---|---|---|
| 2023-2025 | 33,197 | 0.6213 | 0.6371 | −0.0158 [−0.0179, −0.0138] | 64.9% | 63.1% |
| 2026 to Oct 12 | 10,166 | 0.6125 | 0.6268 | −0.0143 [−0.0185, −0.0106] | 66.5% | 64.7% |
| Oct 13 to Jan 1 (last check) | 1,768 | 0.6310 | 0.6474 | −0.0165 [−0.0258, −0.0073] | 64.5% | 61.8% |

Every tour is better in both test periods (2026: ATP −0.011, Challenger −0.015, WTA −0.018).
**Pass** under the spec's rule 4.

Reference only (2026 to Oct 12, the 7,577 matches that also have a Pinnacle close, first version of
the model before the side-neutral fix): model picked 66.3%, Pinnacle's favourite 66.5%, Elo 64.5%;
log loss 0.615 / 0.605 / 0.628. Where the model and Pinnacle disagreed (998 matches) the model's
pick won 48.9% against 43.5% implied by Pinnacle's price. One season; not a money claim.

Calibration (tests 2023-2026): says 52.5/57.5/62.4/67.4/74.5/85.5%, won 53.8/57.0/62.3/66.1/74.7/86.5%.

## Model guard (`v5_model_guard.py`, 45,131 test predictions with names)

- PASS: data integrity, orientation (model average P(player1) 50.0%, won 49.9%), too good to be
  true, hidden answer, calibration (worst bucket z = 1.4), missing history, drift.
- Before the side-neutral fix the guard failed calibration (z = 3.5): the model leaned 1 point
  toward player a. Fixed by training on both sides.
- FAIL "backwards segments": 50 of 1,272 events score better flipped. If the model were exactly
  right, 39-59 would by chance (50 simulations, 5th-95th percentile; median 47.5). Chance, not
  swapped players.
- WARN: no feature timestamps.

## Limits

- No live path yet: features for unplayed fixtures need the same state loop run to the fixture's
  round (next step before production).
- The feature families were explored on 2012-2026 data by the research run, so the test years are
  clean for the fitted weights, not for the choice of features. The registered forward test is the
  clean check.
- The serve-point DP feature fills missing serve rates with 0.62 (a flag column for stats coverage
  is in the table).
