"""Log Kalshi tennis prices together with the live score, during matches (research data).

Usage:  python scripts/log_kalshi_live.py [--minutes 0 (forever)] [--interval 10]

Kalshi's history gives prices but not the score; an in-play model needs both at the same
moment. Every interval, for each open Kalshi tennis match (ATP, Challenger, WTA) whose match
milestone has started and not finished, this records the score from Kalshi's public live data
(sets, games in the current set, point score in the current game, set scores so far, server,
advantage, status) and each player's running match statistics (points won, serve points won and
lost, first and second serves in, aces, double faults, break points), next to both players'
best bid and ask. The running points-won totals change by one per point, so polling every 10 s
gives a timestamped point-by-point record. Public endpoints only: no account, no key, no orders.

Files written before 2026-10-31 08:00 UTC used games_1/games_2 for what is the point score
(Kalshi's current_round_score); they have no points_* or statistics columns.

Every 5 minutes it also records every open market's quote, before and during play, in
market_history/kalshi/live_scores/prematch/YYYY-MM-DD.csv (from the same listing call), so a
next-round price can be followed from the moment the previous match ends.

A second thread (every 5 minutes, its own throttled client) records, for every open Kalshi tennis
market in the match-winner series and in the game-spread, total-games and set-winner series:
- the quotes of the spread / total / set markets in market_history/kalshi/live_scores/props/YYYY-MM-DD.csv;
- the order book in market_history/kalshi/live_scores/orderbook/YYYY-MM-DD.csv: the 10 price levels
  nearest the best price on each side (YES bids and NO bids, "price:size;..."), and each side's total
  resting size. A row is written only when the book changed since the last row for that market.
The match_suffix column (event ticker after the series, e.g. 26NOV06FRIALC) ties a spread, total or
set market to its match-winner event. While an ATP or WTA match is in play, its spread, total-games and
set-winner quotes are also recorded at every poll (10 s) in live_scores/props_live/YYYY-MM-DD.csv, to measure
how long these thin markets take to follow the match-winner price.

Output (append-only): market_history/kalshi/live_scores/YYYY-MM-DD.csv (UTC day), and
market_history/kalshi/live_scores/state.json (milestones found, matches finished).
A match is watched from 10 minutes before its milestone start until Kalshi reports it ended.
"""
from __future__ import annotations

import argparse
import json
import sys
import threading
import time
from pathlib import Path

import pandas as pd
import requests

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))
from scripts.paper_trade_kalshi import Kalshi  # noqa: E402
from scripts.alerts import InplayWatcher, WallWatcher  # noqa: E402

INPLAY_ALERTS = InplayWatcher()                                   # live paper alerts (scripts/alerts.py)

SERIES = ("KXATPMATCH", "KXATPCHALLENGERMATCH", "KXWTAMATCH", "KXWTACHALLENGERMATCH")
OUT_DIR = BASE / "market_history" / "kalshi" / "live_scores"
WATCH_BEFORE_MIN = 10
PREMATCH_EVERY_MIN = 5
NOT_STARTED_RECHECK_S = 60
API_PAUSE_S = 0.25          # between requests (the paper trader keeps its own 0.6 s)
PRE_COLS = ["polled_utc", "series", "event_ticker", "ticker", "competitor", "start_date", "bid", "ask", "last", "volume"]
EXTRA_SERIES = ("KXATPGSPREAD", "KXATPGTOTAL", "KXWTAGSPREAD", "KXWTAGTOTAL", "KXATPSETWINNER", "KXWTASETWINNER")
BOOK_EVERY_MIN = 5
BOOK_LEVELS = 10
PROP_COLS = ["polled_utc", "series", "event_ticker", "match_suffix", "ticker", "yes_sub_title", "line", "strike_type",
             "bid", "ask", "last", "volume", "open_interest"]
BOOK_COLS = ["polled_utc", "series", "ticker", "match_suffix", "best_yes_bid", "best_no_bid", "yes_total", "no_total",
             "yes_levels", "no_levels"]
