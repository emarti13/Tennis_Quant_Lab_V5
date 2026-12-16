import json, sys, urllib.request, urllib.parse, collections, gzip
out=[]; cur=None
while True:
    q={"limit":100}
    if cur: q["cursor"]=cur
    r=urllib.request.urlopen(urllib.request.Request("https://combos-rfq-api.polymarket.com/v1/rfq/combo-markets?"+urllib.parse.urlencode(q),headers={"User-Agent":"research"}),timeout=60)
    d=json.loads(r.read()); out+=d["markets"]; cur=d.get("next_cursor")
    if not cur or not d["markets"] or len(out)>20000: break
json.dump(out,open(sys.argv[1],"w"))
print(len(out)); print(json.dumps(out[0])[:900])
c=collections.Counter()
for m in out:
    for t in (m.get("tags") or []): c[t if isinstance(t,str) else t.get("slug",str(t))]+=1
print(c.most_common(40))
