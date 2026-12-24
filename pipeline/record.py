"""Our calls' live track record, in one report (Umer, 30 Nov 2026: "check our calls performance").

Reads only what the evening jobs already scored and stored; downloads nothing except the KSE-100 history
used for the level alerts. Run inside lab.yml ("lab --record"), which restores the Lab call log, the swing
scanner's data (signal log, model portfolios) and the news pipeline's state:
  - Research Lab blue-chip AI views (state/lab/calls.json 'calls'): 5 and 20 sessions after the call, the stock
    from the next session's open minus the KSE-100 over the same days; the SCS signal and 1-month momentum on
    the same dates as the yardsticks.
  - Daily scan flags ('calls_scan'), the AI views on scan stocks ('calls_scan_ai'), underdog triggers ('underdog').
  - Level alerts (news pipeline state 'level_log'), 5 sessions vs KSE-100.
  - Swing signals (state/swing.json): return after costs minus same-size liquid stocks, closed and still open.
  - Model portfolios (state/model_pf.json) since their start vs the liquid market and the KSE-100.
The text goes to the run log and the owner's bot chat. Counts are small for weeks: say so, never over-claim.
"""
from __future__ import annotations

import json
from statistics import mean, median

from .common import ROOT, esc, log, now_pkt

LAB = ROOT / "state" / "lab" / "calls.json"
SWING = ROOT / "state" / "swing.json"
MODEL = ROOT / "state" / "model_pf.json"


def _read(p) -> dict:
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def ci(xs: list[float]) -> tuple[float, float] | None:
    """(mean, half-width of the 95% range) of a list of returns in %, None under 3 values. The half-width uses the
    plain standard error, so it is NARROWER than the truth when calls overlap in time (daily calls on the same
    stocks): see `independent`."""
    from math import sqrt
    from statistics import stdev
    if len(xs) < 3:
        return None
    return mean(xs), 1.96 * stdev(xs) / sqrt(len(xs))


