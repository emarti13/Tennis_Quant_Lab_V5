# Which parlays does technician2 win, and where does the money come from? (all combos, no Pinnacle)
import gzip, json, sys, numpy as np, pandas as pd
S = sys.argv[1]
E = json.load(open(f"{S}/tech/events_all.json"))
rows, legrows = [], []
for st in ["", "_RESOLVED_WIN", "_RESOLVED_PARTIAL"]:
    for l in gzip.open(f"{S}/tech/combo_pos{st}.jsonl.gz", "rt"):
        p = json.loads(l)
        if p["status"] not in ("RESOLVED_WIN", "RESOLVED_LOSS", "RESOLVED_PARTIAL") or not p["entry_avg_price_usdc"] or p["entry_cost_usdc"] < 0.5:
            continue
        t = pd.Timestamp(p["first_entry_at"]); L = p.get("legs") or []
        starts, sports = [], []
        for g in L:
            e = E.get(str(g["market"]["event"]["event_id"])) or {}
            s = pd.Timestamp(e["start"]) if e.get("start") else pd.NaT
            if s is not pd.NaT and s.tzinfo is None: s = s.tz_localize("UTC")
            starts.append(s); sports.append(g["market"]["slug"].split("-")[0])
            legrows.append(dict(cid=p["combo_condition_id"], token=g["leg_position_id"], t=t, start=s, sport=sports[-1], mtype=g["market"].get("sports_market_type"), event=g["market"]["event"]["event_id"]))
        st_ = pd.Series(starts)
        live = int((st_ <= t).sum()); mins = (st_.min() - t).total_seconds() / 60 if st_.notna().any() else np.nan
        same_game = len(L) - len({g["market"]["event"]["event_id"] for g in L})
        rows.append(dict(cid=p["combo_condition_id"], t=t, side=p["outcome_label"], price=p["entry_avg_price_usdc"], cost=p["entry_cost_usdc"],
                         shares=p["entry_cost_usdc"] / p["entry_avg_price_usdc"], payout=p["realized_payout_usdc"] or 0.0, status=p["status"],
                         nlegs=len(L), live=live, mins_to_first=mins, same_game=same_game, sports="|".join(sorted(set(sports))),
                         n_sports=len(set(sports)), tennis=sum(s in ("atp", "wta", "itf") for s in sports)))
D = pd.DataFrame(rows).drop_duplicates("cid"); LG = pd.DataFrame(legrows).drop_duplicates(["cid", "token"])
D["pnl"] = D.payout - D.cost; D["m"] = D.t.dt.strftime("%Y-%m"); D["day"] = D.t.dt.strftime("%Y-%m-%d")
D.to_pickle(f"{S}/tech/flow.pkl"); LG.to_pickle(f"{S}/tech/flowlegs.pkl")
def boot(x, B=1000):
    g = x.groupby("day").agg(p=("pnl", "sum"), c=("cost", "sum")); r = np.random.default_rng(0); v = []
    for _ in range(B):
        i = r.integers(0, len(g), len(g)); v.append(g.p.values[i].sum() / g.c.values[i].sum())
    return np.percentile(v, [2.5, 97.5]) * 100
def row(x):
    lo, hi = boot(x) if x.day.nunique() > 5 else (np.nan, np.nan)
    return pd.Series(dict(combos=len(x), staked=x.cost.sum(), pnl=x.pnl.sum(), roi=100 * x.pnl.sum() / x.cost.sum(), lo=lo, hi=hi, avg_price=np.average(x.price, weights=x.cost)))
pd.set_option("display.width", 200)
print("combos", len(D), "staked", round(D.cost.sum()), "pnl", round(D.pnl.sum()), "side", D.side.value_counts().to_dict())
D["live_cls"] = np.select([D.live == 0, D.live == D.nlegs], ["all pre-match", "all legs live"], "some legs live")
for name, key in [("Legs live at the fill", "live_cls"), ("Side", "side")]:
    print("\n" + name); print(D.groupby(key).apply(row).round(2).to_string())
print("\nLive legs x month (ROI %)"); print(D.pivot_table(index="m", columns="live_cls", values="pnl", aggfunc="sum").div(D.pivot_table(index="m", columns="live_cls", values="cost", aggfunc="sum")).mul(100).round(2).to_string())
D["lt"] = pd.cut(D.mins_to_first, [-1e9, -60, 0, 15, 60, 360, 1440, 1e9], labels=["first leg live >1h", "live <1h", "0-15m before", "15-60m", "1-6h", "6-24h", ">24h"])
print("\nTime from fill to the first leg's start"); print(D.groupby("lt").apply(row).round(2).to_string())
D["lb"] = pd.cut(D.nlegs, [1, 2, 3, 4, 6, 10, 60]); print("\nLegs"); print(D.groupby("lb").apply(row).round(2).to_string())
D["pb"] = pd.cut(D.price, [0, .3, .5, .7, .8, .9, .95, 1]); print("\nPrice they paid for their side"); print(D.groupby("pb").apply(row).round(2).to_string())
D["sb"] = pd.cut(D.cost, [0, 10, 50, 200, 1000, 5000, 1e9]); print("\nStake size"); print(D.groupby("sb").apply(row).round(2).to_string())
print("\nSame-game legs"); print(D.groupby(D.same_game > 0).apply(row).round(2).to_string())
top = D.groupby("sports").apply(row).sort_values("staked", ascending=False).head(15); print("\nSport mix (top 15 by stake)"); print(top.round(2).to_string())
