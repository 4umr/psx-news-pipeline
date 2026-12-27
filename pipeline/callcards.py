"""Cards for the swing calls that go to the community: BUY, SELL, the Friday scoreboard and the stay-away list.

Drawn in the research-note style (notecard.Note), sent to the owner's bot chat with a WhatsApp-ready text; he shares them.
Levels are fixed in rupees on the day of the call (swingcall.py), so every follower has the same target and exit.
Numbers in TEST / GRADE_A come from research/full_method/card_numbers.out, AVOID from research/public_calls/avoid.out: change them
only with a new test."""
from __future__ import annotations


import pandas as pd

from .notecard import Note, _date, _day_labels, _strip, pct

TEST = {"n": 167, "win": 0.84, "avg": 0.091, "win_avg": 0.14, "loss_avg": -0.15, "days": 47, "run": 2}
GRADE_A = {"n": 106, "win": 0.88, "avg": 0.106}
AVOID = {"d60": -0.022, "behind": 0.55, "weeks": 0.67}
HOLDING = "We may hold shares in the companies named here."
RISK = "Tested on past prices; the next calls can do worse. " + HOLDING


def rs(v: float) -> str:
    return f"Rs {v:,.2f}" if v < 1000 else f"Rs {v:,.0f}"


def _yoy(v: float) -> str:
    return "more than 4 times a year ago" if v >= 3 else "level with a year ago" if abs(v) < 0.005 else f"{abs(v) * 100:.0f}% {'above' if v > 0 else 'below'} a year ago"


def _test_strip(c: Note):
    c.exhibit("Back-test of this rule, last 10 years", "after costs")
    _strip(c, [("Calls", f"{TEST['n']}", 14), ("Made money", f"{TEST['win']:.0%}", 19), ("Average call", f"{TEST['avg'] * 100:+.0f}%", 21),
               ("Average loser", f"{TEST['loss_avg'] * 100:+.0f}%", 22), ("Usual time", "1 to 3 months", 24)])


def buy_card(cfg: dict, c: dict, px: pd.DataFrame, sess) -> bytes:
    """c: a call from swingcall (close, limit, target, stop, y, dps, yoy, label, m200, name, news). px: date + close, adjusted for splits."""
    n = Note(cfg, "Swing Call: Buy", f"{_date(pd.Timestamp(sess).to_pydatetime())}, after the close")
    n.h1(f"Buy {c['sym']} up to {rs(c['limit'])}")
    n.para(f"{c.get('name') or c['sym']} closed at {rs(c['close'])}. It paid {rs(c['dps'])} a share in dividends over the last year, "
           f"{c['y'] * 100:.1f}% of the price, its latest quarterly profit was {_yoy(c['yoy'])}, and the price is above its 200-day average.")
    from .notecard import _stats
    _stats(n, [("Buy up to", rs(c["limit"]), None, "do not pay more"), ("Target", rs(c["target"]), 1, f"{(c['target'] / c['close'] - 1) * 100:+.0f}% from the close"),
               ("Exit below", rs(c["stop"]), -1, "on a closing price"), ("Longest hold", "6 months", None, "usually 1 to 3")])
    p = px.tail(120)
    if len(p) >= 30:
        n.exhibit(f"{c['sym']} closing price, last {len(p)} trading days", "Rupees")
        n.chart([float(v) for v in p["c"]], _day_labels([pd.Timestamp(d).to_pydatetime() for d in p["date"]]), h=300,
                refs=[(c["target"], f"Target {c['target']:,.0f}"), (c["stop"], f"Exit {c['stop']:,.0f}")],
                fmt="{:,.0f}" if c["close"] >= 50 else "{:,.1f}")
    n.exhibit("Why this stock")
    n.table(["", "", ""], [("Dividend", "last 12 months, against the price", f"{c['y'] * 100:.1f}% a year"),
                           ("Profit", f"{c['label']}, a share, against a year ago", "more than 4x" if c["yoy"] >= 3 else pct(c["yoy"] * 100, 0)),
                           ("Trend", "above its 200-day average", rs(c["m200"])), *_check_rows(c)], [20, 52, 28], "llr", fs=24)
    if _grade(c):
        n.para(_grade(c))
    if c.get("news"):
        n.points("News to know", [c["news"]])
    n.points("How to follow it", ["Use about one eighth of your swing money, never all of it in one call.",
                                  "Sell after a close at or above the target, or at or below the exit. We send the sell call too."])
    _test_strip(n)
    n.source(f"PSX prices, dividends and results, own test. {RISK}")
    return n.png("", True)


