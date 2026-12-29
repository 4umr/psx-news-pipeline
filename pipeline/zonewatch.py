"""Accumulation zone alerts: a card when a share comes down into its accumulation zone (30 Dec 2026, owner's request:
"if one stock reaches the accumulation we will get a card notification: how much to accumulate and what to expect").

EVENING (Lab): `table` keeps the stored fair value of every large share the model can value (rightprice.py) in
state/lab/zones.json. A share is worked out again only when its figures change (new result, dividend, book value) or once a
week, so the values are up to date and do not move for any other reason.
SESSION (news loop, every pass): `check` compares live prices with that table.
  enter    price at or below 85% of fair value for 4 minutes, after being above it          -> one card
  steps    price reaches 77.5% and 70% of value (second and third buy)                      -> one line
  value    a new result moved the value and the price is no longer cheap: stop adding       -> one line
  target   price reached fair value, or a year has passed: the result against the KSE-100   -> one line
A share can enter again only after 85 days AND a price 5% above the line (as tested).
SAFE BY DEFAULT: no alert when the table is over 5 days old (said once), on the day of a new result before the value is
redone, or when the price does not fit yesterday's close (bonus, split, big dividend). A missed live alert is caught from the
evening's closing prices. Tested: research/fair_value/zone_alert.py (record in fairmodel.json, "alert").
Sent to the bot chat; `zone_watch.chat: channel` sends the entry cards to the community."""
from __future__ import annotations

import json
import time
from datetime import date, datetime

from .common import ROOT, esc, in_window, log
from .rightprice import BUY, DEEP, MODEL, rs

PATH = ROOT / "state" / "lab" / "zones.json"
MARK = "Yield 10%+"
STEPS = ((BUY, "first"), (round((BUY + DEEP) / 2, 4), "second"), (DEEP, "third"))
REARM, REST_DAYS, HOLD_DAYS, CONFIRM, MAX_AGE, MAX_CHECKS = 1.05 * BUY, 85, 365, 240, 5, 90
_PEND: dict[str, float] = {}


# ---------------------------------------------------------------- evening: the stored table
def fingerprint(sn: dict) -> str:
    """Changes only when the company's figures change, never with the price."""
    v = sn.get("values") or {}
    q = sn.get("eps_quarters") or {}
    return json.dumps([sorted(q.items())[-5:], v.get("bv"), v.get("facevalue"), MODEL["version"]], default=str)


def one(sym: str, sn: dict, close: float | None, cost: float) -> dict:
    """The stored value of one share, or the reason there is none."""
    from . import earnings, underdog
    from .valuewatch import short_name
    ver = underdog.verify(sym, sn, close, cost)
    v = ver["fv"].get("right") or {}
    out = {"name": short_name(sn.get("name") or sym), "sector": sn.get("sector") or "", "grade": v.get("grade")}
    if not v.get("fair"):
        return {**out, "why": v.get("why") or "no value"}
    n, qs = v.get("normal"), ver["quarters"]
    ev = earnings.share_events(sym, 120)              # a bonus or split since the last result: figures and price are on different counts
    res = [r["date"].replace(tzinfo=None) for r in earnings.scs.results_history(sym) if r.get("date")]
    if ev and (not res or max(d for d, _ in ev) > max(res)):
        return {**out, "why": "bonus or split since the last result"}
    h = earnings.company(sym)
    yoy = None
    if h is not None and len(h):
        last = h.sort_values("date").iloc[-1]
        a, b = last.get("eps_q"), last.get("eps_q_ly")
        yoy = [round(float(a), 2), round(float(b), 2)] if a == a and b == b and a is not None and b is not None else None
    return {**out, "fair": round(v["fair"], 2), "low": round(v["low"], 2), "high": round(v["high"], 2), "q": max(qs) if qs else "",
            "eps": round(ver["ttm"], 2), "dps": round(v.get("dps") or 0, 2), "cut": bool(v.get("cut")), "yoy": yoy,
            "usual": round(n["buy"], 2) if n and n.get("fair") and n["fair"] <= 0.95 * v["fair"] else 0 if n and not n.get("fair") else None}


