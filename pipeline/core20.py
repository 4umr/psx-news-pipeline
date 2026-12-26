"""Core 20: the long-term core portfolio that tested best on PSX (12 Dec 2026, research/system/core_portfolio.py).

The live prediction model's 20 highest-scored stocks among the 150 most traded (at most 3 from one sector), equal
weight, rebuilt at every month end, with the trend filter: when the KSE-100's month-end close is below the average of
its last 10 month-end closes, the whole portfolio sits in T-bills (SBP policy rate) for the month.

Tested 2016-2026 on years the model never saw (walk-forward), adjusted closes, 0.4% cost a side:
  Core 20 + trend filter   26.0% a year, worst fall -26%, worst 12 months -17%, 2 losing years of 11
  same without the filter  17.6% a year, worst fall -63%
  KSE-100 (dividends in)   14.2% a year, worst fall -56%;  T-bills 11.8%
  2016-20 16.5% / 2021-26 34.0% a year; at double costs (0.8% a side) 22.4%.
Limits said on every message: the test uses stocks listed today (flatters), the filter costs in quick V-shaped
recoveries (2020 -4.8% vs KSE +7.4%), and a model record needs years, not months.

Live paper record (state/core20.json, swing cache + encrypted backup): decided on the month-end session after the
close, traded at the NEXT session's open (the list sent that evening = the list used), cash earns the policy rate.
Runs at the end of swing.scan. Messages (bot chat): start, every month-end decision with the list and the changes.
"""
from __future__ import annotations

import json

import pandas as pd

from .common import ROOT, esc, log

PATH = ROOT / "state" / "core20.json"
N = 20
SECTOR_CAP = 3
COST = 0.004
TESTED = ("Tested 2016-2026 on years the model never saw: 26.0% a year after costs, worst fall -26% "
          "(KSE-100 14.2% a year, worst fall -56%; T-bills 11.8%), 2 losing years of 11.")
LIMITS = ("Stocks listed today only (flatters the test); the filter lags quick recoveries (2020: -4.8% vs KSE-100 "
          "+7.4%). Judge the live record over years.")


def load() -> dict:
    try:
        return json.loads(PATH.read_text(encoding="utf-8")) if PATH.exists() else {}
    except (OSError, ValueError):
        return {}


def save(st: dict) -> None:
    PATH.parent.mkdir(parents=True, exist_ok=True)
    PATH.write_text(json.dumps(st, separators=(",", ":")), encoding="utf-8")


def choose(scores: pd.Series, sectors: dict, n: int = N, cap: int = SECTOR_CAP) -> list[str]:
    """Highest scores first, at most `cap` names from one sector."""
    out, cnt = [], {}
    for s in scores.dropna().sort_values(ascending=False).index:
        sec = sectors.get(s) or "?"
        if cnt.get(sec, 0) >= cap:
            continue
        out.append(s)
        cnt[sec] = cnt.get(sec, 0) + 1
        if len(out) >= n:
            break
    return out


def _sectors() -> dict:
    try:
        from .sources import scs
        return {(r.get("company_code") or "").strip(): (r.get("sector_name") or "").strip().upper()
                for r in scs.daily_activity() if r.get("company_code")}
    except Exception:  # noqa: BLE001
        return {}


def model_list(df: pd.DataFrame, sess: pd.Timestamp) -> list[str]:
    from . import earnings, predict
    res = earnings.classify(earnings.load_all(sorted(df["sym"].unique())))
    uni, _ = predict.table(df, res, sess)
    return choose(uni["score"], _sectors())


def nav_at(st: dict, px: dict) -> float:
    units = st.get("units") or {}
    last = st.setdefault("last_px", {})
    v = 0.0
    for s, u in units.items():
        p = px.get(s)
        if p is None or p != p or not p:
            p = last.get(s, 0.0)  # suspended: last known price
        else:
            last[s] = p
        v += u * p
    return v + st.get("cash", 0.0)


