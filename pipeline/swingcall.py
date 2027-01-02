"""Value swing calls (private, bot chat): the swing setup that survived the test of 25 Dec 2026.

BUY at the next open when a KSE-100 stock passes all three at the close:
  1 price at 10x the yearly cash dividend or less (paid in both of the last two years; power plants and chemicals
    only after a raise) = engines.div_table 'v2'
  2 the last quarter's profit a share is not below the same quarter a year earlier (result at most 150 days old)
  3 price above its own 200-day average
  Not above the buying limit (2% over the close of the call day): opens higher = call withdrawn.
SELL at the next open after a close at the target or 20% below the close of the call day (both fixed in rupees, the same for
every follower), or after 120 sessions. TARGET = just under the nearest old high (60-session, else one-year closing high that is
6%+ away), 5.5% to 14.5% above the close; no old high within reach = 9.5%. (Calls up to 24 Dec 2026 already bought keep theirs.) At most 8 open calls and 3 in one sector, one eighth of the swing money each; the rest
waits in T-bills. Highest yield first. Cards for the community: callcards.py (BUY, SELL, Friday scoreboard, stay-away list).

GRADE A = the call also passes the full checklist (`checklist`): 4 company checks (profit not falling, 5-year ROE 15%+, no loss
year, P/E under 8), 2+ of the teacher's 5 and 5+ of 8 chart checks. It is a label, not a gate.

TESTED AS CALLED 26 Dec 2026 (research/full_method/, docs/swing-calls.md): last 10 years 167 calls, 84% made money, +9.1% a call
after costs, winners +14%, losers -15%; grade A 106 calls, 88%, +10.6%. Same picks with the old +15% / -15%: 75%, +10.1%, the same
yearly return (22%). Random members above their 200-day with these exits: 65%, +2.1%. 2022: 63%.
OLD EXITS (research/public_calls/): 152 calls, 75%, +10.1%; KSE-100 (dividends in) over the same days +6.8%. Paying 5% more: 61% win.
Holds of 5 to 20 sessions do not work. 45% of months have no call.

TESTED (research/swing_finder/, docs/swing-calls.md): chosen among 16 setups x 10 exits on 2012-2019 only, then read on
2020-2026. 195 calls 2012 - Dec 2026: 76% made money (77% / 76% in the two halves), average +10.4% (winners +18%, losers -13%),
median 42 sessions to the target, account +23.1% a year with a worst fall of 11% (KSE-100, dividends in, 19.9%, 49%).
Random liquid KSE-100 stocks with the same target and stop: 59%, +3.7%. Limits: the dividend rule itself was found on this
history, failed companies are missing from the price file, few calls in weak-dividend years. Judge it on live calls.

State: swing state 'swing_calls' (encrypted swing-data backup). Hooked in swing.scan after the two engines."""
from __future__ import annotations

import pandas as pd

from .common import esc, log

NEW_STOP = 0.20                         # exit line of calls made from 26 Dec 2026; their target comes from `near_target`
TARGET, STOP, HOLD, SLOTS, FRESH, SIDE = 0.15, 0.15, 120, 8, 150, 0.005
LIMIT, SECTOR = 0.02, 3


def _book(st: dict) -> list[dict]:
    return st.setdefault("swing_calls", [])


def _live(st: dict) -> list[dict]:
    return [c for c in _book(st) if c["status"] in ("waiting", "open", "selling")]


def profit(res: pd.DataFrame, sess) -> dict[str, dict]:
    """Latest announced quarter per stock against the same quarter a year earlier."""
    r = res.copy()
    r["date"] = pd.to_datetime(r["date"])
    r = r[(r["date"] <= pd.Timestamp(sess)) & (r["date"] >= pd.Timestamp(sess) - pd.Timedelta(days=FRESH))]
    if "basis" in r:      # newest result not confirmed by the second source: no figure, not the quarter before it
        new = r.sort_values("date").groupby("sym").tail(1)
        r = r[~r["sym"].isin(new.loc[new["basis"] == "unclear", "sym"])]
    last = r[r["yoy_q"].notna()].sort_values("date").groupby("sym").tail(1)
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
                    "m200": float(x["m200"]), "dps": float(x.get("dps12") or x["y"] * x["close"]), "raised": bool(x.get("raised")), "sector": str(x.get("sector") or "")})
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


def levels(c: dict) -> dict:
    """Buying limit, target and exit in rupees, fixed from the close of the call day."""
    if not c.get("limit"):
        c.update(limit=round(c["close"] * (1 + LIMIT), 2), target=round(c["close"] * (1 + c.get("tg", TARGET)), 2), stop=round(c["close"] * (1 - c.get("st", STOP)), 2))
    return c


