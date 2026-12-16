# Polymarket's last traded price for each leg outcome before the fill (via the leg's CLOB condition trades).
import json, sys, time, urllib.request, urllib.parse, pandas as pd, numpy as np
from concurrent.futures import ThreadPoolExecutor
S = sys.argv[1]
D = pd.read_pickle(f"{S}/tech/flow.pkl"); D["sb"] = pd.cut(D.cost, [0, 50, 1000, 5000, 1e9], labels=False); rng = np.random.default_rng(1)
s = pd.concat([g.sample(min(len(g), int(sys.argv[2])), random_state=1) for _, g in D.groupby(["m", "sb"])]); s.to_pickle(f"{S}/tech/samp2.pkl"); LG = pd.read_pickle(f"{S}/tech/flowlegs.pkl")
L = LG[LG.cid.isin(s.cid)]
def j(url):
    for a in range(4):
        try:
            return json.loads(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "research", "Accept-Encoding": "identity"}), timeout=30).read())
        except Exception:
            time.sleep(2 * (a + 1))
    return None
def get(r):
    tk = j("https://data-api.polymarket.com/v2/tokens?" + urllib.parse.urlencode({"token_id": r.token}))
    if not tk or not tk.get("data"): return (r.cid, r.token, None, None, None)
    c = tk["data"][0]; k = c["outcome_index"]
    ts = int(r.t.timestamp())
    cur = None; pages = 0
    while pages < 40:
        q = {"condition": c["condition_id"], "limit": 1000}
        if cur: q["cursor"] = cur
        tr = j("https://data-api.polymarket.com/v2/trades?" + urllib.parse.urlencode(q)); pages += 1
        if not tr or not tr.get("data"): break
        for x in tr["data"]:
            if x["timestamp"] <= ts and x.get("outcome_index") in (0, 1):
                px = x["price"] if x["outcome_index"] == k else 1 - x["price"]
                return (r.cid, r.token, px, ts - x["timestamp"], pages)
        cur = (tr.get("pagination") or {}).get("next_cursor")
        if not cur: break
    return (r.cid, r.token, None, None, pages)
with ThreadPoolExecutor(8) as ex:
    out = list(ex.map(get, L.itertuples()))
P = pd.DataFrame(out, columns=["cid", "token", "px", "age_s", "ntr"]); P.to_pickle(f"{S}/tech/legpx.pkl")
print("legs", len(L), "priced", P.px.notna().sum(), "median age s", P.age_s.median())
