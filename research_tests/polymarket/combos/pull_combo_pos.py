import json, sys, gzip, urllib.request, urllib.parse, time
W, out = sys.argv[1], sys.argv[2]; cur=None; n=0
with gzip.open(out,"wt") as f:
    while True:
        q={"user":W,"limit":500}
        if len(sys.argv)>3: q["status"]=sys.argv[3]
        if cur: q["cursor"]=cur
        for a in range(5):
            try:
                r=urllib.request.urlopen(urllib.request.Request("https://data-api.polymarket.com/v2/positions/combos?"+urllib.parse.urlencode(q),headers={"User-Agent":"research"}),timeout=60)
                d=json.loads(r.read()); break
            except Exception as e:
                print("retry",e,flush=True); time.sleep(3*(a+1))
        else: sys.exit("fail")
        for x in d["data"]:
            x.pop("legs",None) if False else None
            f.write(json.dumps(x)+"\n")
        n+=len(d["data"]); p=d.get("pagination",{})
        if n%5000<500: print(n,flush=True)
        if not p.get("has_more") or not p.get("next_cursor"): break
        cur=p["next_cursor"]
print("done",n, d.get("pagination"))