FINISHED = {"closed", "ended", "finished", "complete", "completed", "cancelled", "canceled"}
STATS = ("points_won", "service_points_won", "service_points_lost", "first_serve_successful",
         "second_serve_successful", "first_serve_points_won", "second_serve_points_won", "aces",
         "double_faults", "breakpoints_won", "total_breakpoints", "tiebreaks_won")
COLS = (["polled_utc", "series", "event_ticker", "milestone_id", "status", "match_status", "widget_status",
         "server", "advantage", "sets_1", "sets_2", "games_1", "games_2", "points_1", "points_2",
         "round_scores_1", "round_scores_2", "competitor_1", "competitor_2"]
        + [f"{k}_{i}" for i in (1, 2) for k in STATS]
        + ["ticker_1", "bid_1", "ask_1", "ticker_2", "bid_2", "ask_2"])


def _f(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def live_details(api: Kalshi, milestone: dict) -> dict:
    return api.get(f"/live_data/{milestone['type']}/milestone/{milestone['id']}").get("live_data", {}).get("details", {})


def load_state() -> dict:
    p = OUT_DIR / "state.json"
    return json.loads(p.read_text()) if p.exists() else {"events": {}}


def save_state(state: dict) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "state.json").write_text(json.dumps(state, indent=1, sort_keys=True) + "\n")


def row_for(series: str, event: str, ms: dict, d: dict, markets: list[dict], now: pd.Timestamp) -> dict:
    """One log row: the score from live data, each competitor's market quote (matched by the
    market's tennis_competitor id; falls back to the market order)."""
    c1, c2 = d.get("competitor1_id"), d.get("competitor2_id")
    by_comp = {(m.get("custom_strike") or {}).get("tennis_competitor"): m for m in markets}
    m1, m2 = by_comp.get(c1), by_comp.get(c2)
    if m1 is None or m2 is None:
        m1, m2 = (markets + [None, None])[:2]
    scores = lambda k: json.dumps([s.get("score") for s in (d.get(k) or [])])  # noqa: E731
    games = lambda k: ((d.get(k) or [{}])[-1]).get("score")  # noqa: E731   current (last) set
    stats = {f"{k}_{i}": (d.get(f"competitor{i}_statistics") or {}).get(k) for i in (1, 2) for k in STATS}
    return {"polled_utc": now.isoformat(), "series": series, "event_ticker": event, "milestone_id": ms.get("id"),
            "status": d.get("status"), "match_status": d.get("match_status"), "widget_status": d.get("widget_status"),
            "server": d.get("server"), "advantage": d.get("advantage"),
            "sets_1": d.get("competitor1_overall_score"), "sets_2": d.get("competitor2_overall_score"),
            "games_1": games("competitor1_round_scores"), "games_2": games("competitor2_round_scores"),
            "points_1": d.get("competitor1_current_round_score"), "points_2": d.get("competitor2_current_round_score"),
            "round_scores_1": scores("competitor1_round_scores"), "round_scores_2": scores("competitor2_round_scores"),
            "competitor_1": c1, "competitor_2": c2, **stats,
            "ticker_1": m1 and m1.get("ticker"), "bid_1": m1 and _f(m1.get("yes_bid_dollars")), "ask_1": m1 and _f(m1.get("yes_ask_dollars")),
            "ticker_2": m2 and m2.get("ticker"), "bid_2": m2 and _f(m2.get("yes_bid_dollars")), "ask_2": m2 and _f(m2.get("yes_ask_dollars"))}


def _append(folder: Path, day: str, df: pd.DataFrame) -> Path:
    """Append to the day's file; if that file was started with other columns (a code update
    during the day), continue in day-v2, day-v3, ... so no file mixes two layouts."""
    n = 1
    while True:
        path = folder / (f"{day}.csv" if n == 1 else f"{day}-v{n}.csv")
        if not path.exists():
            df.to_csv(path, index=False)
            return path
        with open(path) as f:
            if f.readline().rstrip("\n").split(",") == list(df.columns):
                df.to_csv(path, mode="a", header=False, index=False)
                return path
        n += 1


