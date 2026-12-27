"""Teacher's dividend cycle cards (private, bot chat): buy after the ex-date drop, sell when the price is back at the
close before the ex-date (his "value it always comes back to"), hold for the next dividend if it does not come back.

TESTED (research/dividend_swing/study18.py, docs/dividend-swing.md part 6; 862 cash ex-dates of liquid KSE-100
payers 2012-2026, split-adjusted): the ex-date close falls about 1.0x the dividend; the price got back to the
pre-dividend close 96% of the time (banks 98%), median 8-9 sessions; average trade +2.9% (banks +3.7%), worst tenth
+0.2%; buying 5 sessions after the ex-date +4.6% (banks +6.1%). BUT holding the same stock the same days earned a
little more, the 4% that never came back lost about 30%, and capital rotated only through these cycles compounded
8-19% a year vs 32% for the Income engine. So these are short swing calls with a high hit rate, sized small, next
to the two-engine portfolio, not instead of it. Selling BEFORE the ex-date and buying back lost money in the test
(study / part 1): the card says so when a held stock's ex-date is near.

Universe: KSE-100 members that paid a cash dividend in each of the last two years (engines.div_table 'cons') and
trade Rs 10m+ a day. Call: last ex-date 0-7 sessions ago, price still 1%+ under the pre-dividend close (more than the 0.5% round-trip cost), and the
stock's own record (5 years) got back at least 80% of the time. Entry = the next open; target = the pre-dividend
close; stuck after 60 sessions = hold for the next dividend (break-even shown). One call per ex-date.
State: swing state 'cycle' (encrypted swing-data backup). Hooked in swing.scan after the two-engine portfolio.
"""
from __future__ import annotations

from datetime import datetime

import pandas as pd

from .common import esc, log

MAX_SINCE, MIN_GAP, MIN_BACK, MIN_N, STUCK, MAX_CARDS = 7, 0.01, 0.80, 3, 60, 6
TESTED = ("Tested 2012-26 on 862 KSE-100 ex-dates: back to the pre-dividend price 96% of the time (banks 98%), "
          "median 8-9 sessions, average +2.9% a trade (banks +3.7%). Holding the stock earned a little more; "
          "the 4% that never came back lost about 30%.")


TESTED_SHORT = ("Test 2012-26, 862 KSE-100 ex-dates: back at the pre-dividend price 96% of the time, median 8-9 "
                "sessions, +2.9% a trade.")


def _book(st: dict) -> list[dict]:
    return st.setdefault("cycle", [])


def candidates(inc: pd.DataFrame, mem: list[str], liq: dict | None = None, min_adtv: float = 1e7) -> list[dict]:
    out = []
    memset = set(mem)
    for s in inc.index:
        x = inc.loc[s]
        cy = x.get("cyc")
        if s not in memset or not x.get("cons") or not isinstance(cy, dict):
            continue
        if liq is not None and (liq.get(s) or 0) < min_adtv:
            continue
        last = cy["last"]
        gap = last["pre"] / x["close"] - 1 if x["close"] else 0
        if not (0 <= cy["since"] <= MAX_SINCE) or gap < MIN_GAP:
            continue
        ok = (cy.get("n") or 0) >= MIN_N and (cy.get("back") or 0) >= MIN_BACK
        out.append({"sym": s, "close": float(x["close"]), "target": last["pre"], "dps": last["dps"], "ex": last["d"],
                    "since": cy["since"], "gap": gap, "n": cy.get("n"), "back": cy.get("back"), "med": cy.get("med"),
                    "every": cy.get("gap"), "y": float(x.get("y") or 0), "ok": ok})
    return sorted(out, key=lambda c: (not c["ok"], -(c["back"] or 0), -c["gap"]))


