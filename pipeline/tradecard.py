"""Trade cards in the signal-channel layout (buy range, closing-basis stop, two targets, risk, allocation, type),
the format of the 'Trade Flow' FFL call Umer showed on 4 Dec 2026.

Where they come from:
  /trade SYM in the bot chat (commands.py) -> `request` -> card for ANY stock, always answered (READY or WAIT);
  `python -m pipeline trade SYM` (lab.yml menu 'trade' + symbol) -> the same, from GitHub;
  the evening swing scan (`scan`, swing.yml) -> READY setups among liquid stocks, at most
  `trade_cards.max_per_day`, plus a follow-up of every earlier card (entered the range, target, stop, missed).

Levels (chart only, prices adjusted for bonus / split jumps):
  BELOW the price: swing lows (lowest low of 11 sessions centred on it) of the last 250 sessions, the 10- and
  20-day lows, the 50/100/200-day averages, the middle of the 120-day range. ABOVE: swing highs, the 60-day
  and 52-week highs, and any of the 'below' kind now above the price (a broken support becomes resistance).
  Support S = the nearest level at or below the price; the cluster = every level within 3% below S.
  Buy range = cluster low .. S x 1.01 (at least 1.5% wide). Stop (CLOSING basis) = just under the next level
  below the cluster when it is within 4%, else cluster low x 0.98.
  Target 1 = the first level above that is 4%+ above the middle of the range (shown as a 1% band under it);
  Target 2 = the next one 4%+ above Target 1, within 30% of the range.
  READY when the price is in the range or at most 3% above it, the trend is up (price above the 200-day
  average and the 50-day above the 200-day) and Target 1 pays at least 1.5x the risk; else WAIT + the reason.
Risk: daily range (ATR 14) under 2% Low, under 3.5% Medium, else High; a 5% move today or a 8% fall in 5
sessions = High. Allocation: Low 4-5%, Medium 3-5%, High 2-3% of a portfolio.

HONEST RECORD (scratch callstyle.py, PSX 2010-2026, 7,970 calls of this kind): target reached first 41%, stop
53%, and on average no better than holding the market. Tested on our results signals too: stops neither help nor
hurt, targets halve the edge, waiting for the range misses the best ones (project guide, 4 Dec 2026). So the
card shows the record line, and the results backing (a GOOD quarter in the last 90 days: the part that was
tested to work) when there is one. Every card is logged and followed so the live record can be checked.
"""
from __future__ import annotations

from datetime import datetime

import numpy as np
import pandas as pd

from .common import esc, log

RECORD = ("Signal-channel calls (chart levels, sell at the target), tested on PSX 2010-2026 (7,970 calls): target "
          "41%, stop 53%, no better than holding the market. On results-backed buys, selling at a target cut the "
          "average from +3.2% to +1.2% vs similar stocks, so this card holds up to 60 sessions and exits early only "
          "on a close below the stop. A plan with a risk limit, not a forecast. Information only, not investment advice.")
VALID = 5      # sessions the buy range stays valid
MAX_HOLD = 60  # sessions a filled card is held (tested: hold 60, a closing stop is harmless, targets halve the edge)
COST = 0.006   # round trip, mid-cap level (backtest.DEFAULT_COST)


def _f(x: float) -> str:
    return f"{x:,.2f}"


def _lv(vals: list[tuple[float, str]], tol: float = 0.003) -> list[tuple[float, str]]:
    """Sorted high to low, near-duplicates (within 0.3%) merged (the first label kept)."""
    out: list[tuple[float, str]] = []
    for v, lab in sorted(((float(v), lab) for v, lab in vals if v and v == v and v > 0), reverse=True):
        if out and abs(out[-1][0] / v - 1) <= tol:
            continue
        out.append((round(v, 2), lab))
    return out


