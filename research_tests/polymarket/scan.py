"""Pull Polymarket ATP/WTA match-winner events and every trade on them (public APIs, no key)."""
import json, sys, time, gzip, os
from concurrent.futures import ThreadPoolExecutor
import requests
OUT = sys.argv[1]; SINCE = sys.argv[2]  # keep matches starting on/after this date
S = requests.Session(); S.headers["Accept-Encoding"] = "gzip"
def get(url, params):
    for k in range(5):
        try:
            r = S.get(url, params=params, timeout=40)
            if r.status_code == 429: time.sleep(2 + 3 * k); continue
            r.raise_for_status(); return r.json()
        except requests.RequestException:
            time.sleep(2 + 3 * k)
    raise RuntimeError(f"failed {url} {params}")
events = []
import datetime as dt
day = dt.date.fromisoformat(SINCE)
while day <= dt.date.today() + dt.timedelta(days=10):
    nxt = day + dt.timedelta(days=1)
    for series, tour in ((10365, "ATP"), (10366, "WTA")):
        for p in range(50):
            ev = get("https://gamma-api.polymarket.com/events", {"series_id": series, "limit": 100, "offset": 100 * p,
                     "end_date_min": f"{day}T00:00:00Z", "end_date_max": f"{nxt}T00:00:00Z"})
            for e in ev:
                ml = [m for m in e.get("markets", []) if m.get("sportsMarketType") == "moneyline"]
                if not ml: continue
                m = ml[0]
                if (m.get("gameStartTime") or "9999") < SINCE: continue
                events.append({"tour": tour, "slug": e["slug"], "title": e.get("title"), "league": (e.get("eventMetadata") or {}).get("league"),
                               "start": m.get("gameStartTime"), "closed": bool(m.get("closed")), "score": e.get("score"),
                               "outcomes": json.loads(m.get("outcomes") or "[]"), "prices": json.loads(m.get("outcomePrices") or "[]"),
                               "condition": m["conditionId"], "volume": float(m.get("volume") or 0)})
            if len(ev) < 100: break
    day = nxt
events = list({e["condition"]: e for e in events}.values())
print("events", len(events), flush=True)
def trades(e):
    out, cur = [], None
    while True:
        q = {"condition_id": e["condition"], "limit": 1000}
        if cur: q["cursor"] = cur
        d = get("https://data-api.polymarket.com/v2/trades", q)
        for x in d.get("data", []):
            out.append({k: x.get(k) for k in ("proxy_wallet", "pseudonym", "side", "outcome", "outcome_index", "size", "price", "timestamp", "transaction_hash")})
        pg = d.get("pagination") or {}
        if not pg.get("has_more") or not pg.get("next_cursor"): break
        cur = pg["next_cursor"]
    e = dict(e); e["trades"] = out; return e
with ThreadPoolExecutor(6) as ex:
    res = []
    for i, e in enumerate(ex.map(trades, [e for e in events if e["volume"] > 0])):
        res.append(e)
        if i % 50 == 0: print(i, e["slug"], len(e["trades"]), flush=True)
with gzip.open(OUT, "wt") as f: json.dump(res, f)
print("done", len(res), sum(len(e["trades"]) for e in res))
