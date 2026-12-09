"""Test B on Polymarket: resting bids below Pinnacle's de-vigged fair price, pre-match, held to the result.

Fair: Pinnacle moneyline at its latest known point (open, T-24/12/6/1 h, close), de-vigged with
v5_devig (Pinnacle lam). Quotes re-set at each new point, cancelled at the start.
Fills: Polymarket's real trades, conservatively (a taker SELLING that player strictly below our bid).
Each side fills at most Q contracts per match. Maker fee 0 (taker-only schedule), rebates ignored.
Metrics: P&L at settlement and closing-line value = Pinnacle's closing fair minus our price.
Design = Sep, holdout = Oct; Nov+ not read.
"""
import json, sys, gzip, itertools, re, unicodedata
import numpy as np, pandas as pd
BASE = sys.argv[3]; sys.path.insert(0, BASE)
from v5_devig import book_lam, devig

def norm(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z ]", " ", s).split()

ids = json.load(open(sys.argv[2]))
reg = pd.read_csv(f"{BASE}/oddspapi_registry/fixtures.csv", dtype=str, keep_default_na=False)
reg["optic"] = reg.external_providers_json.str.extract(r'opticoddsId":"([^"]+)')
reg = reg.dropna(subset=["optic"]).drop_duplicates("optic").set_index("optic")
fx = pd.concat([pd.read_csv(f"{BASE}/market_history/fixtures/2026-{m}.csv", dtype=str, keep_default_na=False) for m in ("08", "09", "10", "11")]).drop_duplicates("fixture_id").set_index("fixture_id")
pts = pd.concat([pd.read_csv(f"{BASE}/market_history/price_points/2026-{m}.csv", dtype={"fixture_id": str}) for m in ("08", "09", "10", "11")])
pts = pts[(pts.market_group == "moneyline") & (pts.bookmaker == "pinnacle")]
lam = book_lam("pinnacle")
pin = {}
for fid, g in pts.groupby("fixture_id"):
    if set(g.side) != {"p1", "p2"} or fid not in fx.index:
        continue
    st = pd.to_datetime(fx.at[fid, "cutoff_utc"], utc=True)
    a, b = g[g.side == "p1"].iloc[0], g[g.side == "p2"].iloc[0]
    path = []
    for col, when in [("open_price", a.open_utc)] + [(f"t{h}h_price", st - pd.Timedelta(hours=h)) for h in (24, 12, 6, 1)] + ([("close_price", a.close_utc)] if str(a.close_stale) != "True" else []):
        if pd.notna(a[col]) and pd.notna(b[col]) and a[col] > 1 and b[col] > 1 and pd.notna(when):
            path.append((int(pd.Timestamp(when).timestamp()) if isinstance(when, pd.Timestamp) else int(pd.to_datetime(when, utc=True).timestamp()), devig([a[col], b[col]], lam)[0]))
    if path:
        pin[fid] = sorted(path)

ev = json.load(gzip.open(sys.argv[1], "rt"))
M = []
for e in ev:
    meta = ids.get(e["condition"])
    if not meta or not meta["optic"] or meta["optic"] not in reg.index or not e["start"] or not e["closed"] or e["prices"] not in (["1", "0"], ["0", "1"]):
        continue
    r = reg.loc[meta["optic"]]; fid = r.fixture_id
    if fid not in pin:
        continue
    start = pd.Timestamp(e["start"])
    if not (pd.Timestamp("2026-09-01", tz="UTC") <= start < pd.Timestamp("2026-11-01", tz="UTC")):
        continue
    # which Polymarket outcome is registry participant 1? by surname tokens
    p1 = set(norm(r.participant1_name)); p2 = set(norm(r.participant2_name))
    o = [set(norm(x)) for x in e["outcomes"]]
    s0 = len(o[0] & p1) - len(o[0] & p2); s1 = len(o[1] & p1) - len(o[1] & p2)
    if s0 > 0 and s1 <= 0: pm0_is_p1 = True
    elif s1 > 0 and s0 <= 0: pm0_is_p1 = False
    else: continue
    path = [(t, v if pm0_is_p1 else 1 - v) for t, v in pin[fid]]     # fair for Polymarket outcome 0
    st = int(pd.Timestamp(fx.at[fid, "cutoff_utc"]).timestamp()) if fid in fx.index else int(start.timestamp())
    tr = []
    for t in e["trades"]:
        i, p, s = int(t["outcome_index"]), float(t["price"]), float(t["size"])
        if i not in (0, 1) or not 0 < p < 1 or int(t["timestamp"]) >= st: continue
        tr.append((int(t["timestamp"]), p if i == 0 else 1 - p, s, (t["side"] == "BUY") == (i == 0)))
    tr.sort()
    tn = r.tournament_name.lower()
    tier = "Challenger" if "challenger" in tn else ("WTA125" if "125" in tn else e["tour"])
    last = [x[1] for x in tr[-5:]]
    M.append({"tier": tier, "mark0": float(np.median(last)) if last else None, "slug": e["slug"], "tour": e["tour"], "league": e["league"] or "", "start": start, "st": st, "won0": int(e["prices"][0] == "1"),
              "path": path, "close": path[-1][1], "tr": tr})