def _check_rows(c: dict) -> list[tuple]:
    k = c.get("check") or {}
    if not k:
        return []
    comp = "profit, return on equity, no losses, P/E" if k.get("statements") else "yearly accounts not available today"
    return [("Company", comp, f"{k['company']} of 4 checks"), ("Payout", "10x rule, steady, raised, room to rise, ex-date", f"{k['dividend']} of 5 checks"),
            ("Chart", "averages, RSI, MACD, sector, support", f"{k['chart']} of 8 checks")]


def _grade(c: dict) -> str | None:
    return f"Passes our full checklist. In the test, {GRADE_A['win']:.0%} of such calls made money." if (c.get("check") or {}).get("grade") == "A" else None


def buy_text(c: dict, sess) -> str:
    return "\n".join([f"<b>SWING CALL: BUY {c['sym']}</b> ({pd.Timestamp(sess):%-d %b %Y})", "",
                      *(["New levels. They replace our earlier card for this stock.", ""] if c.get("revised") else []), f"Buy up to: {rs(c['limit'])} (last close {rs(c['close'])})", f"Target: {rs(c['target'])}",
                      f"Exit: a close at or below {rs(c['stop'])}", "Usual time: 1 to 3 months, 6 months at most", "",
                      f"Why: dividend {c['y'] * 100:.1f}% of the price, {c['label']} profit {_yoy(c['yoy'])}, price above its 200-day average.",
                      *([_grade(c)] if _grade(c) else []),
                      *([f"News to know: {c['news']}"] if c.get("news") else []),
                      "Size: about one eighth of your swing money. If it opens above the buying limit, do not chase it.", "",
                      f"Back-test of this rule over 10 years: {TEST['n']} calls, {TEST['win']:.0%} made money, losers lost {-TEST['loss_avg']:.0%} on average. "
                      "Past results do not guarantee the next call.", f"{HOLDING} For information only, not investment advice."])


def sell_card(cfg: dict, c: dict, sess) -> bytes:
    g = c.get("now") or 0
    n = Note(cfg, "Swing Call: Sell", f"{_date(pd.Timestamp(sess).to_pydatetime())}, after the close")
    n.h1(f"Sell {c['sym']}: {_reason(c)}")
    n.para(f"Sell at the next opening. {c['sym']} closed at {rs(c['last'])}, {abs(g) * 100:.1f}% {'above' if g >= 0 else 'below'} our entry price"
           f" after {c.get('days', 0)} trading days. " + ("The call did its job; take the money." if g > 0 else
                                                          "This call did not work. We take the loss as planned and move on."))
    from .notecard import _stats
    _stats(n, [("Entry", rs(c["entry"]), None, f"{pd.Timestamp(c['entry_d']):%-d %b %Y}"), ("Last close", rs(c["last"]), None, f"{pd.Timestamp(sess):%-d %b %Y}"),
               ("Result so far", pct(g * 100), g, "before dividends")])
    _test_strip(n)
    n.source(f"PSX closing prices. The final result uses the price we can really sell at, the next opening. {HOLDING}")
    return n.png("", True)


def _reason(c: dict) -> str:
    w = c.get("why") or ""
    return "target reached" if "target" in w else "exit level broken" if "stop" in w else "120 trading days are over"


def sell_text(c: dict, sess) -> str:
    g = c.get("now") or 0
    return "\n".join([f"<b>SWING CALL: SELL {c['sym']}</b> ({pd.Timestamp(sess):%-d %b %Y})", "", f"Reason: {_reason(c)}",
                      "When: at the next opening", f"Entry: {rs(c['entry'])}", f"Last close: {rs(c['last'])} ({pct(g * 100)}, before dividends)", "",
                      f"{HOLDING} For information only, not investment advice."])


def board_card(cfg: dict, live: list[dict], closed: list[dict], sess) -> bytes:
    """Every running call and every closed one: winners and losers alike."""
    n = Note(cfg, "Swing Calls: Scoreboard", _date(pd.Timestamp(sess).to_pydatetime()))
    won, op = sum(c["ret"] > 0 for c in closed), [c for c in live if c["status"] != "waiting"]
    n.h1(f"{len(closed)} calls closed, {won} made money" if closed else f"{len(live)} swing call{'s' if len(live) != 1 else ''} running" if live else "No swing calls running")
    if closed:
        n.para(f"Average closed call {sum(c['ret'] for c in closed) / len(closed) * 100:+.1f}% after costs. Every call we make is counted here, good and bad.")
    elif live:
        n.para("The record starts with these calls. Every call will be counted here, good and bad.")
    if live:
        n.exhibit("Running calls", "Rupees")
        n.table(["Stock", "Entry", "Now", "Target", "Exit", "Change"],
                [(c["sym"], f"{c['entry']:,.2f}" if c.get("entry") else f"up to {c['limit']:,.2f}", f"{(c.get('last') or c['close']):,.2f}", f"{c['target']:,.2f}",
                  f"{c['stop']:,.2f}", (pct((c.get("now") or 0) * 100), c.get("now") or 0) if c in op else "new") for c in live], [16, 24, 16, 16, 16, 14], "lrrrrr")
    if closed:
        n.exhibit("Closed calls, newest first", "after costs, with dividends")
        n.table(["Stock", "Bought", "Sold", "Why", "Result"],
                [(c["sym"], f"{pd.Timestamp(c['entry_d']):%-d %b %Y}", f"{pd.Timestamp(c['exit_d']):%-d %b %Y}", _reason(c), (pct(c["ret"] * 100), c["ret"]))
                 for c in sorted(closed, key=lambda c: c["exit_d"], reverse=True)[:12]], [15, 21, 21, 29, 14], "lllll"[:4] + "r")
    if not live and not closed:
        n.para("No stock passes all our checks now. We wait instead of forcing a call; in the test, almost half of all months had none.")
    _test_strip(n)
    n.source(f"PSX closing prices. {RISK}")
    return n.png("", True)


