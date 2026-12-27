"""Results season mode (Umer, 5 Dec 2026): the results edge, delivered while it can still be used. Private (bot chat).

1. RESULTS DUE (`due`, weekdays from `results_season.due_at`, 08:25): liquid companies with a board meeting today or
   on the next working day, each with its last result (strong / weak), the figure to beat (same quarter a year
   earlier) and a brokerage expectation when one was captured from the news. Strong quarters repeat (41% vs 23%).
2. RULE MET NOW (`trigger`, every pass in the session): a liquid mid / small cap whose result was GOOD (EPS +50% or
   back to profit, `watchers._results_hits` adds it to the watch list) and whose price is now 3%+ up on its reaction
   day (the results day, or the next session for a result after the close). One message per stock with the chart
   check (tested: a strong chart +6.5% to +8.1% vs +4.1% for all; a weak chart about 0%), fresh negative news
   (newsrisk), and the upper-limit warning (47% of cases were locked and could not be bought that day).
   The rule counts only on the CLOSE: tonight's Swing Radar confirms it. Buying at the reaction close tested
   +8.1% vs +5.7% from the next open (60 sessions, before costs), which is why this comes during the session.
3. SECTOR SCOREBOARD (`sector_lines`): the season so far by sector (reported, EPS up, median change) for the
   evening Results Tracker, from state['season'] (60 days).
Every number shown comes from the tests named in docs/history.md; nothing here is advice.
"""
from __future__ import annotations

import re
import statistics
from datetime import date, datetime, timedelta

from .common import esc, log

TESTED_RULE = ("Tested on PSX 2012-2026 (mid and small caps): good results and a close 3%+ higher on the day did "
               "+4.1% better than similar stocks over 60 sessions (371 cases; median about 0, half of them beat). "
               "Bought at that day's close +8.1%, at the next open +5.7%.")
REPEAT = ("On PSX (2012-2026) a strong quarter was followed by another strong one 41% of the time (23% for all "
          "companies); a weak one by another weak quarter 36% of the time.")
LIMIT_SHARE = 47
LARGE_MCAP_BN = 150   # Rs bn: top-30 territory (the rule was tested on mid and small caps only)


def _next_weekday(d: date) -> date:
    d += timedelta(days=1)
    while d.weekday() > 4:
        d += timedelta(days=1)
    return d


def reaction_day(day: date, bm_time: str) -> date:
    """The session that first trades on a result: the same day if it came out before the close on a weekday."""
    from .earnings import after_hours
    if day.weekday() > 4 or after_hours(bm_time or ""):
        return _next_weekday(day)
    return day


def add(state, sym: str, a: dict, day: date, bm_time: str, today: date | None = None) -> None:
    """Put a GOOD, liquid result on the watch list for its reaction day (called by watchers._results_hits)."""
    w = state.data.setdefault("season_watch", {})
    rd = reaction_day(day, bm_time)
    from .earnings import eps_line
    w[sym] = {"label": a.get("label", ""), "line": eps_line(a), "react": f"{rd}", "fired": False}
    if today is None:
        from .common import now_pkt
        today = now_pkt().date()
    cut = f"{today - timedelta(days=5)}"
    for k in [k for k, v in w.items() if v.get("react", "") < cut]:
        del w[k]


def _move(r: dict) -> tuple[float | None, float | None]:
    c, ch = r.get("trading_close"), r.get("trading_change")
    if not c or ch is None or not c - ch:
        return None, None
    return float(c), ch / (c - ch) * 100


def _large(sym: str) -> bool | None:
    """True for large caps (market cap Rs 150bn+, scstrade snapshot), None when unknown."""
    try:
        from .sources import scs_deep
        mc = ((scs_deep.snapshot(sym) or {}).get("values") or {}).get("mktcap")
        return None if mc is None else float(mc) >= LARGE_MCAP_BN
    except Exception:  # noqa: BLE001
        return None