def plan(px: list[tuple], price: float | None = None, chg: float | None = None) -> dict | None:
    """px rows: (date, open, close, volume, high, low), oldest first. price = live price (else last close),
    chg = today's change in % (live). Returns the trade plan or None when there is too little history."""
    px = [p for p in px if p[2]][-260:]
    if len(px) < 130:
        return None
    d = [p[0] for p in px]
    c = np.array([p[2] for p in px], dtype=float)
    hi = np.array([(p[4] or p[2]) for p in px], dtype=float)
    lo = np.array([(p[5] or p[2]) for p in px], dtype=float)
    P = float(price or c[-1])
    ma = {n: float(c[-n:].mean()) for n in (50, 100, 200) if len(c) >= n}
    lvl: list[tuple[float, str]] = []
    for i in range(5, len(px) - 5):
        when = pd.Timestamp(d[i]).strftime("%d %b %Y" if i < len(px) - 230 else "%d %b")
        if lo[i] == lo[i - 5:i + 6].min():
            lvl.append((lo[i], f"{when} low"))
        if hi[i] == hi[i - 5:i + 6].max():
            lvl.append((hi[i], f"{when} high"))
    lvl += [(lo[-10:].min(), "10-day low"), (lo[-20:].min(), "20-day low"),
            (hi[-60:].max(), "60-day high"), (hi[-250:].max(), "52-week high"),
            ((hi[-120:].max() + lo[-120:].min()) / 2, "middle of the 120-day range")]
    lvl += [(v, f"{n}-day average") for n, v in ma.items()]
    below = _lv([x for x in lvl if x[0] <= P])
    above = sorted(_lv([x for x in lvl if x[0] > P * 1.003]))
    if not below:
        return {"status": "WAIT", "why": "no support below the price in the last year (at a new low)", "price": P}
    S = below[0][0]
    cluster = [x for x in below if x[0] >= S * 0.97]
    lo_r, hi_r = cluster[-1][0], S * 1.01
    if hi_r / lo_r - 1 < 0.015:
        lo_r = hi_r / 1.015
    under = [x for x in below if x[0] < lo_r * 0.995]
    if under and under[0][0] >= lo_r * 0.96:
        stop, stop_lab = under[0][0] * 0.995, f"just under the {under[0][1]} {_f(under[0][0])}"
    else:
        stop, stop_lab = lo_r * 0.98, "2% under the bottom of the range"
    lo_r, hi_r, stop = round(lo_r, 2), round(hi_r, 2), round(stop, 2)  # the card's numbers, used for every ratio
    mid = (lo_r + hi_r) / 2
    t1 = next((x for x in above if x[0] >= mid * 1.04), None)
    t2 = next((x for x in above if t1 and x[0] >= t1[0] * 1.04 and x[0] <= mid * 1.30), None)
    risk = mid / stop - 1
    rew1 = (t1[0] * 0.99 / mid - 1) if t1 else None
    tr = np.maximum(hi[1:] - lo[1:], np.maximum(abs(hi[1:] - c[:-1]), abs(lo[1:] - c[:-1])))
    atr = float(pd.Series(tr).ewm(alpha=1 / 14, adjust=False).mean().iloc[-1]) / c[-1] * 100
    move = chg if chg is not None else (c[-1] / c[-2] - 1) * 100
    fell5 = (P / c[-5] - 1) * 100 if len(c) > 5 else 0
    level = "Low" if atr < 2 else ("Medium" if atr < 3.5 else "High")
    if abs(move) >= 5 or fell5 <= -8:
        level = "High"
    alloc = {"Low": (4, 5), "Medium": (3, 5), "High": (2, 3)}[level]
    up = 200 in ma and P > ma[200] and ma.get(50, 0) > ma[200]
    where = "in" if lo_r <= P <= hi_r else ("above" if P > hi_r else "below")
    gap = P / hi_r - 1
    why = []
    if where == "above" and gap > 0.03:
        why.append(f"price is {gap * 100:.1f}% above the buy range: wait for a pullback")
    if not up:
        why.append("trend is not up (price under the 200-day average, or the 50-day under the 200-day)")
    if t1 is None:
        why.append("no resistance level far enough above for a target")
    elif rew1 is not None and rew1 < 1.5 * risk:
        why.append(f"Target 1 pays only {rew1 / risk:.1f}x the risk (needs 1.5x)")
    if where == "below":
        why.append("price is under the buy range")
    return {"status": "READY" if not why else "WAIT", "why": "; ".join(why), "price": P, "chg": move,
            "asof": str(d[-1])[:10], "lo": round(lo_r, 2), "hi": round(hi_r, 2), "stop": round(stop, 2),
            "t1": round(t1[0], 2) if t1 else None, "t1_lab": t1[1] if t1 else "",
            "t2": round(t2[0], 2) if t2 else None, "t2_lab": t2[1] if t2 else "",
            "S": S, "cluster": cluster, "stop_lab": stop_lab, "risk": risk, "rew1": rew1,
            "rew2": (t2[0] * 0.99 / mid - 1) if t2 else None, "mid": mid, "where": where,
            "level": level, "alloc": alloc, "atr": atr, "ma": ma, "up": up}


