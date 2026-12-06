"""Monthly public scorecard: how every one of our calls did, posted to the channel (Umer, 2 Dec 2026).

On the first Research Lab run of a new month (lab.run, after the scoring) one card + a short caption goes to the
main channel, with a WhatsApp-ready copy to the owner. Manual: `lab --scorecard` (channel) or
`lab --scorecard --preview` (bot chat only, the month flag untouched).

Every call is counted, good and bad, from the stores the evening jobs already score:
  Research Lab blue-chip AI views and AI views on scan stocks (calls.json 'calls' / 'calls_scan_ai'), daily scan
  flags ('calls_scan'), underdog triggers ('underdog'): stock minus KSE-100, from the next session's open, after
  5 and 20 sessions. Level alerts (news state 'level_log'): 5 sessions. Swing ideas (state/swing.json): closed
  signals, after costs, minus same-size liquid stocks. Model portfolios (state/model_pf.json): since start.
Last month = calls MADE in that month, judged after 5 sessions (most are ready by the 1st); since the start =
20 sessions where any are that old, else 5. 'Right': a buy-side call beat the KSE-100, a warning / sell-side
call lagged it, a Neutral view stayed within 2%. 'Avg per call' = the result in the direction of the call
(a warning that fell 3% more than the index counts +3%). Neutral views are left out of that average.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
from statistics import mean

from .common import ROOT, log, now_pkt
from .record import MODEL, SWING, _read, _right

FAMILIES = [  # (calls.json key, short label for the card, plain name)
    ("calls", "Blue-chip AI", "Research Lab AI views on the top blue chips"),
    ("calls_scan_ai", "Scan AI views", "AI views on the daily scan stocks"),
    ("calls_scan", "Scan flags", "Daily scan flags"),
    ("underdog", "Underdogs", "Underdog triggers (good results, up 3%, near book value)"),
]


def _dir(view: str | None, rel: float) -> float | None:
    """Result in the direction of the call."""
    return rel if view == "Outperform" else -rel if view == "Underperform" else None


def _sum(items: list[tuple[str | None, float]]) -> dict | None:
    """items = [(view, stock minus KSE-100 %)] -> n, right %, avg in the call's direction."""
    if not items:
        return None
    hits = [x for x in (_right(v, r) for v, r in items) if x is not None]
    dirs = [x for x in (_dir(v, r) for v, r in items) if x is not None]
    return {"n": len(items), "right": sum(hits) / len(hits) * 100 if hits else None,
            "avg": mean(dirs) if dirs else None, "hits": sum(hits), "judged": len(hits), "nd": len(dirs)}


def _family(rows: list[dict], month: str, default_view: str = "Outperform") -> dict:
    v = lambda r: r.get("view") or default_view  # noqa: E731
    return {"calls": len(rows),
            "month_made": sum(1 for r in rows if str(r.get("date", "")).startswith(month)),
            "month": _sum([(v(r), r["r5"]) for r in rows if str(r.get("date", "")).startswith(month)
                           and r.get("r5") is not None]),
            "all": _sum([(v(r), r["r5"]) for r in rows if r.get("r5") is not None]),
            "all20": _sum([(v(r), r["r20"]) for r in rows if r.get("r20") is not None]), "h": 5}


def _swing(st: dict, month: str) -> dict | None:
    from .swing import SPECS
    log_ = st.get("log") or []
    if not log_:
        return None
    items, mitems = [], []
    for e in log_:
        if e.get("status") != "closed" or e.get("edge") is None:
            continue
        risk = (SPECS.get(e["sig"]) or {}).get("kind") == "risk" or e.get("kind") == "risk"
        it = ("Underperform" if risk else "Outperform", e["edge"] * 100)
        items.append(it)
        if str(e.get("date", "")).startswith(month):
            mitems.append(it)
    return {"calls": len(log_), "open": sum(1 for e in log_ if e.get("status") == "open"),
            "all": _sum(items), "month": _sum(mitems), "month_made": sum(1 for e in log_
                                                                           if str(e.get("date", "")).startswith(month))}


