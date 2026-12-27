"""One house view per share (28 Dec 2026). About ten systems used to name shares, and one could like a share while
another warned about it. Now only these speak:

  calls     the two-engine plan (engines.py), the value swing calls (swingcall.py) and the Conviction results calls
            (conviction.py), the third being the results version of a swing call; plus the teacher's dividend cycle
            (cycle.py), kept because the owner asked for it (28 Dec 2026)
  warnings  lower-limit closes, rallies on futures money (smartmoney.py), the monthly Avoid 20 (predict.py), the
            stay-away list (callcards.py) and sell setups of the evening research

Everything else (trade cards, Core 20, Top 20, daily-scan ideas, AI views, underdog watch) is still
worked out, logged and scored, but sends nothing until its live record earns it a place (review: end of March 2027).

WHEN A CALL AND A WARNING MEET, THE CALL STANDS until its own exit, and the message says both. Tested 28 Dec 2026
(research/house_view/block.py, 211 value swing calls 2012-2026): calls made against a warning did as well as the rest
(fell 4.5%+ in a day in the last 10 sessions: 80% won, +8.5%; model bottom fifth: 75% of 12, +7.6%; all calls 83%, +8.8%),
so a warning is told, it does not block.

`build` = pure function of the saved files, `load` reads them, `line` = one sentence for a caption, `night` = the 22:00
message (lab --night)."""
from __future__ import annotations

import json
from datetime import datetime, timedelta

from .common import ROOT, esc, log

WARN_DAYS = 16          # a lower-limit close or a futures rally counts as a warning for this many days
FILES = {"swing": "swing.json", "engines": "engines.json", "predict": "predict.json"}


def _day(s: str | None) -> str:
    try:
        return f"{datetime.strptime(str(s)[:10], '%Y-%m-%d'):%-d %b}"
    except ValueError:
        return str(s or "")


def _rs(v) -> str:
    return f"Rs {float(v):,.2f}"


def build(swing: dict, eng: dict, pred: dict, items: list[dict] | None = None, today: datetime | None = None) -> dict[str, dict]:
    """sym -> {side, calls: [(act, text)], warn: [text]}. act: BUY (next open), HOLD, SELL (next open)."""
    out: dict[str, dict] = {}
    cut = f"{(today or datetime.now()) - timedelta(days=WARN_DAYS):%Y-%m-%d}"

    def add(sym, key, val):
        out.setdefault(sym, {"calls": [], "warn": []})[key].append(val)
    for c in eng.get("calls") or []:
        act = {"buy": "BUY", "open": "HOLD", "sell": "SELL"}.get(c.get("status"))
        if act:
            add(c["sym"], "calls", (act, f"two-engine plan, {'income' if str(c.get('eng')).startswith('inc') else 'growth'} half"))
    for c in swing.get("swing_calls") or []:
        act = {"waiting": "BUY", "open": "HOLD", "selling": "SELL"}.get(c.get("status"))
        if act:
            t = f"swing call of {_day(c.get('date'))}"
            t += (f", buy up to {_rs(c['limit'])}" if act == "BUY" and c.get("limit") else "") + (
                f", target {_rs(c['target'])}, exit {_rs(c['stop'])}" if act != "SELL" and c.get("target") and c.get("stop") else "")
            add(c["sym"], "calls", (act, t))
    last = str(swing.get("cv_day") or "")
    for e in swing.get("conviction") or []:
        if e.get("status") == "open" and e.get("grade", "A") == "A":
            act = "SELL" if e.get("mx") else "BUY" if e.get("date") == last else "HOLD"
            add(e["sym"], "calls", (act, f"results call of {_day(e.get('date'))}, held 60 sessions"))
    for c in swing.get("cycle") or []:
        if c.get("status") in ("waiting", "open") and not c.get("quiet"):
            t = f"dividend cycle call of {_day(c.get('date'))}, sell at {_rs(c['target'])}"
            add(c["sym"], "calls", ("BUY", t) if c["status"] == "waiting" else ("HOLD", t + (", stuck: hold for the next dividend" if c.get("stuck") else "")))
    seen: set[tuple] = set()

    def warn(sym, text):
        if (sym, text) not in seen:
            seen.add((sym, text))
            add(sym, "warn", text)
    for e in swing.get("log") or []:
        if e.get("sig") == "lower_lock" and str(e.get("date", "")) >= cut:
            warn(e["sym"], "closed at its lower limit in the last two weeks")
    for e in swing.get("smart") or []:
        if str(e.get("date", "")) >= cut:
            warn(e["sym"], "rally built on futures money")
    lists = pred.get("lists") or []
    if lists and not lists[-1].get("paused"):
        for s in lists[-1].get("avoid") or []:
            warn(s, "on this month's Avoid 20")
    for it in items or []:
        if it.get("side") == "sell":
            warn(it["sym"], "sell setup in the evening research")
    for h in out.values():
        acts = {a for a, _ in h["calls"]}
        # one system selling while another still holds: the share is still held, and the text names both
        h["side"] = ("BUY" if "BUY" in acts else "HOLD" if "HOLD" in acts else "SELL" if acts else "CAREFUL")
    return out