def independent(rows: list[dict], h: int) -> int:
    """About how many calls are independent: one per stock per h sessions (daily calls on the same stock overlap).
    Rows without a symbol count once each."""
    by: dict[str, list[str]] = {}
    for r in rows:
        by.setdefault(r.get("sym") or r.get("symbol") or f"#{id(r)}", []).append(r.get("date") or "")
    n = 0
    for dates in by.values():
        ds = sorted(d for d in dates if d)
        if len(ds) < 2:
            n += 1
            continue
        from datetime import date
        try:
            span = (date.fromisoformat(ds[-1][:10]) - date.fromisoformat(ds[0][:10])).days * 5 / 7  # sessions
        except ValueError:
            n += len(ds)
            continue
        n += max(1, int(span // h) + 1)
    return n


def verdict(xs: list[float], n_ind: int | None = None, right_if_negative: bool = False) -> str:
    """Plain words: is the average real or still noise? Uses the 95% range and the number of independent calls."""
    c = ci(xs)
    if not c:
        return "too few to judge"
    m, hw = c
    n_eff = n_ind if n_ind else len(xs)
    if n_eff < len(xs):          # overlapping calls: widen the range by the square root of the overlap
        from math import sqrt
        hw *= sqrt(len(xs) / max(1, n_eff))
    good = (m + hw < 0) if right_if_negative else (m - hw > 0)
    bad = (m - hw > 0) if right_if_negative else (m + hw < 0)
    rng = f"{m:+.1f}% (95% range {m - hw:+.1f} to {m + hw:+.1f})"
    if good:
        return f"{rng}: works so far"
    if bad:
        return f"{rng}: failing so far"
    from statistics import stdev
    sd = stdev(xs) if len(xs) > 2 else 0
    need = int((2 * sd / 3) ** 2) if sd else 0
    return f"{rng}: no proof yet" + (f" (a +3% edge needs about {need} independent calls, this has {n_eff})" if need else "")


def per_stock(rows: list[dict], h: int) -> tuple[float, int] | None:
    """Average with each stock counted once: its calls' results averaged first, then the stocks averaged.
    One stock flagged six days running (LEUL in November) no longer moves the whole average six times."""
    by: dict[str, list[float]] = {}
    for r in rows:
        v = r.get(f"r{h}")
        if v is not None:
            by.setdefault(r.get("sym") or r.get("symbol") or f"#{id(r)}", []).append(v)
    if len(by) < 3:
        return None
    return mean(mean(v) for v in by.values()), len(by)


def _right(view: str | None, rel: float) -> bool | None:
    if view == "Outperform":
        return rel > 0
    if view == "Underperform":
        return rel < 0
    if view == "Neutral":
        return abs(rel) <= 2.0
    return None


def _group(rows: list[dict], h: int, view_key: str = "view") -> dict | None:
    done = [r for r in rows if r.get(f"r{h}") is not None]
    if not done:
        return None
    xs = [r[f"r{h}"] for r in done]
    hits = [x for x in (_right(r.get(view_key), r[f"r{h}"]) for r in done) if x is not None]
    by = {}
    for v in ("Outperform", "Neutral", "Underperform"):
        vs = [r[f"r{h}"] for r in done if r.get(view_key) == v]
        if vs:
            by[v] = (len(vs), mean(vs))
    return {"n": len(done), "avg": mean(xs), "med": median(xs), "right": (sum(hits) / len(hits) * 100) if hits else None,
            "by": by, "first": min(r["date"] for r in done), "last": max(r["date"] for r in done)}


def _ai_section(title: str, rows: list[dict], base: bool = True) -> list[str]:
    out = [f"<b>{title}</b>: {len(rows)} calls"]
    for h in (5, 20):
        g = _group(rows, h)
        if not g:
            out.append(f"  {h} sessions: none old enough yet")
            continue
        line = (f"  {h} sessions ({g['n']} scored, {g['first']} to {g['last']}): right {g['right']:.0f}%"
                if g["right"] is not None else f"  {h} sessions ({g['n']} scored)")
        parts = [f"{v} {n} avg {a:+.1f}%" for v, (n, a) in g["by"].items()]
        line += " · " + ", ".join(parts)
        if "Outperform" in g["by"] and "Underperform" in g["by"]:
            line += f" · spread {g['by']['Outperform'][1] - g['by']['Underperform'][1]:+.1f}%"
        out.append(line)
        sc = [r for r in rows if r.get(f"r{h}") is not None]
        outs = [r[f"r{h}"] for r in sc if r.get("view") == "Outperform"]
        if len(outs) >= 3:
            out.append(f"    Outperform calls vs KSE-100: {verdict(outs, independent([r for r in sc if r.get('view') == 'Outperform'], h))}")
            ps = per_stock([r for r in sc if r.get("view") == "Outperform"], h)
            if ps:
                out.append(f"    one per stock: {ps[0]:+.1f}% across {ps[1]} stocks")
        pr = [(r["prob"], r[f"r{h}"]) for r in sc if r.get("prob") is not None]
        if len(pr) >= 30:  # the AI's probability ranked: top third vs bottom third
            pr.sort()
            k = len(pr) // 3
            lo, hi = [b for _, b in pr[:k]], [b for _, b in pr[-k:]]
            out.append(f"    by the AI's probability: top third {mean(hi):+.1f}% vs bottom third {mean(lo):+.1f}% "
                       f"(spread {mean(hi) - mean(lo):+.1f}%, {len(pr)} scored)")
        if base:  # the same dates judged by the simple yardsticks
            for who in ("scs", "momentum"):
                hits = [x for x in (_right((r.get("base") or {}).get(who), r[f"r{h}"]) for r in rows
                                    if r.get(f"r{h}") is not None) if x is not None]
                if hits:
                    out.append(f"    yardstick {'SCS signal' if who == 'scs' else '1-month momentum'}: right "
                               f"{sum(hits) / len(hits) * 100:.0f}% of {len(hits)}")
    return out


def _scan_section(rows: list[dict]) -> list[str]:
    names = {"breakout": "Breakouts (good results + up 3%)", "breakout_backed": "Breakouts at or below 1.2x book",
             "backed": "Asset-backed (P/B at or below 1.2, good results)", "volume": "Volume with good results",
             "warning": "Warnings (volume after bad results)"}
    out = [f"<b>Daily scan flags</b>: {len(rows)} flags"]
    for k, nm in names.items():
        sub = [r for r in rows if r.get("kind") == k]
        if not sub:
            continue
        bits = []
        for h in (5, 20):
            xs = [r[f"r{h}"] for r in sub if r.get(f"r{h}") is not None]
            if xs:
                right = sum((x < 0) if k == "warning" else (x > 0) for x in xs) / len(xs) * 100
                ps = per_stock(sub, h)
                bits.append(f"{h}s: {len(xs)} scored, avg {mean(xs):+.1f}%"
                            + (f" (one per stock {ps[0]:+.1f}%, {ps[1]} stocks)" if ps else "")
                            + f", median {median(xs):+.1f}%, right {right:.0f}%"
                            + (f", {verdict(xs, independent([r for r in sub if r.get(f'r{h}') is not None], h), k == 'warning')}"
                               if h == 5 and len(xs) >= 10 else ""))
        out.append(f"  {nm}: {len(sub)} flags; " + ("; ".join(bits) if bits else "none scored yet"))
    return out


def _swing_section(st: dict) -> list[str]:
    from .swing import SPECS
    log_ = st.get("log") or []
    out = [f"<b>Swing signals</b> (vs same-size liquid stocks, after costs): {len(log_)} logged"]
    names = sorted({e["sig"] for e in log_})
    for sig in names:
        es = [e for e in log_ if e["sig"] == sig]
        risk = (SPECS.get(sig) or {}).get("kind") == "risk"
        closed = [e["edge"] for e in es if e["status"] == "closed" and e.get("edge") is not None]
        open_ = [e["edge"] for e in es if e["status"] == "open" and e.get("edge") is not None]
        nm = (SPECS.get(sig) or {}).get("name", sig)
        s = f"  {nm}: {len(es)} signals"
        if closed:
            right = sum((x < 0) if risk else (x > 0) for x in closed) / len(closed) * 100
            s += (f"; closed {len(closed)}: avg {mean(closed) * 100:+.1f}%, right {right:.0f}%"
                  + (f", {verdict([x * 100 for x in closed], None, risk)}" if len(closed) >= 10 else ""))
        if open_:
            s += f"; still open {len(open_)}: avg so far {mean(open_) * 100:+.1f}%"
        out.append(s)
    return out


def _model_section(st: dict) -> list[str]:
    out = []
    for style, p in st.items():
        h = (p or {}).get("hist") if isinstance(p, dict) else None
        if not h:
            continue
        first, last = h[0], h[-1]
        r = lambda a, b: (a / b - 1) * 100 if a and b else None  # noqa: E731
        port = r(last[1], first[1] / 0.996)
        mkt, kse = r(last[2], first[2]), r(last[3], p.get("kse0") or first[3])
        out.append(f"  {style} since {p.get('start')} ({len(h) - 1} sessions): portfolio {port:+.1f}% after costs, "
                   f"liquid market {mkt:+.1f}%, KSE-100 {kse:+.1f}%")
    return (["<b>Model portfolios</b> (paper)"] + out) if out else []


def _call_alerts(idx: dict) -> str:
    """Live call alerts (news pipeline state 'call_log', read only): each alert's stock vs the KSE-100 from the
    alert price to the close 5 sessions later. Buy-range / buy-day / target alerts are right when the stock beat the
    index; void / stop alerts when it lagged."""
    from .state import State
    lg = (State().data.get("call_log") or [])[-300:]
    if not lg:
        return "Live call alerts: none sent yet."
    if not idx:
        return f"Live call alerts: {len(lg)} sent; the KSE-100 history was not available to score them."
    from .lab import _history
    days = sorted(idx)
    hist: dict[str, dict] = {}
    res: dict[str, list[float]] = {}
    for e in lg:
        later = [d for d in days if d > e["d"]]
        if len(later) < 5 or e["d"] not in idx:
            continue
        if e["sym"] not in hist:
            hist[e["sym"]] = {r[0]: r[2] for r in _history(e["sym"], 120)}
        px = hist[e["sym"]].get(later[4])
        if not px or not e.get("px"):
            continue
        rel = (px / e["px"] - 1) * 100 - (idx[later[4]] / (e.get("kse") or idx[e["d"]]) - 1) * 100
        res.setdefault(f"{e['kind']} {e['ev']}", []).append(rel)
    if not res:
        return f"Live call alerts: {len(lg)} sent; the first are scored 5 sessions after they fire."
    parts = []
    for k, xs in sorted(res.items()):
        bad = k.endswith(("void", "stop"))
        good = sum((x < 0) if bad else (x > 0) for x in xs)
        parts.append(f"{k} {len(xs)}, {mean(xs):+.1f}% vs KSE-100, {good / len(xs) * 100:.0f}% right")
    return "Live call alerts (5 sessions): " + "; ".join(parts) + "."


def _more_sections(sw: dict) -> list[str]:
    """Prediction cards, monthly lists, the Money System and smart-money alerts: every family we send is scored."""
    out: list[str] = []
    try:
        from . import predict
        rows = (predict._read(predict.LOG_FILE) or {}).get("rows") or []
        if rows:
            out += ["", "<b>Prediction cards</b> (/predict): " + esc(predict.record_line(rows))]
        lists = (predict._read(predict.LIST_FILE) or {}).get("lists") or []
        if lists:
            done = [L for L in lists if L.get("top_x21") is not None and L.get("avoid_x21") is not None]
            if done:
                t = mean(L["top_x21"] for L in done) * 100
                a = mean(L["avoid_x21"] for L in done) * 100
                out += ["", f"<b>Monthly Top 20 / Avoid 20</b>: {len(done)} lists scored at 1 month: Top {t:+.1f}% vs "
                            f"Avoid {a:+.1f}% against other liquid stocks (spread {t - a:+.1f}%)"]
            else:
                out += ["", f"<b>Monthly Top 20 / Avoid 20</b>: {len(lists)} list(s) logged, first scored 21 sessions later"]
    except Exception:  # noqa: BLE001
        log.exception("record: predictions failed")
    try:
        from . import moneysys
        ms = moneysys.load()
        if ms.get("hist"):
            out += ["", "<b>Money System</b> (paper, frozen 14 Dec 2026): " + esc(moneysys.record_line(ms))]
    except Exception:  # noqa: BLE001
        log.exception("record: money system failed")
    if sw.get("smart"):
        try:
            from .smartmoney import record as sm_record
            out += ["", "<b>Smart-money trap alerts</b>: " + esc(sm_record(sw["smart"]))]
        except Exception:  # noqa: BLE001
            log.exception("record: smart money failed")
    try:
        from .lab import _index
        out += ["", _call_alerts(_index())]
    except Exception as e:  # noqa: BLE001
        out += ["", f"Live call alerts: could not be scored ({type(e).__name__})."]
    try:
        out += ["", _taken(sw)]
    except Exception:  # noqa: BLE001
        log.exception("record: trade log failed")
    try:
        from . import longterm
        ln = longterm.record_line()
        if ln:
            out += ["", "<b>Buffett 10</b>: " + esc(ln)]
    except Exception:  # noqa: BLE001
        log.exception("record: Buffett 10 failed")
    return out


def _taken(sw: dict) -> str:
    """The calls the owner marked 'Took it' vs 'Skipped' (news state trade_log, sealed), with each call's closed
    result: trade cards after costs, Conviction A vs similar stocks."""
    from .state import State
    lg = State().data.get("trade_log") or []
    if not lg:
        return "Your call log: nothing marked yet (buttons under trade and Conviction cards)."
    res = {("tc", c["sym"], c["date"]): c.get("result") for c in sw.get("trade_cards") or [] if c.get("status") == "closed"}
    res.update({("cv", e["sym"], e["date"]): e.get("edge") for e in sw.get("conviction") or []
                if e.get("status") == "closed" and e.get("edge") is not None})
    parts = []
    for took in (True, False):
        rows = [r for r in lg if r["took"] == took]
        xs = [res[(r["kind"], r["sym"], r["date"])] for r in rows if res.get((r["kind"], r["sym"], r["date"])) is not None]
        parts.append(f"{'taken' if took else 'skipped'} {len(rows)}"
                     + (f" ({len(xs)} closed, average {mean(xs) * 100:+.1f}%)" if xs else ""))
    return "<b>Your call log</b>: " + esc("; ".join(parts)) + "."


def report() -> str:
    lab = _read(LAB)
    now = now_pkt()
    lines = [f"<b>Our calls: live track record</b> · {now:%a %d %b %Y}", ""]
    lines += _ai_section("Research Lab blue-chip AI views (stock vs KSE-100)", lab.get("calls") or [])
    if lab.get("calls_wide"):
        lines += _ai_section("AI views on trial, rest of the top 30 KSE-100 (logged, not sent)", lab["calls_wide"])
    lines += [""] + _ai_section("AI views on daily-scan stocks", lab.get("calls_scan_ai") or [])
    g = lab.get("ai_guard") or {}
    lines += ["", "AI guard (pauses an AI family whose 20-session record fails): "
              + ("; ".join(f"{k} PAUSED: {v}" for k, v in g.items() if v) or "nothing paused")]
    lines += [""] + _scan_section(lab.get("calls_scan") or [])
    ud = lab.get("underdog") or []
    lines += ["", f"<b>Underdog triggers</b> (good results + up 3% + P/B at or below 1.2): {len(ud)}"]
    for h in (5, 20):
        xs = [u[f"r{h}"] for u in ud if u.get(f"r{h}") is not None]
        if xs:
            lines.append(f"  {h} sessions: {len(xs)} scored, avg {mean(xs):+.1f}% vs KSE-100")
    try:
        from .lab import _index, level_record
        lr = level_record(_index())
    except Exception as e:  # noqa: BLE001
        lr = f"Level alerts: could not be scored ({type(e).__name__})."
    lines += ["", lr or "Level alerts: none logged."]
    sw = _read(SWING)
    if sw:
        lines += [""] + _swing_section(sw)
        if sw.get("trade_cards"):   # evening trade-card scan (tradecard.py, from 4 Dec 2026)
            from .tradecard import record as tc_record
            lines += ["", "<b>Trade cards</b>: " + tc_record(sw["trade_cards"])]
        if sw.get("conviction"):  # Conviction Stack (conviction.py, from 7 Dec 2026)
            from .conviction import record as cv_record
            lines += ["", "<b>Conviction Stack</b>: " + cv_record(sw["conviction"])]
    lines += _more_sections(sw or {})
    mp = _model_section(_read(MODEL))
    if mp:
        lines += [""] + mp
    try:  # Core 20 long-term portfolio (core20.py, from 14 Dec 2026)
        from . import core20
        c20 = core20.load()
        if c20:
            lines += ["", "<b>Core 20 portfolio</b>: " + esc(core20.record_line(c20))]
    except Exception:  # noqa: BLE001
        log.exception("record: core 20 failed")
    try:  # value swing calls (swingcall.py, from 25 Dec 2026)
        from . import swingcall
        lines += ["", "<b>Value swing calls</b>: " + esc(swingcall.record_line(sw))]
    except Exception:  # noqa: BLE001
        log.exception("record: swing calls failed")
    try:  # two-engine portfolio (engines.py, from 15 Dec 2026)
        from . import engines
        es = engines.load()
        if es:
            lines += ["", "<b>Two-engine portfolio</b>: " + esc(engines.record_line(es))]
            from . import agree
            if ar := agree.record_line():
                lines += ["", "<b>Agreement score</b> (six proven checks): " + esc(ar)]
    except Exception:  # noqa: BLE001
        log.exception("record: two engines failed")
    lines += ["", "<i>Calls from 12 Nov 2026 onward. A few weeks of overlapping daily calls is a small sample: judge "
                  "after about 3 months. 'Right' = Outperform beat the KSE-100, Underperform lagged it, Neutral within "
                  "2%; warnings are right when the stock lagged.</i>"]
    return "\n".join(lines)


def run(dry: bool = False) -> str:
    txt = report()
    import re
    print(re.sub(r"<[^>]+>", "", txt))  # plain copy in the run log
    if not dry:
        from .lab import chunks
        from .telegram import Sender
        s = Sender()
        for part in chunks(txt):
            s.send_admin(part)
    log.info("record report: %d lines", txt.count("\n") + 1)
    return txt

