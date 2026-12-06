"""The Money System, live (docs/money-system.md): the design that tested best as real money 2010-2026
(30.7% a year before tax, worst fall -33%, vs the KSE-100 with dividends 24.3%, -42%), run every evening as a
paper portfolio of Rs 1m and turned into plain instructions for the owner.

  Base     Core growth: 20 liquid stocks (top 120 by value traded), best mix of earnings growth, 12-1 month
           momentum and low volatility, no loss-makers or defaulters, at most 2 per sector, equal amounts,
           rebuilt at the end of Mar / Jun / Sep / Dec (0.4% a side on what is traded).
  Engine   every tested results signal (swing log: results_momentum with a confirming chart, and Conviction
           Stack grade A) takes a slot of 1/10 of the portfolio, funded from the base, bought at the next open,
           held 60 sessions, then the money goes back to the base. At most 10 slots.
  Safety   10-month trend filter, checked on the last trading day of each month: KSE-100 close below the
           average of its last 10 month-end closes -> the base moves to T-bills (policy rate) at the next open,
           and back when a month-end close is above again. Slots are still taken while out (as tested).

Messages (bot chat by default, config money_system.chat): start, every month-end check (filter, gap to the
line, action, live record vs KSE-100 and T-bills), the quarter-end rebuild list (in / out), and the evening a
slot opens or closes. State: state/money_sys.json (swing cache + encrypted swing-data backup).
Runs at the end of swing.scan, after the model portfolios and the Conviction Stack.
"""
from __future__ import annotations

import json
from datetime import date, timedelta

import numpy as np
import pandas as pd

from .common import ROOT, esc, log

PATH = ROOT / "state" / "money_sys.json"
N, PER_SECTOR, SLOTS, H, COST = 20, 2, 10, 60, 0.004
START_CAPITAL = 1_000_000.0
TIER_COST = {"Large": 0.005, "Mid": 0.006, "Small": 0.009, "Micro": 0.013}
QUARTER_ENDS = (3, 6, 9, 12)
TESTED = ("Tested as money 2010-2026 (costs, T-bill cash, liquidity limits): 30.7% a year before tax, worst fall "
          "-33%; KSE-100 with dividends 24.3%, worst fall -42%; T-bills 10.8%. After ~15% capital gains tax about "
          "26% vs 23%. Our price file lacks delisted companies, which flatters stock lists: expect less.")


# ---------------------------------------------------------------- state
def load() -> dict:
    try:
        return json.loads(PATH.read_text(encoding="utf-8")) if PATH.exists() else {}
    except (OSError, ValueError):
        return {}


def save(st: dict) -> None:
    PATH.parent.mkdir(parents=True, exist_ok=True)
    PATH.write_text(json.dumps(st, separators=(",", ":")), encoding="utf-8")


# ---------------------------------------------------------------- rules
def month_end_session(d: date, holiday=None) -> bool:
    """True when d is the last trading day of its month (next working day falls in another month)."""
    if holiday is None:
        from .marketcal import holiday as _h
        holiday = _h
    n = d + timedelta(days=1)
    while n.weekday() > 4 or holiday(n):
        n += timedelta(days=1)
    return n.month != d.month


def trend(month_closes: pd.Series) -> dict | None:
    """month_closes: KSE-100 closes at month ends, oldest first, the latest = this month's (end) close.
    In the market when the latest close is above the average of the last 10 (itself included)."""
    s = month_closes.dropna()
    if len(s) < 10:
        return None
    avg = float(s.iloc[-10:].mean())
    last = float(s.iloc[-1])
    return {"close": last, "avg": avg, "in": last > avg, "gap": last / avg - 1}


def month_closes(kse: pd.Series, upto: pd.Timestamp) -> pd.Series:
    k = kse[kse.index <= upto].dropna()
    me = k.groupby(k.index.to_period("M")).last()
    return me


