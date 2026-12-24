"""Value swing calls (private, bot chat): the swing setup that survived the test of 25 Dec 2026.

BUY at the next open when a KSE-100 stock passes all three at the close:
  1 price at 10x the yearly cash dividend or less (paid in both of the last two years; power plants and chemicals
    only after a raise) = engines.div_table 'v2'
  2 the last quarter's profit a share is not below the same quarter a year earlier (result at most 150 days old)
  3 price above its own 200-day average
SELL at the next open after a close 15% above the entry, a close 15% below it, or after 120 sessions.
At most 8 open calls, one eighth of the swing money each; the rest waits in T-bills. Highest yield first.

TESTED (research/swing_finder/, docs/swing-calls.md): chosen among 16 setups x 10 exits on 2012-2019 only, then read on
2020-2026. 195 calls 2012 - Dec 2026: 76% made money (77% / 76% in the two halves), average +10.4% (winners +18%, losers -13%),
median 42 sessions to the target, account +23.1% a year with a worst fall of 11% (KSE-100 with dividends 20.8%, 51%).
Random liquid KSE-100 stocks with the same target and stop: 59%, +3.7%. Limits: the dividend rule itself was found on this
history, failed companies are missing from the price file, few calls in weak-dividend years. Judge it on live calls.

State: swing state 'swing_calls' (encrypted swing-data backup). Hooked in swing.scan after the two engines."""
from __future__ import annotations

from datetime import datetime

import pandas as pd

from .common import esc, log

TARGET, STOP, HOLD, SLOTS, FRESH, SIDE = 0.15, 0.15, 120, 8, 150, 0.005
TEST = {"n": 195, "win": 0.76, "avg": 0.104, "days": 42, "win_avg": 0.18, "loss_avg": -0.13}
TESTED = "Test 2012-26, 195 calls: 76% made money, average +10.4% a call (winners +18%, losers -13%), usually 2 to 4 months."


def _book(st: dict) -> list[dict]:
    return st.setdefault("swing_calls", [])


def _live(st: dict) -> list[dict]:
    return [c for c in _book(st) if c["status"] in ("waiting", "open", "selling")]


def profit(res: pd.DataFrame, sess) -> dict[str, dict]:
    """Latest announced quarter per stock against the same quarter a year earlier."""
    r = res[res["yoy_q"].notna()].copy()
    r["date"] = pd.to_datetime(r["date"])
    r = r[(r["date"] <= pd.Timestamp(sess)) & (r["date"] >= pd.Timestamp(sess) - pd.Timedelta(days=FRESH))]
    last = r.sort_values("date").groupby("sym").tail(1)
    return {x.sym: {"yoy": float(x.yoy_q), "label": str(x.label), "eps": x.eps_q, "ly": getattr(x, "eps_q_ly", None)} for x in last.itertuples()}


def candidates(inc: pd.DataFrame, mem: list[str], prof: dict, liq: dict | None, min_adtv: float = 5e6) -> list[dict]:
    out = []
    for s in inc.index:
        x, p = inc.loc[s], prof.get(s)
        if s not in set(mem) or not bool(x.get("v2")) or not bool(x.get("above200")) or not p or not p["yoy"] >= 0:
            continue
        if liq is not None and (liq.get(s) or 0) < min_adtv:
            continue
        out.append({"sym": s, "close": float(x["close"]), "y": float(x["y"]), "yoy": p["yoy"], "label": p["label"],
                    "m200": float(x["m200"]), "raised": bool(x.get("raised")), "sector": str(x.get("sector") or "")})
    return sorted(out, key=lambda c: -c["y"])


def _split(inc, s: str, since: str) -> float:
    """Share-count factor (bonus / split) of ex-dates after `since`: old prices x factor = today's basis."""
    try:
        f = 1.0
        for d, v in inc.loc[s].get("shares") or []:
            if d > since:
                f *= v
        return f
    except (KeyError, TypeError):
        return 1.0


