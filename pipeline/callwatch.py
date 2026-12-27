"""Live alerts for our open calls during the session (private, bot chat): trade cards and Conviction Stack calls
(11 Dec 2026, Umer: "notification of which stock is in buy range, sell range, hit target on our calls; make sure our
calls are done when they are needed").

The evening swing scan makes the calls; this module carries them into the next sessions:
- export(st) (end of swing.scan): the open calls -> state/calls_watch.enc, ENCRYPTED with the bot token (pf.encrypt;
  the repo is public), pushed by swing.yml to the branch 'calls'.
- the news loop reads that file from the branch every 10 minutes (raw URL, decrypted with the same token) and, each
  pass in the session (09:32-16:35, once trading has started), checks live prices:
    trade card   in_range  price inside the buy range (limit orders, valid 5 sessions)
                 stop      price below the closing stop (counts only on the close: says so)
                 target1 / target2   price at the target band (1% under the level)
                 void      a waiting card fell through its range to below the stop
    Conviction A buy_day   the session after the call: the price at the open and how it compares with the call's
                           close; 'limit' when it opens 9%+ up (the test skipped days locked at the limit)
- plan(): one "Today's plan" message at 09:05 on trading days: Conviction buys at the open, trade cards waiting
  for their range (with the range and stop), open cards with their stop and target.
Each event once per call; every alert logged with its price (state call_log, private and sealed).
"""
from __future__ import annotations

import json
import os
import time
from datetime import datetime, timedelta

from .common import ROOT, esc, in_window, log

FILE = ROOT / "state" / "calls_watch.enc"
BRANCH = "calls"
_CACHE: dict = {"t": 0.0, "data": None}
REFRESH = 600


# ---------------------------------------------------------------- export (swing job)
def build(st: dict, sess: str) -> dict:
    calls, sbook = [], []
    for c in st.get("trade_cards") or []:
        if c.get("status") in ("waiting", "open") and not c.get("quiet"):
            calls.append({"kind": "trade", "sym": c["sym"], "date": c["date"], "status": c["status"],
                          "lo": c.get("lo"), "hi": c.get("hi"), "stop": c.get("stop"), "t1": c.get("t1"),
                          "t2": c.get("t2"), "close": c.get("close"), "entry": c.get("entry")})
    for e in st.get("conviction") or []:
        if e.get("status") == "open" and e.get("grade", "A") == "A":
            calls.append({"kind": "conviction", "sym": e["sym"], "date": e["date"], "close": e.get("close"),
                          "label": e.get("label")})
    try:
        from . import swingcall
        calls += swingcall.export_calls(st)
        sbook = swingcall.book(st)
    except Exception:  # noqa: BLE001
        log.exception("call watch: swing calls not added")
    nxt = None
    try:  # two-engine portfolio: open and pending calls, closed ones of the last 30 days (sell reminders)
        from . import engines
        est = engines.load()
        calls += engines.export_calls(est)
        nxt = engines.next_decision(est)
    except Exception:  # noqa: BLE001
        log.exception("call watch: two-engine calls not added")
    lv = {}
    try:  # price levels per stock for the owner's positions (positions.levels_check): dividend, peak, 200-day
        from . import positions
        lv = positions.levels_export(sess)
    except Exception:  # noqa: BLE001
        log.exception("call watch: position levels not added")
    hv = {}
    try:  # one house view per share (houseview.py) for /trade in the news loop
        from . import engines, houseview, predict
        hv = {s: houseview.line(h) for s, h in houseview.build(st, engines.load(), predict._read(predict.LIST_FILE)).items()}
    except Exception:  # noqa: BLE001
        log.exception("call watch: house view not added")
    return {"session": sess, "made": int(time.time()), "calls": calls, "engine_next": nxt, "levels": lv, "swing_book": sbook, "house": hv}


def export(st: dict, sess) -> int:
    """Writes the encrypted file; returns the number of calls. Never raises."""
    try:
        from . import pf
        d = build(st, f"{sess:%Y-%m-%d}")
        if not os.getenv("TELEGRAM_BOT_TOKEN", "").strip():
            log.info("call watch: no bot token, file not written")
            return 0
        FILE.parent.mkdir(parents=True, exist_ok=True)
        FILE.write_text(pf.encrypt(json.dumps(d)), encoding="utf-8")
        log.info("call watch: %d open calls written", len(d["calls"]))
        return len(d["calls"])
    except Exception:  # noqa: BLE001
        log.exception("call watch export failed")
        return 0


