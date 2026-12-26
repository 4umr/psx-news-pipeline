"""Your positions and sell reminders (private, bot chat). Umer, 14 Dec 2026: "when I say I have purchased it, it
will remind me when to sell it ... so I can never miss my entry or exits".

  /bought FFC 100 @ 560      record a purchase (quantity and price optional; without a price the call's entry open
                             is used once known)
  /sold FFC @ 610            close it (kept with its result)
  /positions                 every position: price now, gain, and what the model says (hold / SELL / not a call)
  Buttons 'Bought X' / 'Sold X' under the two-engine card do the same as /bought X and /sold X.

Reminders, from the encrypted calls file the evening swing job publishes (callwatch):
  - in the evening, as soon as a SELL call appears for a stock you hold: 'Sell reminder' (once per call)
  - 09:05 'Today's plan' lists the two-engine buys and sells at the open and your positions to sell
  - from 11:00 on the day the model sold it, and every morning after, while you still hold it: 'you still hold X'
Levels for every stock you hold (Umer, 16 Dec 2026: "make a system which tracks this too"), any stock, not only
the model's calls. The evening swing job exports per stock (callwatch file, `levels`): last close, dividend of the
last 12 months and the 12 months before, 12.5x the dividend (yield 8%), last year's peak (250-session closing high),
200-day average, the price before the last dividend and whether today was a month-end close under the 200-day.
`levels_check` (news loop) then sends, once each:
  - back at the price before the last dividend (sir's 'value it comes back to'; crossing only)
  - 12.5x the dividend reached: sell a third (tested sell point)
  - last year's peak: sell a third when the dividend was NOT raised (sir's rule); with a raise: hold
  - new 1-year high: what usually followed (study 16 Dec 2026, 678 KSE-100 dividend payers 2011-2026)
  - dividend raised: the new levels
  - month-end close under the 200-day average: sell the last part (trend rule)
  /sold FFC 10 @ 620 sells part of a position (the rest stays tracked).
State: my_pos, my_pos_closed, pos_alerts (state.PRIVATE: sealed in the public state branch).
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta

from .common import esc, in_window, log

ENG = {"inc": "Income", "gro": "Growth"}


def _num(x: str) -> float | None:
    try:
        return float(x.replace(",", ""))
    except (TypeError, ValueError):
        return None


def parse(arg: str) -> tuple[str | None, float | None, float | None]:
    """'FFC 100 @ 560' -> ('FFC', 100, 560); 'FFC @560' -> ('FFC', None, 560); 'FFC' -> ('FFC', None, None)."""
    a = re.sub(r"\bRS\.?\s*", "", (arg or "").strip().upper())
    m = re.match(r"^([A-Z][A-Z0-9]{1,9})\b\s*([\d,]+(?:\.\d+)?)?\s*(?:@|AT)?\s*([\d,]+(?:\.\d+)?)?\s*$", a)
    if not m:
        return None, None, None
    return m.group(1), _num(m.group(2) or ""), _num(m.group(3) or "")


def _engine_calls(data: dict | None) -> dict[str, dict]:
    """The latest two-engine call per stock from the calls file."""
    out: dict[str, dict] = {}
    for c in (data or {}).get("calls") or []:
        if c.get("kind") != "engine":
            continue
        prev = out.get(c["sym"])
        if prev is None or (c.get("call_d") or "") >= (prev.get("call_d") or ""):
            out[c["sym"]] = c
    return out


def bought(state, sym: str, qty: float | None, px: float | None, now: datetime, src: str = "command") -> str:
    from . import callwatch
    pos = state.data.setdefault("my_pos", {})
    c = _engine_calls(callwatch.load()).get(sym)
    pos[sym] = {"d": f"{now:%Y-%m-%d}", "qty": qty, "px": px, "src": src, "eng": (c or {}).get("eng")}
    log.info("owner command: position recorded")
    rule = _rule(c)
    return (f"Saved: you hold <b>{esc(sym)}</b>" + (f", {qty:,.0f} shares" if qty else "")
            + (f" at Rs {px:,.2f}" if px else " (price: the call's entry open once known; or send /bought "
               f"{esc(sym)} 100 @ price)") + ".\n"
            + (esc(rule) if rule else "Not one of the two-engine calls: no sell reminder from the model for it.")
            + _lv_line(sym, qty)
            + "\nYou get a message when the model sells it or it reaches a level. /positions shows all.")


def _lv_line(sym: str, qty: float | None) -> str:
    try:
        from . import callwatch
        lv = ((callwatch.load() or {}).get("levels") or {}).get(sym)
        return ("\n" + esc(plan_text(lv, qty))) if lv else ""
    except Exception:  # noqa: BLE001
        return ""


def sold(state, sym: str, px: float | None, now: datetime, qty: float | None = None) -> str:
    pos = state.data.setdefault("my_pos", {})
    p = pos.get(sym)
    if not p:
        return f"No open position in {esc(sym)} is saved. /positions shows what is saved."
    part = bool(qty and p.get("qty") and qty < p["qty"])
    if part:
        p["qty"] = p["qty"] - qty
    else:
        pos.pop(sym, None)
    ent = p.get("px") or p.get("px_fill")
    ret = (px / ent - 1) if px and ent else None
    rows = state.data.setdefault("my_pos_closed", [])
    rows.append({"sym": sym, "d_in": p["d"], "px_in": ent, "qty": qty if part else p.get("qty"), "d_out": f"{now:%Y-%m-%d}",
                 "px_out": px, "ret": ret, "eng": p.get("eng"), "part": part})
    state.data["my_pos_closed"] = rows[-300:]
    log.info("owner command: position %s", "reduced" if part else "closed")
    head = (f"Saved: sold {qty:,.0f} <b>{esc(sym)}</b>" if part else f"Saved: sold <b>{esc(sym)}</b>")
    return (head + (f" at Rs {px:,.2f}" if px else "") + (f", {ret * 100:+.1f}% since Rs {ent:,.2f}" if ret is not None else "")
            + (f". {p['qty']:,.0f} shares still tracked." if part else ". Reminders for it stop."))


def _rule(c: dict | None) -> str:
    if not c:
        return ""
    if c.get("status") == "sell":
        return f"The model SELLS it at the next open: {c.get('why_out') or ''}."
    if c.get("status") == "closed":
        return f"The model sold it on {c.get('exit_d') or c.get('exit_call_d')}: {c.get('why_out') or ''}."
    if c.get("eng") == "inc":
        a = c.get("anchor")
        return ("Income engine: sold at a month-end close when the yield falls to 8%"
                + (f" (price at or above about Rs {a:,.0f})" if a else "") + " or the dividend stops.")
    return "Growth engine: sold at a month end when it drops out of the model's top 20 of the KSE-100."


def _live(syms: set[str]) -> dict[str, float]:
    try:
        from .sources import scs
        view = scs.kse100_view_cached() if hasattr(scs, "kse100_view_cached") else scs.kse100_view()
        from .levelwatch import live_prices
        px, _ = live_prices(view, syms)
        return px
    except Exception:  # noqa: BLE001
        return {}


def text(state, now: datetime) -> str:
    from . import callwatch
    pos = state.data.get("my_pos") or {}
    closed = state.data.get("my_pos_closed") or []
    if not pos and not closed:
        return ("No positions saved. Send /bought FFC 100 @ 560 (quantity and price optional) or tap 'Bought' under "
                "the two-engine card, and the bot reminds you when the model sells it.")
    calls = _engine_calls(callwatch.load())
    px = _live(set(pos))
    L = [f"<b>Your positions</b> · {now:%a %d %b %H:%M}"]
    for s, p in sorted(pos.items()):
        c = calls.get(s)
        ent = p.get("px") or ((c or {}).get("entry_o") if (c or {}).get("entry_d", "") >= p["d"] else None)
        now_px = px.get(s)
        g = f", {now_px / ent - 1:+.1%}" if ent and now_px else ""
        line = (f"<b>{esc(s)}</b> since {p['d'][8:]}/{p['d'][5:7]}" + (f", {p['qty']:,.0f} sh" if p.get("qty") else "")
                + (f", in Rs {ent:,.2f}" if ent else "") + (f", now Rs {now_px:,.2f}{g}" if now_px else "") + ". ")
        line += esc(_rule(c) or "Not a two-engine call.")
        lv = ((callwatch.load() or {}).get("levels") or {}).get(s)
        if lv:
            line += "\n   " + esc(plan_text(lv, p.get("qty")))
        L.append(line)
    if closed:
        done = [r for r in closed if r.get("ret") is not None]
        if done:
            won = sum(r["ret"] > 0 for r in done)
            L.append(esc(f"Closed: {len(closed)} ({won} of {len(done)} with a known price made money, average "
                         f"{sum(r['ret'] for r in done) / len(done):+.1%})."))
    L.append("<i>Private. Not investment advice.</i>")
    return "\n".join(L)


def reminders(now: datetime, state, cfg: dict) -> str | None:
    """One pass: sell reminders for positions you hold (any time of day; quiet before 07:00)."""
    if not ((cfg.get("two_engine") or {}).get("reminders", True)):
        return None
    pos = state.data.get("my_pos") or {}
    if not pos or now.hour < 7:
        return None
    from . import callwatch
    data = callwatch.load()
    calls = _engine_calls(data)
    done = state.data.setdefault("pos_alerts", {})
    today = f"{now:%Y-%m-%d}"
    lines = []
    for s, p in sorted(pos.items()):
        c = calls.get(s)
        if not c or (c.get("entry_d") or c.get("call_d") or "") > p["d"] and c.get("status") == "buy":
            continue
        if c.get("status") == "sell":
            key = f"sell:{s}:{c.get('exit_call_d')}"
            if key not in done:
                done[key] = now.timestamp()
                lines.append(f"<b>{esc(s)}</b>: SELL at the next open. {esc(c.get('why_out') or '')}. "
                             f"<i>{ENG.get(c.get('eng'), '')} engine, decided at the close of {c.get('exit_call_d')}.</i>")
        elif c.get("status") == "closed" and c.get("exit_d") and not c.get("cancelled") and c["exit_d"] >= p["d"]:
            if c["exit_d"] == today and now.hour < 11:
                continue
            key = f"held:{s}:{today}"
            if key in done or not in_window(now, "08:00" if c["exit_d"] < today else "11:00", "17:30"):
                continue
            done[key] = now.timestamp()
            lines.append(f"<b>{esc(s)}</b>: you still hold it. The model sold it at the open of {c['exit_d']}"
                         + (f" (Rs {c['exit_o']:,.2f})" if c.get("exit_o") else "")
                         + f". Send /sold {esc(s)} @ price once you sell.")
    cut = (now - timedelta(days=60)).timestamp()
    for k in [k for k, v in done.items() if isinstance(v, (int, float)) and v < cut]:
        del done[k]
    if not lines:
        return None
    log.info("position reminders: %d", len(lines))
    return "<b>Sell reminder</b>\n" + "\n".join(lines) + "\n<i>Two-engine portfolio rules, tested 2015-2026. Not investment advice.</i>"


def plan_lines(state, data: dict | None, now: datetime) -> list[str]:
    """Two-engine part of the 09:05 'Today's plan'."""
    today = f"{now:%Y-%m-%d}"
    calls = [c for c in (data or {}).get("calls") or [] if c.get("kind") == "engine"]
    pos = state.data.get("my_pos") or {}
    buys = [c for c in calls if c.get("status") == "buy" and (c.get("call_d") or "") < today]
    sells = [c for c in calls if c.get("status") == "sell" and (c.get("exit_call_d") or "") < today]
    sold = [c for c in _engine_calls(data).values() if c.get("status") == "closed" and c.get("exit_d")
            and not c.get("cancelled") and c["sym"] in pos and c["exit_d"] >= pos[c["sym"]]["d"]]
    L = []
    if buys or sells:
        L += ["", "<b>Two-engine portfolio: at the open</b>"]
        L += [f"BUY {esc(c['sym'])} ({ENG.get(c.get('eng'), '')}): {esc(c.get('why_in') or '')}" for c in buys]
        L += [f"SELL {esc(c['sym'])} ({ENG.get(c.get('eng'), '')})" + (" <b>(you hold it)</b>" if c["sym"] in pos else "")
              + f": {esc(c.get('why_out') or '')}" for c in sells]
    if sold:
        L += ["", "<b>Still to sell (the model already sold)</b>"] + [
            f"{esc(c['sym'])}: model sold at the open of {c['exit_d']}" + (f" (Rs {c['exit_o']:,.2f})" if c.get("exit_o") else "")
            for c in sold]
    nd = (data or {}).get("engine_next")
    if nd == today:
        L += ["", "Today's close is the two-engine month-end decision: the new calls arrive this evening."]
    return L