def trade(st: dict, px_open: dict, invest: bool, lst: list[str]) -> float:
    """Move to the target at the open: equal weight on `lst` (invest) or all cash. Returns the turnover (0-1)."""
    nav = nav_at(st, px_open)
    old = {s: u * (px_open.get(s) or st["last_px"].get(s, 0)) / nav for s, u in (st.get("units") or {}).items()} if nav else {}
    lst = [s for s in lst if px_open.get(s) and px_open[s] == px_open[s]]
    new = {s: 1.0 / len(lst) for s in lst} if invest and lst else {}
    traded = sum(abs(new.get(s, 0) - old.get(s, 0)) for s in set(new) | set(old))
    nav2 = nav * (1 - COST * traded)
    st["units"] = {s: nav2 * w / px_open[s] for s, w in new.items()}
    st["cash"] = nav2 - sum(nav2 * w for w in new.values())
    for s in new:
        st["last_px"][s] = px_open[s]
    st["entry"] = {s: (st.get("entry", {}).get(s) if s in old else px_open[s]) for s in new}
    return traded / 2


def step(st: dict, d: pd.Timestamp, ao: dict, ac: dict, rf_day: float, decide) -> list[str]:
    """One session: pending trade at the open, cash interest, value at the close, month-end decision after it."""
    ev = []
    p = st.pop("pending", None)
    if p:
        turn = trade(st, ao, p["in"], p["list"])
        st["in"] = p["in"]
        st["list"] = p["list"] if p["in"] else []
        ev.append(f"traded at the open of {d:%d %b}: {'invested in ' + str(len(st['list'])) + ' stocks' if p['in'] else 'all in T-bills'}"
                  f" (turnover {turn * 100:.0f}%, cost {COST * 2 * turn * 100:.2f}%)")
    st["cash"] = st.get("cash", 0.0) * (1 + rf_day)
    st["nav"] = nav_at(st, ac)
    dec = decide(d)
    if dec:
        st["pending"] = {"in": dec["in"], "list": dec["list"], "date": f"{d:%Y-%m-%d}"}
        st["filter"] = {k: dec[k] for k in ("close", "avg", "in", "gap")} | {"date": f"{d:%Y-%m-%d}"}
        ev.append("decision")
    return ev


def _pct(x):
    return "n/a" if x is None or x != x else f"{x * 100:+.1f}%"


def record_line(st: dict) -> str:
    h = st.get("hist") or []
    if len(h) < 2:
        return "Core 20: live record starts with the first month."
    a, b = h[0], h[-1]
    k = (b[2] / a[2] - 1) if a[2] and b[2] else None
    return (f"Core 20 since {pd.Timestamp(st['start']):%d %b %Y} ({len(h) - 1} sessions): {_pct(b[1] / a[1] - 1)} after costs "
            f"vs KSE-100 {_pct(k)} and T-bills {_pct(b[3] / a[3] - 1)}; now {'invested' if st.get('in') else 'in T-bills'}.")


def decision_text(st: dict, d: pd.Timestamp, prev_list: list[str], start: bool = False) -> str:
    p = st.get("pending") or {}
    f = st.get("filter") or {}
    lst = p.get("list") or []
    head = "<b>Core 20 portfolio</b> · " + ("start · " if start else "month end · ") + f"{d:%a %d %b %Y}"
    trend = (f"KSE-100 {f.get('close', 0):,.0f} vs its 10-month average {f.get('avg', 0):,.0f} ({_pct(f.get('gap'))}): "
             + ("trend UP, invested." if p.get("in") else "trend DOWN, the portfolio moves to T-bills."))
    lines = [head, esc(trend)]
    if p.get("in"):
        lines.append(f"Buy equally at the next open ({len(lst)} stocks, at most {SECTOR_CAP} per sector):")
        lines.append(esc(", ".join(lst)))
        add, out = sorted(set(lst) - set(prev_list)), sorted(set(prev_list) - set(lst))
        if prev_list and (add or out):
            lines.append(esc(f"Changes: in {', '.join(add) or '-'}; out {', '.join(out) or '-'}."))
        elif prev_list:
            lines.append("No changes to the list.")
    else:
        lines.append(esc("Hold T-bills (or a money-market fund) until a month-end close is back above the average."))
    lines += ["", esc(record_line(st)), esc(TESTED), esc(LIMITS),
              esc("Private research, paper record. For information only, not investment advice.")]
    return "\n".join(lines)


