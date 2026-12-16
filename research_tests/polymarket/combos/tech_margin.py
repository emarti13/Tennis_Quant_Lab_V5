import pandas as pd, numpy as np, sys
S = sys.argv[1]
P = pd.read_pickle(f"{S}/tech/legpx.pkl"); s = pd.read_pickle(f"{S}/tech/samp2.pkl")
P["age_min"] = (s.set_index("cid").t.reindex(P.cid).values.astype("datetime64[s]").astype(int) - P.px_ts.fillna(0).astype(int)) / 60 if False else np.nan
g = P.groupby("cid").agg(n=("px", "size"), ok=("px", lambda x: x.notna().all()), yes=("px", "prod"))
D = s.set_index("cid").join(g)
D = D[D.ok & (D.n == D.nlegs)].copy()
D["fair_side"] = np.where(D.side == "No", 1 - D.yes, D.yes)
D["margin_c"] = 100 * (D.fair_side - D.price)              # what Polymarket's own leg prices say he charged
D["real_c"] = 100 * (D.payout / D.shares - D.price)        # what he actually made per share
D["won"] = (D.payout > 0.5 * D.shares).astype(float)
D["sz"] = pd.cut(D.cost, [0, 50, 1000, 5000, 1e9], labels=["<$50", "$50-1k", "$1k-5k", ">$5k"])
D["live_cls"] = np.select([D.live == 0, D.live == D.nlegs], ["all pre-match", "all legs live"], "some legs live")
def r(x):
    w = x.shares
    se = np.sqrt(np.cov(x.real_c, aweights=w) / len(x)) if len(x) > 2 else np.nan
    return pd.Series(dict(n=len(x), margin_c=np.average(x.margin_c, weights=w), realized_c=np.average(x.real_c, weights=w),
                          gap_c=np.average(x.real_c - x.margin_c, weights=w), gap_se=se, median_margin=x.margin_c.median()))
pd.set_option("display.width", 200)
print("sample combos with every leg priced:", len(D))
print("\nAll"); print(r(D).round(2).to_string())
for k in ["sz", "live_cls"]:
    print(f"\nBy {k}"); print(D.groupby(k).apply(r).round(2).to_string())
D["mb"] = pd.cut(D.margin_c, [-100, -2, 0, 1, 2, 3, 5, 100]); print("\nBy margin charged"); print(D.groupby("mb").apply(r).round(2).to_string())
D["lb"] = pd.cut(D.nlegs, [1, 2, 3, 5, 10, 60]); print("\nBy legs"); print(D.groupby("lb").apply(r).round(2).to_string())
