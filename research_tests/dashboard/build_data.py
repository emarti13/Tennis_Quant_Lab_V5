"""Build the data files of the "Tennis Forward Tests" dashboard from the server's logs branch.

Usage:  python research_tests/dashboard/build_data.py REPO_DIR OUT_DIR

REPO_DIR  a clone with origin/data/vm-logs fetched (the server's daily commits)
OUT_DIR   writes tests.json, history.csv, decisions.csv, status.json

tests.json      one row per registered test: its standing in its _summary.json today.
history.csv     the same standing on every day the server committed it (from git history).
decisions.csv   every paper decision of the last 14 days, one row each, in common columns.
status.json     the server's health line from market_history/vm_status.md.
Nothing here is computed beyond reading the trackers' own numbers and putting them side by side.
"""
from __future__ import annotations

import io
import json
import re
import subprocess
import sys
from pathlib import Path

import pandas as pd

REF = "origin/data/vm-logs"
DIR = "market_history/kalshi/registrations"
# what each test bets, in plain words (from docs/registrations/README.md)
TESTS = {
    "longshot_2026-11-03": ("Long shots", "Back the favourite when the long shot's YES bid is 20c or less", "pre-match", "2026-11-03"),
    "season_end_2026-11-03": ("Season end", "After Oct 20, back the opponent of an ATP player ranked 31-90", "pre-match", "2026-11-03"),
    "kalshi_blend_2026-11-04": ("Kalshi blend", "Bet the blend's side at the opening quote (scored on closing-line value)", "pre-match", "2026-11-04"),
    "inplay_fade_2026-11-18": ("In-play fade", "Back the underdog when a 70-90c favourite is 3+ pts above the fair price", "in-play", "2026-11-19"),
    "inplay_serve_out_2026-11-18": ("WTA serve-out", "Back the receiver when a WTA player serves for the match", "in-play", "2026-11-19"),
    "inplay_breaker_2026-11-18": ("WTA breaker", "Back the breaker after a failed WTA serve-out", "in-play", "2026-11-19"),
    "inplay_maker_2026-11-19": ("In-play maker", "Quote 1c inside the market on calm points (Challenger, WTA 125)", "in-play", "2026-11-20"),
    "wall_2026-11-21": ("Order-book wall", "Back the side a dominant resting order holds (scored on closing-line value)", "pre-match", "2026-11-22"),
}


def git(repo: str, *args: str) -> str:
    return subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True, check=False).stdout


def standing(key: str, s: dict) -> dict:
    name, rule, phase, started = TESTS[key]
    rng = s.get("range_cents") or [None, None]
    return {"test": name, "key": key, "rule": rule, "phase": phase, "started": started,
            "status": s.get("status", "running"), "settled": int(s.get("settled") or 0), "needed": int(s.get("min_matches") or 300),
            "cents_per_contract": s.get("cents_per_contract"), "low": rng[0], "high": rng[1],
            "measure": "closing-line value" if "CLV" in str(s.get("metric", "")) or key.startswith("kalshi_blend") or key.startswith("wall") else "profit per contract",
            "note": s.get("note", "")}