def _fit(why: str, room: int) -> str:
    """The wait reasons that fit the card's two lines (whole reasons, in order; the caption keeps them all)."""
    out = ""
    for r in why.split("; "):
        r = r.replace(" (price under the 200-day average, or the 50-day under the 200-day)", "")
        if out and len(out) + 2 + len(r) > room:
            break
        out = f"{out}; {r}" if out else r
    return out


def _target(x: float | None) -> str:
    return f"{_f(x * 0.99)} - {_f(x)}" if x else "n/a"


def spec(sym: str, name: str, p: dict, when: datetime, results: dict | None = None, reason: str = "",
         source: str = "", news: dict | None = None, more: list | None = None) -> dict:
    """alert_card spec for one plan. news = newsrisk.check() (company and sector news of the last 7 days)."""
    from . import newsrisk
    ready = p["status"] == "READY"
    head = (("in the buy range" if p["where"] == "in" else "near the buy range") if ready
            else "news risk, wait" if p.get("news_risk") else "levels to watch, wait")
    rows = [("Price now", f"Rs {_f(p['price'])}" + (f", {p['chg']:+.1f}% today" if p.get("chg") is not None else "")
             + f" (levels from the close of {pd.Timestamp(p['asof']):%d %b})", "", None),
            ("Status", "Ready: buy only inside the range" if ready else "Wait: " + _fit(p["why"], 125), "", None)]
    if news and news.get("negative"):
        it = news["negative"][0]
        rows.append(("News risk", f"{'Sector' if it['scope'] == 'sector' else 'Company'}: {newsrisk.line(it, 80)}. "
                     "Levels predate it and may not hold.", "", -1))
    if reason:
        rows.append(("Why it moved", reason, "", None))
    other = [it for it in (news or {}).get("items", []) if it not in (news or {}).get("negative", [])[:1]][:1]
    if other:
        rows.append(("Recent news", newsrisk.line(other[0], 120), "", None))
    if results:
        tag = {"big_up": "strong", "turnaround": "back to profit", "big_down": "weak", "to_loss": "turned to a loss"}
        good = results["cls"] in ("big_up", "turnaround")
        bad = results["cls"] in ("big_down", "to_loss")
        note = (" (tested: strong results backed +3-5% vs similar stocks over 60 sessions)" if good else
                " (weak results: a tested warning sign)" if bad else "")
        rows.append(("Results", f"{results['label']} {tag.get(results['cls'], '')} {results['line']}".replace("  ", " ")
                     .strip() + note, "", None))
    if not (results and results["cls"] in ("big_up", "turnaround")):
        rows.append(("Tested reason", "none (no strong result in the last 90 days): these are chart levels only, "
                     "which did not beat the market on their own (tested 2012-2026)", "", None))
    rows += more or []
    lo_a, hi_a = p["alloc"]
    rows += [("Risk", {"Low": "Low", "Medium": "Medium", "High": "High"}[p["level"]]
              + f" (moves about {p['atr']:.1f}% a day)", "", None),
             ("Allocation", f"{lo_a}-{hi_a}% of the portfolio (a stop hit then costs about "
              f"{hi_a * p['risk']:.1f}%)", "", None),
             ("Hold", f"Up to {MAX_HOLD} sessions (about 3 months); exit early only on a close below the stop. "
              "Targets are levels to watch, not exits (tested: selling at a target halved the gain)", "", None)]
    rr = f"From {_f(p['mid'])} (mid-range): risk {p['risk'] * 100:.1f}%"
    if p["rew1"] is not None:
        rr += f", Target 1 {p['rew1'] * 100:+.1f}%"
    if p["rew2"] is not None:
        rr += f", Target 2 {p['rew2'] * 100:+.1f}%"
    rows += [("Reward/risk", rr, "", None),
             ("Cancelled if", f"it closes below {_f(p['stop'])}, or the range is not reached in {VALID} sessions",
              "", None)]
    cl = ", ".join(f"{lab} {_f(v)}" for v, lab in p["cluster"][:4])
    why = f"Buy range = support: {cl}. Stop {p['stop_lab']}."
    if p["t1"]:
        why += f" Target 1 = {p['t1_lab']} {_f(p['t1'])}."
    if p["t2"]:
        why += f" Target 2 = {p['t2_lab']} {_f(p['t2'])}."
    return {"theme": "psx", "kicker": "Swing trade setup" if ready else "Trade levels",
            "title": f"{name} ({sym}): {head}",
            "stats": [("Buy range", f"{_f(p['lo'])} - {_f(p['hi'])}", None, f"limit orders, valid {VALID} sessions"),
                      ("Stop loss", _f(p["stop"]), -1, "closing basis"),
                      ("Target 1", _target(p["t1"]), 1, ("watch level; Target 2: " + _target(p["t2"])) if p["t2"]
                       else "a level to watch, not the exit")],
            "rows_title": "Trade plan", "rows": rows, "why_title": "How the levels were found", "why": why,
            "extra_title": "How this kind of call has done", "extra": [RECORD],
            "source": source or ("PSX prices (scstrade), own calculation"
                                 + ("; leverage and order flow: Karachi Stocks" if more else ""))}