def _chart(sym: str) -> str:
    """The tested chart check on the last finished session (ta.verdicts), or ''."""
    from . import lab, ta
    try:
        px = lab._history(sym, 420)
        px = [p for p in px if p[0] < f"{date.today()}"]   # today's unfinished bar is not part of the check
        rs = None
        try:
            rs = ta.rs_ranks().get(sym)
        except Exception:  # noqa: BLE001
            pass
        r = ta.read(px, {}, rs)
        v = ta.verdicts(r, True)
        good = [s for n, s in v if n > 0]
        bad = [s for n, s in v if n < 0]
        if good:
            return "Chart: " + good[0]
        if bad:
            return "Chart warning: " + bad[0]
        if r:
            return f"Chart: {r['stage']}, neither confirms nor cancels (relative strength not available here)" \
                if rs is None else f"Chart: {r['stage']}, neutral"
    except Exception as e:  # noqa: BLE001
        log.warning("results season: chart check failed for %s (%s)", sym, type(e).__name__)
    return ""


def _news(sym: str, today: str) -> str:
    from . import newsrisk
    from .tradecard import _name
    try:
        sector, peers = newsrisk.sector_of(sym)
        nr = newsrisk.check(sym, _name(sym), sector, peers, today=today)
    except Exception:  # noqa: BLE001
        return ""
    if nr.get("risk") and nr.get("negative"):
        it = nr["negative"][0]
        return f"<b>News risk</b> ({it['scope']}): {esc(newsrisk.line(it, 130))}"
    return ""


def trigger(now: datetime, state, cfg: dict, view=None, live=None, chart=None, news=None, large=None) -> str | None:
    """Watch-list stocks 3%+ up on their reaction day, during the session (once each). The keyword arguments are
    stand-ins for tests."""
    rc = cfg.get("results_season") or {}
    if not rc.get("enabled", True) or now.weekday() > 4:
        return None
    w = state.data.get("season_watch") or {}
    todo = {s: v for s, v in w.items() if v.get("react") == f"{now.date()}" and not v.get("fired")}
    if not todo:
        return None
    if live is None:
        from . import watchers
        from .sources import scs
        view = view or scs.kse100_view_cached()
        if not watchers.trading_started(now, view) or (now.hour, now.minute) > (15, 35):
            return None
        rows, _ = scs.live_activity(view, wide=True)
        live = {r["company_code"]: r for r in rows if r.get("company_code")}
    out = []
    thr = float(rc.get("trigger_pct", 3.0))
    for sym, v in sorted(todo.items()):
        px, pm = _move(live.get(sym) or {})
        if pm is None or pm < thr:
            continue
        v["fired"] = True
        big = (large or _large)(sym)
        if big:
            log.info("results season: %s up %.1f%% on good results, but a large cap (rule tested on mid/small)", sym, pm)
            continue
        bits = [f"<b>{esc(sym)}</b> up {pm:+.1f}% now (Rs {px:,.2f}) after its {esc(v['label'])} result: {esc(v['line'])}"]
        if pm >= 9.5:
            bits.append(f"At or near the upper price limit: in {LIMIT_SHARE}% of past cases the stock was locked there "
                        "and could not be bought that day.")
        if c := (chart or _chart)(sym):
            bits.append(esc(c))
        bits.append("Conviction Stack: tonight's call needs a CLOSE of +5% or more, a confirming chart (stage 2 or "
                    "relative strength top 30%) and no run-up above 15% in the 10 sessions before (tested +14.6% vs "
                    "similar stocks over 3 months, 74 cases).")
        if n := (news or _news)(sym, f"{now:%Y-%m-%d}"):
            bits.append(n)
        if big is None:
            bits.append("Size not confirmed (the rule was tested on mid and small caps).")
        out.append("\n".join(bits))
    if not out:
        return None
    return ("<b>Results rule met so far today</b> (private)\n\n" + "\n\n".join(out)
            + f"\n\nIt counts only if the stock CLOSES 3%+ higher; it becomes a call only if tonight's results check sends one. {TESTED_RULE}"
            "\n\n<i>Information only, not investment advice.</i>")


