# event_id -> opticOddsFixtureId, start time, league via gamma (batched).
import gzip
def gz(r):
    b = r.read()
    return json.loads(gzip.decompress(b) if r.headers.get("Content-Encoding") == "gzip" else b)
import json, sys, urllib.request, urllib.parse, time, pandas as pd
S = sys.argv[1]
L = pd.read_pickle(f"{S}/tech/L.pkl"); ids = sorted(L.event_id.astype(str).unique())
out = {}
try: out = json.load(open(f"{S}/tech/optic.json"))
except Exception: pass
todo = [i for i in ids if i not in out]
for k in range(0, len(todo), 40):
    b = todo[k:k+40]
    url = "https://gamma-api.polymarket.com/events?" + urllib.parse.urlencode([("id", i) for i in b] + [("limit", 50)])
    for a in range(5):
        try:
            d = gz(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "research", "Accept-Encoding": "gzip"}), timeout=60)); break
        except Exception as e:
            print("retry", e, flush=True); time.sleep(3 * (a + 1))
    else: continue
    for e in d:
        md = e.get("eventMetadata") or {}
        out[str(e["id"])] = dict(optic=md.get("opticOddsFixtureId"), league=md.get("league"), start=e.get("startTime") or e.get("startDate"))
    for i in b: out.setdefault(i, None)
    if k % 2000 == 0:
        json.dump(out, open(f"{S}/tech/optic.json", "w")); print(k, len(todo), flush=True)
json.dump(out, open(f"{S}/tech/optic.json", "w"))
v = [x for x in out.values() if x]
print("events", len(ids), "found", len(v), "with optic", sum(1 for x in v if x.get("optic")))
