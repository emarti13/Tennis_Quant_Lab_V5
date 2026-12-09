"""Test A: the user's idea as a maker on Polymarket. Rest a bid on the pre-match underdog below the
market, and if it fills, rest a take-profit ask; otherwise hold to the result.

Fills from Polymarket's real trades only, conservatively (queue position unknown):
  our bid at b fills only on a trade where a taker SOLD the underdog at a price strictly BELOW b
  (that seller would have hit us first); our ask at a fills only on a taker BUY strictly ABOVE a.
  A fill is at our price, for at most that trade's size (we quote Q contracts).
Fees: none for makers on Polymarket tennis (feeSchedule takerOnly); maker rebates ignored.
Windows: design = matches starting Sep 1 - Sep 30; holdout = Oct 1 - Oct 31. Nov+ untouched.
"""
import json, sys, gzip, itertools
import numpy as np, pandas as pd

ev = json.load(gzip.open(sys.argv[1], "rt"))
Q = 100.0
rows = []
for e in ev:
    if not e["start"] or not e["closed"] or e["prices"] not in (["1", "0"], ["0", "1"]):
        continue
    start = pd.Timestamp(e["start"])
    if not (pd.Timestamp("2026-09-01", tz="UTC") <= start < pd.Timestamp("2026-11-01", tz="UTC")):
        continue
    win0 = e["prices"].index("1") == 0
    tr = []
    for t in e["trades"]:
        i, p, s = int(t["outcome_index"]), float(t["price"]), float(t["size"])
        if i not in (0, 1) or not 0 < p < 1:
            continue
        p0 = p if i == 0 else 1 - p
        buy0 = (t["side"] == "BUY") == (i == 0)           # taker bought outcome 0 (or sold outcome 1)
        tr.append((int(t["timestamp"]), p0, s, buy0))
    tr.sort()
    ts = np.array([x[0] for x in tr]); p0 = np.array([x[1] for x in tr]); sz = np.array([x[2] for x in tr]); b0 = np.array([x[3] for x in tr])
    if len(tr) < 20:
        continue
    rows.append({"slug": e["slug"], "tour": e["tour"], "league": e["league"], "start": start, "win0": win0,
                 "ts": ts, "p0": p0, "sz": sz, "b0": b0})
print("matches", len(rows), file=sys.stderr)

def run(m, lead_h, ref_band, disc, exit_rule):
    """One match, one setting -> dict or None (no underdog in band at placement time)."""
    st = int(m["start"].timestamp()); t0 = st - int(lead_h * 3600)
    pre = m["ts"] < t0
    if pre.sum() < 3:
        return None
    ref0 = float(np.median(m["p0"][pre][-5:]))           # the market at placement: median of the last 5 trades
    u = 0 if ref0 < 0.5 else 1                             # underdog
    ref = ref0 if u == 0 else 1 - ref0
    if not ref_band[0] <= ref < ref_band[1]:
        return None
    pu = m["p0"] if u == 0 else 1 - m["p0"]
    taker_sells_u = ~m["b0"] if u == 0 else m["b0"]
    won = int(m["win0"] == (u == 0))
    b = round(ref - disc, 3)
    # entry: trades between placement and the start
    w = (m["ts"] >= t0) & (m["ts"] < st) & taker_sells_u & (pu < b - 1e-9)
    if not w.any():
        return {"filled": 0, "ref": ref, "won": won}
    idx = np.where(w)[0]
    got, k_last = 0.0, idx[0]
    for k in idx:
        got += m["sz"][k]; k_last = k
        if got >= Q:
            break
    q = min(got, Q)
    # exit: resting ask from the fill until the end (in play included)
    out = won
    if exit_rule is not None:
        a = round(min(exit_rule(b), 0.99), 3)
        after = (np.arange(len(pu)) > k_last) & ~taker_sells_u & (pu > a + 1e-9)
        if after.any():
            out = a
    return {"filled": 1, "q": q, "ref": ref, "bid": b, "won": won, "pnl": out - b, "exited": int(out != won or (exit_rule is not None and out == a))}

def boot(g, n=2000):
    x = g["pnl"].to_numpy(); rng = np.random.default_rng(11)
    i = rng.integers(0, len(x), (n, len(x)))
    return 100 * x.mean(), *(100 * np.percentile(x[i].mean(1), [2.5, 97.5]))

EXITS = {"hold": None, "at 40c": lambda b: 0.40, "+10c": lambda b: b + 0.10, "+15c": lambda b: b + 0.15, "+20c": lambda b: b + 0.20}
out = []
for lead_h, band, disc, (xn, xf) in itertools.product((6, 2, 0.5), ((0.20, 0.30), (0.30, 0.40)), (0.0, 0.01, 0.03, 0.05), EXITS.items()):
    res = []
    for m in rows:
        r = run(m, lead_h, band, disc, xf)
        if r is not None:
            res.append({**r, "slug": m["slug"], "tour": m["tour"], "period": "design" if m["start"] < pd.Timestamp("2026-10-01", tz="UTC") else "holdout"})
    d = pd.DataFrame(res)
    for per, g in d.groupby("period"):
        f = g[g.filled == 1]
        if len(f) < 30:
            continue
        mu, lo, hi = boot(f)
        # adverse selection check: did the underdog win less often when our bid filled than the market said?
        out.append({"period": per, "lead_h": lead_h, "band": f"{int(band[0]*100)}-{int(band[1]*100)}c", "below_mkt_c": int(disc * 100), "exit": xn,
                    "placed": len(g), "fill_rate": round(len(f) / len(g), 3), "won_when_filled": round(f.won.mean(), 3),
                    "avg_bid": round(f.bid.mean(), 3), "c_per_contract": round(mu, 2), "lo": round(lo, 2), "hi": round(hi, 2)})
r = pd.DataFrame(out)
r.to_csv(sys.argv[2], index=False)
pd.set_option("display.width", 250)
print(r[r.period == "design"].sort_values("c_per_contract", ascending=False).head(25).to_string(index=False))
print("\nhold vs exits, design, averaged over settings:")
print(r[r.period == "design"].groupby("exit").c_per_contract.agg(["mean", "count"]).round(2))
