"""Live paper alerts: a phone notification the moment a registered rule fires (paper only, no orders).

Sent to a Discord channel through its webhook (DISCORD_WEBHOOK_URL in ops/env: Channel settings,
Integrations, Webhooks, New Webhook, Copy Webhook URL), and/or through ntfy (https://ntfy.sh, free, no
account: NTFY_TOPIC in ops/env, with the ntfy app subscribed to that topic). ops/env is git-ignored and
lives on the server only; without either setting nothing is sent. Every alert is also appended to
market_history/kalshi/live_scores/alerts/YYYY-MM-DD.csv, so alerts can be checked against the trackers.

Rules alerted, with the trackers' own code and thresholds (one code path):
- in play (from the live logger's rows, every 10 s): fade, serve_out (WTA), breaker (WTA)
  (scripts/track_inplay_rules.py, registration 2026-11-18);
- before the match (from the order-book sweeps, every 5 min): the order-book wall
  (scripts/track_wall_rule.py, registration 2026-11-21).
"""
from __future__ import annotations

import csv
import os
import sys
from pathlib import Path

import pandas as pd
import requests

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))

ALERT_DIR = BASE / "market_history" / "kalshi" / "live_scores" / "alerts"
ALERT_COLS = ["sent_utc", "rule", "event", "ticker", "side", "price", "detail", "pushed"]
RULE_NAMES = {"fade": "In-play fade", "serve_out": "WTA serve-out", "breaker": "WTA breaker", "wall": "Order-book wall"}


def setting(name: str) -> str | None:
    v = os.environ.get(name)
    if v:
        return v.strip()
    env = BASE / "ops" / "env"
    if env.exists():
        for line in env.read_text().splitlines():
            if line.startswith(f"{name}="):
                v = line.split("=", 1)[1].split("#", 1)[0].strip().strip('"').strip("'")
                return v or None
    return None


def topic() -> str | None:
    return setting("NTFY_TOPIC")


def discord_webhook() -> str | None:
    """Only a Discord webhook address is used, so a typo can't post the alert anywhere else."""
    u = setting("DISCORD_WEBHOOK_URL")
    if u and (u.startswith("https://discord.com/api/webhooks/") or u.startswith("https://discordapp.com/api/webhooks/")):
        return u
    return None


def send(rule: str, event: str, ticker: str, side: str, price: float, detail: str, now: pd.Timestamp) -> bool:
    """Record the alert and push it to the phone (if a topic is set). Never raises."""
    title = f"[paper] {RULE_NAMES.get(rule, rule)}"
    body = f"{detail}\nBack {ticker.rsplit('-', 1)[-1]}{' ' + side if side else ''} at {price:.2f} ({event.split('-', 1)[-1]})"
    pushed = False
    hook = discord_webhook()
    if hook:
        try:
            r = requests.post(hook, json={"content": f"**{title}**\n{body}", "allowed_mentions": {"parse": []}}, timeout=10)
            pushed = r.ok or pushed
        except requests.RequestException:
            pass
    t = topic()
    if t:
        try:
            r = requests.post(f"https://ntfy.sh/{t}", data=body.encode("utf-8"),
                              headers={"Title": title, "Tags": "tennis", "Priority": "default"}, timeout=10)
            pushed = r.ok or pushed
        except requests.RequestException:
            pass
    try:
        ALERT_DIR.mkdir(parents=True, exist_ok=True)
        path = ALERT_DIR / f"{now:%Y-%m-%d}.csv"
        new = not path.exists()
        with open(path, "a", newline="") as f:
            w = csv.writer(f)
            if new:
                w.writerow(ALERT_COLS)
            w.writerow([now.isoformat(), rule, event, ticker, side, round(float(price), 4), detail, pushed])
    except OSError:
        pass
    return pushed


