"""Follow a big bet later: after a bet of >= S dollars on player X (one wallet's order = fills in one tx),
buy X ourselves (a) at the first real taker-buy price of X at least L minutes later, or (b) only if X
later trades at least D below the big bet's price (a resting bid there, filled on a taker sell through it).
Held to the result; Polymarket taker fee 0.05 p(1-p) on (a), none on (b). One entry per match and side.
Design Sep, holdout Oct."""
import json, sys, gzip, itertools
import numpy as np, pandas as pd
PER = sys.argv[2]
M = []
for e in json.load(gzip.open(sys.argv[1], "rt")):
    if not e["start"] or not e["closed"] or e["prices"] not in (["1", "0"], ["0", "1"]): continue
    start = pd.Timestamp(e["start"])
    if not (pd.Timestamp("2026-09-01", tz="UTC") <= start < pd.Timestamp("2026-11-01", tz="UTC")): continue
    if ("design" if start < pd.Timestamp("2026-10-01", tz="UTC") else "holdout") != PER: continue
    tr = []
    for t in e["trades"]:
        i, p, s = int(t["outcome_index"]), float(t["price"]), float(t["size"])
        if i not in (0, 1) or not 0 < p < 1: continue
        b = i if t["side"] == "BUY" else 1 - i; c = p if t["side"] == "BUY" else 1 - p     # backed outcome, its price
        tr.append((int(t["timestamp"]), b, c, s * c, t["transaction_hash"], t["proxy_wallet"]))
    tr.sort()
    M.append({"won": int(e["prices"][1] == "1"), "st": int(start.timestamp()), "tr": tr, "slug": e["slug"], "tour": e["tour"]})
print(PER, "matches", len(M), file=sys.stderr)

def big_bets(m, S):
    agg = {}
    for ts, b, c, usd, tx, w in m["tr"]:
        k = (tx, w, b); a = agg.setdefault(k, [ts, b, 0.0, 0.0]); a[2] += usd; a[3] += usd / c
    return sorted((a[0], a[1], a[2] / a[3], a[2]) for a in agg.values() if a[2] >= S)

def boot(x):
    rng = np.random.default_rng(4); i = rng.integers(0, len(x), (2000, len(x))); return round(100 * x.mean(), 2), *np.round(100 * np.percentile(x[i].mean(1), [2.5, 97.5]), 2)
res = []
for S, phase in itertools.product((2000, 5000, 20000), ("pre", "in")):
    for mode, par in [("later", L) for L in (1, 5, 15)] + [("dip", D) for D in (0.02, 0.05)] + [("same price", 0)]:
        rows = []
        for m in M:
            done = set()
            for ts, b, c, usd in big_bets(m, S):
                if (phase == "pre") != (ts < m["st"]) or b in done or not 0.05 < c < 0.95: continue
                won = int(m["won"] == b)
                if mode == "same price":
                    px, fee = c, 0.05 * c * (1 - c)
                elif mode == "later":
                    nxt = [x for x in m["tr"] if x[0] >= ts + 60 * par and x[1] == b]      # someone bought b: its ask
                    if not nxt: continue
                    px = nxt[0][2]; fee = 0.05 * px * (1 - px)
                else:
                    tgt = round(c - par, 3)
                    hit = [x for x in m["tr"] if x[0] > ts and x[1] != b and (1 - x[2]) < tgt - 1e-9]   # a taker sold b below our bid
                    if not hit: continue
                    px, fee = tgt, 0.0
                done.add(b)
                rows.append(won - px - fee)
        if len(rows) >= 30:
            res.append({"min_bet": S, "phase": phase, "entry": f"{mode} {par}", "n": len(rows), **dict(zip(("c", "lo", "hi"), boot(np.array(rows))))})
pd.set_option("display.width", 200)
print(pd.DataFrame(res).to_string(index=False))
