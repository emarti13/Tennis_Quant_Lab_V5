# Price every tennis leg with Pinnacle (fair at the latest checkpoint before the fill, and at the close).
import json, sys, glob, re, unicodedata
import pandas as pd, numpy as np
S, WT = sys.argv[1], sys.argv[2]
sys.path.insert(0, WT)
from v5_devig import devig, book_lam
LAM = book_lam("pinnacle")
L = pd.read_pickle(f"{S}/tech/L.pkl"); C = pd.read_pickle(f"{S}/tech/C.pkl")
optic = json.load(open(f"{S}/tech/optic.json"))
reg = pd.read_csv(f"{WT}/oddspapi_registry/fixtures.csv", usecols=["fixture_id", "start_time_utc", "participant1_name", "participant2_name", "external_providers_json", "tournament_name"])
reg["optic"] = reg.external_providers_json.map(lambda s: (json.loads(s) or {}).get("opticoddsId") if isinstance(s, str) else None)
reg["start"] = pd.to_datetime(reg.start_time_utc, utc=True)
def toks(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return set(w for w in re.split(r"[^a-z]+", s) if len(w) > 1)
reg["t1"] = reg.participant1_name.map(toks); reg["t2"] = reg.participant2_name.map(toks)
by_optic = reg.dropna(subset=["optic"]).set_index("optic")
pp = []
for f in sorted(glob.glob(f"{WT}/market_history/price_points/*.csv")):
    d = pd.read_csv(f, low_memory=False)
    pp.append(d[(d.bookmaker == "pinnacle") & (d.market_group == "moneyline")])
pp = pd.concat(pp).drop_duplicates(["fixture_id", "side"], keep="last")
CK = ["open", "t24h", "t12h", "t6h", "t1h", "close"]
P = {}
for fid, g in pp.groupby("fixture_id"):
    if set(g.side) >= {"p1", "p2"}:
        P[fid] = {s: g[g.side == s].iloc[0] for s in ("p1", "p2")}
def fair_at(fid, when):
    r1, r2 = P[fid]["p1"], P[fid]["p2"]
    best = None
    for c in CK:
        u1, a, b = r1.get(f"{c}_utc"), r1.get(f"{c}_price"), r2.get(f"{c}_price")
        if not isinstance(u1, str) or not np.isfinite(a) or not np.isfinite(b): continue
        if when is None or pd.Timestamp(u1) <= when: best = (a, b, c)
    if best is None: return None
    try: return devig([best[0], best[1]], LAM)[0], best[2]
    except Exception: return None
out = []; why = {}
for r in L.itertuples():
    t = pd.Timestamp(r.t)
    o = optic.get(str(r.event_id)) or {}
    fx = None
    if o.get("optic") and o["optic"] in by_optic.index:
        fx = by_optic.loc[[o["optic"]]].iloc[0]; how = "optic"
    else:
        a, b = (toks(x) for x in r.outcomes)
        cand = reg[(reg.start > t - pd.Timedelta(days=3)) & (reg.start < t + pd.Timedelta(days=4))]
        m = cand[cand.apply(lambda c: (len(a & c.t1) and len(b & c.t2)) or (len(a & c.t2) and len(b & c.t1)), axis=1).astype(bool)]
        if len(m) == 1: fx = m.iloc[0]; how = "names"
        else: why["no fixture" if len(m) == 0 else "ambiguous"] = why.get("no fixture" if len(m) == 0 else "ambiguous", 0) + 1; continue
    fid = fx.fixture_id
    if fid not in P: why["no pinnacle"] = why.get("no pinnacle", 0) + 1; continue
    pk = toks(r.pick); s1 = len(pk & fx.t1) > 0; s2 = len(pk & fx.t2) > 0
    if s1 == s2: why["side unclear"] = why.get("side unclear", 0) + 1; continue
    fa = fair_at(fid, t); fc = fair_at(fid, None)
    if fa is None or fc is None: why["no checkpoint before fill"] = why.get("no checkpoint before fill", 0) + 1; continue
    p_fill = fa[0] if s1 else 1 - fa[0]; p_close = fc[0] if s1 else 1 - fc[0]
    out.append(dict(cid=r.cid, slug=r.slug, fid=fid, how=how, ck=fa[1], fair_fill=p_fill, fair_close=p_close, tour=r.slug.split("-")[0], tourn=fx.tournament_name))
O = pd.DataFrame(out); O.to_pickle(f"{S}/tech/legfair.pkl")
print("legs", len(L), "priced", len(O), why, O.how.value_counts().to_dict() if len(O) else "", O.ck.value_counts().to_dict() if len(O) else "")
