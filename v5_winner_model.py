"""Standalone match-winner model: regularized logistic on the leak-free feature table.

No odds are inputs, targets or gates. The model is scored on match outcomes only
(log loss, pick rate, calibration) against the leak-free Elo baseline (`v5_baseline_elo.py`).
Rules: docs/superpowers/specs/2027-01-02-standalone-winner-model-design.md.

    python v5_winner_model.py --features .v5_winner_cache/features.pkl

Splits (fixed before fitting): train 2012-2021, choose C and the calibration on 2022,
test 2023-2025 and 2026 (to 2026-10-12), last check 2026-10-13 onward.
numpy/pandas only (PyPI is blocked in chat workspaces; no sklearn/LightGBM needed).
"""
from __future__ import annotations

import argparse
import json
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

META = ("key", "tour", "tid", "level", "date", "year", "a_key", "b_key", "y", "n_min", "retired", "group")
# Columns left out: only player a has it, so the model could not be made side-neutral with it.
DROPPED = ("a_entry_Q_through",)
# Side swap (player a <-> player b). Every feature must be listed by rule here (fail closed).
NEGATE = ("elo_logit", "h2h_diff", "h2h_surf_diff", "h2h_over", "bc_p_logit", "lefty_vs_righty_ace")
PAIRS = (("h2h_a", "h2h_b"), ("h2h_surf_a", "h2h_surf_b"), ("bc_fab", "bc_fba"))
SAME = ("h2h_n", "bigserve_vs_return", "entry_known", "surface_c", "indoor", "level_ord", "is_wta", "is_chall",
        "best_of", "round_rank", "stage", "draw_size")
C_GRID = (0.003, 0.03, 0.3)
NMIN = 18                      # pricing minimum (v5_pricing): both players 18+ rated matches
EPS = 1e-6
SPLITS = {
    "train": ("2012-01-01", "2022-01-01"),
    "choose": ("2022-01-01", "2023-01-01"),
    "test_2023_25": ("2023-01-01", "2026-01-01"),
    "test_2026": ("2026-01-01", "2026-10-13"),
    "last_check": ("2026-10-13", "2100-01-01"),
}


def log_loss(y, p) -> np.ndarray:
    p = np.clip(np.asarray(p, float), EPS, 1 - EPS)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def feature_columns(table: pd.DataFrame) -> list[str]:
    return [c for c in table.columns if c not in META and c not in DROPPED]


def swap_sides(X: pd.DataFrame) -> pd.DataFrame:
    """The same matches seen from the other player's side. Raises on a column with no swap rule."""
    out = X.copy()
    pairs = dict(PAIRS)
    pairs.update({v: k for k, v in PAIRS})
    for c in X.columns:
        if c.startswith("d_") or c in NEGATE:
            out[c] = -X[c]
        elif c.startswith("a_") and "b_" + c[2:] in X.columns:
            out[c] = X["b_" + c[2:]]
        elif c.startswith("b_") and "a_" + c[2:] in X.columns:
            out[c] = X["a_" + c[2:]]
        elif c in pairs:
            out[c] = X[pairs[c]]
        elif c == "elo_p":
            out[c] = 1 - X[c]
        elif c == "hand_pair":                          # 2 * a_lefty + b_lefty
            out[c] = 2 * X["b_lefty"] + X["a_lefty"]
        elif c in SAME:
            pass
        else:
            raise KeyError(f"no side-swap rule for feature {c!r}")
    return out


@dataclass
class Scaler:
    """Clip to the train 1st-99th percentiles, standardize, NaN -> 0 with one flag per missing pattern."""
    lo: pd.Series
    hi: pd.Series
    mu: pd.Series
    sd: pd.Series
    flags: list = field(default_factory=list)          # columns whose missingness gets a flag

    @classmethod
    def fit(cls, X: pd.DataFrame) -> "Scaler":
        lo, hi = X.quantile(0.01), X.quantile(0.99)
        c = X.clip(lo, hi, axis=1)
        flags, seen = [], set()
        for col in X.columns:
            miss = X[col].isna()
            if miss.mean() > 0.01:
                h = hash(miss.values.tobytes())
                if h not in seen:
                    seen.add(h)
                    flags.append(col)
        return cls(lo, hi, c.mean(), c.std().replace(0, 1).fillna(1), flags)

    def transform(self, X: pd.DataFrame) -> np.ndarray:
        cols = list(self.mu.index)
        missing = [c for c in cols if c not in X.columns]
        if missing:
            raise KeyError(f"feature columns missing: {missing[:5]}")   # fail closed
        X = X[cols].astype(float)
        Z = ((X.clip(self.lo, self.hi, axis=1) - self.mu) / self.sd).fillna(0.0).to_numpy()
        F = np.column_stack([X[c].isna().to_numpy(float) for c in self.flags]) if self.flags else np.empty((len(X), 0))
        return np.hstack([Z, F])


