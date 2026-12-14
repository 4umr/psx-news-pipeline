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
            + "\nYou get a message when the model sells it. /positions shows all.")


def sold(state, sym: str, px: float | None, now: datetime) -> str:
    pos = state.data.setdefault("my_pos", {})
    p = pos.pop(sym, None)
    if not p:
        return f"No open position in {esc(sym)} is saved. /positions shows what is saved."
    ent = p.get("px") or p.get("px_fill")
    ret = (px / ent - 1) if px and ent else None
    rows = state.data.setdefault("my_pos_closed", [])
    rows.append({"sym": sym, "d_in": p["d"], "px_in": ent, "qty": p.get("qty"), "d_out": f"{now:%Y-%m-%d}", "px_out": px,
                 "ret": ret, "eng": p.get("eng")})
    state.data["my_pos_closed"] = rows[-300:]
    log.info("owner command: position closed")
    return (f"Saved: sold <b>{esc(sym)}</b>" + (f" at Rs {px:,.2f}" if px else "")
            + (f", {ret * 100:+.1f}% since Rs {ent:,.2f}" if ret is not None else "") + ". Reminders for it stop.")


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