# ---------------------------------------------------------------- price levels for positions you hold
NEW_HIGH = {  # after a close at a new 1-year high, KSE-100 dividend payers 2011-2026 (678 cases), research 16 Dec 2026
    False: "dividend not raised: next 3 months +6.8% on average, up in 58% of cases; it dipped 5%+ below the high "
           "within 6 months 72% of the time and was lower 6 months later 42% of the time",
    True: "dividend raised: next 3 months +11.4% on average, up in 67% of cases; dipped 5%+ within 6 months 62% of "
          "the time, lower 6 months later 34%",
}


def _r(x):
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    return round(x, 2) if x == x and x > 0 else None


def levels_export(sess) -> dict:
    """Evening swing job: per stock levels from the dividend table engines.run just built (engines.LAST)."""
    from . import engines
    tab = engines.LAST.get("inc")
    if tab is None or not len(tab):
        return {}
    try:
        from datetime import date as _date

        from .moneysys import month_end_session
        sd = _date.fromisoformat(str(sess)[:10])
        me = month_end_session(sd)
    except Exception:  # noqa: BLE001
        me = False
    try:
        from .swingcall import profit
        prof = profit(engines.LAST["res"], sess)
    except Exception:  # noqa: BLE001
        prof = {}
    mem = set(engines.LAST.get("mem") or [])
    out = {}
    for sym, r in tab.iterrows():
        cyc = r.get("cyc") if isinstance(r.get("cyc"), dict) else {}
        last = (cyc or {}).get("last") or {}
        c, m200 = _r(r.get("close")), _r(r.get("m200"))
        d12 = float(r.get("dps12") or 0)
        out[sym] = {"c": c, "d12": round(d12, 3), "prev": round(float(r.get("prev") or 0), 3),
                    "raised": bool(r.get("raised")), "anchor": _r(r.get("anchor")),
                    "hi": _r(r.get("hi250")), "m200": m200, "pre": _r(last.get("pre")), "ex": last.get("d"),
                    "me": bool(me and c and m200 and c < m200), "sess": str(sess)[:10],
                    "r20": round(float(r["r20"]), 4) if r.get("r20") == r.get("r20") and r.get("r20") is not None else None, "in": sym in mem, "v2": bool(r.get("v2")),
                    "yq": round(prof[sym]["yoy"], 3) if sym in prof else None}   # profit of the last quarter vs a year ago
        a = (engines.LAST.get("agree") or {}).get(sym)
        if a:                                    # agreement score (agree.py), for /myreport and /trade
            out[sym].update(k=a["k"], kc=a["c"], kin=a["in"])
    return out


