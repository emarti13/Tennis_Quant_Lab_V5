# Every leg's event: start time and series, from gamma (batched, gzip).
import gzip, json, sys, time, urllib.request, urllib.parse
from concurrent.futures import ThreadPoolExecutor
S = sys.argv[1]
ev = set()
for st in ["", "_RESOLVED_WIN", "_RESOLVED_PARTIAL"]:
    for l in gzip.open(f"{S}/tech/combo_pos{st}.jsonl.gz", "rt"):
        for g in json.loads(l).get("legs") or []:
            ev.add(str(g["market"]["event"]["event_id"]))
ev = sorted(ev)
def get(b):
    url = "https://gamma-api.polymarket.com/events?" + urllib.parse.urlencode([("id", i) for i in b] + [("limit", 50)])
    for a in range(5):
        try:
            r = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "research", "Accept-Encoding": "gzip"}), timeout=60)
            raw = r.read(); raw = gzip.decompress(raw) if r.headers.get("Content-Encoding") == "gzip" else raw
            return {str(e["id"]): dict(start=e.get("startTime") or (e.get("eventMetadata") or {}).get("startTime") or e.get("startDate"),
                                       series=e.get("seriesSlug"), live=e.get("live"), ended=e.get("ended"))
                    for e in json.loads(raw)}
        except Exception as e:
            time.sleep(3 * (a + 1))
    return {}
out = {}
with ThreadPoolExecutor(6) as ex:
    for d in ex.map(get, [ev[i:i+50] for i in range(0, len(ev), 50)]):
        out.update(d)
json.dump(out, open(f"{S}/tech/events_all.json", "w"))
print("events", len(ev), "found", len(out), "with start", sum(1 for v in out.values() if v["start"]))