def follow(st: dict, df: pd.DataFrame, inc: pd.DataFrame, sess) -> list[str]:
    """waiting -> open (next open) -> selling (target / stop / time at a close) -> closed (next open)."""
    notes = []
    live = _live(st)
    by = {s: g.sort_values("date") for s, g in df[df["sym"].isin({c["sym"] for c in live})].groupby("sym")}
    for c in live:
        g = by.get(c["sym"])
        if g is None:
            continue
        g = g[(pd.to_datetime(g["date"]) > pd.Timestamp(c["date"])) & (pd.to_datetime(g["date"]) <= pd.Timestamp(sess)) & (g["o"] > 0) & (g["c"] > 0)]
        if g.empty:
            continue
        if c["status"] == "waiting":
            a = g.iloc[0]
            if a["h"] == a["l"] and a["c"] > c["close"] * 1.04:
                c.update(status="missed", why="locked at the upper limit")
                notes.append(f"{c['sym']}: locked at its upper limit all day, could not be bought. Call withdrawn.")
                continue
            c.update(status="open", entry=float(a["o"]), entry_d=str(pd.Timestamp(a["date"]).date()))
        g = g[pd.to_datetime(g["date"]) >= pd.Timestamp(c["entry_d"])].reset_index(drop=True)
        e0 = g.iloc[0]
        for k in range(len(g)):
            x = g.iloc[k]
            day = str(pd.Timestamp(x["date"]).date())
            if c["status"] == "selling" and day > c["sell_d"]:
                gross = float(x["ao"]) / float(e0["ao"])
                c.update(status="closed", exit=float(x["o"]), exit_d=day, ret=gross * (1 - SIDE) / (1 + SIDE) - 1, days=k)
                notes.append(f"{c['sym']}: closed at Rs {c['exit']:,.2f} ({c['why']}), {c['ret'] * 100:+.1f}% after costs and "
                             f"with dividends, {k} sessions.")
                break
            f = _split(inc, c["sym"], c["entry_d"]) / _split(inc, c["sym"], day)
            chg = float(x["c"]) / (c["entry"] * f) - 1
            c.update(last=float(x["c"]), now=chg, days=k + 1, target=round(c["entry"] * f * (1 + TARGET), 2), stop=round(c["entry"] * f * (1 - STOP), 2))
            if c["status"] != "open":
                continue
            why = "target reached" if chg >= TARGET else "15% stop" if chg <= -STOP else "120 sessions are over" if k + 1 >= HOLD else None
            if why:
                c.update(status="selling", why=why, sell_d=day)
        if c["status"] == "selling":
            notes.append(f"SELL {c['sym']} at the next open: {c['why']} (close Rs {c['last']:,.2f}, {c['now'] * 100:+.1f}% on the entry).")
    return notes


def record(st: dict) -> dict:
    cl = [c for c in _book(st) if c["status"] == "closed"]
    op = [c for c in _book(st) if c["status"] in ("open", "selling")]
    return {"closed": len(cl), "won": sum(c["ret"] > 0 for c in cl), "avg": sum(c["ret"] for c in cl) / len(cl) if cl else None,
            "open": len(op), "now": sum(c.get("now") or 0 for c in op) / len(op) if op else None}


def record_line(st: dict) -> str:
    r = record(st)
    if not r["closed"] and not r["open"]:
        return "Live record: starts with the first call."
    s = f"Live record: {r['closed']} closed"
    if r["closed"]:
        s += f", {r['won']} made money ({r['won'] / r['closed']:.0%}; test 76%), average {r['avg'] * 100:+.1f}% (test +10.4%)"
    return s + f"; {r['open']} open" + (f", average {r['now'] * 100:+.1f}% so far" if r["now"] is not None else "") + "."


def _why(c: dict) -> str:
    return (f"Yield {c['y'] * 100:.1f}%{', raised' if c.get('raised') else ''}; {c['label']} profit {_yoy(c['yoy'])}; "
            f"above its 200-day average")


def _yoy(v: float) -> str:
    return f"{v * 100:+.0f}%" if abs(v) < 3 else "more than 4x a year ago"


def spec(new: list[dict], st: dict, sess) -> dict:
    rows = []
    for c in new:
        rows.append((f"BUY {c['sym']}", f"At the open, near Rs {c['close']:,.2f}. Sell at Rs {c['close'] * (1 + TARGET):,.2f} (+15%), "
                     f"exit on a close under Rs {c['close'] * (1 - STOP):,.2f}", "", 1))
        rows.append(("Why", _why(c), "", None))
        if c.get("news"):
            rows.append(("News risk", c["news"], "", -1))
    for c in [x for x in _live(st) if x["status"] in ("open", "selling")]:
        t = "SELL at the next open: " + c["why"] if c["status"] == "selling" else f"In at Rs {c['entry']:,.2f}, sell Rs {c['target']:,.2f}, exit under Rs {c['stop']:,.2f}, day {c['days']} of {HOLD}"
        rows.append((c["sym"], t, f"{(c.get('now') or 0) * 100:+.1f}%", 1 if (c.get("now") or 0) > 0 else -1))
    r = record(st)
    ttl = (f"Swing call: buy {' and '.join(c['sym'] for c in new)}" if 0 < len(new) <= 2 else f"{len(new)} swing calls" if new else "Swing calls: where they stand")
    return {"theme": "psx", "kicker": "Value swing calls", "title": ttl,
            "stats": [("Won in the test", "76%", 1, "of 195 calls"), ("Average call", "+10.4%", 1, "after costs"),
                      ("Live record", f"{r['closed']} closed", None, f"{r['won']} made money" if r["closed"] else f"{r['open']} open")],
            "rows_title": "Calls", "rows": rows,
            "why": ("A paying company at 10x its dividend or less, profit not falling, price already above its 200-day average. "
                    "Put one eighth of the swing money in each call. About 1 call in 4 loses, usually about 13%."),
            "extra_title": "Record", "extra": [TESTED, record_line(st)],
            "source": f"PSX closing prices {pd.Timestamp(sess):%d %b %Y}, results and dividends filed on PSX, own calculation"}