def board_text(live: list[dict], closed: list[dict], sess) -> str:
    L = [f"<b>SWING CALLS: SCOREBOARD</b> ({pd.Timestamp(sess):%-d %b %Y})", ""]
    if closed:
        L += [f"Closed: {len(closed)}, made money: {sum(c['ret'] > 0 for c in closed)}, average {sum(c['ret'] for c in closed) / len(closed) * 100:+.1f}% after costs", ""]
    for c in live:
        L.append(f"{c['sym']}: " + (f"entry {rs(c['entry'])}, now {rs(c['last'])} ({pct((c.get('now') or 0) * 100)})" if c.get("entry") and c.get("last") else f"new, buy up to {rs(c['limit'])}")
                 + f", target {rs(c['target'])}, exit {rs(c['stop'])}")
    if not live:
        L.append("No call is running: no stock passes all our checks.")
    return "\n".join(L + ["", f"{HOLDING} For information only, not investment advice."])


# ------------------------------------------------------------------ stay-away list
def avoid(inc: pd.DataFrame, mem: list[str], prof: dict, liq: dict | None, n: int = 10) -> list[dict]:
    """KSE-100, last quarter's profit down 30%+ and price below its own 200-day average; the most traded first."""
    out = []
    for s in inc.index:
        x, p = inc.loc[s], prof.get(s)
        if s in set(mem) and p and p["yoy"] < -0.3 and x["m200"] == x["m200"] and not bool(x["above200"]) and (liq is None or (liq.get(s) or 0) >= 5e6):
            out.append({"sym": s, "close": float(x["close"]), "yoy": p["yoy"], "label": p["label"], "gap": float(x["close"]) / float(x["m200"]) - 1, "v": (liq or {}).get(s) or 0})
    return sorted(out, key=lambda c: -c["v"])[:n]


def _drop(c: dict) -> str:
    return "loss" if c["yoy"] <= -1 else f"{c['yoy'] * 100:+.0f}%"


def avoid_card(cfg: dict, rows: list[dict], sess) -> bytes:
    n = Note(cfg, "Stay-Away List", _date(pd.Timestamp(sess).to_pydatetime()))
    n.h1("Weak profit, weak price: no new buying here yet")
    n.para("These KSE-100 companies earned at least 30% less than a year ago in their last quarter, and their shares trade below their 200-day average.")
    n.exhibit("The list, most traded first")
    n.table(["Stock", "Price (Rs)", "Quarter", "Profit, a year", "Against 200-day"],
            [(c["sym"], f"{c['close']:,.2f}", c["label"], (_drop(c), -1), (pct(c["gap"] * 100), c["gap"])) for c in rows], [18, 20, 18, 22, 22], "lrlrr")
    n.points("What it means", [f"Over the last 10 years such stocks did {-AVOID['d60'] * 100:.0f}% worse than the average KSE-100 stock over the next 3 months.",
                               "It is a warning, not a sell call: about half of them still went up. A stock leaves the list when profit or price recovers."])
    n.source(f"PSX prices and results, own test. {HOLDING}")
    return n.png("", True)


def avoid_text(rows: list[dict], sess, ours: list[str] | None = None) -> str:
    return "\n".join([f"<b>STAY-AWAY LIST</b> ({pd.Timestamp(sess):%-d %b %Y})", "", "Profit down 30% or more and price below the 200-day average:",
                      ", ".join(c["sym"] for c in rows), "", "No new buying here until profit or price recovers. It is a warning, not a sell call.",
                      *([f"We also have an open call on {', '.join(ours)}: it stands until its own target or exit."] if ours else []),
                      f"{HOLDING} For information only, not investment advice."])