def _models(st: dict) -> list[dict]:
    out = []
    for style, p in (st or {}).items():
        h = (p or {}).get("hist") if isinstance(p, dict) else None
        if not h or len(h) < 2:
            continue
        first, last = h[0], h[-1]
        port = (last[1] / (first[1] / 0.996) - 1) * 100
        kse0 = p.get("kse0") or first[3]
        kse = (last[3] / kse0 - 1) * 100 if last[3] and kse0 else None
        out.append({"style": style, "start": p.get("start"), "sessions": len(h) - 1, "port": port, "kse": kse})
    return out


def collect(month: str, lab: dict | None = None, swing: dict | None = None, model: dict | None = None,
            levels: tuple[int, dict] | None = None) -> dict:
    """Everything the card needs for calls made in `month` ('YYYY-MM') and since the start."""
    from .lab import LOG_PATH, LEVEL_RISK
    lab = lab if lab is not None else _read(LOG_PATH)
    fam = {k: _family(lab.get(k) or [], month) for k, _, _ in FAMILIES}
    sw_st = swing if swing is not None else _read(SWING)
    sw = _swing(sw_st, month)
    cv = _swing({"log": [e for e in (sw_st or {}).get("conviction") or [] if e.get("grade") == "A"]}, month)
    if levels is None:
        try:
            from .lab import _index, level_stats
            levels = level_stats(_index())
        except Exception as e:  # noqa: BLE001
            log.warning("scorecard: level alerts not scored (%s)", type(e).__name__)
            levels = (0, {})
    n_lv, lv = levels
    lv_items = [("Underperform" if ev in LEVEL_RISK else "Outperform", rel) for ev, xs in lv.items() for _, rel in xs]
    lv_month = [("Underperform" if ev in LEVEL_RISK else "Outperform", rel) for ev, xs in lv.items()
                for d_, rel in xs if str(d_).startswith(month)]
    # the simple yardsticks on the blue-chip dates (does the AI beat them?)
    yard = {}
    calls = lab.get("calls") or []
    h = fam["calls"]["h"]
    for who in ("scs", "momentum"):
        hits = [x for x in (_right((r.get("base") or {}).get(who), r[f"r{h}"]) for r in calls
                            if r.get(f"r{h}") is not None) if x is not None]
        if hits:
            yard[who] = (sum(hits) / len(hits) * 100, len(hits))
    first = min([str(r["date"]) for k, _, _ in FAMILIES for r in lab.get(k) or [] if r.get("date")] or [""])
    return {"month": month, "fam": fam, "swing": sw, "conviction": cv, "levels": {"n": n_lv, "all": _sum(lv_items),
                                                                "month": _sum(lv_month)},
            "models": _models(model if model is not None else _read(MODEL)), "yard": yard, "first": first}


def _month_name(month: str) -> str:
    return datetime.strptime(month + "-01", "%Y-%m-%d").strftime("%B %Y")


def _pct(x: float | None, sign: bool = True) -> str:
    if x is None:
        return "-"
    return "0.0%" if round(x, 1) == 0 else (f"{x:+.1f}%" if sign else f"{x:.0f}%")


def _totals(c: dict) -> tuple[dict | None, dict | None]:
    """All families together: (last month, since the start)."""
    def add(parts):
        parts = [p for p in parts if p]
        if not parts:
            return None
        n = sum(p["n"] for p in parts)
        judged = sum(p["judged"] for p in parts)
        avg_parts = [(p["avg"], p["nd"]) for p in parts if p["avg"] is not None]
        return {"n": n, "right": sum(p["hits"] for p in parts) / judged * 100 if judged else None,
                "avg": sum(a * w for a, w in avg_parts) / sum(w for _, w in avg_parts) if avg_parts else None}
    fams = list(c["fam"].values()) + [c["swing"] or {}, c.get("conviction") or {}, c["levels"]]
    return add([f.get("month") for f in fams]), add([f.get("all") for f in fams])


