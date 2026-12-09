"""Big Polymarket tennis bets: who, when, and did backing their side pay (settled matches only)."""
import json, sys, gzip
import numpy as np, pandas as pd
ev = json.load(gzip.open(sys.argv[1], "rt"))
rows = []
for e in ev:
    start = pd.Timestamp(e["start"]) if e["start"] else None
    win = None
    if e["closed"] and e["prices"] in (["1", "0"], ["0", "1"]):
        win = e["prices"].index("1")
    for t in e["trades"]:
        i, p, s = int(t["outcome_index"]), float(t["price"]), float(t["size"])
        if i not in (0, 1) or not 0 < p < 1: continue
        b, cost = (i, p) if t["side"] == "BUY" else (1 - i, 1 - p)     # a sell of one player = backing the other
        ts = pd.Timestamp(int(t["timestamp"]), unit="s", tz="UTC")
        rows.append({"slug": e["slug"], "tour": e["tour"], "league": e["league"], "ts": ts,
                     "phase": "pre-match" if start is not None and ts < start else "in-play",
                     "mins_to_start": (start - ts).total_seconds() / 60 if start is not None else np.nan,
                     "wallet": t["proxy_wallet"], "name": t["pseudonym"], "backed": b, "player": e["outcomes"][b] if len(e["outcomes"]) == 2 else "",
                     "cost": cost, "stake": s * cost, "contracts": s, "win": None if win is None else int(b == win), "tx": t["transaction_hash"]})
f = pd.DataFrame(rows)
# one bet = one wallet's fills on one side in one transaction (an order filled against several resting orders)
d = (f.groupby(["slug", "wallet", "tx", "backed"], as_index=False)
      .agg(tour=("tour", "first"), league=("league", "first"), ts=("ts", "min"), phase=("phase", "first"), mins_to_start=("mins_to_start", "first"),
           name=("name", "first"), player=("player", "first"), stake=("stake", "sum"), contracts=("contracts", "sum"), win=("win", "first")))
d["cost"] = d.stake / d.contracts
PERIOD = sys.argv[3] if len(sys.argv) > 3 else "all"
cut = pd.Timestamp("2026-11-01", tz="UTC")
if PERIOD == "pre":  d = d[d.ts < cut]
if PERIOD == "post": d = d[d.ts >= cut]
print("period", PERIOD, d.ts.min(), d.ts.max())
print("bets by size:", {k: int((d.stake >= k).sum()) for k in (1000, 5000, 10000, 20000, 50000)}, "| by payout >=20k:", int((d.contracts >= 20000).sum()))
print(f"matches {d.slug.nunique()} (settled {d.dropna(subset=['win']).slug.nunique()}), trades {len(d)}, $ staked {d.stake.sum():,.0f}")
print(d.groupby('tour').agg(matches=('slug','nunique'), trades=('slug','size'), staked=('stake','sum')).round(0))
s = d.dropna(subset=["win"]).copy()
def boot(g, n=2000, seed=7):
    """clustered by match: profit per $1 staked = sum(stake*(win/cost-1))/sum(stake)"""
    g = g.assign(pnl=g.stake * (g.win / g.cost - 1))
    per = g.groupby("slug").agg(pnl=("pnl", "sum"), st=("stake", "sum"))
    rng = np.random.default_rng(seed); idx = rng.integers(0, len(per), (n, len(per)))
    r = per.pnl.values[idx].sum(1) / per.st.values[idx].sum(1)
    return per.pnl.sum() / per.st.sum(), np.percentile(r, 2.5), np.percentile(r, 97.5)
def excess(g):  # win rate minus price paid, stake-weighted, in points
    return 100 * ((g.win - g.cost) * g.stake).sum() / g.stake.sum()
print("\nprofit per $1 staked, settled matches (95% range, clustered by match); edge = win rate minus price, points")
out = []
for lab, lo, hi in (("< $100", 0, 100), ("$100-1k", 100, 1000), ("$1k-5k", 1000, 5000), ("$5k-20k", 5000, 20000), ("$20k+", 20000, 1e12)):
    for ph in ("pre-match", "in-play"):
        g = s[(s.stake >= lo) & (s.stake < hi) & (s.phase == ph)]
        if len(g) < 20: continue
        m, a, b = boot(g)
        out.append({"size": lab, "phase": ph, "trades": len(g), "matches": g.slug.nunique(), "staked": round(g.stake.sum()),
                    "avg_price": round(np.average(g.cost, weights=g.stake), 3), "edge_pts": round(excess(g), 2),
                    "roi_%": round(100 * m, 1), "lo": round(100 * a, 1), "hi": round(100 * b, 1)})
print(pd.DataFrame(out).to_string(index=False))
# price bands for big bets
big = s[s.stake >= 1000]
print("\n$1k+ bets by price paid")
big = big.assign(band=pd.cut(big.cost, [0, .2, .4, .6, .8, .9, 1]))
for (ph, band), g in big.groupby(["phase", "band"], observed=True):
    if len(g) < 15: continue
    m, a, b = boot(g)
    print(f"  {ph:9s} {str(band):12s} n={len(g):4d} matches={g.slug.nunique():3d} staked ${g.stake.sum():>10,.0f}  edge {excess(g):+5.1f} pts  ROI {100*m:+5.1f}% ({100*a:+.1f} to {100*b:+.1f})")
# timing before start
pm = big[big.phase == "pre-match"]
print("\n$1k+ pre-match bets by time before start")
for lab, lo, hi in (("<1h", 0, 60), ("1-6h", 60, 360), ("6-24h", 360, 1440), (">24h", 1440, 1e9)):
    g = pm[(pm.mins_to_start >= lo) & (pm.mins_to_start < hi)]
    if len(g) < 15: continue
    m, a, b = boot(g)
    print(f"  {lab:6s} n={len(g):4d} staked ${g.stake.sum():>10,.0f} edge {excess(g):+5.1f} pts ROI {100*m:+5.1f}% ({100*a:+.1f} to {100*b:+.1f})")
# wallets
w = s.groupby(["wallet"]).agg(name=("name", "first"), matches=("slug", "nunique"), trades=("slug", "size"), staked=("stake", "sum"),
                              pnl=("stake", lambda x: 0)).reset_index()
pn = s.assign(pnl=s.stake * (s.win / s.cost - 1)).groupby("wallet").pnl.sum()
w["pnl"] = w.wallet.map(pn); w["roi_%"] = (100 * w.pnl / w.staked).round(1)
w = w.sort_values("staked", ascending=False)
print("\ntop 15 wallets by $ staked (as taker), settled matches")
print(w.head(15).assign(staked=lambda x: x.staked.round(0), pnl=lambda x: x.pnl.round(0), wallet=lambda x: x.wallet.str[:10]).to_string(index=False))
print("\nwallets with 10+ matches: share with positive P&L", round((w[w.matches >= 10].pnl > 0).mean(), 3), "of", (w.matches >= 10).sum())
# open / upcoming matches: biggest bets now
o = d[d.win.isna()]
if len(o):
    print("\nbiggest bets on matches not yet settled")
    print(o.sort_values("stake", ascending=False).head(15)[["ts", "tour", "slug", "phase", "player", "cost", "stake", "name"]].assign(stake=lambda x: x.stake.round(0)).to_string(index=False))
d.to_parquet(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2] != "-" else None