def plan_text(lv: dict, qty: float | None = None) -> str:
    """One line: the levels and the plan in thirds."""
    third = f" (about {qty / 3:,.0f} shares)" if qty and qty >= 3 else ""
    steps = []
    if lv.get("anchor"):
        steps.append((lv["anchor"], f"sell 1/3{third} at Rs {lv['anchor']:,.2f} (12.5x the dividend, yield 8%)"))
    if lv.get("hi") and lv.get("d12") and not lv.get("raised"):
        steps.append((lv["hi"] * 0.98, f"sell 1/3 at Rs {lv['hi'] * 0.98:,.2f}-{lv['hi']:,.2f} (last year's peak, "
                                        "dividend not raised)"))
    steps.sort()
    parts = [t for _, t in steps]
    if lv.get("raised") and lv.get("hi"):
        parts.append(f"last year's peak Rs {lv['hi']:,.2f} does not count as a sell (dividend raised)")
    if lv.get("m200"):
        parts.append((f"keep the rest until a month-end close under the 200-day average (Rs {lv['m200']:,.2f})" if steps
                      else f"sell on a month-end close under the 200-day average (Rs {lv['m200']:,.2f})"))
    if lv.get("pre"):
        parts.insert(0, f"price before the last dividend Rs {lv['pre']:,.2f}")
    return "Levels: " + "; ".join(parts) + "." if parts else "No levels yet (needs about 150 sessions of prices)."