def _line(f: dict, h: int | None = None) -> str:
    """'November: 60 made, 52% right after 5 sessions (avg +0.4%). Since the start: ...'"""
    def part(lab, x):
        return f"{lab} {x['n']}" + (f" ({x['right']:.0f}% right)" if x["right"] is not None else "")
    bits = []
    m, a, a20 = f.get("month"), f.get("all"), f.get("all20")
    if m:
        bits.append(part("last month", m))
    elif f.get("month_made"):
        bits.append(f"last month {f['month_made']} made, not yet scored")
    if a and (not m or a["n"] != m["n"]):
        bits.append(part("since start", a))
    if a20:
        bits.append(part("after 20 sessions", a20))
    return ", ".join(bits) or "no calls scored yet"


def build(cfg: dict, c: dict) -> tuple[dict, str]:
    """(card spec for cards.alert_card, caption / WhatsApp text)."""
    mname = _month_name(c["month"])
    mt, at = _totals(c)
    rows = []
    for k, short, _ in FAMILIES:
        f = c["fam"][k]
        if not f["calls"]:
            continue
        a = f["all"]
        rows.append((short, _line(f, f["h"]), _pct(a["avg"]) if a and a["avg"] is not None else "-",
                     (a["avg"] if a and a["avg"] is not None else None)))
    if c["levels"]["n"]:
        a = c["levels"]["all"]
        rows.append(("Level alerts", _line(c["levels"], 5), _pct(a["avg"]) if a else "-", a["avg"] if a else None))
    if c["swing"]:
        a = c["swing"]["all"]
        rows.append(("Swing ideas", "closed: " + _line(c["swing"]) + (f", {c['swing']['open']} still open" if c["swing"]["open"] else "")
                     + "; after costs, vs similar stocks", _pct(a["avg"]) if a else "-", a["avg"] if a else None))
    if c.get("conviction"):
        a = c["conviction"]["all"]
        rows.append(("Conviction", "A calls closed: " + _line(c["conviction"])
                     + (f", {c['conviction']['open']} still open" if c["conviction"]["open"] else "")
                     + "; 60 sessions, after costs, vs similar stocks", _pct(a["avg"]) if a else "-", a["avg"] if a else None))
    for m in c["models"]:
        diff = m["port"] - m["kse"] if m["kse"] is not None else None
        short = m["style"] if len(m["style"]) <= 12 else m["style"].split()[-1].capitalize()
        rows.append((short, f"{m['style']} model portfolio since {_short_date(m['start'] or '')} ({m['sessions']} session{'s' if m['sessions'] != 1 else ''}): "
                     f"{_pct(m['port'])} after costs, KSE-100 {_pct(m['kse'])}", _pct(diff), diff))
    if c["yard"]:
        rows.append(("Yardsticks", "same dates, blue chips: " + ", ".join(
            f"{'SCS signal' if w == 'scs' else '1-month momentum'} {r:.0f}% right of {n}" for w, (r, n) in c["yard"].items()),
            "", None))
    stats = []
    if at:
        stats.append(("Calls scored", f"{at['n']:,}", None, "since " + _short_date(c["first"]) if c["first"] else ""))
        stats.append(("Right", _pct(at["right"], False) if at["right"] is not None else "-",
                      None if at["right"] is None else (1 if at["right"] >= 50 else -1),
                      f"last month {mt['right']:.0f}%" if mt and mt["right"] is not None else "of calls scored"))
        stats.append(("Avg per call", _pct(at["avg"]), None if at["avg"] is None else (1 if at["avg"] > 0 else -1),
                      "vs KSE-100, call's direction"))
    why = ("Every call is counted, the good and the bad. Right = a buy-side call beat the KSE-100, a warning lagged "
           "it, a neutral view stayed within 2%. Before costs, except swing ideas. Calls began "
           f"{_short_date(c['first']) or 'in November 2026'}: judge after about 3 months, not a few weeks. "
           "Past results do not promise future ones. Information only, not investment advice.")
    spec = {"theme": "markets", "kicker": "Our record", "title": f"How our calls did: {mname}",
            "stats": stats, "rows_title": "5 sessions after each call, vs KSE-100",
            "rows": rows, "why": why, "why_title": "How to read this",
            "source": "Pakistan Investors research log; prices from PSX and scstrade"}
    lines = [f"<b>How our calls did: {mname}</b>", ""]
    if at:
        lines.append(f"Since {_short_date(c['first'])}: {at['n']:,} calls scored 5 sessions after the call, "
                     + (f"{at['right']:.0f}% right, " if at["right"] is not None else "")
                     + f"average {_pct(at['avg'])} per call against the KSE-100.")
    if mt and (not at or mt["n"] != at["n"]):
        lines.append(f"Calls made in {mname}: {mt['n']} scored"
                     + (f", {mt['right']:.0f}% right" if mt["right"] is not None else "")
                     + (f", average {_pct(mt['avg'])}." if mt["avg"] is not None else "."))
    best = [r for r in rows if r[3] is not None and r[0] not in ("Yardsticks",)]
    if best:
        b = max(best, key=lambda r: r[3])
        w = min(best, key=lambda r: r[3])
        lines.append(f"Best: {b[0]} ({b[2]}). Weakest: {w[0]} ({w[2]}).")
    lines += ["", "Every call is counted, good and bad. Small sample so far: judge after about 3 months.",
              "Information only, not investment advice."]
    return spec, "\n".join(lines)