def picks(uni: pd.DataFrame | None = None) -> list[str]:
    """Today's Core growth list: growth + momentum + low volatility, at most 2 per sector (pf/select universe)."""
    if uni is None:
        from .pf import select
        uni = select.universe()
    u = uni.copy()
    if "name" in u:
        u = u[~u["name"].astype(str).str.contains("defaulter", case=False)]
    u = u[~(u["ttm"] < 0)]

    def z(s):
        r = s.rank(pct=True)
        return (r - r.mean()) / r.std()
    sc = pd.concat([z(u["gro"]), z(u["mom"]), -z(u["vol"])], axis=1).mean(axis=1, skipna=True).sort_values(ascending=False)
    out, cnt = [], {}
    for s in sc.index:
        sec = u.loc[s, "sector"]
        if cnt.get(sec, 0) >= PER_SECTOR:
            continue
        out.append(s)
        cnt[sec] = cnt.get(sec, 0) + 1
        if len(out) == N:
            break
    return out


def signals_on(swing_st: dict, day: str) -> list[dict]:
    """Tested signals dated `day` (signal session): results_momentum with a confirming chart, Conviction A."""
    out = []
    for e in swing_st.get("log") or []:
        if e.get("date") == day and e.get("sig") == "results_momentum" and e.get("chart") == "confirm":
            out.append({"sym": e["sym"], "tier": e.get("tier"), "why": "strong result + chart confirms", "prio": 1})
    for e in swing_st.get("conviction") or []:
        if e.get("date") == day and e.get("grade") == "A":
            out.append({"sym": e["sym"], "tier": e.get("tier"), "why": "Conviction Stack grade A", "prio": 0})
    best = {}
    for x in sorted(out, key=lambda x: x["prio"]):
        best.setdefault(x["sym"], x)
    return list(best.values())


# ---------------------------------------------------------------- paper portfolio
def _value(units: dict, px: dict, last: dict) -> float:
    tot = 0.0
    for s, u in units.items():
        p = px.get(s)
        if p is None or p != p:
            p = last.get(s, 0.0)
        else:
            last[s] = p
        tot += u * p
    return tot


def _buy_base(value: float, lst: list[str], px: dict) -> dict:
    ok = [s for s in lst if px.get(s) and px[s] == px[s]]
    return {s: value / len(ok) / px[s] for s in ok} if ok else {}


