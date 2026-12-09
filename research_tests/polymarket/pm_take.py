"""Polymarket vs Pinnacle, taker: at a Pinnacle checkpoint, if a taker could BUY a player on Polymarket
(an actual taker-buy trade within the next 10 minutes) at least e below Pinnacle's fair, buy at that trade's price
plus the taker fee (0.05 * p * (1-p), the sports_fees_v3 rate with exponent 1 - an assumption to verify). Held."""
import sys, runpy, numpy as np, pandas as pd, itertools
g = runpy.run_path(sys.argv[5], run_name="lib")   # reuse loaders from pm_pinnacle (patched to not run its grid)
M = g["M"]
def boot(x, n=2000):
    rng = np.random.default_rng(3); i = rng.integers(0, len(x), (n, len(x))); return 100 * x.mean(), *(100 * np.percentile(x[i].mean(1), [2.5, 97.5]))
out = []
for ck, e in itertools.product(("t6h", "t1h", "close"), (0.0, 0.02, 0.04, 0.06)):
    rows = []
    for m in M:
        pts = m["path"]
        if ck == "close": t, f = pts[-1]
        else:
            hh = int(ck[1]); tt = m["st"] - hh * 3600
            c = [(t, v) for t, v in pts if abs(t - tt) < 60]
            if not c: continue
            t, f = c[0]
        if t >= m["st"]: t = m["st"] - 600
        for side in (0, 1):
            fair = f if side == 0 else 1 - f
            cand = [(ts, p0 if side == 0 else 1 - p0) for ts, p0, s, buy0 in m["tr"] if t <= ts < min(t + 600, m["st"]) and (buy0 == (side == 0))]
            if not cand: continue
            ts, px = cand[0]
            if px > fair - e: continue
            fee = 0.05 * px * (1 - px)
            won = m["won0"] if side == 0 else 1 - m["won0"]
            rows.append({"period": "design" if m["start"] < pd.Timestamp("2026-10-01", tz="UTC") else "holdout", "tier": m["tier"],
                         "pnl": won - px - fee, "clv": (m["close"] if side == 0 else 1 - m["close"]) - px - fee, "edge": fair - px})
    d = pd.DataFrame(rows)
    if d.empty: print(ck, e, "no bets"); continue
    for (per, tier), gg in list(d.groupby(["period", "tier"])) + [((p, "ALL"), gg) for p, gg in d.groupby("period")]:
        if per != "design" or len(gg) < 25: continue
        a = boot(gg.pnl.values); c = boot(gg.clv.values)
        out.append({"ck": ck, "e_c": int(e * 100), "tier": tier, "n": len(gg), "avg_edge_c": round(100 * gg.edge.mean(), 1), "pnl_c": round(a[0], 2), "lo": round(a[1], 2), "hi": round(a[2], 2), "clv_c": round(c[0], 2)})
print(pd.DataFrame(out).to_string(index=False))