def read_log(path) -> pd.DataFrame:
    """Read a live-score log, including the one day (2026-11-01) whose file mixes the 23-column
    layout (before that day's update) with the 49-column one appended without a header."""
    import csv
    import gzip
    opener = gzip.open if str(path).endswith(".gz") else open
    with opener(path, "rt", newline="") as f:
        rows = list(csv.reader(f))
    head, out, extra = rows[0], [], []
    for r in rows[1:]:
        (out if len(r) == len(head) else extra).append(r)
    frames = [pd.DataFrame(out, columns=head)]
    if extra and len(extra[0]) == len(COLS):
        frames.append(pd.DataFrame([r for r in extra if len(r) == len(COLS)], columns=COLS))
    df = pd.concat(frames, ignore_index=True).replace("", None)
    for c in df.columns:
        num = pd.to_numeric(df[c], errors="coerce")
        if num.notna().sum() == df[c].notna().sum():            # every value is a number
            df[c] = num
    return df


def prematch_rows(series: str, markets: list[dict], state: dict, now: pd.Timestamp) -> list[dict]:
    """Every open market's quote, before and during play (from the same listing call: no extra
    requests). With the live log's start and end times this shows how a next-round price moves
    once the previous match is over."""
    out = []
    for m in markets:
        ms = (state["events"].get(m["event_ticker"]) or {}).get("milestone") or {}
        out.append({"polled_utc": now.isoformat(), "series": series, "event_ticker": m["event_ticker"],
                    "ticker": m.get("ticker"), "competitor": (m.get("custom_strike") or {}).get("tennis_competitor"),
                    "start_date": ms.get("start_date"), "bid": _f(m.get("yes_bid_dollars")), "ask": _f(m.get("yes_ask_dollars")),
                    "last": _f(m.get("last_price_dollars")), "volume": _f(m.get("volume_fp", m.get("volume")))})
    return out