def _closes(df: pd.DataFrame, inc: pd.DataFrame, sym: str, n: int = 320) -> pd.Series:
    """Last n closes on today's share count (splits and bonus out, dividends left in), as in the test."""
    g = df[(df["sym"] == sym) & (df["c"] > 0)].sort_values("date").tail(n)
    return pd.Series([float(c) * _split(inc, sym, str(pd.Timestamp(d).date())) for d, c in zip(g["date"], g["c"])], dtype=float)


def near_target(p: pd.Series) -> float:
    """Just under the nearest old high that is 6%+ away (60 sessions, else 250), 5.5% to 14.5%; none = 9.5%."""
    now = float(p.iloc[-1])
    a, b = float(p.tail(60).max()) / now - 1, float(p.tail(250).max()) / now - 1
    return min(max(a if a >= 0.06 else b if b >= 0.06 and len(p) >= 200 else 0.10, 0.06), 0.15) - 0.005


def chart_checks(p: pd.Series, sector_top: bool, calm: bool) -> list[bool]:
    d = p.diff()
    rsi = 100 - 100 / (1 + d.clip(lower=0).ewm(alpha=1 / 14).mean().iloc[-1] / max((-d.clip(upper=0)).ewm(alpha=1 / 14).mean().iloc[-1], 1e-9))
    m = p.ewm(span=12).mean() - p.ewm(span=26).mean()
    now, a20, a50, a200 = p.iloc[-1], p.tail(20).mean(), p.tail(50).mean(), p.tail(200).mean()
    return [bool(x) for x in (now > a200, now > a50, a20 > a50, 45 <= rsi <= 65, m.iloc[-1] > m.ewm(span=9).mean().iloc[-1], sector_top, calm,
                              now / p.tail(60).min() - 1 <= 0.08)]


def market(df: pd.DataFrame, inc: pd.DataFrame, mem: list[str]) -> dict:
    """Sector rank (median 3-month return) and the usual 60-session swing of KSE-100 members."""
    w = df[df["sym"].isin(set(mem)) & (df["c"] > 0)].pivot_table(index="date", columns="sym", values="ac").sort_index().ffill().tail(64)
    r = (w.iloc[-1] / w.iloc[0] - 1).groupby(inc["sector"].reindex(w.columns).astype(str)).median().rank(pct=True)
    vol = w.pct_change(fill_method=None).std()
    return {"sector": r.to_dict(), "vol": vol.to_dict(), "mid": float(vol.median())}


def checklist(c: dict, p: pd.Series, x, res: pd.DataFrame, mk: dict, stm: dict | None, sess, inc=None) -> dict:
    """The full method on one call: passed / total per family, and grade A. stm: longterm.features (None = statements not available)."""
    q = res[(res["sym"] == c["sym"]) & res["eps_q"].notna() & (pd.to_datetime(res["date"]) <= pd.Timestamp(sess))].sort_values("date").tail(4)
    # quarters announced before a split or bonus are put on today's share count
    ttm = sum(float(e) * (_split(inc, c["sym"], str(d)[:10]) if inc is not None else 1.0) for e, d in zip(q["eps_q"], q["date"])) if len(q) == 4 else 0.0
    pe = c["close"] / ttm if ttm > 0 else None
    comp = [c["yoy"] >= 0, bool(stm) and stm["roe5"] >= 0.15, bool(stm) and stm["loss_yrs5"] == 0, pe is not None and pe < 8]
    room = float(p.tail(250).max()) / float(p.iloc[-1]) - 1
    ex = x.get("last_div")
    ex = (pd.Timestamp(sess) - pd.Timestamp(ex[0])).days if isinstance(ex, (tuple, list)) and ex else 999
    div = [True, bool(x.get("cons")), 0.08 <= room <= 0.35, ex <= 43, bool(x.get("raised"))]     # 43 days = 30 sessions
    ch = chart_checks(p, mk["sector"].get(str(x.get("sector")), 0) > 0.5, mk["vol"].get(c["sym"], 9) < mk["mid"])
    return {"company": sum(comp), "dividend": sum(div), "chart": sum(ch), "pe": pe, "roe5": stm["roe5"] if stm else None, "statements": bool(stm),
            "grade": "A" if sum(comp) == 4 and sum(div) >= 2 and sum(ch) >= 5 else "B"}