def caption(new: list[dict], notes: list[str], st: dict, sess) -> str:
    L = [f"<b>Value swing calls</b> · {pd.Timestamp(sess):%a %d %b} close"]
    for c in new:
        L.append(f"<b>BUY {esc(c['sym'])}</b> at the next open (last Rs {c['close']:,.2f}). Sell at +15%, about Rs {c['close'] * (1 + TARGET):,.2f}. "
                 f"Exit if it closes 15% down, about Rs {c['close'] * (1 - STOP):,.2f}. Longest hold 120 sessions. {esc(_why(c))}."
                 + (f" News risk: {esc(c['news'])}." if c.get("news") else ""))
    L += [esc(n) for n in notes]
    L += [esc(record_line(st)), "<i>Exact sell prices follow your own buying price. Info only, not investment advice.</i>"]
    return "\n\n".join(L)


def _news(c: dict) -> str | None:
    """A decided negative item of the last 7 days (newsrisk rules); a caution, not part of the test."""
    try:
        from . import newsrisk
        from .sources import scs_deep
        nm = (scs_deep.snapshot(c["sym"]) or {}).get("name") or c["sym"]
        r = newsrisk.check(c["sym"], nm, c.get("sector") or "")
        return str(r["negative"][0]["title"])[:110] if r.get("risk") and r.get("negative") else None
    except Exception:  # noqa: BLE001
        log.exception("swing call: news check failed")
        return None


def export_calls(st: dict) -> list[dict]:
    return [{"kind": "swing", "sym": c["sym"], "date": c["date"], "status": c["status"], "close": c["close"], "entry": c.get("entry"),
             "target": c.get("target"), "stop": c.get("stop"), "why": c.get("why")} for c in _live(st)]


def scan(cfg: dict, df: pd.DataFrame, sess, sender, st: dict, force: bool = False) -> list[dict]:
    cc = cfg.get("swing_calls") or {}
    if not cc.get("enabled", True):
        return []
    from . import engines
    L = engines.LAST
    if L.get("sess") is not None and pd.Timestamp(L["sess"]) == pd.Timestamp(sess) and L.get("res") is not None:
        inc, mem, res = L["inc"], L["mem"], L["res"]
    else:   # menu 'swing --calls': the engines did not run in this job
        from . import earnings
        from .core20 import _sectors
        res = earnings.classify(earnings.load_all(sorted(df["sym"].unique())))
        inc, mem = engines.div_table(df, res, sess, _sectors()), engines.members(engines.load())
    if inc is None or inc.empty or len(mem) < 80:
        log.warning("swing calls: dividend table or member list missing, nothing done")
        return []
    notes = follow(st, df, inc, sess)
    t = df[pd.to_datetime(df["date"]) > pd.Timestamp(sess) - pd.Timedelta(days=45)]
    liq = (t["c"] * t["v"]).groupby(t["sym"]).median().to_dict()
    day, new = str(pd.Timestamp(sess).date()), []
    busy = {c["sym"] for c in _live(st)}
    again = {c["sym"] for c in _book(st) if c.get("exit_d") == day or c.get("date") == day}   # sold or called today: not again tonight
    cand = candidates(inc, mem, profit(res, sess), liq, float(cc.get("min_adtv", 5e6)))
    log.info("swing calls: %d stocks pass, %d calls running", len(cand), len(busy))
    for c in cand:
        if len(busy) + len(new) >= SLOTS:
            break
        if c["sym"] in busy or c["sym"] in again:
            continue
        c["news"] = _news(c)
        new.append(c)
        _book(st).append({**{k: c[k] for k in ("sym", "close", "y", "yoy", "label", "news")}, "date": day, "status": "waiting"})
    friday = pd.Timestamp(sess).weekday() == 4
    if not (new or notes or force or (friday and _live(st))):
        return new
    try:
        from . import cards
        sender.send_admin_photo(cards.alert_card(cfg, spec(new, st, sess), datetime.now()), caption(new, notes, st, sess)[:1000], name="swing_calls")
        if len(caption(new, notes, st, sess)) > 1000:
            sender.send_admin(caption(new, notes, st, sess))
    except Exception:  # noqa: BLE001
        log.exception("swing calls: card failed")
        sender.send_admin(caption(new, notes, st, sess))
    return new