print("matches joined", len(M), file=sys.stderr)

def run(m, h, first_h, Q=100.0):
    """Both sides: bid on outcome 0 at fair-h, bid on outcome 1 at (1-fair)-h, from first_h hours before start."""
    fills = []          # (side 0/1, price, q)
    got = [0.0, 0.0]
    t_from = m["st"] - int(first_h * 3600)
    for ts, p0, s, buy0 in m["tr"]:
        if ts < t_from: continue
        fair = None
        for t, v in m["path"]:
            if t <= ts: fair = v
            else: break
        if fair is None: continue
        b0, b1 = np.floor((fair - h) * 100) / 100, np.floor((1 - fair - h) * 100) / 100
        if not buy0 and p0 < b0 - 1e-9 and got[0] < Q:          # taker sold outcome 0 below our bid
            q = min(s, Q - got[0]); got[0] += q; fills.append((0, b0, q))
        if buy0 and (1 - p0) < b1 - 1e-9 and got[1] < Q:        # taker sold outcome 1 below our bid
            q = min(s, Q - got[1]); got[1] += q; fills.append((1, b1, q))
    return fills

def score(m, fills):
    pnl = sum(q * ((m["won0"] if k == 0 else 1 - m["won0"]) - p) for k, p, q in fills)
    clv = sum(q * ((m["close"] if k == 0 else 1 - m["close"]) - p) for k, p, q in fills)
    mk = sum(q * ((m["mark0"] if k == 0 else 1 - m["mark0"]) - p) for k, p, q in fills)
    return pnl, clv, mk, sum(q for _, _, q in fills)

def boot(per, col):
    rng = np.random.default_rng(5); i = rng.integers(0, len(per), (2000, len(per)))
    r = per[col].values[i].sum(1) / np.maximum(per.q.values[i].sum(1), 1)
    return 100 * per[col].sum() / per.q.sum(), *(100 * np.percentile(r, [2.5, 97.5]))

out = []
for h, first_h in itertools.product((0.0, 0.01, 0.02, 0.03, 0.05), (24, 6, 1)):
    rows = []
    for m in M:
        pnl, clv, mk, q = score(m, run(m, h, first_h))
        rows.append({"slug": m["slug"], "tour": m["tier"], "mk": mk,
                     "period": "design" if m["start"] < pd.Timestamp("2026-10-01", tz="UTC") else "holdout", "pnl": pnl, "clv": clv, "q": q})
    d = pd.DataFrame(rows)
    for (per_, tour), g in list(d.groupby(["period", "tour"])) + [((p_, "ALL"), g) for p_, g in d.groupby("period")]:
        g = g[g.q > 0]
        if len(g) < 30: continue
        a = boot(g, "pnl"); c = boot(g, "clv"); k = boot(g, "mk")
        out.append({"period": per_, "tour": tour, "h_c": int(h * 100), "from_h": first_h, "matches_filled": len(g), "contracts": int(g.q.sum()),
                    "pnl_c": round(a[0], 2), "pnl_lo": round(a[1], 2), "pnl_hi": round(a[2], 2), "clv_c": round(c[0], 2), "clv_lo": round(c[1], 2), "clv_hi": round(c[2], 2), "mark_c": round(k[0], 2), "mark_lo": round(k[1], 2), "mark_hi": round(k[2], 2)})
r = pd.DataFrame(out); r.to_csv(sys.argv[4], index=False)
pd.set_option("display.width", 250)
print(r[r.period == "design"].to_string(index=False))
