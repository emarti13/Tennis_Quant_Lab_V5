# Build per-combo and per-leg tables for technician2's tennis combos.
import gzip, json, sys, os, collections
import pandas as pd
S = sys.argv[1]
rows, legs = [], []
for st in ["", "_RESOLVED_WIN", "_RESOLVED_PARTIAL"]:
    for l in gzip.open(f"{S}/tech/combo_pos{st}.jsonl.gz", "rt"):
        p = json.loads(l)
        if p["status"] not in ("RESOLVED_WIN", "RESOLVED_LOSS", "RESOLVED_PARTIAL"):
            continue
        L = p.get("legs") or []
        ten = [g for g in L if g["market"]["slug"].split("-")[0] in ("atp", "wta", "itf")]
        price = p["entry_avg_price_usdc"]
        if not price or price <= 0 or p["entry_cost_usdc"] < 0.5:
            continue
        rows.append(dict(cid=p["combo_condition_id"], status=p["status"], t=p["first_entry_at"], cost=p["entry_cost_usdc"],
                         price=price, shares=p["entry_cost_usdc"] / price, payout=p["realized_payout_usdc"] or 0.0,
                         nlegs=len(L), nten=len(ten), side=p["outcome_label"]))
        for g in ten:
            m = g["market"]
            legs.append(dict(cid=p["combo_condition_id"], t=p["first_entry_at"], event_id=m["event"]["event_id"], slug=m["slug"],
                             q=m["question"], outcomes=m["outcomes"], pick=m.get("outcome") or g["leg_outcome_label"],
                             pick_idx=g["leg_outcome_index"], leg_status=g["leg_status"]))
C = pd.DataFrame(rows).drop_duplicates("cid"); Lg = pd.DataFrame(legs).drop_duplicates(["cid", "slug"])
C.to_pickle(f"{S}/tech/C.pkl"); Lg.to_pickle(f"{S}/tech/L.pkl")
print(len(C), C.status.value_counts().to_dict(), "sides", C.side.value_counts().to_dict())
print("all-tennis combos", (C.nten == C.nlegs).sum(), "with any tennis", (C.nten > 0).sum(), "tennis legs", len(Lg), "events", Lg.event_id.nunique())