def events(sym: str, p: dict, lv: dict, price: float | None, month: str) -> list[tuple[str, str]]:
    """Price-level events for one held stock: [(key, text)]. Pure (self-tested)."""
    out: list[tuple[str, str]] = []
    if not price or not lv:
        return out
    q = p.get("qty")
    third = f" (about {q / 3:,.0f} shares)" if q and q >= 3 else ""
    prev = lv.get("c")
    if lv.get("pre") and lv.get("ex") and prev and prev < lv["pre"] <= price:
        out.append((f"pre:{lv['ex']}", f"back at its price before the last dividend (Rs {lv['pre']:,.2f}, ex-date "
                    f"{lv['ex']}): the level it came back to 96% of the time in tests, the exit for a dividend-cycle "
                    "trade. For a long holding it is not a sell signal on its own."))
    if lv.get("anchor") and price >= lv["anchor"] * 0.99:
        out.append((f"anchor:{lv['anchor']:.0f}", f"SELL 1/3{third}: Rs {lv['anchor']:,.2f} = 12.5x the yearly dividend "
                    f"(Rs {lv['d12']:,.2f}, yield 8%), our tested sell point."))
    hi = lv.get("hi")
    if hi and lv.get("d12") and price >= 0.98 * hi:
        if not lv.get("raised"):
            out.append((f"peak:{hi:.0f}", f"SELL 1/3{third}: at last year's peak (Rs {hi:,.2f}) and the dividend was "
                        "not raised (your teacher's rule)."))
        else:
            out.append((f"peakr:{hi:.0f}", f"at last year's peak (Rs {hi:,.2f}) but the dividend was raised: hold. In "
                        "tests, stocks at a peak after a raise went on to gain about 8% more."))
    if hi and price > hi:
        m = (f" Keep the last third until a month-end close under the 200-day average (Rs {lv['m200']:,.2f})."
             if lv.get("m200") else "")
        out.append((f"high:{month}", f"new 1-year high (above Rs {hi:,.2f}). What usually followed for dividend "
                    f"payers, {NEW_HIGH[bool(lv.get('raised'))]}. So sell in parts, not all at once.{m}"))
    return out


