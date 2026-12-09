"""Polymarket priced off Kalshi: when a player can be bought on Polymarket at least e below Kalshi's
mid (Kalshi spread <= 3c, candle at most 2 min old), buy on Polymarket at that real taker-buy price
plus the taker fee (0.05 p (1-p), assumed), held to the result. One bet per match and side
(the first signal). Pre-match and in-play reported apart. Design Sep, holdout Oct."""
import json, sys, gzip, re, unicodedata, pickle, itertools
from pathlib import Path
import numpy as np, pandas as pd
BASE = Path(sys.argv[3]); sys.path.insert(0, str(BASE))
from scripts.simulate_kalshi_making import load_raw
from v5_kalshi_history import rebuild_fixture_map

cache = Path(sys.argv[5])
if cache.exists():
    J = pickle.load(open(cache, "rb"))
else:
    def norm(s):
        s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
        return set(re.sub(r"[^a-z ]", " ", s).split())
    raw = load_raw(Path(sys.argv[4]))
    mk = pd.concat([pd.read_csv(p, dtype=str, keep_default_na=False) for p in sorted((BASE / "market_history/kalshi/markets").glob("*.csv"))]).drop_duplicates("ticker")
    reg = pd.read_csv(BASE / "oddspapi_registry/fixtures.csv", dtype=str, keep_default_na=False)
    fmap = rebuild_fixture_map(mk, reg); fmap = fmap[fmap.match_method == "names"].merge(mk[["ticker", "family"]], on="ticker")
    k_by_fid = {}
    for r in fmap.itertuples():
        if r.side == "p1" and r.ticker in raw:
            k_by_fid[r.fixture_id] = (r.family, [(int(t.timestamp()), b, a) for t, b, a in raw[r.ticker]["candles"] if b and a and 0 < b < a < 1])
    reg["optic"] = reg.external_providers_json.str.extract(r'opticoddsId":"([^"]+)')
    rg = reg.dropna(subset=["optic"]).drop_duplicates("optic").set_index("optic")
    ids = json.load(open(sys.argv[2]))
    J = []
    for e in json.load(gzip.open(sys.argv[1], "rt")):
        meta = ids.get(e["condition"])
        if not meta or meta["optic"] not in rg.index or not e["start"] or not e["closed"] or e["prices"] not in (["1", "0"], ["0", "1"]):
            continue
        r = rg.loc[meta["optic"]]
        if r.fixture_id not in k_by_fid:
            continue
        p1, p2 = norm(r.participant1_name), norm(r.participant2_name); o = [norm(x) for x in e["outcomes"]]
        s0, s1 = len(o[0] & p1) - len(o[0] & p2), len(o[1] & p1) - len(o[1] & p2)
        if s0 > 0 >= s1: flip = False
        elif s1 > 0 >= s0: flip = True
        else: continue
        fam, kc = k_by_fid[r.fixture_id]
        st = int(pd.Timestamp(r.true_start_time_utc or r.start_time_utc).timestamp())
        tr = sorted((int(t["timestamp"]), (float(t["price"]) if int(t["outcome_index"]) == 0 else 1 - float(t["price"])), float(t["size"]),
                     (t["side"] == "BUY") == (int(t["outcome_index"]) == 0)) for t in e["trades"] if int(t["outcome_index"]) in (0, 1) and 0 < float(t["price"]) < 1)
        # Kalshi candles in Polymarket-outcome-0 terms
        kc0 = [(t, (1 - a, 1 - b) if flip else (b, a)) for t, b, a in kc]
        J.append({"slug": e["slug"], "fam": fam, "start": pd.Timestamp(e["start"]), "st": st, "won0": int(e["prices"][0] == "1"), "tr": tr, "kc": kc0})
    pickle.dump(J, open(cache, "wb"))
print("joined", len(J), file=sys.stderr)

def bets(m, e, phase):
    kt = np.array([t for t, _ in m["kc"]])
    if len(kt) == 0: return []
    out, done = [], set()
    for ts, p0, s, buy0 in m["tr"]:
        if (phase == "pre" and ts >= m["st"]) or (phase == "in" and ts < m["st"]): continue
        side = 0 if buy0 else 1                         # a taker BUY of outcome 0 shows the ask on 0; a taker sell of 0 = buy of 1
        if side in done: continue
        j = np.searchsorted(kt, ts, side="right") - 1    # Kalshi candle ending at or before the trade
        if j < 0 or ts - kt[j] > 120: continue
        kb, ka = m["kc"][j][1]
        if ka - kb > 0.03: continue
        kmid = (kb + ka) / 2
        px = p0 if side == 0 else 1 - p0
        fair = kmid if side == 0 else 1 - kmid
        fee = 0.05 * px * (1 - px)
        if px + fee > fair - e or px < 0.03 or px > 0.97: continue
        done.add(side)
        won = m["won0"] if side == 0 else 1 - m["won0"]
        out.append({"pnl": won - px - fee, "gap": fair - px, "px": px})
    return out

def boot(x):
    rng = np.random.default_rng(9); i = rng.integers(0, len(x), (2000, len(x))); return 100 * x.mean(), *(100 * np.percentile(x[i].mean(1), [2.5, 97.5]))
res = []
for phase, e in itertools.product(("pre", "in"), (0.0, 0.02, 0.04, 0.06, 0.10)):
    rows = []
    for m in J:
        per = "design" if m["start"] < pd.Timestamp("2026-10-01", tz="UTC") else "holdout"
        if per != sys.argv[6]: continue
        for b in bets(m, e, phase):
            rows.append({**b, "fam": m["fam"], "slug": m["slug"]})
    d = pd.DataFrame(rows)
    if d.empty: continue
    for fam, g in list(d.groupby("fam")) + [("ALL", d)]:
        if len(g) < 25: continue
        a = boot(g.pnl.values)
        res.append({"phase": phase, "e_c": int(e * 100), "fam": fam, "bets": len(g), "avg_gap_c": round(100 * g.gap.mean(), 1), "avg_px": round(g.px.mean(), 2), "pnl_c": round(a[0], 2), "lo": round(a[1], 2), "hi": round(a[2], 2)})
pd.set_option("display.width", 200)
print(pd.DataFrame(res).to_string(index=False))