def fit_logistic(Z: np.ndarray, y: np.ndarray, C: float, iters: int = 50) -> np.ndarray:
    """L2 logistic with intercept (not penalized), Newton steps; same objective as sklearn's C."""
    X1 = np.c_[Z, np.ones(len(Z))]
    w = np.zeros(X1.shape[1])
    R = np.eye(len(w)) / C
    R[-1, -1] = 0.0
    y = np.asarray(y, float)
    for _ in range(iters):
        p = 1 / (1 + np.exp(-(X1 @ w)))
        g = X1.T @ (p - y) + R @ w
        H = (X1 * (p * (1 - p))[:, None]).T @ X1 + R
        step = np.linalg.solve(H, g)
        w -= step
        if np.abs(step).max() < 1e-8:
            break
    return w


def raw_logit(w: np.ndarray, Z: np.ndarray) -> np.ndarray:
    return np.c_[Z, np.ones(len(Z))] @ w


def fit_platt(z: np.ndarray, y: np.ndarray) -> tuple[float, float]:
    """Calibration p = sigmoid(a * z + b), fitted on the choose year only."""
    w = fit_logistic(np.asarray(z, float)[:, None], y, C=1e9)
    return float(w[0]), float(w[1])


@dataclass
class WinnerModel:
    scaler: Scaler
    w: np.ndarray
    C: float
    platt: tuple[float, float]
    columns: list

    def predict(self, table: pd.DataFrame) -> np.ndarray:
        """P(player a wins) for each row. Rows without an Elo are refused (fail closed)."""
        if not np.isfinite(table["elo_logit"].astype(float)).all():
            raise ValueError("rows without an Elo rating cannot be priced")
        X = table[self.columns].astype(float)
        z = side_neutral_logit(self.w, self.scaler, X)
        a, b = self.platt
        return 1 / (1 + np.exp(-(a * z + b)))


def side_neutral_logit(w: np.ndarray, scaler: "Scaler", X: pd.DataFrame) -> np.ndarray:
    """Average of the logit from a's side and minus the logit from b's side: swapping the players
    gives exactly 1 - p."""
    return 0.5 * (raw_logit(w, scaler.transform(X)) - raw_logit(w, scaler.transform(swap_sides(X))))


def split_mask(table: pd.DataFrame, name: str) -> np.ndarray:
    lo, hi = SPLITS[name]
    d = pd.to_datetime(table["date"])
    return ((d >= lo) & (d < hi)).to_numpy()


def train(table: pd.DataFrame) -> tuple[WinnerModel, dict]:
    table = table[np.isfinite(table["elo_logit"].astype(float))].reset_index(drop=True)
    cols = feature_columns(table)
    y = table["y"].to_numpy(float)
    tr, ch = split_mask(table, "train"), split_mask(table, "choose")
    X = table[cols].astype(float)
    Xs = swap_sides(X)
    both = pd.concat([X[tr], Xs[tr]], ignore_index=True)          # train on both sides of every match
    y2 = np.r_[y[tr], 1 - y[tr]]
    scaler = Scaler.fit(both)
    Zb = scaler.transform(both)
    tried, best = [], None
    for C in C_GRID:
        w = fit_logistic(Zb, y2, C / 2)                        # same penalty per match as one side
        s = float(log_loss(y[ch], 1 / (1 + np.exp(-side_neutral_logit(w, scaler, X[ch])))).mean())
        tried.append({"C": C, "log_loss_2022": round(s, 5)})
        if best is None or s < best[0]:
            best = (s, C, w)
    _, C, w = best
    zc = side_neutral_logit(w, scaler, X[ch])
    platt = (fit_platt(np.r_[zc, -zc], np.r_[y[ch], 1 - y[ch]])[0], 0.0)   # no side bias
    return WinnerModel(scaler, w, C, platt, cols), {"C_grid": tried, "C": C, "platt": platt}


def elo_baseline(table: pd.DataFrame) -> np.ndarray:
    """The current engine's probability for player a: Elo logit recalibrated on the train years."""
    t = table[np.isfinite(table["elo_logit"].astype(float))].reset_index(drop=True)
    tr = split_mask(t, "train")
    w = fit_logistic(t[["elo_logit"]].to_numpy(float)[tr], t["y"].to_numpy(float)[tr], C=1e9)
    return 1 / (1 + np.exp(-raw_logit(w, t[["elo_logit"]].to_numpy(float))))


def paired(a: np.ndarray, b: np.ndarray, rng, reps: int = 1000) -> dict:
    d = np.asarray(a, float) - np.asarray(b, float)
    idx = rng.integers(0, len(d), size=(reps, len(d)))
    m = d[idx].mean(axis=1)
    return {"mean": round(float(d.mean()), 5), "ci95": [round(float(np.percentile(m, 2.5)), 5), round(float(np.percentile(m, 97.5)), 5)]}