def caption(sym: str, name: str, p: dict, news: dict | None = None) -> str:
    """Short WhatsApp-ready text in the signal-channel order."""
    from . import newsrisk
    lines = [f"<b>{esc(sym)}</b> | {esc(name)}" + ("" if p["status"] == "READY" else " (wait)"),
             f"Buy: {_f(p['lo'])} - {_f(p['hi'])}",
             f"Stop loss: {_f(p['stop'])} (closing basis)"]
    if p["t1"]:
        lines.append(f"TP1: {_target(p['t1'])}" + (f" | TP2: {_target(p['t2'])}" if p["t2"] else "") + " (levels to watch)")
    lo_a, hi_a = p["alloc"]
    lines.append(f"Risk: {p['level']} | Allocation: {lo_a}-{hi_a}% | Hold up to {MAX_HOLD} sessions, exit on a close below the stop")
    if p["status"] != "READY":
        lines.append(f"Wait: {esc(p['why'])}")
    if news and news.get("negative"):
        lines.append(f"News risk: {esc(newsrisk.line(news['negative'][0]))}")
    lines.append("<i>Info only, not investment advice.</i>")
    return "\n".join(lines)


def _name(sym: str) -> str:
    from .sources import scs
    try:
        for r in scs.daily_activity():
            if r.get("company_code") == sym and r.get("company_name"):
                n = r["company_name"]
                for w in (" (Consolidated)", " Consolidated", " Limited", " Ltd.", " Ltd"):
                    n = n.replace(w, "")
                return n.strip()
    except Exception:  # noqa: BLE001
        pass
    return sym