def follow(st: dict, df: pd.DataFrame, sess: pd.Timestamp) -> list[str]:
    """Open calls: filled at the next open after the call; closed the first session whose high reaches the target."""
    notes = []
    by = {s: g.sort_values("date") for s, g in df[df["sym"].isin({c["sym"] for c in _book(st) if c["status"] in ("waiting", "open")})].groupby("sym")}
    for c in _book(st):
        if c["status"] in ("closed", "missed") or c["sym"] not in by:
            continue
        g = by[c["sym"]]
        g = g[pd.to_datetime(g["date"]) > pd.Timestamp(c["date"])]
        if g.empty:
            continue
        if c["status"] == "waiting":
            c["entry"] = float(g["o"].iloc[0]) if g["o"].iloc[0] > 0 else float(g["c"].iloc[0])
            c["entry_d"] = str(pd.Timestamp(g["date"].iloc[0]).date())
            c["status"] = "open"
            if c["entry"] >= c["target"]:      # opened at or above the target: nothing to win, not a trade
                c.update(status="missed", why="opened at or above the target")
                continue
        g2 = g[pd.to_datetime(g["date"]) >= pd.Timestamp(c["entry_d"])]
        hit = g2[g2["h"] >= c["target"]] if "h" in g2 else g2[g2["c"] >= c["target"]]
        c["days"] = int(len(g2))
        c["last"] = float(g2["c"].iloc[-1])
        if len(hit):
            d0 = hit.iloc[0]
            px = max(c["target"], float(d0["o"])) if d0["o"] >= c["target"] else c["target"]
            c.update(status="closed", exit=px, exit_d=str(pd.Timestamp(d0["date"]).date()),
                     ret=px * 0.9975 / (c["entry"] * 1.0025) - 1, days=int(len(g2[pd.to_datetime(g2["date"]) <= pd.Timestamp(d0["date"])])))
            notes.append(f"{c['sym']}: back at its pre-dividend value Rs {c['target']:,.2f} on {c['exit_d']} after "
                         f"{c['days']} sessions, {c['ret'] * 100:+.1f}% (bought Rs {c['entry']:,.2f}). Sell.")
        elif c["days"] >= STUCK and not c.get("stuck"):
            c["stuck"] = True
            notes.append(f"{c['sym']}: {c['days']} sessions and not back at Rs {c['target']:,.2f} (now Rs {c['last']:,.2f}, "
                         f"{(c['last'] / c['entry'] - 1) * 100:+.1f}%). Plan: hold for the next dividend and sell when it is back.")
    return notes