TREND_TESTED = ("Tested on the KSE-100, 2008-2026 (T-bills when out): 16.7% a year vs 14.0% holding, worst fall "
                "-30% vs -64% (2008: -8% vs -58%). From 2010, with no crash, it earned a little less (17.4% vs 18.6%). "
                "Insurance against crashes, not a way to beat the market.")
TREND_CAPTION = ("In choppy years the rule can sell near a low and buy back higher; it pays in big falls only and "
                 "must be followed every month.")


def trend_spec(kse: pd.Series, d: pd.Timestamp) -> tuple[dict, str] | None:
    """Public month-end card (plan 14 Dec 2026): where the KSE-100 closed the month against its 10-month
    average, the last 6 month ends, and the tested meaning of the rule. Market facts only: no stock list."""
    from .moneysys import month_closes, trend
    mc = month_closes(kse, d)
    t = trend(mc)
    if not t:
        return None
    rows = []
    for i in range(max(10, len(mc) - 5), len(mc) + 1):
        w = mc.iloc[:i]
        tt = trend(w)
        if not tt:
            continue
        rows.append((f"{w.index[-1].strftime('%b %Y')}", f"{tt['close']:,.0f} vs {tt['avg']:,.0f}",
                     ("above" if tt["in"] else "below") + f" {tt['gap'] * 100:+.1f}%", 1 if tt["in"] else -1))
    up = t["in"]
    title = f"KSE-100 {'above' if up else 'below'} its 10-month average at the {d:%B} close"
    spec = {"theme": "markets", "kicker": "Market trend · month end",
            "title": title,
            "stats": [("Month-end close", f"{t['close']:,.0f}", None, f"{d:%d %b %Y}"),
                      ("10-month average", f"{t['avg']:,.0f}", None, "of month-end closes"),
                      ("Gap", f"{t['gap'] * 100:+.1f}%", 1 if up else -1, "above" if up else "below")],
            "rows_title": "Last month ends (close vs 10-month average)",
            "rows": rows[::-1],
            "why": ("Trend is up: the rule stays in shares. " if up else
                    "Trend is down: the rule holds T-bills until a month-end close is back above it. ") + TREND_TESTED,
            "source": "PSX / scstrade index history (the KSE-100 counts dividends); our own back-test, 29 switches in 19 years"}
    cap = (f"<b>KSE-100 trend check, {d:%B %Y}</b>\n"
           f"Month-end close {t['close']:,.0f} vs 10-month average {t['avg']:,.0f} ({t['gap'] * 100:+.1f}%): "
           + ("the trend is up." if up else "the trend is down.") + "\n" + TREND_TESTED + " " + TREND_CAPTION
           + "\nFor information only, not investment advice.")
    return spec, cap


def trend_post(cfg: dict, st: dict, kse: pd.Series, d: pd.Timestamp, sender) -> bool:
    """Once a month after the month-end decision: the trend card on the main channel (config core20.public_trend)."""
    if not ((cfg or {}).get("core20") or {}).get("public_trend", True):
        return False
    key = f"{d:%Y-%m}"
    if st.get("trend_posted") == key:
        return False
    made = trend_spec(kse, d)
    if not made:
        return False
    from .cards import alert_card
    from .common import now_pkt
    from .style import to_whatsapp
    spec, cap = made
    png = alert_card(cfg, spec, now_pkt())
    ok = sender.send_photo(png, cap, name="trend")
    if ok and getattr(sender, "admin", None) and (cfg.get("brand") or {}).get("whatsapp_copy", "important") != "off":
        sender.send_admin_plain("WhatsApp-ready copy (long-press, copy, paste):\n\n" + to_whatsapp(cap, cfg))
    if ok:
        st["trend_posted"] = key
    return ok