def _live(sym: str, now: datetime) -> tuple[float | None, float | None, str]:
    """(price, change %, what it is) during the session; (None, None, '') otherwise."""
    from . import watchers
    from .sources import psx, scs
    if now.weekday() > 4 or not (9, 15) <= (now.hour, now.minute) <= (16, 45):
        return None, None, ""
    try:
        view = scs.kse100_view_cached()
        if not watchers.trading_started(now, view):
            return None, None, ""
        scr = psx.live_screener(view)
        if sym in scr:
            return scr[sym][0], scr[sym][1], "live"
        row = next((r for r in view if r.get("company_code") == sym), None)
        if row and row.get("CurrentPrice") and row.get("LDCP"):
            return row["CurrentPrice"], (row["CurrentPrice"] / row["LDCP"] - 1) * 100, "live"
    except Exception:  # noqa: BLE001
        log.warning("trade card: live price failed")
    return None, None, ""


def build(sym: str, now: datetime, state=None) -> tuple[bytes | None, str, dict | None]:
    """(png, caption, plan) for one stock now; png None + a message when it cannot be done."""
    from . import cards, lab, scan
    from .common import load_config
    px = lab._history(sym, 420)
    if not px:
        return None, f"No price history found for {esc(sym)}.", None
    today = f"{now:%Y-%m-%d}"
    price, chg, _ = _live(sym, now)
    if price is not None and px[-1][0][:10] == today:
        px = px[:-1]  # today's bar (if any) is still moving: levels come from the last finished session
    p = plan(px, price, chg)
    if p is None:
        return None, f"{esc(sym)}: less than 130 sessions of prices, too short for levels.", None
    if "lo" not in p:
        return None, f"{esc(sym)} at Rs {_f(p['price'])}: {esc(p['why'])}. No trade levels.", p
    name = _name(sym)
    results = None
    try:
        results = scan._last_result(sym, today)
    except Exception:  # noqa: BLE001
        pass
    reason = ""
    if state is not None and p.get("chg") is not None and abs(p["chg"]) >= 3:
        try:
            from . import watchers
            reason = watchers.move_reasons([sym], {sym: name}, state, now).get(sym, "")
        except Exception:  # noqa: BLE001
            log.warning("trade card: move reason failed")
    news = news_for(sym, name, p, px, today)
    more = khi_rows(sym, live=price is not None) if state is not None else []
    try:  # agreement score from last evening's encrypted calls file
        from . import agree, callwatch
        lv = (((callwatch.load() if state is not None else None) or {}).get("levels") or {}).get(sym) or {}
        if lv.get("k") is not None:
            more.insert(0, ("Checks", agree.words({"k": lv["k"], "c": lv.get("kc"), "in": lv.get("kin", True)}), "", agree.sign(lv["k"])))
    except Exception:  # noqa: BLE001
        log.exception("trade card: agreement row failed for %s", sym)
    if state is not None:
        try:  # is the price right? (rightprice.py: the tested method of its sector; information, never moves the levels)
            from . import rightprice
            v = rightprice.lookup(sym, None)[0]
            if v:
                more.insert(0, ("Right price", rightprice.normal_note(v) if v.get("fair") and rightprice.normal_note(v) and v["zone"] == "buy"
                                and (v["normal"].get("buy") or 0) < v["price"] else rightprice.headline(v).removeprefix("Right price to buy: "), "",
                                {"buy": 1, "above": -1, "far": -1}.get(v.get("zone"))))
        except Exception:  # noqa: BLE001
            log.exception("trade card: fair value row failed")
    cfg = load_config()
    png = cards.alert_card(cfg, spec(sym, name, p, now, results, reason, news=news, more=more), now)
    cap = caption(sym, name, p, news)
    try:  # one house view per share: what our own calls and warnings say (encrypted calls file of last evening)
        from . import callwatch, houseview
        f = callwatch.load() if state is not None else None
        if f and "house" in f:
            cap += f"\n\n<b>{esc(f['house'].get(sym) or houseview.line(None))}</b>"
    except Exception:  # noqa: BLE001
        log.exception("trade card: house view failed for %s", sym)
    return png, cap, p