def record(st: dict) -> dict:
    cl = [c for c in _book(st) if c["status"] == "closed"]
    op = [c for c in _book(st) if c["status"] == "open"]
    return {"closed": len(cl), "won": sum(1 for c in cl if c["ret"] > 0),
            "avg": (sum(c["ret"] for c in cl) / len(cl)) if cl else None,
            "days": (sorted(c["days"] for c in cl)[len(cl) // 2]) if cl else None, "open": len(op),
            "stuck": sum(1 for c in op if c.get("stuck"))}


def record_line(st: dict) -> str:
    r = record(st)
    if not r["closed"] and not r["open"]:
        return "Dividend cycle calls: none yet."
    s = f"Dividend cycle calls: {r['closed']} closed"
    if r["closed"]:
        s += f", {r['won']} made money, average {r['avg'] * 100:+.1f}%, median {r['days']} sessions"
    return s + f"; {r['open']} open" + (f" ({r['stuck']} stuck, held for the next dividend)" if r["stuck"] else "") + "."


def spec(new: list[dict], st: dict, sess: pd.Timestamp, soon: list[str]) -> dict:
    rows = []
    for c in new:
        rows.append((c["sym"], f"BUY near Rs {c['close']:,.2f}, sell at Rs {c['target']:,.2f}. "
                     f"Back {c['back'] * 100:.0f}% of {c['n']} times, ~{c['med']:.0f} sessions",
                     f"+{c['gap'] * 100:.1f}%", 1))
    for c in [c for c in _book(st) if c["status"] == "open"][-6:]:
        now = (c.get("last") or c["entry"]) / c["entry"] - 1
        rows.append((c["sym"], f"Bought Rs {c['entry']:,.2f} ({pd.Timestamp(c['entry_d']):%d %b}), sell at Rs {c['target']:,.2f}"
                     + (". Stuck: hold for the next dividend" if c.get("stuck") else ""),
                     f"{now * 100:+.1f}%", 1 if now > 0 else -1 if now < 0 else None))
    for s in soon[:4]:
        rows.append(("Ex-date soon", s, "", None))
    r = record(st)
    return {"theme": "psx", "kicker": "Dividend cycle · teacher's method, tested",
            "title": ((f"{new[0]['sym']} is below its price before the dividend" if len(new) == 1 else
                       f"{len(new)} stocks below their price before the dividend") if new else "Dividend cycle: open calls"),
            "stats": [("New calls", f"{len(new)}", None, f"{sess:%d %b %Y} close"),
                      ("Back in the test", "96%", 1, "median 8-9 sessions"),
                      ("Your record", f"{r['closed']} closed", None,
                       f"avg {r['avg'] * 100:+.1f}%" if r["avg"] is not None else "starts now")],
            "rows_title": "Calls", "rows": rows,
            "why": ("Buy after the ex-date drop, sell when the price is back where it was before the dividend. Small "
                    "size each: high hit rate, small gains; about 1 in 25 got stuck and lost about 30% before it came back."),
            "extra_title": "Record", "extra": [TESTED_SHORT, record_line(st)],
            "source": f"PSX closing prices {sess:%d %b %Y}, dividends from PSX reference prices, own calculation"}


def cautions(new: list[dict], st: dict, sess) -> list[str]:
    """What our own warnings say about today's new calls (houseview.py): told beside the call, they do not block it."""
    try:
        from . import houseview, predict
        hv = houseview.build(st, {}, predict._read(predict.LIST_FILE), today=pd.Timestamp(sess).to_pydatetime())
        return [f"Caution on {c['sym']}: {'; '.join(hv[c['sym']]['warn'])}." for c in new if (hv.get(c["sym"]) or {}).get("warn")]
    except Exception:  # noqa: BLE001
        log.exception("cycle: cautions failed")
        return []


def caption(new: list[dict], notes: list[str], st: dict, sess: pd.Timestamp) -> str:
    lines = [f"<b>Dividend cycle</b> · {sess:%a %d %b}"]
    for c in new:
        lines.append(f"BUY {esc(c['sym'])} at the open near Rs {c['close']:,.2f}, sell at Rs {c['target']:,.2f} "
                     f"(+{c['gap'] * 100:.1f}%); back {c['back'] * 100:.0f}% of {c['n']} times, ~{c['med']:.0f} sessions")
    lines += [esc(x) for x in cautions(new, st, sess)]
    lines += [esc(n) for n in notes]
    lines += [esc(record_line(st)), "<i>Info only, not investment advice.</i>"]
    return "\n".join(lines)


def _soon(held: set[str], sess: pd.Timestamp) -> list[str]:
    try:
        from .sources import scs
        rows = scs.book_closures()
    except Exception:  # noqa: BLE001
        return []
    out = []
    for r in rows:
        s, d = (r.get("company_code") or r.get("symbol") or "").strip(), r.get("date")
        if s in held and d and 0 <= (pd.Timestamp(d) - sess).days <= 10:
            out.append(f"{s} goes ex-dividend {d:%a %d %b}. The teacher sells the day before and buys back; tested, "
                       "that lost money on average: holding through is fine.")
    return out


def scan(cfg: dict, df: pd.DataFrame, sess: pd.Timestamp, sender, st: dict, force: bool = False) -> list[dict]:
    cc = cfg.get("dividend_cycle") or {}
    if not cc.get("enabled", True):
        return []
    from . import engines
    if engines.LAST.get("sess") is not None and pd.Timestamp(engines.LAST["sess"]) == pd.Timestamp(sess):
        inc, mem = engines.LAST["inc"], engines.LAST["mem"]
    else:
        from . import earnings
        from .core20 import _sectors
        res = earnings.classify(earnings.load_all(sorted(df["sym"].unique())))
        inc, mem = engines.div_table(df, res, sess, _sectors()), engines.members(engines.load())
    if inc is None or inc.empty or len(mem) < 80:
        log.warning("cycle: no dividend table or member list; nothing done")
        return []
    liq = None
    if "v" in df:
        t = df[pd.to_datetime(df["date"]) > pd.Timestamp(sess) - pd.Timedelta(days=45)]
        liq = (t["c"] * t["v"]).groupby(t["sym"]).median().to_dict()
    notes = follow(st, df, sess)
    done = {(c["sym"], c["ex"]) for c in _book(st)}
    new = []
    for c in candidates(inc, mem, liq, float(cc.get("min_adtv", 1e7))):
        if not c["ok"] or (c["sym"], c["ex"]) in done:
            continue
        new.append(c)
        _book(st).append({"sym": c["sym"], "ex": c["ex"], "date": str(pd.Timestamp(sess).date()), "call_px": c["close"],
                          "target": c["target"], "dps": c["dps"], "status": "waiting", "n": c["n"], "back": c["back"],
                          **({} if cc.get("send", True) else {"quiet": True})})
        if len(new) >= int(cc.get("max_cards", MAX_CARDS)):
            break
    if not cc.get("send", True) and not force:
        # 28 Dec 2026 (houseview.py): new calls are logged and followed silently; calls sent before still get their SELL
        told = {c["sym"] for c in _book(st) if not c.get("quiet")}
        mine = [n for n in notes if n.split(":")[0] in told]
        if mine:
            sender.send_admin("<b>Dividend cycle: earlier calls</b>\n\n" + "\n\n".join(esc(n) for n in mine))
        log.info("cycle: %d new calls logged, not sent; %d follow-ups sent", len(new), len(mine))
        return new
    friday = pd.Timestamp(sess).weekday() == 4
    if not (new or notes or force or (friday and any(c["status"] == "open" for c in _book(st)))):
        log.info("cycle: nothing new")
        return new
    held = {c["sym"] for c in _book(st) if c["status"] == "open"}
    try:
        from . import cards
        png = cards.alert_card(cfg, spec(new, st, sess, _soon(held, sess)), datetime.now())
        sender.send_admin_photo(png, caption(new, notes, st, sess), name="dividend_cycle")
    except Exception:  # noqa: BLE001
        log.exception("cycle: card failed")
        sender.send_admin(caption(new, notes, st, sess))
    return new
