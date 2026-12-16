import json, sys, time, gzip, urllib.request, urllib.parse
W, out = sys.argv[1], sys.argv[2]
base = "https://data-api.polymarket.com/v2/activity"
cur = None; n = 0
with gzip.open(out, "wt") as f:
    while True:
        q = {"user": W, "limit": 1000}
        if cur: q["cursor"] = cur
        req = urllib.request.Request(base + "?" + urllib.parse.urlencode(q), headers={"Accept-Encoding": "gzip", "User-Agent": "research"})
        for a in range(5):
            try:
                r = urllib.request.urlopen(req, timeout=60); raw = r.read()
                if r.headers.get("Content-Encoding") == "gzip": raw = gzip.decompress(raw)
                d = json.loads(raw); break
            except Exception as e:
                print("retry", e, flush=True); time.sleep(3 * (a + 1))
        else:
            sys.exit("failed")
        for x in d["data"]: f.write(json.dumps(x) + "\n")
        n += len(d["data"])
        if n % 20000 < 1000: print(n, d["data"][-1]["timestamp"] if d["data"] else None, flush=True)
        p = d.get("pagination", {})
        if not p.get("has_more") or not p.get("next_cursor"): break
        cur = p["next_cursor"]
print("done", n)