def khi_rows(sym: str, live: bool) -> list[tuple]:
    """On request only (/trade): borrowed money in the stock (MTS, futures open interest) and, during the session,
    today's order flow from the tick record (Karachi Stocks). Information, not tested; never changes the plan."""
    from .sources import khi
    rows: list[tuple] = []
    try:
        if not khi.enabled("trade"):
            return rows
        from datetime import timedelta
        t = datetime.now().date()
        parts = []
        m = khi.mts(sym, f"{t - timedelta(days=10):%Y-%m-%d}", f"{t:%Y-%m-%d}")
        if m and (last := max(m, key=lambda r: r["date"])).get("net_amt"):
            parts.append(f"MTS Rs {last['net_amt'] / 1e6:,.0f} m financed ({last['date'][5:]})")
        oi = khi.by_stock(khi.futures_oi(sym, f"{t - timedelta(days=7):%Y-%m-%d}", f"{t:%Y-%m-%d}"), "pct_ff")
        if oi.get(sym):
            parts.append(f"futures open interest {oi[sym]:.2f}% of free float")
        if parts:
            rows.append(("Leverage", "; ".join(parts) + " (borrowed money: forced selling if it falls)", "", None))
        if live and (of := khi.orderflow(khi.ticks(sym))):
            s = f"VWAP {_f(of['vwap'])}"
            if of.get("buy_pct") is not None:
                s += f"; {of['buy_pct']:.0f}% of volume bought at the offer"
            if of.get("bid_qty") and of.get("ask_qty"):
                s += f"; quote {of['bid_qty']:,.0f} bid / {of['ask_qty']:,.0f} offered"
            rows.append(("Order flow today", s + " (not tested)", "", None))
    except Exception:  # noqa: BLE001
        log.exception("trade card: Karachi Stocks rows failed for %s", sym)
    return rows


def news_for(sym: str, name: str, p: dict, px: list[tuple], today: str) -> dict | None:
    """Company + sector news of the last 7 days (newsrisk); negative news turns the plan to WAIT, risk High."""
    from . import newsrisk
    try:
        sector, peers = newsrisk.sector_of(sym)
        fell5 = (p["price"] / px[-5][2] - 1) * 100 if len(px) >= 5 and px[-5][2] else None
        news = newsrisk.check(sym, name, sector, peers, fell5, today=today)
    except Exception:  # noqa: BLE001
        log.exception("trade card: news check failed for %s", sym)
        return None
    newsrisk.apply(p, news)
    return news


def request(sym: str, state, now: datetime) -> tuple[bytes | None, str]:
    """The /trade command: card + caption for one stock; logged privately (state 'trade_req')."""
    png, cap, p = build(sym, now, state)
    if p and "lo" in p:
        log_ = state.data.setdefault("trade_req", [])
        log_.append({"sym": sym, "ts": int(now.timestamp()), "status": p["status"], "price": p["price"],
                     "lo": p["lo"], "hi": p["hi"], "stop": p["stop"], "t1": p["t1"], "t2": p["t2"]})
        state.data["trade_req"] = log_[-200:]
    return png, cap


# ---------------------------------------------------------------- evening scan + follow-up (swing.yml)
def _px_rows(g: pd.DataFrame) -> list[tuple]:
    return [(f"{r.date:%Y-%m-%d}", r.o, r.c, r.v, r.h, r.l) for r in g.itertuples()]