# ---------------------------------------------------------------- import (news loop)
def _fetch() -> str | None:
    from .common import http
    repo = os.getenv("GITHUB_REPOSITORY") or "4umr/psx-news-pipeline"
    try:
        r = http().get(f"https://raw.githubusercontent.com/{repo}/{BRANCH}/calls_watch.enc",
                       params={"t": int(time.time() // REFRESH)}, timeout=20)
        if r.status_code == 200 and r.text.strip():
            return r.text
        log.info("call watch: branch file not available (HTTP %s)", r.status_code)
    except Exception as e:  # noqa: BLE001
        log.info("call watch: fetch failed: %s", e)
    return None


def load(force: bool = False) -> dict | None:
    if not force and _CACHE["data"] is not None and time.time() - _CACHE["t"] < REFRESH:
        return _CACHE["data"]
    from . import pf
    txt = _fetch() or (FILE.read_text(encoding="utf-8") if FILE.exists() else None)
    if not txt:
        return _CACHE["data"]
    try:
        _CACHE.update(t=time.time(), data=json.loads(pf.decrypt(txt)))
    except Exception:  # noqa: BLE001
        log.warning("call watch: file could not be read (key or format)")
        _CACHE["t"] = time.time()
    return _CACHE["data"]


# ---------------------------------------------------------------- events
def _f(x) -> str:
    return f"{x:,.2f}"


def events(c: dict, price: float, prev_close: float | None, today: str) -> list[tuple[str, str]]:
    out = []
    if c["kind"] == "trade":
        lo, hi, stop, t1, t2 = c.get("lo"), c.get("hi"), c.get("stop"), c.get("t1"), c.get("t2")
        if c["date"] >= today:
            return out  # made tonight / today: nothing to watch yet
        if c["status"] == "waiting" and lo and hi and lo <= price <= hi:
            out.append(("in_range", f"is in its buy range ({_f(lo)} to {_f(hi)}). Stop {_f(stop)} on a closing basis"
                                    + (f", target 1 {_f(t1)}" if t1 else "")))
        if stop and price < stop:
            if c["status"] == "waiting":
                out.append(("void", f"fell through its buy range to below the stop {_f(stop)}: the card is void, do not buy"))
            else:
                out.append(("stop", f"is below the stop {_f(stop)}. The stop counts on the CLOSE: if it closes below, exit"))
        if t1 and price >= t1 * 0.99 and c["status"] == "open":
            out.append(("target1", f"reached target 1 ({_f(t1)}): the plan holds up to 60 sessions (selling at a "
                                   "target halved the gain in tests); keep the stop as it is"
                                   + (f"; target 2 is {_f(t2)}" if t2 else "")))
        if t2 and price >= t2 * 0.99 and c["status"] == "open":
            out.append(("target2", f"reached target 2 ({_f(t2)})"))
    elif c["kind"] == "swing":
        t, x = c.get("target"), c.get("stop")
        if c["status"] == "open" and t and price >= t:
            out.append(("target1", f"is at the swing target {_f(t)}. If it closes there, sell at the next open"))
        if c["status"] == "open" and x and price <= x:
            out.append(("stop", f"is under the swing exit {_f(x)}. It counts on the CLOSE: if it closes there, sell at the next open"))
    elif c["kind"] == "conviction":
        if c["date"] >= today:
            return out
        base = prev_close or c.get("close")
        chg = (price / base - 1) * 100 if base else None
        txt = (f"Conviction A buy day: trading at {_f(price)}"
               + (f" ({chg:+.1f}% vs the close)" if chg is not None else "")
               + ". The tested entry is today's open, held 60 sessions")
        if chg is not None and chg >= 9.0:
            txt += ". It is near the upper limit: the test skipped days locked up all day, so do not chase"
        out.append(("buy_day", txt))
    return out


def _sessions_since(day: str, today: datetime) -> int:
    d = datetime.strptime(day, "%Y-%m-%d")
    n, x = 0, d
    while x.date() < today.date():
        x += timedelta(days=1)
        if x.weekday() < 5:
            n += 1
    return n


def check(now, state, cfg: dict, view: list[dict]) -> str | None:
    """One pass: the alert message or None (weekdays 09:32-16:35, once trading has started)."""
    conf = cfg.get("call_alerts") or {}
    if not conf.get("enabled", True) or now.weekday() > 4 or not in_window(now, "09:32", "16:35"):
        return None
    moving = sum(1 for r in view or [] if r.get("CurrentPrice") and r.get("LDCP") and abs(r["CurrentPrice"] - r["LDCP"]) >= 0.006)
    if moving < 20:
        return None
    from . import watchers
    if watchers.view_session(view, state, now) == "previous" or not watchers.trading_started(now, view):
        return None
    d = load()
    calls = (d or {}).get("calls") or []
    today = f"{now:%Y-%m-%d}"
    # conviction: only on the first session after the call; trade cards: while waiting / open
    calls = [c for c in calls if c["kind"] in ("trade", "swing") or (c["kind"] == "conviction" and _sessions_since(c["date"], now) == 1)]
    if not calls:
        return None
    from .levelwatch import live_prices
    px, src = live_prices(view, {c["sym"] for c in calls})
    prev = {r["company_code"]: r.get("LDCP") for r in view or [] if r.get("company_code")}
    done = state.data.setdefault("call_alerts", {})
    lines = []
    for c in calls:
        p = px.get(c["sym"])
        if not p:
            continue
        if c["kind"] == "trade" and c["status"] == "waiting" and f"trade:{c['sym']}:{c['date']}:in_range" in done:
            c = {**c, "status": "open"}  # it came into the range earlier: from now on watch its stop and targets
        for ev, txt in events(c, p, prev.get(c["sym"]), today):
            key = f"{c['kind']}:{c['sym']}:{c['date']}:{ev}" + (f":{today}" if ev == "stop" else "")
            if key in done:
                continue
            done[key] = f"{now:%Y-%m-%d %H:%M}"
            lg = state.data.setdefault("call_log", [])
            lg.append({"d": today, "t": f"{now:%H:%M}", "sym": c["sym"], "kind": c["kind"], "ev": ev, "px": round(p, 2),
                       "kse": (view[0].get("CurrentIndex") if view else None)})
            state.data["call_log"] = lg[-600:]
            name = {"trade": "Trade card", "swing": "Swing call"}.get(c["kind"], "Conviction")
            lines.append(f"<b>{esc(c['sym'])}</b> Rs {p:,.2f} {esc(txt)}. <i>{name} of {c['date'][8:]}/{c['date'][5:7]}</i>")
    cut = f"{now - timedelta(days=90):%Y-%m-%d}"
    for k in [k for k, v in done.items() if v[:10] < cut]:
        del done[k]
    if not lines:
        return None
    log.info("call alerts: %d", len(lines))
    return (f"<b>Our calls · {now:%H:%M}</b>\n" + "\n".join(lines)
            + f"\n\n<i>{src}. Trade cards: chart levels, only after strong results; Conviction A: tested "
              "(+14.6% vs similar stocks over 60 sessions on average, 2010-2026). Not investment advice.</i>")


def plan(now, state, cfg: dict) -> str | None:
    """'Today's plan' once at 09:05 on weekdays when there are open calls."""
    conf = cfg.get("call_alerts") or {}
    if not conf.get("enabled", True) or now.weekday() > 4 or not in_window(now, conf.get("plan_at", "09:05"), "09:30"):
        return None
    from .marketcal import holiday
    if holiday(now.date()):
        return None
    flag = f"callplan:{now:%Y-%m-%d}"
    if state.flag(flag):
        return None
    d = load(force=True)
    if d is None:
        return None
    state.set_flag(flag)   # flags hold a time stamp (number): State.save prunes them by age
    calls = d.get("calls") or []
    buys = [c for c in calls if c["kind"] == "conviction" and _sessions_since(c["date"], now) == 1]
    wait = [c for c in calls if c["kind"] == "trade" and c["status"] == "waiting" and c["date"] < f"{now:%Y-%m-%d}"]
    held = [c for c in calls if c["kind"] == "trade" and c["status"] == "open"]
    from . import positions
    eng = positions.plan_lines(state, d, now)
    sw = [c for c in calls if c["kind"] == "swing" and c["date"] < f"{now:%Y-%m-%d}"]
    if not (buys or wait or held or eng or sw):
        return None
    L = [f"<b>Today's plan · {now:%a %d %b}</b>"]
    if buys:
        L += ["", "<b>Buy at the open (Conviction A)</b>"] + [
            f"{esc(c['sym'])}: called at the close of {c['date'][8:]}/{c['date'][5:7]} (Rs {_f(c['close'])}). Skip it if it is "
            "locked at the upper limit." for c in buys]
    sb, ss = [c for c in sw if c["status"] == "waiting"], [c for c in sw if c["status"] == "selling"]
    if sb:
        L += ["", "<b>Swing calls: buy at the open</b>"] + [
            f"{esc(c['sym'])}: buy up to Rs {_f(c.get('limit') or c['close'] * 1.02)}, not above. Target Rs {_f(c.get('target') or c['close'] * 1.15)}, exit on a close under Rs {_f(c.get('stop') or c['close'] * 0.85)}. One eighth of the swing money." for c in sb]
    if ss:
        L += ["", "<b>Swing calls: SELL at the open</b>"] + [f"{esc(c['sym'])}: {esc(c.get('why') or '')}, bought at Rs {_f(c['entry'])}" for c in ss]
    if wait:
        L += ["", "<b>Limit orders (trade cards, valid 5 sessions)</b>"] + [
            f"{esc(c['sym'])}: buy {_f(c['lo'])} to {_f(c['hi'])}, stop {_f(c['stop'])} on the close"
            + (f", target 1 {_f(c['t1'])}" if c.get("t1") else "") for c in wait]
    if held:
        L += ["", "<b>Open trades</b>"] + [
            f"{esc(c['sym'])}: in at {_f(c['entry']) if c.get('entry') else 'the range'}, stop {_f(c['stop'])} on the close"
            + (f", target 1 {_f(c['t1'])}" if c.get("t1") else "") for c in held]
    L += eng
    L += ["", "<i>You get a message when a price reaches a range, a stop or a target, and when the model sells a "
          "stock you hold (/bought SYM). Not investment advice.</i>"]
    return "\n".join(L)