def step(st: dict, d: pd.Timestamp, ao: dict, ac: dict, rf_day: float, sigs_prev: list[dict],
         decide=None, new_list=None) -> list[str]:
    """Advance the paper system by one session. Order: pending switch / rebuild at the open, new slots at the
    open (signals of the previous session), base and slots marked at the close, exits at the close (60th
    session), then the month-end decision (decide(d) -> trend dict or None, applied at the next open).
    new_list() -> list for a rebuild / buying back. Returns event lines."""
    ev = []
    last = st.setdefault("last_px", {})
    # 1. at the open: pending switch / rebuild
    pend = st.pop("pending", None)
    if pend:
        if st["in"] and pend in ("out",):
            v = _value(st["units"], ao, last) * (1 - COST)
            st["cash"], st["units"], st["in"] = st.get("cash", 0.0) + v, {}, False
            ev.append("base moved to T-bills")
        elif not st["in"] and pend in ("in", "rebuild"):
            lst = (new_list() if new_list else None) or st.get("list") or []
            st["list"] = lst
            v = st.get("cash", 0.0) * (1 - COST)
            st["units"], st["cash"], st["in"] = _buy_base(v, lst, ao), 0.0, True
            ev.append(f"base bought back ({len(st['units'])} stocks)")
        elif st["in"] and pend == "rebuild":
            lst = (new_list() if new_list else None) or st.get("list") or []
            if lst:
                v = _value(st["units"], ao, last)
                old = {s: u * (ao.get(s) or last.get(s, 0)) / v for s, u in st["units"].items()} if v else {}
                traded = sum(abs(1 / len(lst) - old.get(s, 0)) for s in lst) + sum(w for s, w in old.items() if s not in lst)
                v *= 1 - COST * traded
                st["units"] = _buy_base(v, lst, ao)
                ins, outs = sorted(set(lst) - set(old)), sorted(set(old) - set(lst))
                st["list"] = lst
                ev.append(f"base rebuilt: {len(ins)} in, {len(outs)} out")
    # 2. new slots at the open
    nav_open = _value(st["units"], ao, last) + st.get("cash", 0.0) + sum(_value({p["sym"]: p["units"]}, ao, last) for p in st["slots"])
    held = {p["sym"] for p in st["slots"]}
    for s in sorted(sigs_prev, key=lambda x: x.get("prio", 9)):
        if len(st["slots"]) >= SLOTS or s["sym"] in held or not ao.get(s["sym"]):
            continue
        base_v = _value(st["units"], ao, last) if st["in"] else st.get("cash", 0.0)
        size = min(nav_open / SLOTS, base_v)
        if size <= 0:
            continue
        if st["in"]:
            k = 1 - size / base_v
            st["units"] = {x: u * k for x, u in st["units"].items()}
        else:
            st["cash"] -= size
        cost = TIER_COST.get(s.get("tier") or "", 0.013) + (COST if st["in"] else 0.0)
        st["slots"].append({"sym": s["sym"], "units": size * (1 - cost) / ao[s["sym"]], "entry": ao[s["sym"]],
                            "date": f"{d:%Y-%m-%d}", "held": 0, "why": s.get("why", "")})
        held.add(s["sym"])
        ev.append(f"slot opened: {s['sym']} at {ao[s['sym']]:,.2f} ({s.get('why', '')})")
    # 3. at the close
    if not st["in"]:
        st["cash"] *= 1 + rf_day
    keep = []
    for p in st["slots"]:
        p["held"] += 1
        px = ac.get(p["sym"])
        if px is not None and px == px:
            last[p["sym"]] = px
        if p["held"] >= H:
            v = p["units"] * last.get(p["sym"], p["entry"]) * (1 - COST)
            r = last.get(p["sym"], p["entry"]) / p["entry"] - 1
            if st["in"]:
                b = _value(st["units"], ac, last)
                st["units"] = ({x: u * (b + v) / b for x, u in st["units"].items()} if b > 0
                               else _buy_base(v, st.get("list") or [], ac))
            else:
                st["cash"] += v
            st.setdefault("closed", []).append({"sym": p["sym"], "in": p["date"], "out": f"{d:%Y-%m-%d}", "ret": round(r, 4)})
            ev.append(f"slot closed: {p['sym']} after {H} sessions, {r * 100:+.1f}% (money back to the base)")
        else:
            keep.append(p)
    st["slots"] = keep
    st["nav"] = _value(st["units"], ac, last) + st.get("cash", 0.0) + sum(p["units"] * last.get(p["sym"], p["entry"]) for p in keep)
    # 4. month-end decision (at the close, acted at the next open)
    t = decide(d) if decide else None
    if t:
        st["filter"] = {**t, "date": f"{d:%Y-%m-%d}"}
        if t["in"] != st["in"]:
            st["pending"] = "in" if t["in"] else "out"
        elif t["in"] and d.month in QUARTER_ENDS:
            st["pending"] = "rebuild"
    return ev


# ---------------------------------------------------------------- messages
def _pct(x: float | None) -> str:
    return "n/a" if x is None or x != x else f"{x * 100:+.1f}%"


def record_line(st: dict) -> str:
    h = st.get("hist") or []
    if len(h) < 2:
        return f"Live record starts {st.get('start', '')}."
    nav = [x[1] for x in h]
    k0 = next((x[2] for x in h if x[2]), None)
    k1 = next((x[2] for x in reversed(h) if x[2]), None)
    t = h[-1][3] / h[0][3] - 1 if h[0][3] else None
    mdd = float(min(np.array(nav) / np.maximum.accumulate(nav) - 1))
    return (f"Since {h[0][0]} ({len(h) - 1} sessions): system {_pct(nav[-1] / nav[0] - 1)} (Rs 1m paper = "
            f"Rs {START_CAPITAL * nav[-1] / nav[0]:,.0f}), KSE-100 {_pct(k1 / k0 - 1 if k0 and k1 else None)} "
            f"(price only), T-bills {_pct(t)}; worst fall so far {_pct(mdd)}.")