def score(table: pd.DataFrame, p_model: np.ndarray, p_elo: np.ndarray, seed: int = 20270102) -> dict:
    rng = np.random.default_rng(seed)
    t = table[np.isfinite(table["elo_logit"].astype(float))].reset_index(drop=True)
    y = t["y"].to_numpy(float)
    ok = t["n_min"].to_numpy(float) >= NMIN
    out = {}
    for name in ("choose", "test_2023_25", "test_2026", "last_check"):
        for grp in ("ALL", "ATP", "Challenger", "WTA"):
            g = split_mask(t, name) & ok & ((t["group"].to_numpy() == grp) if grp != "ALL" else True)
            if g.sum() < 50:
                continue
            lm, le = log_loss(y[g], p_model[g]), log_loss(y[g], p_elo[g])
            right_m = np.where(y[g] == 1, p_model[g], 1 - p_model[g]) > 0.5
            right_e = np.where(y[g] == 1, p_elo[g], 1 - p_elo[g]) > 0.5
            out[f"{name}|{grp}"] = {"n": int(g.sum()), "log_loss_model": round(float(lm.mean()), 5),
                                    "log_loss_elo": round(float(le.mean()), 5), "model_minus_elo": paired(lm, le, rng),
                                    "picked_model": round(float(right_m.mean()), 4), "picked_elo": round(float(right_e.mean()), 4)}
    g = (split_mask(t, "test_2023_25") | split_mask(t, "test_2026")) & ok
    conf = np.maximum(p_model[g], 1 - p_model[g])
    right = np.where(y[g] == 1, p_model[g], 1 - p_model[g]) > 0.5
    bins = pd.cut(conf, [0.5, 0.55, 0.6, 0.65, 0.7, 0.8, 1.0], include_lowest=True)
    out["calibration_tests"] = {str(k): {"n": int((bins == k).sum()), "said": round(float(conf[bins == k].mean()), 3),
                                         "won": round(float(right[bins == k].mean()), 3)} for k in bins.categories if (bins == k).sum()}
    return out


def passes(report: dict) -> dict:
    """The agreed rule: beats Elo on log loss in both test periods (interval below zero) and no tour worse."""
    verdict = {}
    for name in ("test_2023_25", "test_2026"):
        allr = report.get(f"{name}|ALL")
        tours = [report[k] for k in report if k.startswith(name + "|") and not k.endswith("|ALL")]
        verdict[name] = bool(allr and allr["model_minus_elo"]["ci95"][1] < 0 and all(t["model_minus_elo"]["mean"] <= 0 for t in tours))
    verdict["pass"] = all(verdict.values())
    return verdict


def score_forward(table: pd.DataFrame, p_model: np.ndarray, p_elo: np.ndarray, start: str, seed: int = 20270102) -> dict:
    """Forward-window score for a registration: events dated on/after `start`, both players 18+ matches.
    Pass: model log loss below Elo's with the paired 95% interval below zero."""
    rng = np.random.default_rng(seed)
    t = table[np.isfinite(table["elo_logit"].astype(float))].reset_index(drop=True)
    y = t["y"].to_numpy(float)
    g = (pd.to_datetime(t["date"]) >= pd.Timestamp(start)).to_numpy() & (t["n_min"].to_numpy(float) >= NMIN)
    if g.sum() == 0:
        return {"n": 0, "pass": None}
    lm, le = log_loss(y[g], p_model[g]), log_loss(y[g], p_elo[g])
    diff = paired(lm, le, rng)
    right = np.where(y[g] == 1, p_model[g], 1 - p_model[g]) > 0.5
    right_e = np.where(y[g] == 1, p_elo[g], 1 - p_elo[g]) > 0.5
    return {"n": int(g.sum()), "log_loss_model": round(float(lm.mean()), 5), "log_loss_elo": round(float(le.mean()), 5),
            "model_minus_elo": diff, "picked_model": round(float(right.mean()), 4), "picked_elo": round(float(right_e.mean()), 4),
            "pass": bool(diff["ci95"][1] < 0)}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Fit and score the standalone winner model")
    ap.add_argument("--features", default=".v5_winner_cache/features.pkl")
    ap.add_argument("--out", default="docs/experiments/data/winner_model.json")
    ap.add_argument("--predictions", default=".v5_winner_cache/predictions.csv")
    ap.add_argument("--forward-from", default=None, help="also score a registered forward window from this date")
    a = ap.parse_args(argv)
    table = pd.read_pickle(a.features)
    model, fit_info = train(table)
    t = table[np.isfinite(table["elo_logit"].astype(float))].reset_index(drop=True)
    p_model, p_elo = model.predict(t), elo_baseline(t)
    report = {"fit": fit_info, "splits": SPLITS, "min_rated_matches": NMIN, **score(t, p_model, p_elo)}
    report["verdict"] = passes(report)
    if a.forward_from:
        report["forward"] = {"from": a.forward_from, **score_forward(t, p_model, p_elo, a.forward_from)}
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(report, indent=1, default=str) + "\n", encoding="utf-8")
    Path(a.predictions).parent.mkdir(parents=True, exist_ok=True)
    t.assign(p_model=p_model, p_elo=p_elo)[["key", "tour", "group", "date", "a_key", "b_key", "y", "n_min", "p_model", "p_elo"]].to_csv(a.predictions, index=False)
    print(json.dumps(report["verdict"]), "C", fit_info["C"], "platt", fit_info["platt"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
