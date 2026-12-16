import pandas as pd, numpy as np, sys
S = sys.argv[1]
C = pd.read_pickle(f"{S}/tech/C.pkl"); L = pd.read_pickle(f"{S}/tech/L.pkl"); F = pd.read_pickle(f"{S}/tech/legfair.pkl")
C["t"] = pd.to_datetime(C.t, utc=True)
F["pre"] = F.ck != "close"
agg = F.groupby("cid").agg(n_priced=("fair_fill", "size"), n_pre=("pre", "sum"), yes_fill=("fair_fill", "prod"), yes_close=("fair_close", "prod"),
                           tour=("tour", lambda s: "|".join(sorted(set(s)))), tourn=("tourn", "first"))
D = C.set_index("cid").join(agg, how="inner")
D = D[(D.n_priced == D.nlegs) & (D.n_pre == D.nlegs)].copy()      # every leg tennis, priced, and pre-match at the fill
# their side: NO (sold the parlay) or YES
D["fair_side_fill"] = np.where(D.side == "No", 1 - D.yes_fill, D.yes_fill)
D["fair_side_close"] = np.where(D.side == "No", 1 - D.yes_close, D.yes_close)
D["edge_fill"] = D.fair_side_fill - D.price          # Pinnacle says their price was this much better than fair (per share)
D["edge_close"] = D.fair_side_close - D.price
D["pnl"] = D.payout - D.cost; D["pnl_sh"] = D.pnl / D.shares
D["day"] = D.t.dt.strftime("%Y-%m-%d"); D["m"] = D.t.dt.strftime("%Y-%m")
D.to_pickle(f"{S}/tech/D.pkl")
print("all-tennis, fully priced, all legs pre-match:", len(D), "of", (C.nten == C.nlegs).sum(), "all-tennis combos; staked", round(D.cost.sum()), "P&L", round(D.pnl.sum()))
print(D.side.value_counts().to_dict(), D.nlegs.value_counts().sort_index().to_dict())
def boot(x, B=2000, key="day"):
    g = x.groupby(key).agg(p=("pnl", "sum"), c=("cost", "sum")); rng = np.random.default_rng(0); v = []
    for _ in range(B):
        i = rng.integers(0, len(g), len(g)); v.append(g.p.values[i].sum() / g.c.values[i].sum())
    return np.percentile(v, [2.5, 97.5]) * 100
def row(x):
    lo, hi = boot(x) if len(x) > 20 else (np.nan, np.nan)
    return pd.Series(dict(n=len(x), staked=x.cost.sum(), pnl=x.pnl.sum(), roi=100 * x.pnl.sum() / x.cost.sum(), lo=lo, hi=hi,
                          edge_fill_c=100 * np.average(x.edge_fill, weights=x.cost), edge_close_c=100 * np.average(x.edge_close, weights=x.cost)))
print("\nOverall"); print(row(D).round(2).to_string())
print("\nBy month"); print(D.groupby("m").apply(row).round(2).to_string())
D["eb"] = pd.cut(100 * D.edge_fill, [-100, -5, -3, -2, -1, 0, 1, 2, 3, 5, 100])
print("\nBy Pinnacle edge at the fill (cents per share; positive = their price beat Pinnacle fair)"); print(D.groupby("eb").apply(row).round(2).to_string())
D["ec"] = pd.cut(100 * D.edge_close, [-100, -5, -3, -2, -1, 0, 1, 2, 3, 5, 100])
print("\nBy Pinnacle edge at the close"); print(D.groupby("ec").apply(row).round(2).to_string())
print("\nFilter: keep only fills where Pinnacle edge at the fill >= x")
for x in [-100, -3, -2, -1, 0, 1, 2, 3]:
    s = D[100 * D.edge_fill >= x]; r = row(s); print(f"  x={x:>4}c  n={int(r.n):>5}  staked={r.staked:>10.0f}  pnl={r.pnl:>9.0f}  roi={r.roi:6.2f}%  [{r.lo:6.2f},{r.hi:6.2f}]  share_of_stake={100*s.cost.sum()/D.cost.sum():5.1f}%")
print("\nBy tour"); print(D.groupby("tour").apply(row).round(2).sort_values("staked", ascending=False).head(6).to_string())
print("\nCalibration: Pinnacle fair vs outcome, their side")
D["won"] = (D.payout > 0.5 * D.shares).astype(float)
D["fb"] = pd.cut(D.fair_side_fill, [0, .5, .6, .7, .8, .85, .9, .95, 1])
print(D.groupby("fb").agg(n=("won", "size"), pin_fair=("fair_side_fill", "mean"), price_paid=("price", "mean"), won=("won", "mean")).round(3).to_string())
