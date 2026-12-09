"""Streaming version of cv_rows.py: per-match tests run batch by batch (memory), C once from its join."""
import json, sys, gzip, itertools, pickle, runpy
import numpy as np, pandas as pd
S = sys.argv[1]; FILES = sys.argv[2].split(","); IDS = sys.argv[3]; OUT = sys.argv[4]
def tkey(league, tour, start):
    s = pd.Timestamp(start); return f"{tour}|{league}|{s.isocalendar().year}-{s.isocalendar().week:02d}"
def batches(n=600):
    seen, buf = set(), []
    for f in FILES:
        fh = gzip.open(f, "rt")
        it = (json.loads(l) for l in fh if l.strip()) if f.endswith(".jsonl.gz") else iter(json.load(fh))
        for e in it:
            if e["condition"] in seen: continue
            seen.add(e["condition"])
            if e["start"] and e["closed"] and e["prices"] in (["1", "0"], ["0", "1"]):
                buf.append(e)
            if len(buf) >= n: yield buf; buf = []
    if buf: yield buf
out, PIN, TK, ST = [], None, {}, {}
for bi, ev in enumerate(batches()):
    for e in ev:
        TK[e["slug"]] = tkey(e["league"] or e["slug"].split("-")[1], e["tour"], e["start"]); ST[e["slug"]] = e["start"]
    A = runpy.run_path(f"{S}/pmcode/maker_underdog_lib.py", init_globals={"EV": ev})
    for lead_h, band, disc, (xn, xf) in itertools.product((6, 2, 0.5), ((0.20, 0.30), (0.30, 0.40)), (0.0, 0.01, 0.03, 0.05), A["EXITS"].items()):
        v = f"A|{lead_h}h|{int(band[0]*100)}-{int(band[1]*100)}|{int(disc*100)}c|{xn}"
        for m in A["rows"]:
            r = A["run"](m, lead_h, band, disc, xf)
            if r and r["filled"]: out.append(("A", v, m["slug"], r["pnl"], np.nan, 1.0))
    B = runpy.run_path(f"{S}/pmcode/pm_pinnacle_lib2.py", init_globals={"ARGV": ["", IDS, f"{S}/wt_main"], "EVLIST": ev, "PIN": PIN})
    PIN = B["PIN"]
    for h, first_h in itertools.product((0.0, 0.01, 0.02, 0.03, 0.05), (24, 6, 1)):
        for tier_f in ("ALL", "Challenger", "ATP", "WTA", "WTA125"):
            v = f"B1|{tier_f}|{int(h*100)}c|{first_h}h"
            for m in B["M"]:
                if tier_f != "ALL" and m["tier"] != tier_f: continue
                pnl, clv, mk, q = B["score"](m, B["run"](m, h, first_h))
                if q > 0: out.append(("B1", v, m["slug"], pnl / q, clv / q, q))
    D = runpy.run_path(f"{S}/pmcode/follow_lib.py", init_globals={"EV": ev})
    for v, slug, pnl in D["all_rows"]():
        out.append(("D", v, slug, pnl, np.nan, 1.0))
    print("batch", bi, "matches so far", len(TK), "rows", len(out), "B1 joined", len(B["M"]), flush=True)
J = pickle.load(open(f"{S}/pm/pmk_join.pkl", "rb"))
Csrc = open(f"{S}/pmcode/pm_vs_kalshi.py").read(); Csrc = Csrc[Csrc.index("def bets("):Csrc.index("def boot(x)")]
Cg = {"np": np, "pd": pd}; exec(Csrc, Cg)
for phase, e in itertools.product(("pre", "in"), (0.0, 0.02, 0.04, 0.06, 0.10)):
    for fam_f in ("ALL", "CHALLENGER", "ATP", "WTA", "WTA125"):
        v = f"C|{phase}|{int(e*100)}c|{fam_f}"
        for m in J:
            if fam_f != "ALL" and m["fam"] != fam_f: continue
            for b in Cg["bets"](m, e, phase): out.append(("C", v, m["slug"], b["pnl"], np.nan, 1.0))
R = pd.DataFrame(out, columns=["test", "version", "slug", "pnl", "clv", "q"])
R["tourn"] = R.slug.map(TK).fillna(R.slug); R["start"] = R.slug.map(ST)
R.to_parquet(OUT); print("done", len(R), R.groupby("test").slug.nunique().to_dict())
