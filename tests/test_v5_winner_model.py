import numpy as np
import pandas as pd
import pytest

import v5_winner_model as wm


def _table(n=4000, seed=0):
    rng = np.random.default_rng(seed)
    years = rng.integers(2012, 2027, n)
    date = pd.to_datetime([f"{y}-06-01" for y in years])
    x = rng.normal(size=n)
    elo = rng.normal(size=n)
    miss = rng.random(n) < 0.2
    f2 = np.where(miss, np.nan, rng.normal(size=n))
    z = 0.8 * elo + 0.5 * x + np.where(miss, -0.3, 0.2 * np.nan_to_num(f2))
    y = (rng.random(n) < 1 / (1 + np.exp(-z))).astype(int)
    grp = rng.choice(["ATP", "Challenger", "WTA"], n)
    return pd.DataFrame({"key": np.arange(n).astype(str), "tour": "MEN", "tid": "t", "level": "A", "date": date,
                         "year": years, "a_key": "a", "b_key": "b", "y": y, "n_min": 50.0, "retired": False,
                         "group": grp, "elo_logit": elo, "d_x": x, "d_f2": f2})


def test_no_odds_columns_are_features():
    cols = wm.feature_columns(_table(50))
    assert not [c for c in cols if any(s in c.lower() for s in ("odds", "price", "market", "pinnacle", "implied"))]
    assert "y" not in cols and "date" not in cols


def test_fit_logistic_solves_the_penalized_problem():
    t = _table()
    Z = t[["elo_logit", "d_x"]].to_numpy()
    y = t["y"].to_numpy(float)
    C = 0.5
    w = wm.fit_logistic(Z, y, C)
    X1 = np.c_[Z, np.ones(len(Z))]
    p = 1 / (1 + np.exp(-(X1 @ w)))
    grad = X1.T @ (p - y) + np.r_[w[:2] / C, 0.0]
    assert np.abs(grad).max() < 1e-6
    assert 0.6 < w[0] < 1.0 and 0.35 < w[1] < 0.65


def test_scaler_flags_missing_values_and_fails_closed_on_missing_columns():
    t = _table()
    s = wm.Scaler.fit(t[["d_x", "d_f2"]])
    assert s.flags == ["d_f2"]
    Z = s.transform(t[["d_x", "d_f2"]])
    assert Z.shape == (len(t), 3)
    assert np.array_equal(Z[:, 2], t["d_f2"].isna().to_numpy(float))
    assert not np.isnan(Z).any()
    with pytest.raises(KeyError):
        s.transform(t[["d_x"]])


def test_splits_are_in_order_and_do_not_overlap():
    bounds = [tuple(map(pd.Timestamp, v)) for v in wm.SPLITS.values()]
    for (a0, a1), (b0, b1) in zip(bounds, bounds[1:]):
        assert a0 < a1 <= b0 < b1


def test_train_uses_only_train_and_choose_years():
    t = _table()
    base, _ = wm.train(t)
    t2 = t.copy()
    late = wm.split_mask(t2, "test_2023_25") | wm.split_mask(t2, "test_2026") | wm.split_mask(t2, "last_check")
    t2.loc[late, "y"] = 1 - t2.loc[late, "y"]          # scramble the test outcomes
    again, _ = wm.train(t2)
    assert np.allclose(base.w, again.w) and base.platt == again.platt


def test_model_beats_elo_on_synthetic_signal_and_rule_passes():
    t = _table(20000)
    model, _ = wm.train(t)
    rep = wm.score(t, model.predict(t), wm.elo_baseline(t))
    assert rep["test_2023_25|ALL"]["model_minus_elo"]["ci95"][1] < 0
    assert wm.passes(rep)["pass"]


def test_rule_fails_when_a_tour_gets_worse():
    rep = {f"{s}|ALL": {"model_minus_elo": {"mean": -0.01, "ci95": [-0.02, -0.005]}} for s in ("test_2023_25", "test_2026")}
    rep["test_2026|WTA"] = {"model_minus_elo": {"mean": 0.001, "ci95": [-0.01, 0.01]}}
    assert not wm.passes(rep)["pass"]


def test_predict_refuses_rows_without_elo():
    t = _table()
    model, _ = wm.train(t)
    bad = t.head(3).copy()
    bad.loc[bad.index[0], "elo_logit"] = np.nan
    with pytest.raises(ValueError):
        model.predict(bad)


def test_forward_score_counts_only_matches_from_the_start_date():
    t = _table(20000)
    model, _ = wm.train(t)
    f = wm.score_forward(t, model.predict(t), wm.elo_baseline(t), "2026-01-01")
    assert f["n"] == int(((t["date"] >= "2026-01-01") & (t["n_min"] >= wm.NMIN)).sum())
    assert wm.score_forward(t, model.predict(t), wm.elo_baseline(t), "2030-01-01")["n"] == 0


def test_swapping_players_gives_one_minus_p():
    t = _table()
    t["a_age"], t["b_age"] = 25.0 + t["d_x"], 27.0 - t["d_x"]
    t["d_age"] = t["a_age"] - t["b_age"]
    model, _ = wm.train(t)
    X = t[model.columns]
    sw = t.copy()
    sw[model.columns] = wm.swap_sides(X)
    assert np.allclose(model.predict(t) + model.predict(sw), 1.0)


def test_swap_refuses_unknown_feature():
    with pytest.raises(KeyError):
        wm.swap_sides(pd.DataFrame({"mystery": [1.0]}))