def follow(cards_: list[dict], df: pd.DataFrame) -> list[str]:
    """Move every waiting / open card forward with the sessions after it. Returns lines for what changed."""
    out = []
    by = {s: g.sort_values("date") for s, g in df[df["sym"].isin({c["sym"] for c in cards_})].groupby("sym")}
    for c in cards_:
        if c["status"] not in ("waiting", "open"):
            continue
        g = by.get(c["sym"])
        if g is None:
            continue
        g = g[g["date"] > pd.Timestamp(c["date"])]
        seen = c.get("seen", 0)
        prev = None
        for k, r in enumerate(g.itertuples(), 1):
            if k <= seen:
                prev = r.c
                continue
            if prev and abs(r.c / prev - 1) > 0.105 and abs(r.c - prev) > 1.05:
                c.update(status="ended", how="corporate action (price jump)", end=f"{r.date:%Y-%m-%d}")
                out.append(f"{c['sym']}: card ended, bonus or split changed the prices")
                break
            prev = r.c
            c["seen"] = k
            if c["status"] == "waiting":
                if k > VALID:
                    c.update(status="missed", end=f"{r.date:%Y-%m-%d}")
                    out.append(f"{c['sym']}: never came into the buy range in {VALID} sessions (card closed)")
                    break
                if r.l <= c["hi"]:
                    c.update(status="open", entry=round(min(r.o, c["hi"]), 2), entry_date=f"{r.date:%Y-%m-%d}", k0=k)
                    out.append(f"{c['sym']}: entered the buy range at {_f(c['entry'])} ({r.date:%d %b})")
                else:
                    continue
            held = k - c["k0"] + 1
            px_out, how = None, None
            if c.get("t1") and not c.get("t1_hit") and r.h >= c["t1"] * 0.99:
                c["t1_hit"] = f"{r.date:%Y-%m-%d}"  # noted, not an exit (tested: target exits halve the edge)
                out.append(f"{c['sym']}: reached target 1 {_f(c['t1'])} ({r.date:%d %b}); the plan holds to {MAX_HOLD} sessions")
            if r.c < c["stop"]:
                px_out, how = r.c, "stopped"
            elif held >= c.get("hold", MAX_HOLD):
                px_out, how = r.c, "time limit"
            if how:
                res = px_out / c["entry"] - 1 - COST
                c.update(status="closed", how=how, exit=round(px_out, 2), end=f"{r.date:%Y-%m-%d}", result=round(res, 4))
                out.append(f"{c['sym']}: {how} at {_f(px_out)} ({r.date:%d %b}), {res * 100:+.1f}% after costs")
                break
    return out


def record(cards_: list[dict]) -> str:
    done = [c for c in cards_ if c["status"] == "closed"]
    n_all = len([c for c in cards_ if c["status"] != "ended"])
    if not done:
        return f"Trade cards so far: {n_all}, none closed yet."
    tg = sum(c["how"] == "target 1" for c in done)  # cards closed at a target before 14 Dec 2026 (old plan)
    sl = sum(c["how"] == "stopped" for c in done)
    tm = sum(c["how"] == "time limit" for c in done)
    hit = sum(1 for c in cards_ if c.get("t1_hit"))
    miss = sum(c["status"] == "missed" for c in cards_)
    avg = sum(c["result"] for c in done) / len(done)
    return (f"Trade cards so far: {n_all}; closed {len(done)}: held to the end {tm}, stopped {sl}"
            + (f", sold at a target (old plan) {tg}" if tg else "") + f"; reached target 1 on the way {hit}; "
            f"never filled {miss}. Average closed result {avg * 100:+.1f}% after costs.")