def poll_once(api: Kalshi, state: dict, now: pd.Timestamp) -> dict:
    rows, failed, watched = [], 0, 0
    live_suffixes: set[str] = set()                               # ATP / WTA matches in play: their thin markets are polled too
    last = state.get("last_prematch_utc")
    prematch_due = last is None or now - pd.Timestamp(last) >= pd.Timedelta(minutes=PREMATCH_EVERY_MIN)
    pre = []
    for series in SERIES:
        try:
            markets = api.open_markets(series)
        except RuntimeError:
            failed += 1
            continue
        if prematch_due:
            pre += prematch_rows(series, markets, state, now)
        by_event: dict[str, list] = {}
        for m in markets:
            by_event.setdefault(m["event_ticker"], []).append(m)
        for event, ms_list in by_event.items():
            e = state["events"].setdefault(event, {"milestone": None, "finished": False})
            if e["finished"]:
                continue
            try:
                if e["milestone"] is None:
                    e["milestone"] = api.milestone(event)
                ms = e["milestone"]
                if not ms or not ms.get("start_date"):
                    continue
                if now < pd.Timestamp(ms["start_date"]) - pd.Timedelta(minutes=WATCH_BEFORE_MIN):
                    continue
                # a match past its scheduled time but not started yet ("followed by" scheduling)
                # is re-checked once a minute, not every poll: dozens of them made each poll take ~30 s
                waiting = e.get("not_started_checked_utc")
                if waiting and now - pd.Timestamp(waiting) < pd.Timedelta(seconds=NOT_STARTED_RECHECK_S):
                    continue
                d = live_details(api, ms)
            except (RuntimeError, requests.HTTPError):
                failed += 1
                continue
            status = str(d.get("status") or "").lower()
            if status == "not_started" and not d.get("match_status"):
                e["not_started_checked_utc"] = now.isoformat()
                continue
            e.pop("not_started_checked_utc", None)
            watched += 1
            if series in ("KXATPMATCH", "KXWTAMATCH"):
                live_suffixes.add(match_suffix(event))
            # re-read this match's quotes right after its score: the listing above can be tens of
            # seconds older, which made breaks look under-priced (docs/experiments/2026-11-03-inplay-breaks.md)
            fresh = []
            for m in ms_list:
                try:
                    fresh.append({**m, **(api.get(f"/markets/{m['ticker']}").get("market") or {})})
                except (RuntimeError, requests.HTTPError):
                    fresh.append(m)
            rows.append(row_for(series, event, ms, d, fresh, now))
            if status in FINISHED or str(d.get("match_status") or "").lower() in FINISHED:
                e["finished"] = True
    if rows:
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        _append(OUT_DIR, f"{now:%Y-%m-%d}", pd.DataFrame(rows, columns=COLS))
        try:
            touched = INPLAY_ALERTS.add([r for r in rows if r["series"] in ("KXATPMATCH", "KXWTAMATCH", "KXATPCHALLENGERMATCH")])
            INPLAY_ALERTS.check(api, touched, now)
            INPLAY_ALERTS.forget_finished({ev for ev, e in state["events"].items() if e.get("finished")})
        except Exception as exc:                                   # alerts never stop the logger
            print(f"{now.isoformat()} alerts failed: {exc}", flush=True)
    live_props = []
    if live_suffixes:
        # the spread, total-games and set-winner markets of matches in play, every poll (10 s), to measure how
        # long they take to follow the match-winner price (the user's observation, 2026-11-25)
        for es in EXTRA_SERIES:
            try:
                live_props += [prop_row(es, m, now) for m in api.open_markets(es) if match_suffix(m.get("event_ticker")) in live_suffixes]
            except RuntimeError:
                failed += 1
    if live_props:
        (OUT_DIR / "props_live").mkdir(parents=True, exist_ok=True)
        _append(OUT_DIR / "props_live", f"{now:%Y-%m-%d}", pd.DataFrame(live_props, columns=PROP_COLS))
    if pre:
        (OUT_DIR / "prematch").mkdir(parents=True, exist_ok=True)
        _append(OUT_DIR / "prematch", f"{now:%Y-%m-%d}", pd.DataFrame(pre, columns=PRE_COLS))
        state["last_prematch_utc"] = now.isoformat()
    return {"rows": len(rows), "live_matches": watched, "prematch_quotes": len(pre), "live_prop_quotes": len(live_props),
            "failures": failed, "api_calls": api.calls}


def match_suffix(event_ticker: str) -> str:
    return str(event_ticker).split("-", 1)[1] if "-" in str(event_ticker) else ""


def _levels(raw) -> list[tuple[float, float]]:
    """[["0.4200", "15.00"], ...] -> [(0.42, 15.0), ...], best (highest) price first."""
    out = []
    for lv in raw or []:
        p, q = _f(lv[0]) if len(lv) > 0 else None, _f(lv[1]) if len(lv) > 1 else None
        if p is not None and q is not None and q > 0:
            out.append((p, q))
    return sorted(out, key=lambda x: -x[0])


def book_row(series: str, ticker: str, event_ticker: str, book: dict, now: pd.Timestamp) -> dict:
    y, n = _levels(book.get("yes_dollars")), _levels(book.get("no_dollars"))
    fmt = lambda lv: ";".join(f"{p:.2f}:{q:g}" for p, q in lv[:BOOK_LEVELS])  # noqa: E731
    return {"polled_utc": now.isoformat(), "series": series, "ticker": ticker, "match_suffix": match_suffix(event_ticker),
            "best_yes_bid": y[0][0] if y else None, "best_no_bid": n[0][0] if n else None,
            "yes_total": round(sum(q for _, q in y), 2), "no_total": round(sum(q for _, q in n), 2),
            "yes_levels": fmt(y), "no_levels": fmt(n)}


