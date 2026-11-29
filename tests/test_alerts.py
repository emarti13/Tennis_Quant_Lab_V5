"""Live paper alerts fire on the trackers' own decisions, once each, and are recorded even without a topic."""
import pandas as pd

import scripts.alerts as A
from tests.test_track_inplay_rules import log


class Api:
    def get(self, path, params=None):
        return {"milestones": [{"primary_event_tickers": ["EV"], "details": {"best_of": "3", "tournament_name": "WTA Test"}}]}

    def milestone(self, ev):
        return {"start_date": "2026-11-25T15:00:00Z"}


def test_inplay_alerts_once_per_rule_and_recorded(tmp_path, monkeypatch):
    monkeypatch.setattr(A, "ALERT_DIR", tmp_path)
    monkeypatch.setattr(A, "topic", lambda: None)
    w = A.InplayWatcher()
    rows = log().assign(polled_utc=lambda d: d["t"].astype(str)).drop(columns=["t"]).to_dict("records")
    now = pd.Timestamp("2026-11-20T11:31Z")
    assert w.check(Api(), w.add(rows), now) == 2                           # serve_out and breaker
    assert w.check(Api(), w.add([]) | {"EV"}, now) == 0                     # never twice
    rec = pd.read_csv(tmp_path / "2026-11-20.csv")
    assert set(rec["rule"]) == {"serve_out", "breaker"} and not rec["pushed"].any()


def test_wall_alert_only_on_the_first_wall_before_the_last_hour(tmp_path, monkeypatch):
    monkeypatch.setattr(A, "ALERT_DIR", tmp_path)
    monkeypatch.setattr(A, "topic", lambda: None)
    w = A.WallWatcher()
    row = {"ticker": "KXATPMATCH-26NOV25AAABBB-AAA", "series": "KXATPMATCH", "match_suffix": "26NOV25AAABBB",
           "yes_levels": "0.45:40;0.44:3000;0.43:50", "no_levels": "0.53:200;0.52:100", "best_yes_bid": 0.45, "best_no_bid": 0.53}
    assert w.check(Api(), [row], pd.Timestamp("2026-11-25T14:30Z")) == 0      # inside the last hour
    assert w.check(Api(), [row], pd.Timestamp("2026-11-25T10:00Z")) == 1
    assert w.check(Api(), [row], pd.Timestamp("2026-11-25T10:05Z")) == 0      # first wall only


def test_discord_webhook_gets_the_alert_and_other_addresses_are_ignored(tmp_path, monkeypatch):
    monkeypatch.setattr(A, "ALERT_DIR", tmp_path)
    sent = []

    class R:
        ok = True

    monkeypatch.setattr(A.requests, "post", lambda url, **kw: sent.append((url, kw)) or R())
    monkeypatch.setattr(A, "topic", lambda: None)
    monkeypatch.setenv("DISCORD_WEBHOOK_URL", "https://discord.com/api/webhooks/1/abc")
    assert A.send("breaker", "KXWTAMATCH-26NOV25AAABBB", "KXWTAMATCH-26NOV25AAABBB-AAA", "", 0.41, "sets 1-1 games 5-5", pd.Timestamp("2026-11-25T10:00Z"))
    url, kw = sent[0]
    assert url.endswith("/webhooks/1/abc") and "WTA breaker" in kw["json"]["content"] and "AAA" in kw["json"]["content"]
    assert kw["json"]["allowed_mentions"] == {"parse": []}
    monkeypatch.setenv("DISCORD_WEBHOOK_URL", "https://example.com/hook")
    sent.clear()
    assert not A.send("breaker", "E-X", "E-X-A", "", 0.5, "x", pd.Timestamp("2026-11-25T10:01Z"))
    assert sent == []