def scan(cfg: dict, df: pd.DataFrame, sess: pd.Timestamp, sender, st: dict, min_adtv: float,
         force: bool = False) -> None:
    """After the close: follow earlier cards, then card the best READY setups among liquid stocks."""
    from . import cards, lab, scan as dscan
    tc = cfg.get("trade_cards") or {}
    if not tc.get("enabled", True):
        return
    book = st.setdefault("trade_cards", [])
    if st.get("tc_day") == f"{sess:%Y-%m-%d}" and not force:
        return
    # send: false (24 Dec 2026, 15 of 15 closed cards stopped out): cards are still picked, logged and followed, nothing is
    # sent; cards sent before that keep their follow-up messages and live alerts until they close
    quiet = not tc.get("send", True)
    changes = follow([c for c in book if not c.get("quiet")], df)
    follow([c for c in book if c.get("quiet")], df)
    day = df[df["date"] == sess]
    lock = day["lock_up"].fillna(False).astype(bool) if "lock_up" in day else False
    liquid = day[(day["adtv20"] >= min_adtv) & ~lock]["sym"].tolist()
    recent = {c["sym"] for c in book if c["date"] >= f"{sess - pd.Timedelta(days=14):%Y-%m-%d}"}
    hist = df[df["sym"].isin(liquid) & (df["date"] > sess - pd.Timedelta(days=420))]
    ready = []
    for sym, g in hist.groupby("sym"):
        if sym in recent:
            continue
        try:
            g = g.sort_values("date")
            refs = ({f"{d:%Y-%m-%d}": r for d, r in zip(g["date"], g["ref"]) if pd.notna(r) and r > 0}
                    if "ref" in g else None)
            p = plan(lab.adjust_jumps(_px_rows(g), refs))
        except Exception:  # noqa: BLE001
            log.exception("trade card plan failed for %s", sym)
            continue
        if p and p.get("status") == "READY":
            ready.append((sym, p))
    ready.sort(key=lambda x: -(x[1]["rew1"] / x[1]["risk"]))
    picked, held = [], []
    day_s = f"{sess:%Y-%m-%d}"
    for sym, p in ready[:12]:
        res = dscan._last_result(sym, day_s)
        # only stocks with a TESTED reason get a card: a strong result in the last 90 days (11 Dec 2026: the
        # levels recipe alone was positive in 4 of 17 years; a zone fill held 20 sessions -0.6% vs the market,
        # research/levels). Weak or no recent result -> no card.
        if not (res and res["cls"] in ("big_up", "turnaround")):
            continue
        picked.append((0, sym, p, res))
    picked.sort(key=lambda x: x[0])
    final = []
    for k, sym, p, res in picked:  # news check only for the candidates (two Google searches each, memoised)
        if len(final) >= int(tc.get("max_per_day", 3)):
            break
        name = _name(sym)
        rows = _px_rows(hist[hist["sym"] == sym].sort_values("date"))
        news = news_for(sym, name, p, rows, day_s)
        if news and news.get("risk"):
            from . import newsrisk
            held.append(f"{sym}: {newsrisk.line(news['negative'][0])}")
            continue  # fresh negative company / sector news: the levels were set before it
        final.append((k, sym, p, res, name, news))
    picked = final
    to_channel = tc.get("chat") == "channel"
    when = datetime.now()
    for _, sym, p, res, name, news in picked:
        png = cap = None
        if not quiet:
            png = cards.alert_card(cfg, spec(sym, name, p, when, res,
                                             source=f"PSX closing prices {sess:%d %b %Y}, own calculation",
                                             news=news), when)
            cap = caption(sym, name, p, news)
        if quiet:
            pass
        elif to_channel:
            sender.send_photo(png, cap, name=f"trade_{sym}")
        else:
            from .commands import log_buttons
            sender.send_admin_photo(png, cap, name=f"trade_{sym}", buttons=log_buttons("tc", sym, sess))
        book.append({"sym": sym, "date": f"{sess:%Y-%m-%d}", "status": "waiting", "lo": p["lo"], "hi": p["hi"],
                     "stop": p["stop"], "t1": p["t1"], "t2": p["t2"], "close": p["price"],
                     "results": bool(res and res["cls"] in ("big_up", "turnaround")), **({"quiet": True} if quiet else {})})
    if quiet:
        held = []
    if changes or held or (not quiet and sess.dayofweek == 4 and (picked or book)):
        lines = ["<b>Trade cards: follow-up</b>"] + [esc(x) for x in changes]
        if held:
            lines += ["", "Chart setups held back for fresh negative news (no card):"] + [esc(x) for x in held]
        sender.send_admin("\n".join(lines + ["", esc(record(book))]))
    st["trade_cards"] = [c for c in book if c["status"] in ("waiting", "open")
                         or c["date"] >= f"{sess - pd.Timedelta(days=400):%Y-%m-%d}"]
    st["tc_day"] = f"{sess:%Y-%m-%d}"
    log.info("trade cards: %d ready, %d sent, %d held for news, %d follow-up changes", len(ready), len(picked), len(held), len(changes))