def run(cfg: dict, df: pd.DataFrame, sess: pd.Timestamp, sender, force: bool = False, kse: pd.Series | None = None,
        rf_annual: float | None = None, list_fn=None, holiday=None) -> dict:
    cc = (cfg or {}).get("core20") or {}
    if not cc.get("enabled", True):
        return {}
    from .moneysys import month_closes, month_end_session, trend
    # chat "off": still decided, traded on paper and scored, nothing sent (24 Dec 2026: one plan gives instructions, the
    # two engines; Core 20 could say "T-bills" on the evening the engines say "buy")
    send = (sender.send if cc.get("chat") == "channel" else (lambda *_a, **_k: None) if cc.get("chat") == "off"
            else sender.send_admin)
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
    list_fn = list_fn or (lambda d: model_list(df, d))

    def decide(d: pd.Timestamp, always: bool = False):
        if not always and not month_end_session(d.date(), holiday):
            return None
        mc = month_closes(kse, d)
        if not month_end_session(d.date(), holiday):
            mc = mc.iloc[:-1]  # start / missed month end: judge on the last COMPLETED month, as tested
        t = trend(mc)
        if not t:
            return None
        lst = list_fn(d) if t["in"] else []
        if t["in"] and len(lst) < 10:
            log.warning("core20: list too short (%d), decision skipped", len(lst))
            return None
        return {**t, "list": lst}

    if not st:
        dec = decide(sess, always=True)
        if not dec:
            log.warning("core20: cannot start yet (trend or list missing)")
            return {}
        k0 = float(kse.loc[sess]) if sess in kse.index else None
        st = {"start": f"{sess:%Y-%m-%d}", "in": False, "list": [], "units": {}, "cash": 1.0, "nav": 1.0,
              "last_px": {}, "entry": {}, "hist": [[f"{sess:%Y-%m-%d}", 1.0, k0, 1.0]], "done": f"{sess:%Y-%m-%d}",
              "pending": {"in": dec["in"], "list": dec["list"], "date": f"{sess:%Y-%m-%d}"},
              "filter": {k: dec[k] for k in ("close", "avg", "in", "gap")} | {"date": f"{sess:%Y-%m-%d}"}}
        save(st)
        send(decision_text(st, sess, [], start=True))
        log.info("core20: started (%s)", "invested" if dec["in"] else "T-bills")
        return st
    done = pd.Timestamp(st["done"])
    me_days = [x for x in days if x <= sess and month_end_session(x.date(), holiday)]
    for d in [x for x in days if done < x <= sess]:
        prev_list = list(st.get("list") or [])
        # a month end passed without a decision (no job that evening): decide at the latest session instead
        missed = (d == sess and bool(me_days) and me_days[-1] < sess and not st.get("pending")
                  and pd.Timestamp((st.get("filter") or {}).get("date", st["start"])) < me_days[-1])
        ev = step(st, d, AO.loc[d].to_dict(), AC.loc[d].to_dict(), rf_day,
                  (lambda x: decide(x, always=missed)) if d == sess else (lambda x: None))
        tb = st["hist"][-1][3] * (1 + rf_day)
        kv = kse.get(d)
        st["hist"].append([f"{d:%Y-%m-%d}", round(st["nav"], 6), float(kv) if kv is not None and kv == kv else None, tb])
        st["hist"] = st["hist"][-2500:]
        st["done"] = f"{d:%Y-%m-%d}"
        if "decision" in ev:
            send(decision_text(st, d, prev_list))
            if month_end_session(d.date(), holiday):
                try:
                    trend_post(cfg, st, kse, d, sender)
                except Exception:  # noqa: BLE001
                    log.exception("core20: public trend card failed")
        elif force and d == sess:
            send(decision_text(st, d, prev_list) if st.get("pending") else
                 "<b>Core 20 portfolio</b>\n" + esc(record_line(st)))
    save(st)
    log.info("core20: nav %.4f, %s, %d stocks", st.get("nav", 1.0), "in" if st.get("in") else "T-bills",
             len(st.get("units") or {}))
    return st
