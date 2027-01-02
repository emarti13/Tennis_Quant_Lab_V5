# Registration: the standalone winner model beats the leak-free Elo on new matches

Registered 2027-01-02 under `docs/superpowers/specs/2026-11-01-rolling-forward-test-amendment.md`.
This file is never edited; a changed rule is a new registration.

## Hypothesis and the decision it would change

The results-only winner model (`v5_winner_model.py`, spec
`docs/superpowers/specs/2027-01-02-standalone-winner-model-design.md`) predicts match winners better
than the current engine, the leak-free Elo. If it passes, it becomes the model the pick log and
production are built on (after its live path and parity tests). If it fails, production stays on
Elo and the model is rebuilt and registered again.

Where it came from (data before this registration): `docs/experiments/2027-01-02-standalone-winner-model.md`.
Log loss against Elo −0.0158 on 2023-2025 and −0.0143 on 2026, every tour better; −0.0165 on
2026-10-13 to 2027-01-01.

## The rule (scored by `v5_winner_features.py` and `v5_winner_model.py` at commit `eae1dcf093c69c010727c04cf2811f513a8e3018`, branch `research/winner-model`)

- **Matches:** ATP main draw and qualifying, Challenger, WTA, from the TennisMyLife files the repo
  reads, in events whose TennisMyLife date is **2027-01-06 or later** (every such match starts
  after this commit). Walkovers excluded. Both players need 18+ rated matches before the match.
- **Model:** exactly as coded at that commit. It is fitted on 2012-2021 with its settings and
  calibration chosen on 2022, so no match in the window can change it.
- **Baseline:** the Elo logit recalibrated on 2012-2021, as coded (`elo_baseline`).
- **How to score:** rebuild the history cache (`bootstrap_v5_history.py`), refresh
  `v5_results_ready`, then run
  `python v5_winner_features.py --out .v5_winner_cache/features.pkl` and
  `python v5_winner_model.py --forward-from 2027-01-06`. The result is the `forward` block.
- **Metric and pass rule:** mean per-match log loss, model minus Elo, paired bootstrap 95% interval
  (1,000 resamples, seed 20270102). Pass if the upper end is below zero.
- **Also reported, not part of the pass rule:** pick rate for both, calibration, and where a
  Pinnacle close exists, Pinnacle's pick rate and log loss on the same matches as a reference.
- **Minimum sample and end:** the first 1,000 qualifying matches with results, or 2027-03-31,
  whichever comes first; at least 300 matches or the result is void. Scored once.