# ---------------------------------------------------------------- results due
def _to_beat(sym: str, last: dict | None) -> str:
    """'same quarter last year: EPS x' for the next result, from the company's history."""
    if not last or not last.get("label"):
        return ""
    m = re.match(r"(1Q|HY|3Q|FY|CY)(\d{2})$", last["label"])
    if not m:
        return ""
    kind, yy = m.group(1), int(m.group(2))
    nxt = {"1Q": ("HY", yy), "HY": ("3Q", yy), "3Q": ("FY", yy), "FY": ("1Q", yy + 1), "CY": ("1Q", yy + 1)}[kind]
    from . import earnings
    try:
        h = earnings.company(sym)
    except Exception:  # noqa: BLE001
        return ""
    if kind == "3Q":   # next is the annual result; its kind is whatever the company files
        kinds = set(h["kind"]) & {"FY", "CY"}
        if not kinds:
            return ""
        nxt = (sorted(kinds)[0], yy)
    want = f"{nxt[0]}{nxt[1] - 1:02d}"
    ly = h[h["label"] == want]
    if ly.empty:
        return f"next: {nxt[0]}{nxt[1]:02d}"
    r = ly.iloc[-1]
    q4 = nxt[0] in ("FY", "CY")
    eps = r["eps_q"] if r["eps_q"] == r["eps_q"] else None
    if eps is None:
        return f"next: {nxt[0]}{nxt[1]:02d}"
    return (f"next: {nxt[0]}{nxt[1]:02d}; a year earlier the {'4th quarter' if q4 else 'quarter'} earned EPS {eps:.2f}")