def table(cfg: dict, radar: dict, session: str, dry: bool = False, now: datetime | None = None) -> dict:
    """Called by the Lab every trading evening. Keeps old values, renews what changed; one bad company never stops the rest."""
    from concurrent.futures import ThreadPoolExecutor

    from . import fairvalue, lab
    from .common import now_pkt
    from .sources import scs, scs_deep
    from .valuewatch import _large, valued
    now, old = now or now_pkt(), load()
    snaps, act = dict(radar.get("snaps") or {}), radar.get("act") or {}
    keep = {s: x for s, x in (old.get("shares") or {}).items()}
    try:
        fresh = {(r.get("company_code") or "").strip() for r in scs.results() if r.get("date") and (now - r["date"]).days <= 4}
    except Exception:  # noqa: BLE001
        fresh = set()
    # The radar leaves out shares that hardly traded today. One quiet day must not drop a KSE-100 member or a share we follow.
    try:
        index = {(r.get("company_code") or "").strip() for r in scs.kse100_view_cached() or []}
    except Exception:  # noqa: BLE001
        index = set()
    quiet = sorted(s for s in (index | set(keep)) - set(snaps) if s)

    def snap(s):
        try:
            return scs_deep.snapshot(s)
        except Exception:  # noqa: BLE001
            return None
    with ThreadPoolExecutor(4) as ex:
        snaps.update({s: sn for s, sn in zip(quiet, ex.map(snap, quiet)) if sn})
    names = [s for s in dict.fromkeys(_large(snaps, act) + list(keep)) if s in snaps and valued(snaps[s])]
    cost = radar.get("coe") or fairvalue.coe(cfg, None)
    week = f"{now:%G-%V}"

    def stale(s):
        x = keep.get(s) or {}
        return x.get("fp") != fingerprint(snaps[s]) or s in fresh or x.get("week") != week
    todo = sorted((s for s in names if stale(s)), key=lambda s: (s in keep and s not in fresh and keep[s].get("fp") == fingerprint(snaps[s]), names.index(s)))[:MAX_CHECKS]

    def safe(s):
        try:
            return s, {**one(s, snaps[s], (act.get(s) or {}).get("trading_close"), cost), "fp": fingerprint(snaps[s]), "week": week}
        except Exception as e:  # noqa: BLE001
            log.warning("zone table: %s could not be valued (%s)", s, type(e).__name__)
            return s, None
    with ThreadPoolExecutor(3) as ex:
        got = {s: x for s, x in ex.map(safe, todo) if x}
    shares = {}
    for s in names:
        x, was = got.get(s) or keep.get(s), keep.get(s) or {}
        if x and x.get("why") and was.get("fair") and s not in fresh and was.get("fp") == fingerprint(snaps[s]):
            x = was                                     # same company figures, so a source had a bad evening: the stored value stays, tried again tomorrow
        if not x or (s in todo and s not in got and s in fresh):      # a new result we could not read: no old value is used
            continue
        c = (act.get(s) or {}).get("trading_close")
        shares[s] = {**x, "close": c}
        if x.get("fair") and c and c <= 1.15 * BUY * x["fair"]:
            try:
                px = [t[2] for t in lab._history(s)][-200:]
                shares[s]["ma200"] = round(sum(px) / len(px), 2) if len(px) >= 150 else None
            except Exception:  # noqa: BLE001
                pass
    for s, x in keep.items():                           # its page could not be read this evening: the stored value stays (at most a week)
        if s not in snaps and s not in fresh and x.get("week") == week:
            shares[s] = {**x, "close": (act.get(s) or {}).get("trading_close") or x.get("close")}
    d = {"session": session, "made": f"{now:%Y-%m-%d %H:%M}", "ver": MODEL["version"], "shares": shares}
    n = sum(1 for x in shares.values() if x.get("fair"))
    log.info("zone table: %d shares with a stored value, %d worked out again today, %d without a value", n, len(got), len(shares) - n)
    if n and not dry:
        PATH.parent.mkdir(parents=True, exist_ok=True)
        tmp = PATH.with_suffix(".tmp")
        tmp.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
        tmp.replace(PATH)
    return d