def load(items: list[dict] | None = None, root=None) -> dict[str, dict]:
    """From the evening files (swing, Lab and report jobs); a missing file leaves its part out."""
    def rd(name):
        p = (root or ROOT) / "state" / name
        try:
            return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
        except (OSError, ValueError):
            return {}
    return build(*(rd(f) for f in FILES.values()), items=items)


def line(h: dict | None) -> str:
    """Plain sentence under any card about one share."""
    if not h:
        return "Our view: no open call on this share."
    w = "; ".join(h["warn"])
    if not h["calls"]:
        return f"Our view: be careful, no new buying ({w})."
    word = {"BUY": "buy", "HOLD": "hold", "SELL": "sell"}[h["side"]]
    s = f"Our view: {word} (" + "; ".join((f"{a.lower()}: " if len({x for x, _ in h['calls']}) > 1 else "") + t for a, t in h["calls"]) + ")."
    if w:
        s += f" Caution: {w}. " + ("The call stands until its own exit." if h["side"] != "SELL" else "")
    return s.strip()


def line_for(sym: str, root=None) -> str:
    """The sentence for one share from the evening files; '' when they are not there (never claims 'no open call' blindly)."""
    try:
        if not all(((root or ROOT) / "state" / FILES[k]).exists() for k in ("swing", "engines")):
            return ""
        return line(load(root=root).get(sym))
    except Exception:  # noqa: BLE001
        log.exception("house view line failed")
        return ""


def split(names: list[str], hv: dict) -> tuple[list[str], list[str]]:
    """(names to warn about, names where we have an open call ourselves)."""
    ours = [s for s in names if (hv.get(s) or {}).get("calls")]
    return [s for s in names if s not in ours], ours


def ours_line(ours: list[str]) -> str:
    return (f"Also flagged, but we have an open call there: {', '.join(ours)}. The call stands until its own exit; "
            "no extra buying.") if ours else ""


def night_sections(hv: dict, items: list[dict] | None = None) -> list[tuple[str, list[str]]]:
    """(title, plain lines) of the 22:00 message: what to do at the open, open calls, warnings. No buy zones: price
    levels on their own had no edge (tested 2012-2026; live 39 buy-zone alerts, 46% right, 0.0%)."""
    by = {a: [(s, t) for s, h in sorted(hv.items()) for x, t in h["calls"] if x == a] for a in ("BUY", "SELL", "HOLD")}
    todo = [f"{a} {s}: {t}" for a in ("BUY", "SELL") for s, t in by[a]]
    hold = [f"{s}: {t}" for s, t in by["HOLD"] if not t.startswith("two-engine")]
    for half in ("income", "growth"):
        names = [s for s, t in by["HOLD"] if t == f"two-engine plan, {half} half"]
        if names:
            hold.append(f"Two-engine plan, {half} half: {', '.join(names)}")
    lv = {it["sym"]: it for it in items or [] if it.get("side") == "sell"}
    warn: dict[str, list[str]] = {}
    for s, h in sorted(hv.items()):
        for t in h["warn"]:
            if t.startswith("sell setup"):
                z, ex = lv.get(s, {}).get("sell_zone"), lv.get(s, {}).get("exit")
                t = "sell setup" + (f", holders can lighten at Rs {z[0]:,.2f} to {z[1]:,.2f}" if z else "") + (f", support breaks below {_rs(ex)}" if ex else "")
                warn.setdefault("one", []).append(f"{s}: {t}")
            else:
                warn.setdefault(t, []).append(s)
    W = [x for x in warn.pop("one", [])]
    for t, names in warn.items():
        a, ours = split(names, hv)
        if a:
            W.append(f"{t[0].upper() + t[1:]}: {', '.join(a)}")
        W += [ours_line(ours)] if ours else []
    return [("Do at the open", todo), ("Our open calls", hold), ("Be careful with", W)]


def card(cfg: dict, secs: list[tuple[str, list[str]]], new: list[str], when: str, close: str) -> bytes:
    from .notecard import Note
    n = Note(cfg, "Plan for the Next Session", when)
    todo = secs[0][1]
    n.h1(f"{len(todo)} thing{'s' if len(todo) != 1 else ''} to do at the open" if todo else "Nothing to buy or sell at the open")
    n.para(f"Worked out after the close of {close}.")
    for title, rows in secs:
        if rows:
            n.points(title, rows[:12])
    if new:
        n.points("New since the close", new[:8])
    n.source("Two-engine plan, swing calls and tested warnings, own calculation. For information only, not investment advice.")
    return n.png("", True)


def text(secs: list[tuple[str, list[str]]], new: list[str], timing: list[str], when: str, close: str) -> str:
    L = [f"<b>Plan for {esc(when)}</b>", f"Worked out after the close of {esc(close)}."]
    for title, rows in secs:
        L += ["", f"<b>{title}</b>"] + ([esc(x) for x in rows] or ["Nothing."])
    L += ["", "<b>New since the close</b>"] + ([esc(x) for x in new] or ["No new filing, headline, board meeting or ex-date for these shares."])
    if timing:
        L += ["", "<b>Timing</b>"] + [esc(x) for x in timing]
    return "\n".join(L + ["", "<i>For information only, not investment advice.</i>"])