class InplayWatcher:
    """Keeps today's logged rows per match and alerts each in-play rule's first decision per match."""

    def __init__(self):
        self.rows: dict[str, list[dict]] = {}
        self.meta: dict[str, dict] = {}
        self.sent: set[tuple[str, str]] = set()

    def add(self, rows: list[dict]) -> set[str]:
        touched = set()
        for r in rows:
            self.rows.setdefault(r["event_ticker"], []).append(r)
            touched.add(r["event_ticker"])
        return touched

    def meta_for(self, api, event: str) -> dict:
        if event not in self.meta:
            try:
                ms = api.get("/milestones", {"related_event_ticker": event, "limit": 5}).get("milestones", [])
                ms = [x for x in ms if event in (x.get("primary_event_tickers") or [])] or ms
                det = (ms[0].get("details") or {}) if ms else {}
                self.meta[event] = {"best_of": det.get("best_of"), "tournament_name": det.get("tournament_name")}
            except Exception:                                          # no meta: decide with best of 3
                return {}
        return self.meta[event]

    def check(self, api, events: set[str], now: pd.Timestamp) -> int:
        from scripts import track_inplay_rules as R
        registered = pd.Timestamp(R.REGISTERED_DEFAULT)
        n = 0
        for ev in events:
            m = pd.DataFrame(self.rows.get(ev, []))
            if m.empty or "series" not in m:
                continue
            m["t"] = pd.to_datetime(m["polled_utc"], utc=True, errors="coerce")
            m["server"] = m["server"].astype(object).where(m["server"].notna(), None)
            try:
                decs = R.event_decisions(ev, m, self.meta_for(api, ev), registered)
            except Exception as exc:                                   # an alert must never stop the logger
                print(f"{now.isoformat()} alert check failed for {ev}: {exc}", flush=True)
                continue
            for d in decs:
                key = (ev, d["rule"])
                if key in self.sent or not d.get("scored", True):
                    continue
                self.sent.add(key)
                detail = f"{d['score']}; fair {d['fair_backed']:.2f}, market {d['mid_backed']:.2f}"
                send(d["rule"], ev, d["backed_ticker"], "", d["price"], detail, now)
                n += 1
        return n

    def forget_finished(self, finished: set[str]) -> None:
        for ev in finished:
            self.rows.pop(ev, None)


class WallWatcher:
    """Alerts the order-book wall rule's decision on each market, from the book sweeps."""

    def __init__(self):
        self.sent: set[str] = set()
        self.starts: dict[str, str | None] = {}

    def check(self, api, book_rows: list[dict], now: pd.Timestamp) -> int:
        from scripts import track_wall_rule as W
        registered = pd.Timestamp(W.REGISTERED_DEFAULT)
        if now < registered:
            return 0
        n = 0
        for r in book_rows:
            ticker = r["ticker"]
            if ticker in self.sent or r["series"] not in W.WINNER_SERIES:
                continue
            ev = f"{W.WINNER_SERIES[r['series']]}-{r['match_suffix']}"
            if ev not in self.starts:
                try:
                    ms = api.milestone(ev)
                    self.starts[ev] = (ms or {}).get("start_date")
                except Exception:
                    continue
            st = self.starts.get(ev)
            if not st:
                continue
            start = pd.Timestamp(st)
            if now > start - pd.Timedelta(minutes=W.LEAD_MIN):
                continue                                               # inside the last hour: the rule never decides here
            from types import SimpleNamespace
            if W.wall(SimpleNamespace(**r)) is None:
                continue
            self.sent.add(ticker)                                      # the rule decides on the first wall only
            dec = W.decide(pd.DataFrame([{**r, "t": now}]), start, registered)
            if dec is None:
                continue                                               # the ask is more than 3c above the wall: no bet
            detail = f"wall of {dec['wall_contracts']:.0f} at {dec['wall_price']:.2f}; starts {pd.Timestamp(st):%H:%M} UTC"
            send("wall", ev, ticker, dec["side"].upper(), dec["price"], detail, now)
            n += 1
        return n