def prop_row(series: str, m: dict, now: pd.Timestamp) -> dict:
    return {"polled_utc": now.isoformat(), "series": series, "event_ticker": m.get("event_ticker"),
            "match_suffix": match_suffix(m.get("event_ticker")), "ticker": m.get("ticker"), "yes_sub_title": m.get("yes_sub_title"),
            "line": _f(m.get("floor_strike")), "strike_type": m.get("strike_type"),
            "bid": _f(m.get("yes_bid_dollars")), "ask": _f(m.get("yes_ask_dollars")), "last": _f(m.get("last_price_dollars")),
            "volume": _f(m.get("volume_fp", m.get("volume"))), "open_interest": _f(m.get("open_interest_fp", m.get("open_interest")))}


def books_once(api: Kalshi, last_seen: dict, now: pd.Timestamp) -> dict:
    """One sweep: quotes of the spread / total / set markets, and every open market's order book
    (written only when it changed since the last row for that market)."""
    props, books, failed = [], [], 0
    for series in SERIES + EXTRA_SERIES:
        try:
            markets = api.open_markets(series)
        except RuntimeError:
            failed += 1
            continue
        if series in EXTRA_SERIES:
            props += [prop_row(series, m, now) for m in markets]
        for m in markets:
            try:
                book = api.get(f"/markets/{m['ticker']}/orderbook").get("orderbook_fp") or {}
            except (RuntimeError, requests.HTTPError):
                failed += 1
                continue
            row = book_row(series, m["ticker"], m["event_ticker"], book, now)
            sig = (row["yes_levels"], row["no_levels"], row["yes_total"], row["no_total"])
            if last_seen.get(m["ticker"]) != sig:
                books.append(row)
                last_seen[m["ticker"]] = sig
    day = f"{now:%Y-%m-%d}"
    if props:
        (OUT_DIR / "props").mkdir(parents=True, exist_ok=True)
        _append(OUT_DIR / "props", day, pd.DataFrame(props, columns=PROP_COLS))
    if books:
        (OUT_DIR / "orderbook").mkdir(parents=True, exist_ok=True)
        _append(OUT_DIR / "orderbook", day, pd.DataFrame(books, columns=BOOK_COLS))
    return {"prop_quotes": len(props), "book_rows": len(books), "book_failures": failed, "rows": books}


def books_loop(stop: threading.Event) -> None:
    api, last_seen = Kalshi(pause=API_PAUSE_S), {}
    walls = WallWatcher()
    while not stop.is_set():
        started = time.time()
        now = pd.Timestamp.now(tz="UTC").floor("s")
        try:
            info = books_once(api, last_seen, now)
            try:
                info["wall_alerts"] = walls.check(api, info.pop("rows", []), now)
            except Exception as exc:                                   # alerts never stop the sweep
                info["wall_alerts"] = f"failed: {exc}"
            print(f"{now.isoformat()} books {json.dumps(info)}", flush=True)
        except Exception as exc:                               # keep going; the next sweep retries
            print(f"{now.isoformat()} books sweep failed: {exc}", flush=True)
        stop.wait(max(0.0, BOOK_EVERY_MIN * 60 - (time.time() - started)))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--minutes", type=float, default=0, help="stop after this long (0 = run forever)")
    ap.add_argument("--interval", type=float, default=10)
    ap.add_argument("--no-books", action="store_true", help="do not record order books and spread/total quotes")
    args = ap.parse_args()
    api, state = Kalshi(pause=API_PAUSE_S), load_state()
    stop = threading.Event()
    if not args.no_books:
        threading.Thread(target=books_loop, args=(stop,), daemon=True, name="books").start()
    end = time.time() + args.minutes * 60 if args.minutes else None
    while True:
        started = time.time()
        now = pd.Timestamp.now(tz="UTC").floor("s")
        try:
            info = poll_once(api, state, now)
            save_state(state)
            print(f"{now.isoformat()} {json.dumps(info)}", flush=True)
        except Exception as exc:                               # keep logging; the next poll retries
            print(f"{now.isoformat()} poll failed: {exc}", flush=True)
        if end is not None and time.time() >= end:
            stop.set()
            return 0
        time.sleep(max(0.0, args.interval - (time.time() - started)))


if __name__ == "__main__":
    raise SystemExit(main())