def due(now: datetime, state, cfg: dict, meetings=None, assess=None, values=None, to_beat=None,
        odds_fn=None) -> str | None:
    """Morning list of liquid companies with results today or on the next working day (once a day)."""
    rc = cfg.get("results_season") or {}
    if not rc.get("enabled", True) or now.weekday() > 4:
        return None
    hh, mm = (int(x) for x in str(rc.get("due_at", "08:25")).split(":"))
    flag = f"season_due:{now:%Y-%m-%d}"
    if (now.hour, now.minute) < (hh, mm) or state.flag(flag):
        return None
    state.set_flag(flag)
    from . import earnings, expectations, watchers
    from .sources import scs
    d0, d1 = now.date(), _next_weekday(now.date())
    rows = meetings if meetings is not None else scs.board_meetings()
    pick: dict[str, tuple[date, str]] = {}
    for r in rows:
        s, d = (r.get("company_code") or "").strip(), r.get("date")
        if s and d and d.date() in (d0, d1):
            pick.setdefault(s, (d.date(), (r.get("bm_time") or "").strip()))
    if not pick:
        return None
    if values is None:
        try:
            act = {r["company_code"]: r for r in scs.daily_activity() if r.get("company_code")}
        except Exception:  # noqa: BLE001
            act = {}
        values = watchers.avg_values(state, act)
    min_val = float((cfg.get("swing") or {}).get("min_adtv", 10e6))
    liquid = sorted((s for s in pick if values.get(s, 0) >= min_val), key=lambda s: (pick[s][0], -values.get(s, 0)))
    if not liquid:
        return None
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(6) as ex:
        last = dict(zip(liquid, ex.map(lambda s: _safe_assess(assess or earnings.assess, s), liquid)))
    lines, strong, weak, autos = [], 0, 0, False
    for day in (d0, d1):
        names = [s for s in liquid if pick[s][0] == day][:15]
        if not names:
            continue
        lines += ["", f"<b>{'Today' if day == d0 else day.strftime('%A %d %b')}</b>"]
        for s in names:
            a = last.get(s)
            cls = (a or {}).get("cls")
            strong += cls in earnings.GOOD
            weak += cls in earnings.BAD
            tag = " <b>(strong last time)</b>" if cls in earnings.GOOD else (" (weak last time)" if cls in earnings.BAD else "")
            t = f" {pick[s][1]}" if pick[s][1] else ""
            bits = [f"<b>{esc(s)}</b>{esc(t)}{tag}"]
            if a and a.get("eps") == a.get("eps"):
                bits.append(f"last {esc(a['label'])}: {esc(earnings.eps_line(a))}")
            if tb := (to_beat or _to_beat)(s, a):
                bits.append(esc(tb))
            if a and a.get("label") and odds_fn is not False:
                try:  # chance of a strong result from its own record (nowcast.py; information, not a call)
                    from . import nowcast
                    o = (odds_fn or nowcast.odds)(s, a["label"])
                    if o:
                        bits.append(esc(nowcast.line(o[1])))
                        nowcast.log_pred(state, s, o[0], o[1], f"{now:%Y-%m-%d}")
                except Exception:  # noqa: BLE001
                    log.exception("results odds failed for %s", s)
            try:  # car / tractor / bike makers: the quarter's PAMA units vs a year earlier (official.AUTO_TESTED)
                from . import official
                if u := official.units_for(state, s, day):
                    bits.append(esc(official.units_line(u)))
                    autos = True
            except Exception:  # noqa: BLE001
                log.exception("auto units line failed for %s", s)
            exp = [e for k, e in (state.data.get("expect") or {}).items() if k.startswith(f"{s}:")]
            if exp:
                e = max(exp, key=lambda e: e.get("ts", 0))
                bits.append(f"expected EPS {e['eps']:.2f} for {esc(e['label'])} ({esc(e['src'])})")
            lines.append("; ".join(bits))
    head = f"<b>Results due</b> (liquid stocks, {len(liquid)})"
    note = [REPEAT] if strong or weak else []
    if autos:
        from . import official
        note.append(esc(official.AUTO_TESTED))
    if odds_fn is not False:
        try:  # score earlier odds whose result is now out, then the live record line
            from . import nowcast
            if odds_fn is None:
                nowcast.score(state)
            if rec := nowcast.record(state):
                note.append(esc(rec))
        except Exception:  # noqa: BLE001
            log.exception("results odds record failed")
    return "\n".join([head] + lines + [""] + note +
                     ["If a strong result comes with a 3%+ rise during the session, a 'rule met' note follows.",
                      "<i>Information only, not investment advice.</i>"])


def _safe_assess(fn, s):
    try:
        return fn(s)
    except Exception:  # noqa: BLE001
        return None


# ---------------------------------------------------------------- sector scoreboard
def sector_lines(state, sectors: dict[str, str] | None = None, min_n: int = 3, top: int = 8) -> list[str]:
    """'Cement: 9 reported, 7 grew EPS, median +38%' per sector from the season so far (state['season'])."""
    season = state.data.get("season") or {}
    if not season:
        return []
    if sectors is None:
        try:
            from .sources import scs
            sectors = {r["company_code"]: r.get("sector_name") or "" for r in scs.daily_activity() if r.get("company_code")}
        except Exception:  # noqa: BLE001
            sectors = {}
    by: dict[str, list[float]] = {}
    for c, v in season.items():
        if v.get("yoy") is None or not sectors.get(c):
            continue
        by.setdefault(sectors[c], []).append(v["yoy"])
    rows = [(s, len(x), sum(1 for y in x if y > 0), statistics.median(x)) for s, x in by.items() if len(x) >= min_n]
    rows.sort(key=lambda r: (-r[3]))
    return [f"{_title(s)}: {n} reported, {up} grew EPS, median {med:+.0f}%" for s, n, up, med in rows[:top]]


def _title(s: str) -> str:
    small = {"and", "of", "&"}
    return " ".join(w if w in small else w.capitalize() for w in s.lower().split())