def _finish(c: dict, df, inc, res, mk, sess) -> dict:
    """Target, exit and checklist of a new call."""
    p = _closes(df, inc, c["sym"])
    c.update(tg=round(near_target(p), 4), st=NEW_STOP)
    c.pop("limit", None)
    levels(c)
    try:
        from . import longterm
        c["check"] = checklist(c, p, inc.loc[c["sym"]], res, mk, longterm.for_stock(c["sym"], c["close"], c.get("sector")), sess, inc)
    except Exception:  # noqa: BLE001
        log.exception("swing call: checklist %s", c["sym"])
    return c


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
        levels(c)
        if c["status"] == "waiting":
            a = g.iloc[0]
            f0 = _split(inc, c["sym"], c["date"]) / _split(inc, c["sym"], str(pd.Timestamp(a["date"]).date()))
            if a["o"] > c["limit"] * f0 * 1.0001:
                c.update(status="missed", why="opened above the buying limit")
                notes.append(f"{c['sym']}: opened at Rs {a['o']:,.2f}, above our buying limit. Call withdrawn, do not chase it.")
                continue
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
            fc = _split(inc, c["sym"], c["date"]) / _split(inc, c["sym"], day)
            chg = float(x["c"]) / (c["entry"] * f) - 1
            c.update(last=float(x["c"]), now=chg, days=k + 1, target=round(c["close"] * fc * (1 + c.get("tg", TARGET)), 2),
                     stop=round(c["close"] * fc * (1 - c.get("st", STOP)), 2))
            if c["status"] != "open":
                continue
            why = "target reached" if x["c"] >= c["target"] else f"{c.get('st', STOP):.0%} stop" if x["c"] <= c["stop"] else "120 sessions are over" if k + 1 >= HOLD else None
            if why:
                c.update(status="selling", why=why, sell_d=day)
        if c["status"] == "selling":
            notes.append(f"SELL {c['sym']} at the next open: {c['why']} (close Rs {c['last']:,.2f}, {c['now'] * 100:+.1f}% on the entry).")
    return notes


def mark_index(st: dict, closes: dict[str, float]) -> None:
    """KSE-100 beside every call: its close on the entry day and on the latest (or exit) day. closes: 'YYYY-MM-DD' -> close."""
    if not closes:
        return
    last = max(closes)
    for c in _book(st):
        if not c.get("entry_d") or c.get("k_done"):
            continue
        c.setdefault("k0", closes.get(c["entry_d"]))
        if not c["k0"]:
            del c["k0"]
            continue
        end = c.get("exit_d") or last
        if end in closes:
            c.update(k1=closes[end], k_done=c["status"] == "closed")


def book(st: dict) -> list[dict]:
    """Every call ever made, for the owner's /calls command (goes into the encrypted calls file)."""
    keep = ("sym", "date", "status", "close", "limit", "target", "stop", "entry", "entry_d", "last", "now", "days", "exit", "exit_d", "ret", "why", "k0", "k1")
    return [{k: c[k] for k in keep if c.get(k) is not None} for c in _book(st)]