def _short_date(d: str) -> str:
    try:
        return datetime.strptime(d[:10], "%Y-%m-%d").strftime("%d %b %Y").lstrip("0")
    except ValueError:
        return ""


def prev_month(day: str | date) -> str:
    d = datetime.strptime(str(day)[:10], "%Y-%m-%d").date() if not isinstance(day, date) else day
    return (d.replace(day=1) - timedelta(days=1)).strftime("%Y-%m")


def post(cfg: dict, sender, month: str, preview: bool = False, lab: dict | None = None) -> bool:
    """Build and send the card (channel, or bot chat when preview). True when something was sent."""
    from .cards import alert_card
    from .style import to_whatsapp
    c = collect(month, lab=lab)
    if not any(f["calls"] for f in c["fam"].values()) and not c["swing"] and not c["models"]:
        log.info("scorecard %s: no calls logged, nothing to show", month)
        return False
    spec, text = build(cfg, c)
    png = alert_card(cfg, spec, now_pkt())
    print(text.replace("<b>", "").replace("</b>", ""))  # plain copy in the run log (public research)
    if preview:
        sender.send_admin_photo(png, "[Preview, not posted] " + text, name="scorecard")
        return True
    ok = sender.send_photo(png, text, name="scorecard")
    if sender.admin and cfg.get("brand", {}).get("whatsapp_copy", "important") != "off":
        sender.send_admin_plain("WhatsApp-ready copy (long-press, copy, paste):\n\n" + to_whatsapp(text, cfg))
    log.info("scorecard %s posted to the channel: %s", month, ok)
    return ok


def monthly(cfg: dict, st: dict, sender, session: str) -> None:
    """Called by lab.run after the scoring: once per month, last month's card on the channel."""
    mon = session[:7]
    if st.get("scorecard") == mon or not (cfg.get("lab", {}).get("scorecard", True)):
        return
    last = prev_month(session)
    if not any(str(r.get("date", "")).startswith(last) for k, _, _ in FAMILIES for r in st.get(k) or []):
        st["scorecard"] = mon  # nothing made last month (start-up): wait for next month
        return
    if post(cfg, sender, last, lab=st):
        st["scorecard"] = mon


def run(cfg: dict, dry: bool = False, preview: bool = False, month: str = "") -> None:
    """Manual: `lab --scorecard [--preview] [--month YYYY-MM]`. A channel post also sets the month flag."""
    from .lab import _load, _save
    from .telegram import Sender
    st = _load()
    month = month or prev_month(now_pkt().strftime("%Y-%m-%d"))
    sent = post(cfg, Sender(dry), month, preview=preview, lab=st)
    if sent and not preview and not dry:
        st["scorecard"] = now_pkt().strftime("%Y-%m")
        _save(st)
