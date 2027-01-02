# Standalone match-winner model

Status: goal set by the user in chat on 2027-01-02 ("pick the match winners and have a model that
isn't trying to be Pinnacle"); the build and its pass rules below were approved in chat the same
day ("Proceed with the model", then "OK" to the rules).

Supersedes, for model work: the goal line in `CLAUDE.md` and Gate 2 of
`docs/superpowers/specs/2026-10-12-fair-price-to-market-making-roadmap-design.md` ("beat the no-vig
sharp close"). Market making is dropped (user, 2027-01-02). The CLAUDE.md goal line is updated in a
separate docs change.

## Goal

A win probability for each match that picks winners as often as possible and is well calibrated
(a 60% call wins about 60% of the time), built from results data only.

## Rules

1. **No odds as inputs, targets or gates.** Pinnacle and other prices may appear only as a
   reference column in reports.
2. **Yardsticks on outcomes:** log loss (primary), pick rate, calibration. Baselines: the leak-free
   Elo (`v5_baseline_elo.py`, the current engine) and "higher ranking wins".
3. **Splits fixed before fitting:** train 2012-2021, choose settings and calibration on 2022, test
   2023-2025 and 2026 to 2026-10-12; 2026-10-13 onward is a last check.
4. **Pass (a model or a new input):** beats the current model on log loss in both test periods with
   the paired 95% interval below zero, and no tour (ATP, Challenger, WTA) worse on average. Both
   players need 18+ rated matches (the pricing minimum).
5. **Forward test:** a model that passes is registered under
   `docs/superpowers/specs/2026-11-01-rolling-forward-test-amendment.md` and scored once on matches
   after the registration commit (at least 300 matches).
6. **New inputs one at a time,** each under rule 4 against the model without it, rules written
   before the run. Earlier "adds nothing on top of the close" verdicts do not settle whether an
   input helps this model.
7. Existing CLAUDE.md rules still hold: leak-free ordering, one code path for history and live
   (with parity tests), fail closed, no paid data.

## Pieces

- `v5_winner_features.py`: leak-free feature table (ported from `research_tests/features` on
  `research/kit`), Elo parity asserted on every build.
- `v5_winner_model.py`: side-neutral L2 logistic (numpy only), calibration on 2022, scoring and the
  pass rule.
- Not built yet: the live path (features for fixtures not yet played, from the same state loop),
  which production needs before it can use this model.