def book_text(calls: list[dict], px: dict[str, float] | None = None) -> str:
    """/calls: running calls with the live price, closed calls, and the total against the KSE-100."""
    px, rs = px or {}, lambda v: f"Rs {v:,.2f}"  # noqa: E731
    run, cl = [c for c in calls if c["status"] in ("waiting", "open", "selling")], [c for c in calls if c["status"] == "closed"]
    miss = [c for c in calls if c["status"] == "missed"]
    L = [f"<b>Our swing calls</b>: {len(calls)} made, {len(run)} running, {len(cl)} closed"]
    if cl:
        w = sum(c["ret"] > 0 for c in cl)
        L.append(f"Closed: {w} of {len(cl)} made money ({w / len(cl):.0%}; back-test 84%), average {sum(c['ret'] for c in cl) / len(cl) * 100:+.1f}% after costs (back-test +9.1%)")
        k = [(c["ret"], c["k1"] / c["k0"] - 1) for c in cl if c.get("k0") and c.get("k1")]
        if k:
            L.append(f"KSE-100 over the same days: {sum(b for _, b in k) / len(k) * 100:+.1f}%; our call did better in {sum(a > b for a, b in k)} of {len(k)}")
    if run:
        L += ["", "<b>Running</b>"]
    for c in run:
        p = px.get(c["sym"])
        if c["status"] == "waiting":
            L.append(f"{esc(c['sym'])}: called {pd.Timestamp(c['date']):%-d %b}, buy up to {rs(c['limit'])}" + (f", now {rs(p)}" if p else ""))
            continue
        p = p or c["last"]
        chg = (p / c["entry"] - 1) if c["last"] > c["entry"] * 0.6 or c["now"] < -0.35 else c["now"]     # after a split the stored change is right
        L.append(f"{esc(c['sym'])}: bought {pd.Timestamp(c['entry_d']):%-d %b} at {rs(c['entry'])}, now {rs(p)} (<b>{chg * 100:+.1f}%</b>), "
                 f"target {rs(c['target'])}, exit {rs(c['stop'])}, day {c['days']} of {HOLD}" + (f". SELL at the next open: {esc(c['why'])}" if c["status"] == "selling" else ""))
    if cl:
        L += ["", "<b>Closed, newest first</b>"]
    for c in sorted(cl, key=lambda c: c["exit_d"], reverse=True)[:15]:
        L.append(f"{esc(c['sym'])}: {pd.Timestamp(c['entry_d']):%-d %b} at {rs(c['entry'])}, sold {pd.Timestamp(c['exit_d']):%-d %b %Y} at {rs(c['exit'])}, <b>{c['ret'] * 100:+.1f}%</b> ({esc(c['why'])})")
    if miss:
        L += ["", "Withdrawn, never bought: " + ", ".join(f"{esc(c['sym'])} ({pd.Timestamp(c['date']):%-d %b}, {esc(c.get('why') or '')})" for c in miss[-8:])]
    if not cl:
        L += ["", "No call has closed yet. They usually need 1 to 3 months."]
    return "\n".join(L)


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
        s += f", {r['won']} made money ({r['won'] / r['closed']:.0%}; test 84%), average {r['avg'] * 100:+.1f}% (test +9.1%)"
    return s + f"; {r['open']} open" + (f", average {r['now'] * 100:+.1f}% so far" if r["now"] is not None else "") + "."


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
    return [{"kind": "swing", "sym": c["sym"], "date": c["date"], "status": c["status"], "close": c["close"], "entry": c.get("entry"), "limit": c.get("limit"),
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
        res = earnings.current(sorted(df["sym"].unique()))
        inc, mem = engines.div_table(df, res, sess, _sectors()), engines.members(engines.load())
    if inc is None or inc.empty or len(mem) < 80:
        log.warning("swing calls: dividend table or member list missing, nothing done")
        return []
    notes = follow(st, df, inc, sess)
    try:
        from . import watchers
        mark_index(st, {str(d)[:10]: float(v) for d, v in dict(watchers.official_closes()).items()})
    except Exception:  # noqa: BLE001
        log.exception("swing calls: KSE-100 closes not added")
    t = df[pd.to_datetime(df["date"]) > pd.Timestamp(sess) - pd.Timedelta(days=45)]
    liq = (t["c"] * t["v"]).groupby(t["sym"]).median().to_dict()
    day, new = str(pd.Timestamp(sess).date()), []
    busy = {c["sym"] for c in _live(st)}
    again = {c["sym"] for c in _book(st) if c.get("exit_d") == day or c.get("date") == day}   # sold or called today: not again tonight
    mk = market(df, inc, mem)
    for c in _book(st):   # not bought yet and no session since the call: give it the new exits (and a new card)
        if c["status"] == "waiting" and "tg" not in c and c["date"] == day and c["sym"] in inc.index:
            c.setdefault("sector", str(inc.at[c["sym"], "sector"]))
            _finish(c, df, inc, res, mk, sess)
            c.update(carded=False, revised=True)
            log.info("swing calls: %s levels revised before the first session", c["sym"])
    cand = candidates(inc, mem, profit(res, sess), liq, float(cc.get("min_adtv", 5e6)))
    log.info("swing calls: %d stocks pass, %d calls running", len(cand), len(busy))
    for c in cand:
        if len(busy) + len(new) >= SLOTS:
            break
        if c["sym"] in busy or c["sym"] in again:
            continue
        sec = lambda s: str(inc.at[s, "sector"]) if s in inc.index else ""  # noqa: E731
        if c["sector"] and sum(sec(s) == c["sector"] for s in busy | {n["sym"] for n in new}) >= SECTOR:
            log.info("swing calls: %s passes but its sector is full", c["sym"])
            continue
        c["news"] = _news(c)
        new.append(_finish(c, df, inc, res, mk, sess))
        _book(st).append({**{k: c[k] for k in ("sym", "close", "y", "yoy", "label", "news", "limit", "target", "stop", "tg", "st", "check") if k in c}, "date": day, "status": "waiting"})
    friday = pd.Timestamp(sess).weekday() == 4
    _send(cfg, df, inc, mem, res, liq, sess, sender, st, new, notes, friday or force)
    return new


def _own_calls(st: dict, syms: list[str]) -> tuple[list[str], list[str]]:
    """Shares of a public list we have an open call on: (calls shared with members, two-engine plan or dividend cycle only = private)."""
    from . import engines, houseview
    hv = houseview.build(st, engines.load(), {})
    ours = {s: [t for _, t in hv[s]["calls"]] for s in syms if (hv.get(s) or {}).get("calls")}
    shared = [s for s, t in ours.items() if any(not x.startswith(("two-engine", "dividend cycle")) for x in t)]
    return shared, [s for s in ours if s not in shared]


def _facts(c: dict, inc: pd.DataFrame, prof: dict) -> dict:
    """A stored call with the figures its card needs (calls made before 26 Dec 2026 lack some)."""
    x, p = inc.loc[c["sym"]], prof.get(c["sym"]) or {}
    return {**{"y": float(x["y"]), "yoy": p.get("yoy", 0.0), "label": p.get("label", "last quarter")}, **c,
            "dps": c.get("dps") or float(x.get("dps12") or 0), "m200": float(x["m200"]), "name": c.get("name") or _name(c["sym"])}


def _name(sym: str) -> str:
    try:
        from .sources import scs_deep
        return str((scs_deep.snapshot(sym) or {}).get("name") or sym)
    except Exception:  # noqa: BLE001
        return sym


def _history(df: pd.DataFrame, inc: pd.DataFrame, sym: str) -> pd.DataFrame:
    """Closing prices on today's share count (splits and bonus taken out, dividends left in)."""
    g = df[(df["sym"] == sym) & (df["c"] > 0)].sort_values("date").tail(150)[["date", "c"]].copy()
    g["c"] = [c * _split(inc, sym, str(pd.Timestamp(d).date())) for d, c in zip(g["date"], g["c"])]
    return g


def _send(cfg, df, inc, mem, res, liq, sess, sender, st, new, notes, weekly: bool) -> None:
    """One card per BUY and per SELL, the scoreboard and the stay-away list on Fridays. Each with a text ready for WhatsApp.
    A call is marked only after its card was sent, so a failed card is tried again the next evening."""
    from . import callcards as K
    prof, odds = profit(res, sess), None

    def out(name, card, text):
        try:
            return bool(sender.send_admin_photo(card(), text if len(text) <= 1000 else "", name=name) and (len(text) <= 1000 or sender.send_admin(text)))
        except Exception:  # noqa: BLE001
            log.exception("swing calls: card %s failed, text sent", name)
            return bool(sender.send_admin(text))
    for c in _live(st):
        levels(c)
        if c["status"] == "waiting" and not c.get("carded") and c["sym"] in inc.index:
            f = _facts(c, inc, prof)
            if odds is None:      # one line, only in the phase where such calls did worse (marketcompass.py)
                from . import marketcompass
                odds = marketcompass.odds_line("hard") if marketcompass.now_phase() == "hard" else ""
            c["carded"] = out(f"swing_buy_{c['sym']}", lambda f=f: K.buy_card(cfg, f, _history(df, inc, f["sym"]), f["date"]),
                              K.buy_text(f, f["date"]) + (f"\n\n{esc(odds)}" if odds else ""))
        if c["status"] == "selling" and not c.get("sell_carded"):
            c["sell_carded"] = out(f"swing_sell_{c['sym']}", lambda c=c: K.sell_card(cfg, c, c["sell_d"]), K.sell_text(c, c["sell_d"]))
    rest = [n for n in notes if not n.startswith("SELL ")]
    if rest:
        sender.send_admin("<b>Swing calls</b>\n\n" + "\n\n".join(esc(n) for n in rest) + "\n\n" + esc(record_line(st)))
    if weekly:
        live, closed = _live(st), [c for c in _book(st) if c["status"] == "closed"]
        out("swing_board", lambda: K.board_card(cfg, live, closed, sess), K.board_text(live, closed, sess))
        rows = K.avoid(inc, mem, prof, liq)   # never shortened because of our own calls: members get this list
        shared, private = _own_calls(st, [r["sym"] for r in rows])
        log.info("stay-away list: %d stocks", len(rows))
        if len(rows) >= 3:
            out("stay_away", lambda: K.avoid_card(cfg, rows, sess), K.avoid_text(rows, sess, shared))
            if private:
                sender.send_admin(f"<b>For you only</b>\n{esc(', '.join(private))} on the stay-away list has an open call of ours that members do "
                                  "not see (two-engine plan or dividend cycle). The call stands until its own exit.")
