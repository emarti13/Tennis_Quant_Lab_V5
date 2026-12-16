# Who was on the other side of technician2's combos? (combo condition trades)
import json, sys, time, urllib.request, urllib.parse, pandas as pd, numpy as np
from concurrent.futures import ThreadPoolExecutor
S = sys.argv[1]; ME = "0x26cf4a41eb49f0c560d32a2d2e4f45715e47c612"
D = pd.read_pickle(f"{S}/tech/flow.pkl")
big = D[D.cost > 5000]; small = D[D.cost <= 5000].sample(2000, random_state=0)
X = pd.concat([big, small])
def j(url):
    for a in range(4):
        try: return json.loads(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "research"}), timeout=30).read())
        except Exception: time.sleep(2 * (a + 1))
def get(cid):
    d = j("https://data-api.polymarket.com/v2/trades?" + urllib.parse.urlencode({"condition": cid, "limit": 200}))
    return cid, (d or {}).get("data") or []
with ThreadPoolExecutor(8) as ex:
    res = dict(ex.map(get, X.cid))
rows = []
for cid, tr in res.items():
    for t in tr:
        rows.append(dict(cid=cid, wallet=t["proxy_wallet"], name=t.get("name") or t.get("pseudonym"), side=t["side"], token=t["token_id"], size=t["size"], price=t["price"], ts=t["timestamp"]))
T = pd.DataFrame(rows); T.to_pickle(f"{S}/tech/cp_trades.pkl")
print("combos", len(X), "with trades", T.cid.nunique(), "rows", len(T), "wallets", T.wallet.nunique(), "me rows", (T.wallet == ME).sum())
