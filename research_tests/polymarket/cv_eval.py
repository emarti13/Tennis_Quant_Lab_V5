"""Grouped cross-validation over tournaments: pick the best version on 4/5 of the tournaments, score it on the
other 1/5; repeat over 5 folds and 20 random fold assignments. Also each version's tournament breadth."""
import sys, numpy as np, pandas as pd
d = pd.read_parquet(sys.argv[1])
MIN_TRAIN = 60
def wmean(g, col): return float((g[col] * g.q).sum() / g.q.sum())
def tourn_boot(g, col, n=2000, seed=1):
    t = g.groupby("tourn").apply(lambda x: pd.Series({"s": (x[col] * x.q).sum(), "q": x.q.sum()}), include_groups=False)
    rng = np.random.default_rng(seed); i = rng.integers(0, len(t), (n, len(t)))
    r = t.s.values[i].sum(1) / t.q.values[i].sum(1); return np.percentile(r, [2.5, 97.5])
res, vers = [], []
for test, metric in (("A", "pnl"), ("B1", "pnl"), ("B1", "clv"), ("C", "pnl"), ("D", "pnl")):
    g = d[d.test == test].dropna(subset=[metric])
    tourns = np.array(sorted(g.tourn.unique()))
    # per-version breadth
    for v, gv in g.groupby("version"):
        if len(gv) < 60: continue
        tv = gv.groupby("tourn").apply(lambda x: (x[metric] * x.q).sum() / x.q.sum(), include_groups=False)
        lo, hi = tourn_boot(gv, metric)
        vers.append({"test": test, "metric": metric, "version": v, "bets": len(gv), "tournaments": len(tv), "c": round(100 * wmean(gv, metric), 2),
                     "lo": round(100 * lo, 2), "hi": round(100 * hi, 2), "share_tourn_pos": round(float((tv > 0).mean()), 2)})
    # nested CV
    oof_runs, picks = [], []
    for rep in range(20):
        rng = np.random.default_rng(100 + rep); fold = dict(zip(tourns, rng.integers(0, 5, len(tourns))))
        g = g.assign(fold=g.tourn.map(fold))
        oof = []
        for k in range(5):
            tr, te = g[g.fold != k], g[g.fold == k]
            sc = tr.groupby("version").apply(lambda x: wmean(x, metric) if len(x) >= MIN_TRAIN else -9, include_groups=False)
            best = sc.idxmax(); picks.append(best)
            oof.append(te[te.version == best])
        o = pd.concat(oof); oof_runs.append(wmean(o, metric))
        if rep == 0: o0 = o
    lo, hi = tourn_boot(o0, metric)
    res.append({"test": test, "metric": metric, "versions": g.version.nunique(), "tournaments": len(tourns),
                "out_of_sample_c (mean of 20 splits)": round(100 * np.mean(oof_runs), 2), "min..max over splits": f"{100*min(oof_runs):+.2f}..{100*max(oof_runs):+.2f}",
                "split-1 range": f"{100*lo:+.2f}..{100*hi:+.2f}", "most-picked version": pd.Series(picks).value_counts().index[0],
                "picked share": round(pd.Series(picks).value_counts().iloc[0] / len(picks), 2)})
pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 60)
print(pd.DataFrame(res).to_string(index=False))
V = pd.DataFrame(vers); V.to_csv(sys.argv[2], index=False)
print("\nversions whose tournament-clustered 95% range is above zero (expected by chance about 2.5% of versions):")
for (t, m), gv in V.groupby(["test", "metric"]):
    print(f"  {t} {m}: {int((gv.lo > 0).sum())} of {len(gv)}")
print(V[V.lo > 0].sort_values("c", ascending=False).head(20).to_string(index=False))