def main() -> int:
    repo, out = sys.argv[1], Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for key in TESTS:
        txt = git(repo, "show", f"{REF}:{DIR}/{key}_summary.json")
        if txt.strip():
            rows.append(standing(key, json.loads(txt)))
    (out / "tests.json").write_text(json.dumps(rows, indent=0) + "\n")

    hist = []
    for key in TESTS:
        log = git(repo, "log", REF, "--format=%H %cI", "--", f"{DIR}/{key}_summary.json")
        for line in log.splitlines():
            sha, when = line.split(" ", 1)
            txt = git(repo, "show", f"{sha}:{DIR}/{key}_summary.json")
            if not txt.strip():
                continue
            s = json.loads(txt)
            if s.get("cents_per_contract") is None:
                continue
            hist.append({"date": when[:10], "test": TESTS[key][0], "settled": int(s.get("settled") or 0),
                         "cents_per_contract": s.get("cents_per_contract"),
                         "low": (s.get("range_cents") or [None, None])[0], "high": (s.get("range_cents") or [None, None])[1]})
    h = pd.DataFrame(hist, columns=["date", "test", "settled", "cents_per_contract", "low", "high"])
    if len(h):
        h = h.sort_values(["test", "date"]).drop_duplicates(["test", "date"], keep="last")
    h.to_csv(out / "history.csv", index=False)

    dec = []
    since = (pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=14))
    for key in TESTS:
        txt = git(repo, "show", f"{REF}:{DIR}/{key}.csv")
        if not txt.strip():
            continue
        d = pd.read_csv(io.StringIO(txt))
        name = TESTS[key][0]
        if key.startswith("inplay_maker"):
            g = d.groupby("event_ticker").agg(series=("series", "first"), contracts=("contracts", "sum"), pnl=("pnl", "sum")).reset_index()
            g = g[g["contracts"] > 0]
            for r in g.itertuples():
                dec.append({"when": "", "test": name, "counts": "counts" if str(r.series) in ("KXATPCHALLENGERMATCH", "KXWTACHALLENGERMATCH") else "comparison",
                            "match": r.event_ticker.split("-", 1)[-1], "bet": f"{r.contracts:.0f} contracts filled",
                            "price": None, "result": "settled" if pd.notna(r.pnl) else "open",
                            "cents": round(100 * r.pnl / r.contracts, 2) if pd.notna(r.pnl) and r.contracts else None})
            continue
        if key.startswith("kalshi_blend"):
            d = d[d["bet"].astype(str) == "True"]
        when = d.get("decided_utc", d.get("open_utc", pd.Series([""] * len(d))))
        d = d.assign(when=pd.to_datetime(when, utc=True, errors="coerce"))
        d = d[d["when"] >= since]
        for r in d.itertuples():
            ticker = getattr(r, "backed_ticker", None) or getattr(r, "favourite_ticker", None) or getattr(r, "opponent_ticker", None) or getattr(r, "ticker", "")
            match = str(getattr(r, "event_ticker", "") or getattr(r, "match_event", "")).split("-", 1)[-1]
            cents = getattr(r, "clv_per_contract", None) if key.startswith(("kalshi_blend", "wall")) else getattr(r, "pnl_per_contract", None)
            side = getattr(r, "side", None)
            scored = getattr(r, "scored", True)
            counts = "counts" if str(scored) not in ("False", "false", "0") else f"comparison ({getattr(r, 'tour', '')})"
            dec.append({"when": r.when.strftime("%Y-%m-%d %H:%M"), "test": name, "counts": counts, "match": match,
                        "bet": f"{str(ticker).rsplit('-', 1)[-1]}{' ' + side.upper() if isinstance(side, str) else ''}",
                        "price": round(float(r.price), 2) if pd.notna(getattr(r, "price", None)) else None,
                        "result": str(getattr(r, "result", "") or "open") if str(getattr(r, "result", "")) in ("yes", "no") else "open",
                        "cents": round(100 * float(cents), 2) if cents is not None and pd.notna(cents) else None})
    dd = pd.DataFrame(dec, columns=["when", "test", "counts", "match", "bet", "price", "result", "cents"])
    dd = dd.sort_values("when", ascending=False).reset_index(drop=True)
    dd.insert(0, "id", [f"d{i + 1}" for i in range(len(dd))])
    dd.to_csv(out / "decisions.csv", index=False)

    vs = git(repo, "show", f"{REF}:market_history/vm_status.md")
    m = re.search(r"# Server status, (\S+)", vs)
    tests = re.search(r"Tests \((\w+)\): `([^`]*)`", vs)
    probs = vs.split("## Problems", 1)[1].split("##", 1)[0].strip().splitlines() if "## Problems" in vs else []
    status = [{"updated": m.group(1) if m else "", "tests": tests.group(1) if tests else "", "tests_line": tests.group(2) if tests else "",
               "problems": "; ".join(p.lstrip("- ").strip() for p in probs if p.strip()) or "none"}]
    (out / "status.json").write_text(json.dumps(status, indent=0) + "\n")
    print(f"tests {len(rows)}, history {len(h)}, decisions {len(dd)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