def month_text(st: dict, d: pd.Timestamp, changed: bool, rebuild: dict | None) -> str:
    f = st.get("filter") or {}
    inn = f.get("in")
    lines = [f"<b>Money System: month-end check</b> · {d:%d %b %Y}", "",
             f"KSE-100 month-end close {f.get('close', 0):,.0f} vs its 10-month average {f.get('avg', 0):,.0f} "
             f"({_pct(f.get('gap'))}): <b>{'INVESTED' if inn else 'OUT (T-bills)'}</b>"]
    if changed and inn is False:
        lines.append("<b>Action tomorrow at the open:</b> sell the 20 base stocks and put the money in T-bills / a money "
                     "market fund. Keep any open results slots until their 60 sessions end.")
    elif changed and inn:
        lines.append("<b>Action tomorrow at the open:</b> buy the base list below again in equal amounts (the market "
                     "is back above its 10-month average).")
    else:
        lines.append("No switch: keep the plan as it is." + (
            f" The line is {abs(f.get('gap', 0)) * 100:.1f}% away." if f.get("gap") is not None else ""))
    if rebuild:
        lines += ["", "<b>Quarterly rebuild</b> (tomorrow at the open, equal amounts, max 2 a sector):",
                  "List: " + ", ".join(rebuild["list"])]
        if rebuild.get("in") or rebuild.get("out"):
            lines.append(f"Buy new: {', '.join(rebuild['in']) or 'none'} | Sell: {', '.join(rebuild['out']) or 'none'}")
    if st.get("slots"):
        lines += ["", "Open results slots: " + ", ".join(
            f"{p['sym']} ({p['held']}/{H}, {_pct(st['last_px'].get(p['sym'], p['entry']) / p['entry'] - 1)})" for p in st["slots"])]
    lines += ["", record_line(st), "", f"<i>{TESTED}</i>",
              "<i>Paper portfolio for research, not investment advice.</i>"]
    return "\n".join(lines)


def start_text(st: dict, d: pd.Timestamp) -> str:
    f = st.get("filter") or {}
    return "\n".join([
        f"<b>Money System started</b> · {d:%d %b %Y} (Rs 1m paper portfolio, followed every session)", "",
        "1. Base: these 20 Core growth stocks in equal amounts, rebuilt at the end of every quarter:",
        ", ".join(st.get("list") or []), "",
        "2. Engine: when a tested results signal comes (strong result + chart confirms, or a Conviction A card), "
        "take 10% of the portfolio from the base and buy it at the next open; hold 60 sessions, then back to the base.", "",
        "3. Safety: on the last trading day of each month, if the KSE-100 closes below the average of its last 10 "
        "month-end closes, move the base to T-bills until it closes above again.",
        f"Now: {f.get('close', 0):,.0f} vs {f.get('avg', 0):,.0f} ({_pct(f.get('gap'))}): "
        f"{'INVESTED' if f.get('in') else 'OUT (T-bills)'}.", "",
        "You get a message at every month end, every quarterly rebuild and when a slot opens or closes.",
        f"<i>{TESTED}</i>", "<i>Paper portfolio for research, not investment advice.</i>"])


