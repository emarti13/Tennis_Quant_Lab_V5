"""Total games, version 2 (form on the day): does the winner price, through the point model with form on
the day, say something the totals line misses?

Usage:  python research_tests/totals_model/run_totals_model_v2.py ODDS_CSV HISTORY_DIR OUT_JSON

ODDS_CSV  the Kaggle file tennis_matches_2014_2025.csv (alimoh89/tennis-results-and-betting-odds-20142025):
          bet365 winner odds, bet365 total-games line and over / under odds, the final score.

Pre-registered 2026-11-29, before any result of this version. Version 1 (run_totals_model.py, 2026-11-21)
was void: independent points over-predict deciding sets. This version uses research_kit.inplay's form
model and fits nothing on 2022-2025. HISTORY_DIR: .v5_history_cache (TennisMyLife serve statistics). The r/algobetting post the user shared (2026-11-05) found
its edge in totals and spreads, not moneylines; Kalshi lists ATP / WTA total games and ATP game spreads.
Exploratory: all data before 2026-11-01.

  MATCHES   ATP main, ATP Challenger, WTA main (ITF out of scope), completed (no retirement or walkover),
            with bet365 winner odds, a total-games line and over / under odds; best of 3 or 5.
  MODEL     research_kit.inplay form model: serve probabilities level + g/2 + u and level - g/2 - u, u ~ N(0, sigma^2)
            (9-node quadrature), g solved so that the average pre-match chance equals the de-vigged bet365
            winner price; P_model(over) = P(total > line) under the mixture.
  LEVEL     per tour level x surface, ATP main and Challenger: the share of serve points won in TennisMyLife
            2016-2021 (no 2022-25 data); WTA main: 0.56 on every surface (no WTA serve statistics on file).
  SIGMA     per tour level, fitted on 2016-2021 best-of-3 matches only (up to 800 per level, seed): the
            sigma (grid 0 to 0.09, step 0.01, linear interpolation) at which the model's chance that the
            set-1 winner also wins set 2 equals the actual share. Frozen for 2022-25.
  ROWS      every 2022-2025 match; for the 2016-2021 fit of the combining logistic, a random 15,000 matches
            (seed), to keep the run within the time limit. Computed in 4 processes.
  BOOK      P_book(over) = de-vigged bet365 over / under (proportional).
  PRIMARY   2022-2025: logistic of (total > line) on logit(P_book) alone vs logit(P_book) + (logit(P_model)
            - logit(P_book)), fitted on 2016-2021 (C = 1); log-loss difference on 2022-25, 95% range
            resampling matches. Integer lines that land exactly on the total (pushes) are dropped.
  MONEY     2022-2025, bet365 close: bet over when P_model - 1 / odds_over >= 0.03 (and under the same way),
            one bet per match, 1 unit; ROI with a 95% range. Also at 0.05.
  ALSO      by level and by surface; calibration of P_model and P_book in bins; the mean model and book
            lines; the coefficient on the model term.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from research_kit import inplay as ip  # noqa: E402
from research_kit.core import boot_mean, log_loss, logit  # noqa: E402

SEED = 20261121
TEST = range(2022, 2026)
GRID = np.round(np.arange(0.52, 0.7201, 0.02), 2)


def load(path: str) -> pd.DataFrame:
    d = pd.read_csv(path, low_memory=False)
    d["level"] = np.where(d["tour"] == "ATP", np.where(d["tournament"].str.contains("challenger", case=False), "ATP Challenger", "ATP main"),
                          np.where(d["tournament"].str.contains("ITF", case=False), "WTA ITF", "WTA main"))
    d = d[d["level"] != "WTA ITF"]
    for c in ("bet365_odds_a", "bet365_odds_b", "bet365_total_games_line", "bet365_odds_over", "bet365_odds_under", "total_games", "match_format"):
        d[c] = pd.to_numeric(d[c], errors="coerce")
    ok = (d["bet365_odds_a"] > 1) & (d["bet365_odds_b"] > 1) & (d["bet365_odds_over"] > 1) & (d["bet365_odds_under"] > 1)
    ok &= d["bet365_total_games_line"].between(10, 50) & d["total_games"].between(12, 66) & d["match_format"].isin([3, 5])
    if "completed" in d:
        ok &= pd.to_numeric(d["completed"], errors="coerce") == 1
    d = d[ok].copy()
    d["surf"] = d["surface"].astype(str).str.title().replace({"Indoors": "Hard", "Carpet": "Hard", "Indoor": "Hard"})
    d = d[d["surf"].isin(["Hard", "Clay", "Grass"])]
    pa = (1 / d["bet365_odds_a"]) / (1 / d["bet365_odds_a"] + 1 / d["bet365_odds_b"])
    d["p_win"] = pa                                                  # player_a is the winner: symmetric for totals
    d["p_book_over"] = (1 / d["bet365_odds_over"]) / (1 / d["bet365_odds_over"] + 1 / d["bet365_odds_under"])
    d["year"] = d["tournament_year"].astype(int)
    d["ftb"] = np.where(d["match_format"] == 5, np.where(d["year"] >= 2022, 10, 7), 7)
    return d.reset_index(drop=True)


def model_row(p_win: float, level: float, sigma: float, bo: int, ftb: int) -> dict:
    p = min(max(p_win, 0.02), 0.98)
    nodes = ip.solve_form(p, level, sigma, best_of=bo, final_set_tb=ftb)
    return ip.total_games_dist_form(nodes, best_of=bo, final_set_tb=ftb)


def serve_levels(hist_dir: str) -> dict:
    out = {}
    for f, lv in (("ATP.csv", "ATP main"), ("Challenger.csv", "ATP Challenger")):
        h = pd.read_csv(Path(hist_dir) / f, low_memory=False)
        h = h[(h["tourney_date"] >= 20160101) & (h["tourney_date"] < 20220101)]
        for sf, g in h.groupby(h["surface"].astype(str).str.title()):
            won = pd.to_numeric(g["w_1stWon"], errors="coerce") + pd.to_numeric(g["w_2ndWon"], errors="coerce") \
                + pd.to_numeric(g["l_1stWon"], errors="coerce") + pd.to_numeric(g["l_2ndWon"], errors="coerce")
            pts = pd.to_numeric(g["w_svpt"], errors="coerce") + pd.to_numeric(g["l_svpt"], errors="coerce")
            ok = won.notna() & pts.notna() & (pts > 0)
            if ok.sum() >= 200 and sf in ("Hard", "Clay", "Grass"):
                out[f"{lv}|{sf}"] = round(float(won[ok].sum() / pts[ok].sum()), 4)
    for sf in ("Hard", "Clay", "Grass"):
        out[f"WTA main|{sf}"] = 0.56
    return out


def fit_sigmas(d: pd.DataFrame, levels: dict) -> dict:
    t = d[(d["year"] >= 2016) & (d["year"] <= 2021) & (d["match_format"] == 3)].copy()
    for c in ("set1_score_a", "set1_score_b", "set2_score_a", "set2_score_b"):
        t[c] = pd.to_numeric(t[c], errors="coerce")
    t = t.dropna(subset=["set1_score_a", "set1_score_b", "set2_score_a", "set2_score_b"])
    t = t[(t["set1_score_a"] != t["set1_score_b"]) & (t["set2_score_a"] != t["set2_score_b"])]
    rng = np.random.default_rng(SEED)
    grid = np.round(np.arange(0.0, 0.0901, 0.01), 2)
    out = {}
    for lv, g in t.groupby("level"):
        s = g.iloc[rng.choice(len(g), size=min(800, len(g)), replace=False)]
        actual = float(((s["set1_score_a"] > s["set1_score_b"]) == (s["set2_score_a"] > s["set2_score_b"])).mean())
        car = []
        for sig in grid:
            vals = []
            for r in s.itertuples():
                vals.append(ip.set_carryover(ip.solve_form(min(max(r.p_win, 0.02), 0.98), levels[f"{lv}|{r.surf}"], float(sig))))
                _clear_caches()
            car.append(float(np.mean(vals)))
        _clear_caches()
        sig = float(np.interp(actual, car, grid)) if car[0] <= actual <= car[-1] else float(grid[int(np.argmin(np.abs(np.array(car) - actual)))])
        out[lv] = {"sigma": round(sig, 4), "actual_carryover": round(actual, 4), "n_fit": int(len(s))}
    return out


def _clear_caches():
    for f in (ip._game, ip._tb, ip._set_dist, ip._match):
        f.cache_clear()


def _one(job):
    p_win, level, sigma, bo, ftb, line = job
    dist = model_row(p_win, level, sigma, bo, ftb)
    _clear_caches()                                              # each match has its own strengths: unbounded caches ran out of memory
    return ip.p_over(dist, line), sum(k * v for k, v in dist.items())


def main() -> int:
    d = load(sys.argv[1])
    lv_map = serve_levels(sys.argv[2])
    d = d[d["year"] >= 2016].copy()
    d["key"] = d["level"] + "|" + d["surf"]
    d = d[d["key"].isin(lv_map)].reset_index(drop=True)
    sig = fit_sigmas(d, lv_map)
    levels = {"serve_levels": lv_map, "sigmas": sig}
    rng = np.random.default_rng(SEED)
    tr_idx = np.flatnonzero(d["year"].lt(2022).to_numpy())
    keep = np.zeros(len(d), bool)
    keep[d["year"].ge(2022).to_numpy()] = True
    keep[rng.choice(tr_idx, size=min(15000, len(tr_idx)), replace=False)] = True
    d = d[keep].reset_index(drop=True)
    jobs = [(r.p_win, lv_map[r.key], sig[r.level]["sigma"], int(r.match_format), int(r.ftb), float(r.bet365_total_games_line)) for r in d.itertuples()]
    from multiprocessing import Pool
    with Pool(4) as pool:
        out = pool.map(_one, jobs, chunksize=200)
    pm = [o[0] for o in out]
    mmean = [o[1] for o in out]
    d["p_model_over"] = np.clip(pm, 0.01, 0.99)
    d["model_mean_games"] = mmean
    d = d[d["total_games"] != d["bet365_total_games_line"]].reset_index(drop=True)      # pushes out
    d["y"] = (d["total_games"] > d["bet365_total_games_line"]).astype(int)
    test = d["year"].isin(TEST).to_numpy()
    train = ~test
    from sklearn.linear_model import LogisticRegression
    xb = logit(d["p_book_over"].to_numpy())
    xm = logit(d["p_model_over"].to_numpy()) - xb
    y = d["y"].to_numpy()
    m0 = LogisticRegression(C=1.0, max_iter=1000).fit(xb[train].reshape(-1, 1), y[train])
    m1 = LogisticRegression(C=1.0, max_iter=1000).fit(np.column_stack([xb, xm])[train], y[train])
    p0 = m0.predict_proba(xb[test].reshape(-1, 1))[:, 1]
    p1 = m1.predict_proba(np.column_stack([xb, xm])[test])[:, 1]
    yt = y[test]
    res = {"levels": levels, "matches": int(len(d)), "test_matches": int(test.sum()),
           "by_level": d.loc[test, "level"].value_counts().to_dict(), "results": {}}
    R = res["results"]
    R["PRIMARY log loss (book + model) minus (book), 2022-25"] = [round(v, 5) for v in boot_mean(log_loss(yt, p1) - log_loss(yt, p0), seed=SEED)]
    R["model term coefficient (fitted 2016-21; 0 = no information)"] = round(float(m1.coef_[0][1]), 4)
    R["log loss, book alone / raw model alone, 2022-25"] = [round(float(log_loss(yt, d.loc[test, "p_book_over"]).mean()), 5),
                                                           round(float(log_loss(yt, d.loc[test, "p_model_over"]).mean()), 5)]
    t = d[test]
    R["mean line / model mean games / actual mean games, 2022-25"] = [round(float(t["bet365_total_games_line"].mean()), 2),
                                                                      round(float(t["model_mean_games"].mean()), 2), round(float(t["total_games"].mean()), 2)]
    for lv in ("ATP main", "ATP Challenger", "WTA main"):
        mm = test & (d["level"] == lv).to_numpy()
        R[f"log loss difference, {lv}"] = [round(v, 5) for v in boot_mean(log_loss(y[mm], m1.predict_proba(np.column_stack([xb, xm])[mm])[:, 1])
                                                                          - log_loss(y[mm], m0.predict_proba(xb[mm].reshape(-1, 1))[:, 1]), seed=SEED)] + [int(mm.sum())]
    for edge in (0.03, 0.05):
        eo = t["p_model_over"] - 1 / t["bet365_odds_over"]
        eu = (1 - t["p_model_over"]) - 1 / t["bet365_odds_under"]
        over = (eo >= edge) & (eo >= eu)
        under = (eu >= edge) & (eu > eo)
        won = np.where(over, t["y"] == 1, t["y"] == 0)
        odds = np.where(over, t["bet365_odds_over"], t["bet365_odds_under"])
        pnl = np.where(won, odds - 1, -1.0)[(over | under).to_numpy()]
        bets = t[(over | under).to_numpy()]
        R[f"MONEY edge >= {int(100 * edge)} pts at bet365 close, 2022-25"] = {
            "n": int(len(pnl)), "roi": [round(v, 4) for v in boot_mean(pnl, seed=SEED)] if len(pnl) else None,
            "share_over": round(float(over.sum() / max(len(pnl), 1)), 3),
            "by_level": {lv: int(n) for lv, n in bets["level"].value_counts().items()}}
    bins = pd.cut(t["p_model_over"] - t["p_book_over"], [-1, -0.10, -0.05, -0.02, 0.02, 0.05, 0.10, 1])
    R["over rate minus book, by model-minus-book gap (pts), 2022-25"] = {str(b): [int(len(g)), round(100 * float((g["y"] - g["p_book_over"]).mean()), 2)]
                                                                         for b, g in t.groupby(bins, observed=True)}
    Path(sys.argv[3]).write_text(json.dumps(res, indent=1, default=str) + "\n")
    print(json.dumps(res, indent=1, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