def manual(cfg: dict, dry: bool = False) -> None:
    """`lab --zones`: build the stored table now, on the last closed session (nothing is sent)."""
    from concurrent.futures import ThreadPoolExecutor

    from . import lab
    from .sources import scs, scs_deep
    act = {r["company_code"].strip(): r for r in scs.daily_activity() if r.get("company_code")}
    names = [s for s, r in act.items() if (r.get("trading_close") or 0) * (r.get("trading_vol") or 0) >= 1e6]
    with ThreadPoolExecutor(4) as ex:
        snaps = {s: sn for s, sn in zip(names, ex.map(scs_deep.snapshot, names)) if sn}
    table(cfg, {"snaps": snaps, "act": act}, max(lab._index()), dry)


def load() -> dict:
    try:
        return json.loads(PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


# ---------------------------------------------------------------- session: what happened to a price
def step_of(r: float) -> int:
    return sum(1 for k, _ in STEPS if r <= k)


def move(z: dict, sym: str, x: dict, p: float, day: str, kse: float | None) -> tuple[str, str] | None:
    """One share against its stored value: (event, detail) or None. z = state: open / rest / past."""
    fair, r, o = x["fair"], p / x["fair"], z["open"].get(sym)
    if o is None:
        rest = z["rest"].get(sym)
        if rest:
            if r > REARM and (date.fromisoformat(day) - date.fromisoformat(rest)).days >= REST_DAYS:
                z["rest"].pop(sym)
            return None
        if r > BUY:
            return None
        z["open"][sym] = {"d": day, "px": p, "fair": fair, "step": step_of(r), "k": kse}
        z["rest"][sym] = day
        return "enter", ""
    age = (date.fromisoformat(day) - date.fromisoformat(o["d"])).days
    res = f"{p / o['px'] - 1:+.0%} since the alert at {rs(o['px'])} on {_day(o['d'])}" + (f", KSE-100 {kse / o['k'] - 1:+.0%}" if kse and o.get("k") else "") + ", dividends not counted"
    if r >= 1 or age >= HOLD_DAYS:
        z["past"].append({"sym": sym, **o, "end": day, "px1": p, "k1": kse, "why": "value" if r >= 1 else "year"})
        del z["past"][:-300]
        z["open"].pop(sym)
        return "target", (f"reached its fair value of {rs(fair)}: stop adding, no safety margin is left. {res}" if r >= 1 else f"one year since the alert. {res}")
    if abs(fair / o["fair"] - 1) > 0.03:
        was, o["fair"] = o["fair"], fair
        o["step"] = max(o["step"], step_of(r))
        if r > BUY:
            return "value", f"new figures moved its fair value from {rs(was)} to {rs(fair)}. The right price is now {rs(BUY * fair)} or less, so at {rs(p)} stop adding"
        return "value", f"new figures moved its fair value from {rs(was)} to {rs(fair)}. It is still in the zone at {rs(p)}; the right price is now {rs(BUY * fair)} or less"
    n = step_of(r)
    if n > o["step"]:
        o["step"] = n
        return "step", f"{rs(p)}: the {STEPS[n - 1][1]} buying step ({rs(STEPS[n - 1][0] * fair)} or less) is reached. Check the latest news before adding"
    return None


def _day(d: str) -> str:
    return f"{date.fromisoformat(d[:10]):%d %b %Y}".lstrip("0")


def fits(p: float, change: float | None, x: dict, table_is_last: bool) -> bool:
    """The live price belongs to the same share count as the table: yesterday's close in the feed = the table's close."""
    c = x.get("close")
    if not c or not p:
        return False
    if table_is_last and change is not None and change > -99:
        return abs(p / (1 + change / 100) / c - 1) <= 0.025
    return abs(p / c - 1) <= 0.12


def check(now: datetime, state, cfg: dict, view: list[dict], res_rows: list[dict] | None = None, d: dict | None = None) -> list[tuple[str, dict]]:
    """[(kind, data)] to send: kind 'card' {sym, x, px}, 'list' {rows}, 'text' {lines}, 'warn' {text}."""
    conf = cfg.get("zone_watch") or {}
    d = load() if d is None else d
    if not conf.get("enabled", True) or not d.get("shares") or not in_window(now, "08:30", "22:30"):
        return []
    z = state.data.setdefault("zone_watch", {})
    for k, v in (("open", {}), ("rest", {}), ("past", [])):
        z.setdefault(k, v)
    from . import watchers
    good = {s: x for s, x in d["shares"].items() if x.get("fair")}
    today, kse, prices, live = f"{now:%Y-%m-%d}", (view[0].get("CurrentIndex") if view else None), {}, False
    if now.weekday() < 5 and in_window(now, "09:32", "15:45") and d["session"] < today and watchers.trading_started(now, view) \
            and watchers.view_session(view, state, now) != "previous":
        live, last = True, _last_session(state, now)
        if last != d["session"] and (now.date() - date.fromisoformat(d["session"])).days > int(conf.get("max_age_days", MAX_AGE)):
            if z.get("old_said") == d["session"]:
                return []
            z["old_said"] = d["session"]
            return [("warn", {"text": f"<b>Accumulation alerts are paused.</b> The stored fair values are from {_day(d['session'])}: the evening research has not renewed them. They start again by themselves with the next good run."})]
        from .levelwatch import live_prices
        from .sources import psx
        px, _ = live_prices(view, set(good))
        scr = psx.live_screener(view) or {}
        chg = {r["company_code"]: (r["CurrentPrice"] / r["LDCP"] - 1) * 100 for r in view or [] if r.get("LDCP") and r.get("CurrentPrice")}
        new = {(r.get("company_code") or "").strip() for r in res_rows or [] if r.get("date") and f"{r['date']:%Y-%m-%d %H:%M}" > d["made"]}
        for s, x in good.items():
            p = px.get(s)
            c = chg.get(s, scr[s][1] if s in scr else None)
            if p and s not in new and fits(p, c, x, last is None or last == d["session"]):
                prices[s] = p
    elif z.get("table") != d["made"]:                 # the evening's closing prices: catches what the session missed, and starts the list
        prices = {s: x["close"] for s, x in good.items() if x.get("close")}
        z["table"] = d["made"]
    first, enter, lines = not z.get("seeded"), [], []
    for s, o in z["open"].items():                     # the value itself is gone (a loss, figures that fail a check): said after two evenings
        x = d["shares"].get(s) or {}
        if x.get("fair"):
            o.pop("gone", None)
        elif x.get("why") and d["made"] not in (o.get("gone") or []):
            o["gone"] = (o.get("gone") or [])[-2:] + [d["made"]]
            if len(o["gone"]) == 2:
                lines.append(f"<b>{esc(s)}</b> has no fair value now: {esc(x['why'])}. Stop adding until there is one.")
    if not prices and not lines:
        return []
    for s, p in prices.items():
        r, x = p / good[s]["fair"], good[s]
        if live and s not in z["open"] and s not in z["rest"] and r <= BUY:      # one odd print is not an entry
            if time.time() - _PEND.setdefault(s, time.time()) < CONFIRM:
                continue
        elif live and r > BUY:
            _PEND.pop(s, None)
        ev = move(z, s, x, p, today if live else d["session"], kse)
        if not ev:
            continue
        _PEND.pop(s, None)
        if ev[0] == "enter":
            enter.append((s, x, p))
        else:
            lines.append(f"<b>{esc(s)}</b> {esc(ev[1])}.")
    z["seeded"] = True
    out: list[tuple[str, dict]] = []
    if enter and (first or len(enter) > 3):
        out.append(("list", {"rows": sorted(enter, key=lambda t: t[2] / t[1]["fair"]), "first": first}))
    else:
        out += [("card", {"sym": s, "x": x, "px": p}) for s, x, p in enter]
    if lines:
        out.append(("text", {"lines": lines}))
    log.info("zone alerts: %d shares watched, %d entered, %d updates", len(prices), len(enter), len(lines))
    return out


def _last_session(state, now) -> str | None:
    """The trading day before today, when the news loop knows it."""
    v = (state.data.get("snap") or {}).get("kse_session_date")
    return v if v and v < f"{now:%Y-%m-%d}" else None


# ---------------------------------------------------------------- the card
def expect() -> str:
    a = MODEL["alert"]
    return (f"In our test, shares entered this zone {a['cases']} times from 2011 to 2025. A year later {a['won']}% had made money, the middle result was "
            f"{a['middle']:+d}%, and {a['lost20']}% had lost 20% or more. The price usually fell about {-a['dip']}% more first, and in one of four cases {-a['dip_quarter']}% or more, "
            f"which is why we buy in steps. {a['reached']}% reached fair value within the year. In 2017 and 2018 only {a['bad'][0]} of {a['bad'][1]} made money: "
            "a cheap share still falls when the whole market falls")


def high(x: dict, p: float) -> bool:
    """The second test: dividends of the last 12 months are 10% or more of this price (research/fair_value/money_test2.py)."""
    return bool(p and (x.get("dps") or 0) / p >= MODEL["yield"]["line"] / 100)


def both() -> str:
    y = MODEL["yield"]
    return (f"{MARK} marks a share that also paid {y['line']}% or more of this price in dividends over the last 12 months, before tax. In our {y['years']} test, "
            f"shares that passed both made {y['both']:.0f}% a year, cheap shares paying less than 8% made {y['low']:.0f}%, and the KSE-100 {y['kse']}%")


def spec(sym: str, x: dict, p: float, news: dict | None = None, view: str = "") -> dict:
    from . import newsrisk
    from .rightprice import rule
    fair, n = x["fair"], step_of(p / x["fair"])
    lv = [rs(k * fair) for k, _ in STEPS]
    rows = [("First buy", f"One third at {lv[0]} or less" + (" (now)" if n == 1 else ""), "", None),
            ("Second buy", f"One third at {lv[1]} or less" + (" (now, together with the first)" if n == 2 else ""), "", None),
            ("Last buy", f"One third at {lv[2]} or less" + (" (now: the price is already below the whole zone, so read the news first)" if n == 3 else ""), "", None),
            ("Limit", "All three together no more than 5% of your portfolio in one company", "", None),
            ("Stop adding", f"If a new result lowers the fair value, or the price goes above {lv[0]}", "", None)]
    if x.get("yoy"):
        a, b = x["yoy"]
        rows.append(("Latest profit", f"Rs {a:,.2f} a share in the quarter, against Rs {b:,.2f} a year ago", "", None if a >= b else -1))
    if x.get("dps"):
        rows.append(("Dividend", "Paid out more than it earned over 12 months, so expect less next year" if x.get("cut")
                     else f"Rs {x['dps']:,.2f} a share over 12 months, {x['dps'] / p:.1%} of this price before tax",
                     MARK if high(x, p) else "", 1 if high(x, p) else -1 if x.get("cut") else None))
    if x.get("usual") is not None and x["usual"] < p:
        rows.append(("Careful", "Profit is above its usual level. On a usual year's profit " + (f"the right price would be {rs(x['usual'])} or less" if x["usual"] else "there would be no fair value"), "", -1))
    if x.get("ma200"):
        up = p > x["ma200"]
        rows.append(("Trend", f"{'Above' if up else 'Below'} its 200-day average of {rs(x['ma200'])}" + ("" if up else ", so do not rush"), "", 1 if up else -1))
    bad = (news or {}).get("negative") or []
    if bad:
        rows.append(("News risk", newsrisk.line(bad[0], 88 if high(x, p) else 115), "", -1))
    elif (news or {}).get("items"):
        rows.append(("Recent news", newsrisk.line(news["items"][0], 88 if high(x, p) else 115), "", None))
    if view:
        v = view.removeprefix("Our view: ")
        rows.append(("Our calls", v[:1].upper() + v[1:], "", None))
    return {"theme": "psx", "kicker": "Accumulation zone", "title": f"{x['name']} ({sym}) is {'below' if p < DEEP * fair else 'in'} its accumulation zone",
            "stats": [("Price", rs(p), None, f"{1 - p / fair:.0%} below fair value"),
                      ("Accumulation zone", f"{rs(DEEP * fair)} - {rs(BUY * fair).removeprefix('Rs ')}", 1, "buy in steps"),
                      ("Fair value", rs(fair), None, f"range {rs(x['low'])} - {rs(x['high']).removeprefix('Rs ')}")],
            "rows_title": "How to accumulate", "rows": rows, "why_title": "What to expect", "why": expect() + ".",
            "extra_title": "Where the value comes from",
            "extra": [f"Profit of Rs {x['eps']:,.2f} a share over the last 4 quarters (to {x['q']}), book value and dividends. It changes only when the company reports new figures."
                      + (f" Few past cases for {rule(x['sector'])['name']}, so less certain." if x.get("grade") == "B" else "")] + ([both() + "."] if high(x, p) else []),
            "source": "Company results and prices from PSX and scstrade; our own fair value model. Companies still listed today only"}


def caption(sym: str, x: dict, p: float) -> str:
    a, fair = MODEL["alert"], x["fair"]
    return (f"<b>{esc(x['name'])} ({esc(sym)}) is {'below' if p < DEEP * fair else 'in'} its accumulation zone</b>\n\nPrice {rs(p)}, fair value {rs(fair)}.\nBuy in three equal steps: "
            f"{rs(STEPS[0][0] * fair)}, {rs(STEPS[1][0] * fair)} and {rs(STEPS[2][0] * fair)} or less."
            + ((f"\n{MARK}, but it paid out more than it earned, so expect less." if x.get("cut") else f"\n{MARK}: it also paid {x['dps'] / p:.1%} in dividends over 12 months, before tax.") if high(x, p) else "") + f"\n\nWhat to expect: it can fall further first. In our test "
            f"{a['won']}% of such entries made money in a year, middle {a['middle']:+d}%, and {a['lost20']}% lost 20% or more.\n\nInformation only, not investment advice.")


def num(v: float) -> str:
    return rs(v).removeprefix("Rs ")


def care(x: dict, p: float) -> str:
    """One short caution for the list card."""
    if x.get("usual") is not None and x["usual"] < p:
        return ". Careful: profit is above its usual level"
    if x.get("cut"):
        return ". Careful: it paid out more than it earned"
    if x.get("yoy") and x["yoy"][0] < x["yoy"][1]:
        return ". Latest profit is below a year ago"
    return ""


def list_spec(rows: list[tuple[str, dict, float]], first: bool, day: str) -> dict:
    return {"theme": "psx", "kicker": "Accumulation zone",
            "title": f"{len(rows)} shares are in or below their accumulation zone" if first else f"{len(rows)} shares entered their accumulation zone together",
            "rows_title": "Price, zone and fair value (Rs)",
            "rows": [(s, f"{num(p)} now, zone {num(DEEP * x['fair'])} to {num(BUY * x['fair'])}, value {num(x['fair'])}" + (f". {MARK}" if high(x, p) else "") + care(x, p), f"{1 - p / x['fair']:.0%} below",
                      None) for s, x, p in rows[:14]],
            "why_title": "What to expect", "why": ("From now on you get a card when another share comes into its zone. " if first else "When many fall together it is usually the whole market, so go slowly. ") + expect() + ".",
            "extra_title": "How to use it", "extra": ["One third at the top of the zone, one third in the middle, one third at the bottom. No more than 5% of a portfolio in one company."]
            + ([both() + "."] if any(high(x, p) for _, x, p in rows) else [])
            + ([f"Also in the zone: {', '.join(s for s, _, _ in rows[14:])}"] if len(rows) > 14 else []),
            "source": f"Prices of {_day(day)} from PSX and scstrade; our own fair value model"}


def price_day(state, now) -> str:
    """The day the prices belong to: before the market opens they are the last session's closing prices."""
    return f"{now:%Y-%m-%d}" if (now.hour, now.minute) >= (9, 30) else _last_session(state, now) or load().get("session") or f"{now:%Y-%m-%d}"


def deliver(items: list[tuple[str, dict]], cfg: dict, state, sender, now: datetime) -> None:
    from . import callwatch, houseview
    from .cards import alert_card
    from .tradecard import news_for
    public = (cfg.get("zone_watch") or {}).get("chat", "admin") == "channel"
    photo = sender.send_photo if public else sender.send_admin_photo
    for kind, a in items:
        if kind == "card":
            s, x, p = a["sym"], a["x"], a["px"]
            try:
                news = news_for(s, x["name"], {"price": p, "level": "Low", "alloc": (4, 5), "status": "", "why": ""}, [], f"{now:%Y-%m-%d}")
            except Exception:  # noqa: BLE001  the alert goes out without the news row
                news = None
            try:                                        # one house view per share: our own calls and warnings of last evening
                view = ((callwatch.load() or {}).get("house") or {}).get(s) or houseview.line(None)
            except Exception:  # noqa: BLE001
                view = ""
            ok = photo(alert_card(cfg, spec(s, x, p, news, "" if public else view), now), caption(s, x, p), name=f"zone_{s}")
            if not ok:                                  # not delivered: the next pass tries again
                state.data["zone_watch"]["open"].pop(s, None)
                state.data["zone_watch"]["rest"].pop(s, None)
        elif kind == "list":
            sp = list_spec(a["rows"], a["first"], price_day(state, now))
            sender.send_admin_photo(alert_card(cfg, sp, now), f"<b>{esc(sp['title'])}</b>\n\n" + "\n".join(f"{esc(s)}: {rs(p)}, zone {rs(DEEP * x['fair'])} to {rs(BUY * x['fair'])}" for s, x, p in a["rows"][:14])
                                    + "\n\nInformation only, not investment advice.", name="zones")
        elif kind == "text":
            sender.send_admin("<b>Accumulation zone updates</b>\n\n" + "\n".join(a["lines"]))
        else:
            sender.send_admin(a["text"])


def status(state, px: dict | None = None) -> str:
    """/zones: what is in its zone now and how our alerts have done."""
    d, z = load(), state.data.get("zone_watch") or {}
    sh = {s: x for s, x in (d.get("shares") or {}).items() if x.get("fair")}
    if not sh:
        return "The stored fair values are not here yet. The evening research makes them after the close."
    px = px or {}
    now = sorted(((s, x, px.get(s) or x.get("close") or 0) for s, x in sh.items()), key=lambda t: t[2] / t[1]["fair"])
    inn = [t for t in now if t[2] and t[2] / t[1]["fair"] <= BUY]
    near = [t for t in now if t[2] and BUY < t[2] / t[1]["fair"] <= BUY * 1.05]
    f = lambda s, x, p: f"<b>{esc(s)}</b> {rs(p)}, zone {rs(DEEP * x['fair'])} to {rs(BUY * x['fair'])}, fair value {rs(x['fair'])}" + (f" ({MARK})" if high(x, p) else "")  # noqa: E731
    L = [f"<b>Accumulation zones</b> ({len(sh)} shares valued, figures of {_day(d['session'])})", ""] + ([f(*t) for t in inn[:20]] or ["No share is in its zone."])
    if near:
        L += ["", "<b>Within 5% of the zone</b>"] + [f(*t) for t in near[:8]]
    past, op = z.get("past") or [], z.get("open") or {}
    res = [(px.get(s) or (sh.get(s) or {}).get("close") or 0) / o["px"] - 1 for s, o in op.items() if o.get("px") and (px.get(s) or (sh.get(s) or {}).get("close"))]
    if op or past:
        L += ["", f"<b>Our record:</b> {len(op)} alerts open" + (f", {sum(r > 0 for r in res)} of {len(res)} above their alert price" if res else "")
              + (f"; {len(past)} closed, {sum(o['px1'] > o['px'] for o in past)} with a gain" if past else "") + ". Dividends not counted."]
    return "\n".join(L)
