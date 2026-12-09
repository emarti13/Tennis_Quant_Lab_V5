"""condition id -> OpticOdds fixture id and outcome names, for Polymarket ATP/WTA match winners."""
import json, sys, time, datetime as dt
import requests
S = requests.Session(); S.headers["Accept-Encoding"] = "gzip"
def get(params):
    for k in range(5):
        try:
            r = S.get("https://gamma-api.polymarket.com/events", params=params, timeout=40)
            if r.status_code == 429: time.sleep(3 + 3 * k); continue
            r.raise_for_status(); return r.json()
        except requests.RequestException:
            time.sleep(3 + 3 * k)
    raise RuntimeError(params)
out = {}
day = dt.date.fromisoformat(sys.argv[2]); end = dt.date.fromisoformat(sys.argv[3])
while day <= end:
    nxt = day + dt.timedelta(days=1)
    for series in (10365, 10366):
        for p in range(50):
            ev = get({"series_id": series, "limit": 100, "offset": 100 * p, "end_date_min": f"{day}T00:00:00Z", "end_date_max": f"{nxt}T00:00:00Z"})
            for e in ev:
                for m in e.get("markets", []):
                    if m.get("sportsMarketType") == "moneyline":
                        out[m["conditionId"]] = {"optic": (e.get("eventMetadata") or {}).get("opticOddsFixtureId"),
                                                 "outcomes": json.loads(m.get("outcomes") or "[]"), "slug": e["slug"]}
            if len(ev) < 100: break
    day = nxt
json.dump(out, open(sys.argv[1], "w"))
print(len(out), sum(1 for v in out.values() if v["optic"]))