# ---------------------------------------------------------------- run (end of swing.scan)
def run(df: pd.DataFrame, sess: pd.Timestamp, sender, swing_st: dict, cfg: dict | None = None,
        force: bool = False, kse: pd.Series | None = None, rf_annual: float | None = None,
        list_fn=None, holiday=None) -> dict:
    mc = (cfg or {}).get("money_system") or {}
    if not mc.get("enabled", True):
        return {}
    send = sender.send if mc.get("chat") == "channel" else sender.send_admin
    st = load()
    AC = df.pivot_table(index="date", columns="sym", values="ac").sort_index()
    AO = df.pivot_table(index="date", columns="sym", values="ao").sort_index().reindex_like(AC)
    days = list(AC.index)
    if kse is None:
        from . import prices
        kse = prices.index_history((days[0] - pd.Timedelta(days=400)).to_pydatetime())
    kse = kse[~kse.index.duplicated(keep="last")].sort_index()
    if rf_annual is None:
        from .pf.data import POLICY
        rf_annual = POLICY[-1][1] / 100
    rf_day = (1 + rf_annual) ** (1 / 250) - 1
    list_fn = list_fn or picks

    def decide(d: pd.Timestamp):
        if not month_end_session(d.date(), holiday):
            return None
        return trend(month_closes(kse, d))

    if not st:
        t = trend(month_closes(kse, sess))
        lst = list_fn()
        if not t or len(lst) < 10:
            log.warning("money system: cannot start (trend %s, list %d)", bool(t), len(lst))
            return {}
        px = AC.loc[sess].to_dict()
        st = {"start": f"{sess:%Y-%m-%d}", "in": t["in"], "list": lst, "units": {}, "cash": 0.0, "slots": [],
              "filter": {**t, "date": f"{sess:%Y-%m-%d}"}, "last_px": {}, "hist": [], "done": f"{sess:%Y-%m-%d}"}
        if t["in"]:
            st["units"] = _buy_base(1.0 * (1 - COST), lst, px)
        else:
            st["cash"] = 1.0
        st["nav"] = 1.0
        st["hist"].append([f"{sess:%Y-%m-%d}", 1.0, float(kse.get(sess, np.nan)) if sess in kse.index else None, 1.0])
        save(st)
        send(start_text(st, sess))
        return st
    done = pd.Timestamp(st["done"])
    todo = [d for d in days if done < d <= sess]
    for d in todo:
        i = days.index(d)
        prev = f"{days[i - 1]:%Y-%m-%d}" if i else ""
        sigs = signals_on(swing_st, prev) if prev else []
        old_list = list(st.get("list") or [])
        # a rebuild / buy-back uses the list sent in the month-end message (computed that evening)
        ev = step(st, d, AO.loc[d].to_dict(), AC.loc[d].to_dict(), rf_day, sigs, decide,
                  lambda: st.pop("next_list", None) or list_fn())
        tbill = st["hist"][-1][3] * (1 + rf_day) if st["hist"] else 1.0
        st["hist"].append([f"{d:%Y-%m-%d}", st["nav"], float(kse.loc[d]) if d in kse.index and kse.loc[d] == kse.loc[d] else None, tbill])
        st["hist"] = st["hist"][-1500:]
        st["done"] = f"{d:%Y-%m-%d}"
        rb = None
        if st.get("pending") == "rebuild" or st.get("pending") == "in":
            st["next_list"] = list_fn()
            rb = {"list": st["next_list"], "in": sorted(set(st["next_list"]) - set(old_list)),
                  "out": sorted(set(old_list) - set(st["next_list"]))}
        if d != sess:
            continue  # catching up: messages only for the latest session
        if st.get("filter", {}).get("date") == f"{d:%Y-%m-%d}":
            send(month_text(st, d, st.get("pending") in ("in", "out"), rb))
        msgs = [x for x in ev if x.startswith("slot")]
        if msgs:
            send(f"<b>Money System</b> · {d:%d %b %Y}\n" + "\n".join(esc(m) for m in msgs) + (
                "\n\nSlot = 10% of the portfolio taken equally from the base stocks, bought at the open, sold after "
                f"{H} sessions." if any("opened" in m for m in msgs) else ""))
    save(st)
    log.info("money system: nav %.4f, %s, %d slots", st.get("nav", 1.0), "in" if st["in"] else "out", len(st["slots"]))
    return st