def levels_check(now: datetime, state, cfg: dict, view: list[dict] | None) -> str | None:
    """One pass: level alerts for every stock you hold (private, bot chat)."""
    if not ((cfg.get("position_levels") or {}).get("enabled", True)):
        return None
    pos = state.data.get("my_pos") or {}
    if not pos or not in_window(now, "07:00", "22:00"):
        return None
    from . import callwatch
    lvs = (callwatch.load() or {}).get("levels") or {}
    if not lvs:
        return None
    done = state.data.setdefault("pos_alerts", {})
    lines = []
    for s, p in sorted(pos.items()):   # evening data: dividend raised, month-end trend exit
        lv = lvs.get(s)
        if not lv:
            continue
        d12 = lv.get("d12") or 0
        if p.get("d12") is None:
            p["d12"] = d12
        elif d12 > p["d12"] * 1.02 and d12 > 0:
            lines.append(f"<b>{esc(s)}</b>: dividend raised, Rs {p['d12']:,.2f} to Rs {d12:,.2f} a year. "
                         + esc(plan_text(lv, p.get("qty"))))
            p["d12"] = d12
        elif d12 < p["d12"]:
            p["d12"] = d12
        if lv.get("me") and f"lv:{s}:trend:{lv.get('sess')}" not in done:
            done[f"lv:{s}:trend:{lv.get('sess')}"] = now.timestamp()
            lines.append(f"<b>{esc(s)}</b>: SELL the rest at the next open: the month closed under its 200-day average "
                         f"(Rs {lv['m200']:,.2f}, close Rs {lv['c']:,.2f}). The trend rule that halved the worst falls.")
    live = now.weekday() < 5 and in_window(now, "09:32", "16:35") and view
    if live:
        from . import watchers
        live = watchers.trading_started(now, view) and watchers.view_session(view, state, now) != "previous"
    if live:
        from .levelwatch import live_prices
        px, _ = live_prices(view, set(pos))
        for s, p in sorted(pos.items()):
            for key, txt in events(s, p, lvs.get(s) or {}, px.get(s), f"{now:%Y-%m}"):
                if p.get("sells") and key.split(":")[0] in ("anchor", "peak"):
                    continue   # your own sell levels (myportfolio) replace the system's thirds
                k = f"lv:{s}:{key}"
                if k in done:
                    continue
                done[k] = now.timestamp()
                lines.append(f"<b>{esc(s)}</b> Rs {px[s]:,.2f}: {esc(txt)}")
    if not lines:
        return None
    log.info("position levels: %d", len(lines))
    return ("<b>Your positions: levels</b>\n" + "\n".join(lines)
            + "\n<i>Send /sold SYM shares @ price when you sell a part. Private. Not investment advice.</i>")
