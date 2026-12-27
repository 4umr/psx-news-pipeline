"""Full research report on any stock, on request (/report SYM in the bot chat).

The report is the Stock of the Day research note (key data, checklist, financials, analysis, valuation and peers,
technical page, story, deals, news, ownership, business) with one page in front: "The short version". That page
and the Telegram text say in plain words what the numbers add up to, so a reader can stop there:

- the call: the Lab setup label (only tested signals vote: results, value for mid / small caps, the chart as a
  results filter, warnings), held at "Wait" when serious company news is out in the last 7 days;
- what is good and what to watch (from the filed figures, dividend record, balance sheet, chart, news,
  similar past cases);
- what would change the view (next results and the figure to beat, the 200-day average, the chart zone);
- a price range 12 months out = profit a share x the stock's own P/E range (simple arithmetic, not a forecast).

Every sentence is built from a template and the stored numbers: no AI writes any of it.
Sent to the owner's bot chat only.
"""
from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timedelta

import numpy as np

from .common import esc, now_pkt

log = logging.getLogger(__name__)

CALLS = {  # setup label -> (short call, what it means, colour key)
    "BUY SIDE": ("Buy side", "Several tested signs line up in its favour.", "up"),
    "LEANING BUY": ("Leaning buy", "More tested signs for it than against, but not enough for a full yes.", "up"),
    "MIXED, WAIT": ("Wait", "No tested buy or sell sign at today's price.", "wait"),
    "LEANING SELL": ("Leaning sell", "More tested warning signs than good ones.", "down"),
    "SELL SIDE": ("Avoid for now", "Several tested warning signs at once.", "down"),
}
_MON = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}


# ---------------------------------------------------------------- small helpers
def _num(x: float) -> str:
    return f"{x:,.0f}" if abs(x) >= 1000 else f"{x:,.2f}" if abs(x) < 10 else f"{x:,.1f}"


def _rs(x: float) -> str:
    return f"Rs {_num(x)}"


def _bn(thousands) -> str:  # PSX profile figures are in Rs thousands
    rs = thousands * 1000
    return f"Rs {rs / 1e9:,.1f} bn" if abs(rs) >= 1e9 else f"Rs {rs / 1e6:,.0f} m"


def _pc(x: float) -> str:
    return f"{abs(x) * 100:.0f}%"


def _qkey(label: str):
    m = re.match(r"Q(\d)\s+(\d{4})", label or "")
    return (int(m.group(2)), int(m.group(1))) if m else None


def _event_date(events: list[str], today: datetime):
    """First board meeting date in the events list ('Board meeting on Wed 30 Dec 2026')."""
    for e in events or []:
        m = re.search(r"Board meeting on \w{3} (\d{1,2}) (\w{3}) (\d{4})", e)
        if m and m.group(2).lower() in _MON:
            dt = datetime(int(m.group(3)), _MON[m.group(2).lower()], int(m.group(1)))
            if dt.date() >= today.date():
                return dt
    return None


# ---------------------------------------------------------------- facts
def quarter_change(d: dict):
    """Latest quarter's profit after tax vs the same quarter a year earlier (PSX company figures)."""
    q = (d.get("profile") or {}).get("quarterly") or {}
    keys = sorted((k for k in q if _qkey(k)), key=_qkey)
    if not keys:
        return None
    last = keys[-1]
    yy, n = _qkey(last)
    prev = q.get(f"Q{n} {yy - 1}")
    a, b = (q[last] or {}).get("Profit after Taxation"), (prev or {}).get("Profit after Taxation")
    if a is None or b is None or b <= 0 or a <= 0:
        return {"label": last, "now": a, "before": b, "chg": None}
    return {"label": last, "now": a, "before": b, "chg": a / b - 1}


def year_change(d: dict, key="Profit after Taxation"):
    ann = (d.get("profile") or {}).get("annual") or {}
    ys = sorted(ann)
    if len(ys) < 2:
        return None
    a, b = ann[ys[-1]].get(key), ann[ys[-2]].get(key)
    if a is None or b is None or a <= 0 or b <= 0:
        return None
    return {"year": ys[-1], "now": a, "before": b, "chg": a / b - 1}


def next_bar(d: dict):
    """The next result and last year's figure for the same period (what it has to beat)."""
    prof = d.get("profile") or {}
    q, ann = prof.get("quarterly") or {}, prof.get("annual") or {}
    keys = sorted((k for k in q if _qkey(k)), key=_qkey)
    if not keys:
        return None
    yy, n = _qkey(keys[-1])
    if n >= 3:
        last = ann.get(str(yy - 1)) or {}
        if last.get("Profit after Taxation") is not None:
            return {"what": f"full-year {yy} profit", "bar": last["Profit after Taxation"], "ref": str(yy - 1)}
        return None
    ref = q.get(f"Q{n + 1} {yy - 1}") or {}
    if ref.get("Profit after Taxation") is not None:
        return {"what": f"Q{n + 1} {yy} profit", "bar": ref["Profit after Taxation"], "ref": f"Q{n + 1} {yy - 1}"}
    return None


def pe_range(d: dict, pe_hist: list[float] | None = None):
    """(low, middle, high) P/E: the stock's own trailing P/E over the past year when known, else the past year's
    prices divided by today's profit a share."""
    eps = ((d.get("ta") or {}).get("fv") or {}).get("eps_used") or d.get("eps")
    # the LAST YEAR of daily P/E (was two years: a stock whose market re-rated, e.g. MEBL 4x -> 10x since 2024,
    # got a bear case of -58% from a P/E it has not seen in a year)
    vals = [x for x in (pe_hist or [])[-250:] if x and 0 < x < 200]
    if len(vals) >= 120:
        a = np.array(vals)
        return float(np.percentile(a, 10)), float(np.median(a)), float(np.percentile(a, 90)), "its own P/E range over the past year"
    ser = [v for _, v in d.get("series") or []]
    if not eps or eps <= 0 or len(ser) < 120:
        return None
    a = np.array(ser) / eps
    return float(np.percentile(a, 10)), float(np.median(a)), float(np.percentile(a, 90)), "the P/E range of the past year"


def scenarios(d: dict, pe_hist: list[float] | None = None):
    """Bear / base / bull price 12 months out = profit a share x P/E. None for loss makers."""
    fv = (d.get("ta") or {}).get("fv") or {}
    eps = fv.get("eps_used") or d.get("eps")
    price = d.get("price")
    rng = pe_range(d, pe_hist)
    if not eps or eps <= 0 or not price or not rng:
        return None
    lo, mid, hi, basis = rng
    g = fv.get("g") if fv.get("g") is not None else 0.0
    g = max(0.0, min(float(g), 0.08))
    gh = max(g, min(float(fv.get("g_hist") or g), 0.25))
    qc = quarter_change(d) or {}
    bear_g = -0.10 if (qc.get("chg") is not None and qc["chg"] < -0.10) else 0.0
    rows = [("Bear", eps * (1 + bear_g), lo, 0.25), ("Base", eps * (1 + g), mid, 0.5), ("Bull", eps * (1 + gh), hi, 0.25)]
    out = [{"case": c, "eps": e, "pe": p, "price": e * p, "chg": e * p / price - 1, "w": w} for c, e, p, w in rows]
    dps = None
    dr = d.get("divrec") or {}
    if (dr.get("cur") or {}).get("cash") and dr.get("face"):
        dps = dr["cur"]["cash"] / 100 * dr["face"]
    weighted = sum(r["price"] * r["w"] for r in out)
    ret = weighted / price - 1 + ((dps or 0) / price)
    return {"rows": out, "weighted": weighted, "ret": ret, "dps": dps, "coe": fv.get("coe"), "basis": basis,
            "bear_cut": bear_g < 0}


def news_flags(d: dict, today: datetime):
    """(serious negative company items in 7 days, best positive item, worst negative item)."""
    items = (d.get("news") or {}).get("items") or []
    cut = (today - timedelta(days=7)).strftime("%Y-%m-%d")
    serious = [x for x in items if x.get("scope") == "company" and x.get("effect") == "negative"
               and x.get("size") == "high" and str(x.get("date")) >= cut]
    pos = [x for x in items if x.get("effect") == "positive" and x.get("size") in ("high", "medium") and x.get("scope") != "peer"]
    neg = [x for x in items if x.get("effect") == "negative" and x.get("size") in ("high", "medium") and x.get("scope") != "peer"]
    return serious, (pos[0] if pos else None), (neg[0] if neg else None)


def _headline(x: dict) -> str:
    t = x["title"].rstrip(". ")
    t = t if len(t) <= 110 else t[:107].rsplit(" ", 1)[0] + "..."
    src = x.get("source") or ""
    return f"\"{t}\" ({src}{', not confirmed' if not x.get('trusted') else ''})"


# ---------------------------------------------------------------- the assessment
def assess(d: dict, pe_hist: list[float] | None = None, today: datetime | None = None) -> dict:
    today = today or now_pkt().replace(tzinfo=None)
    ta = d.get("ta") or {}
    setup, fv, ch = ta.get("setup") or {}, ta.get("fv") or {}, ta.get("chart") or {}
    price = d["price"]
    call, meaning, tone = CALLS.get(setup.get("label") or "", ("Wait", "Not enough data for a tested call.", "wait"))
    serious, pos, neg = news_flags(d, today)
    held = False
    if serious and tone == "up":
        call, meaning, tone, held = "Wait", "Tested signs lean its way, but serious company news came out this week.", "wait", True

    good, watch, change = [], [], []
    qc, yc, sc = quarter_change(d), year_change(d), year_change(d, "Sales")
    ann = (d.get("profile") or {}).get("annual") or {}
    profits = [v.get("Profit after Taxation") for _, v in sorted(ann.items()) if v.get("Profit after Taxation") is not None]
    losses = sum(1 for p in profits if p < 0)
    if profits and not losses:
        good.append(f"Made a profit in each of the last {len(profits)} years.")
    elif losses:
        watch.append(f"Made a loss in {losses} of the last {len(profits)} years.")
    if yc and yc["chg"] >= 0.10:
        good.append(f"Profit rose {_pc(yc['chg'])} in {yc['year']} to {_bn(yc['now'])}"
                    + (f", on sales up {_pc(sc['chg'])}." if sc and sc["chg"] > 0 else "."))
    elif yc and yc["chg"] <= -0.10:
        watch.append(f"Profit fell {_pc(yc['chg'])} in {yc['year']} to {_bn(yc['now'])}.")
    if qc and qc.get("chg") is not None:
        if qc["chg"] >= 0.10:
            good.append(f"Profit in {qc['label']} was up {_pc(qc['chg'])} on a year earlier ({_bn(qc['now'])}).")
        elif qc["chg"] <= -0.10:
            watch.append(f"Profit in {qc['label']} was down {_pc(qc['chg'])} on a year earlier ({_bn(qc['now'])} "
                         f"vs {_bn(qc['before'])}).")
    elif qc and qc.get("now") is not None and qc["now"] < 0:
        watch.append(f"Made a loss in {qc['label']} ({_bn(qc['now'])}).")
    # group (scstrade) vs company-only (PSX) figures telling different stories
    lt = d.get("latest") or {}
    if qc and qc.get("chg") is not None and lt.get("yoy_q") is not None and not lt.get("annual"):
        try:
            g_yoy = float(lt["yoy_q"])
            if (g_yoy > 0.10 and qc["chg"] < -0.05) or (g_yoy < -0.10 and qc["chg"] > 0.05):
                watch.append(f"Group and company-only figures disagree for the last quarter (group {'+' if g_yoy > 0 else '-'}"
                             f"{_pc(g_yoy)}, company only {'+' if qc['chg'] > 0 else '-'}{_pc(qc['chg'])}), "
                             "so treat the growth story with care.")
        except (TypeError, ValueError):
            pass
    dr = d.get("divrec") or {}
    face = dr.get("face") or (d.get("profile") or {}).get("face_value")
    cur, prev = dr.get("cur") or {}, dr.get("prev") or {}
    if dr.get("status") == "raised" and face and cur.get("cash") and prev.get("cash"):
        good.append(f"Dividend raised to Rs {cur['cash'] / 100 * face:,.2f} a share for {cur.get('label', '')} "
                    f"from Rs {prev['cash'] / 100 * face:,.2f}.")
    elif dr.get("status") in ("cut", "skipped", "none") and prev.get("cash"):
        watch.append("The dividend was cut or skipped last time.")
    if not fv.get("financial") and fv.get("liab_pct") is not None:
        if fv["liab_pct"] <= 35:
            good.append(f"Light balance sheet: liabilities are only {fv['liab_pct']:.0f}% of assets.")
        elif fv["liab_pct"] >= 70:
            watch.append(f"Heavy balance sheet: liabilities are {fv['liab_pct']:.0f}% of assets.")
    if pos:
        good.append("Good news in the flow: " + _headline(pos) + ".")
    if neg:
        watch.append("News to keep an eye on: " + _headline(neg) + ".")
    sma200 = ch.get("sma200")
    if ch.get("stage4"):
        watch.append("The chart is in a downtrend (stage 4). Stocks in this state have tended to lag.")
    elif ch.get("stage2"):
        good.append("The chart is in an uptrend (stage 2).")
    elif sma200 and price < sma200:
        watch.append(f"The price is below its 200-day average ({_rs(sma200)}), so the trend is not up yet.")
    up_stay, up_fade = fv.get("upside"), fv.get("fade_upside")
    if up_stay is not None and up_fade is not None:
        if up_stay < -30 and up_fade < -30:
            watch.append(f"Our value model puts it well below the price ({_rs(fv['fair'])} if returns hold). "
                         "The model is strict with fast growers; it means the price already counts on growth.")
        elif up_stay > 30 and up_fade > 30:
            good.append(f"Our value model puts it well above the price ({_rs(fv['fair'])} if returns hold, "
                        f"{_rs(fv['fade'])} if they fade).")
    bx = d.get("longterm")
    if bx:
        if bx["checks"] >= 4:
            good.append(f"Passes {bx['checks']} of 5 Buffett quality rules (steady returns, low debt, cash profits). "
                        "Companies like this beat the market over 5 years in 12 of 12 tested starting years.")
        elif bx["checks"] <= 2:
            watch.append(f"Passes only {bx['checks']} of 5 Buffett quality rules, so it is not a buy-and-hold kind of "
                         "company on our long-term test.")
    cases = (ta.get("analog") or {}).get("cases") or {}
    if cases.get("n") and abs(cases.get("avg") or 0) >= 1.5:
        line = (f"In {cases['n']:,} similar past cases, stocks {'beat' if cases['avg'] > 0 else 'lagged'} similar "
                f"stocks by {abs(cases['avg']):.1f}% on average over 3 months.")
        (good if cases["avg"] > 0 else watch).append(line)

    # what would change the view
    meet = _event_date(d.get("events"), today)
    bar = next_bar(d)
    if meet:
        change.append(f"Board meeting on {meet.day} {meet:%b}" + (f". Next results: {bar['what']} needs to beat "
                                                                   f"{_bn(bar['bar'])} ({bar['ref']})." if bar else "."))
    elif bar:
        change.append(f"Next results: {bar['what']} needs to beat {_bn(bar['bar'])} ({bar['ref']}).")
    if sma200 and price < sma200:
        change.append(f"A close above {_rs(sma200)} (the 200-day average) would turn the trend up.")
    z = setup.get("zone")
    if setup.get("side") == "buy" and z:
        if price and z[0] <= price <= z[1]:  # already inside: tested, a zone it closed in does no better
            change.append(f"The price closed inside the chart's buy zone (Rs {_num(z[0])}-{_num(z[1])}); a zone the "
                          f"stock already sits in did no better than the market in our test, so wait for a fresh dip. "
                          f"Below {_rs(setup['risk'])} the setup fails.")
        else:
            change.append(f"A dip to Rs {_num(z[0])}-{_num(z[1])} is the chart's buy zone; below {_rs(setup['risk'])} that setup fails.")
    elif setup.get("side") == "sell" and z:
        change.append(f"Rs {_num(z[0])}-{_num(z[1])} is the chart's sell zone; a close below {_rs(setup['s1'])} breaks support.")
    if serious:
        change.append("Clarity on " + _headline(serious[0]) + ".")

    scen = scenarios(d, pe_hist)
    # one sentence: what kind of company, at what kind of price
    if losses or (profits and profits[-1] <= 0):
        kind = "Profits have been patchy."
    elif qc and qc.get("chg") is not None and qc["chg"] <= -0.10:
        kind = "Profitable, but profit is slipping."
    elif yc and yc["chg"] >= 0.10 and not (qc and qc.get("chg") is not None and qc["chg"] < 0):
        kind = "A growing, profitable company."
    else:
        kind = "A steady, profitable company."
    if scen and scen.get("coe"):
        gap = scen["ret"] - scen["coe"]
        price_w = (" The price leaves some room." if gap >= 0.05 else " The price looks fair for what it earns."
                   if gap >= -0.05 else " The price looks full.")
    else:
        price_w = ""
    short = kind + price_w
    return {"call": call, "meaning": meaning, "tone": tone, "held": held, "short": short,
            "good": good[:5], "watch": watch[:5], "change": change[:4], "scen": scen, "setup_label": setup.get("label")}


# ---------------------------------------------------------------- the short text for Telegram / WhatsApp
def summary_text(d: dict, a: dict, html: bool = True) -> str:
    b = (lambda s: f"<b>{esc(s)}</b>") if html else (lambda s: s)
    e = esc if html else (lambda s: s)
    L = [b(f"{d['name']} ({d['sym']}) at Rs {d['price']:,.2f}: {a['call'].lower()}"),
         e(a["short"] + " " + a["meaning"]), ""]
    if a["good"]:
        L += [b("Good"), *[e("- " + x) for x in a["good"][:4]], ""]
    if a["watch"]:
        L += [b("Watch out"), *[e("- " + x) for x in a["watch"][:4]], ""]
    if a["change"]:
        L += [b("What would change it"), *[e("- " + x) for x in a["change"][:3]], ""]
    pr = d.get("pred")
    if pr:
        from . import sectorview
        sv, cal = pr["sector_view"], pr["p"]["cal"]
        sl = sectorview.lines(sv, 3)
        if sl:
            L += [b(f"Sector lens: {sv.get('name') or ''}"), *[e("- " + x) for x in sl], ""]
        L += [e(f"Odds from history: {pr['outlook'].lower()}. Stocks scoring like this beat the market {cal['beat3']:.0f}% "
                f"of the time over 3 months (average {cal['avg3']:+.1f}%)."), ""]
    sc = a.get("scen")
    if sc:
        r = {x["case"]: x for x in sc["rows"]}
        L.append(e(f"Likely range in 12 months: Rs {r['Bear']['price']:,.0f} to Rs {r['Bull']['price']:,.0f}, "
                   f"middle about Rs {r['Base']['price']:,.0f} (profit a share times {sc['basis']}; "
                   "arithmetic, not a forecast)."))
    L.append(e("Full report in the pages above. For information only, not investment advice."))
    return "\n".join(L)


# ---------------------------------------------------------------- the front page
def draw_page(p, d: dict, a: dict, price_day: datetime) -> None:
    from . import note as N
    y = N._title(p, d, price_day)
    full = N.W - 2 * N.M
    col = {"up": N.UP, "down": N.DOWN, "wait": N.GOLD}[a["tone"]]
    # call banner
    h = 136
    p.rect(N.M, y, full, h, N.LIGHT)
    p.rect(N.M, y, 10, h, col, z=2)
    p.text(N.M + 30, y + 30, "OUR READ", 8.5, N.MUTED, bold=True)
    p.text(N.M + 30, y + 88, a["call"].upper(), 22, col, bold=True)
    tx = N.M + 30 + max(N.text_w(a["call"].upper(), 22, True), 200) + 40
    yy = p.para(tx, y + 22, a["short"], N.M + full - tx - 20, size=11, bold=True, max_lines=2)
    p.para(tx, yy + 2, a["meaning"] + (" Held at Wait because of the news." if a["held"] else ""),
           N.M + full - tx - 20, size=9.5, color=N.MUTED, max_lines=3)
    y += h + 24
    half = (full - 30) / 2
    y1 = p.section(N.M, y, half, "What is good")
    y1, _ = p.bullets(N.M, y1, a["good"] or ["Nothing stands out on the plus side."], half, size=9.2, max_y=N.BOTTOM - 700)
    y2 = p.section(N.M + half + 30, y, half, "What to watch")
    y2, _ = p.bullets(N.M + half + 30, y2, a["watch"] or ["No red flags in the figures we track."], half, size=9.2,
                      max_y=N.BOTTOM - 700)
    y = max(y1, y2) + 12
    y = p.section(N.M, y, full, "What would change the view")
    y, _ = p.bullets(N.M, y, a["change"] or ["The next results are the next real test."], full, size=9.2, max_y=N.BOTTOM - 430)
    y += 10
    pr = d.get("pred")
    if pr:
        from . import sectorview
        sv = pr["sector_view"]
        y = p.section(N.M, y, full, f"Sector lens: {sv.get('name') or 'the market'}")
        items = (["What drives it: " + " ".join((sv.get("drivers") or [])[:2])] if sv.get("drivers") else []) \
            + sectorview.lines(sv, 4)
        y, _ = p.bullets(N.M, y, items[:5], full, size=8.8, max_y=N.BOTTOM - 340)
        cal = pr["p"]["cal"]
        line = (f"Odds from history: {pr['outlook']}. Stocks scoring like this beat the market {cal['beat3']:.0f}% of the time "
                f"over 3 months (average {cal['avg3']:+.1f}%, median {cal['med3']:+.1f}%), judged on results, trend, calmness, "
                "distance to the 52-week high and the stock's own calendar (tested on 2016-2026 years the model never saw).")
        y = p.para(N.M, y + 4, line, full, size=8.6, color=N.INK, max_y=N.BOTTOM - 300) + 10
    sc = a.get("scen")
    if sc:
        y = p.section(N.M, y, full, "Where the price could be in 12 months")
        rows, cols = [], []
        for r in sc["rows"]:
            rows.append([r["case"], f"{r['eps']:,.2f}", f"{r['pe']:.1f}x", f"{r['price']:,.0f}",
                         f"{'+' if r['chg'] >= 0 else '-'}{abs(r['chg']) * 100:.0f}%", f"{r['w'] * 100:.0f}%"])
            cols.append([None, None, None, None, N.UP if r["chg"] >= 0 else N.DOWN, None])
        y = p.table(N.M, y, [200, 220, 180, 200, 150, full - 950], rows,
                    header=["Case", "Profit a share (Rs)", "P/E", "Price (Rs)", "vs today", "Weight"], colors=cols)
        ret = sc["ret"]
        div = f" (Rs {sc['dps']:,.2f})" if sc.get("dps") else ""
        line = (f"Weighted together, with the last dividend{div}, that is about {'+' if ret >= 0 else '-'}"
                f"{abs(ret) * 100:.0f}% over 12 months"
                + (f", against the {sc['coe'] * 100:.1f}% a year a PSX share should earn for its risk." if sc.get("coe") else ".")
                + f" P/E taken from {sc['basis']}. Bear: profit {'10% lower' if sc.get('bear_cut') else 'flat'} at the low P/E;"
                " base: the model's growth at the middle P/E; bull: the past growth at the high P/E.")
        y = p.para(N.M, y + 2, line, full, size=8.6, color=N.INK, max_y=N.BOTTOM - 120)
    if N.BOTTOM - 110 - y > 200:
        y = p.section(N.M, y + 14, full, "Key numbers")
        fv = (d.get("ta") or {}).get("fv") or {}
        eps = fv.get("eps_used") or d.get("eps")
        rets = d.get("returns") or {}
        r1 = rets.get("1 year")
        kse = d.get("kse_1y")
        dps = (sc or {}).get("dps")
        left = [["Price", _rs(d["price"])],
                ["Trailing P/E", f"{d['price'] / eps:.1f}x" if eps and eps > 0 else "n/m (loss)"],
                ["Dividend yield", f"{dps / d['price'] * 100:.1f}%" if dps else "-"],
                ["12-month high / low", f"{_num(d['hi'])} / {_num(d['lo'])}" if d.get("hi") else "-"]]
        right = [["1-year return", (f"{r1 * 100:+.0f}%" if r1 is not None else "-")
                  + (f" (KSE-100 {kse * 100:+.0f}%)" if kse is not None else "")],
                 ["Value traded a day", f"Rs {d['adtv'] / 1e6:,.0f} m" if d.get("adtv") else "-"],
                 ["Model value: returns hold / fade", f"{_num(fv['fair'])} / {_num(fv['fade'])}" if fv.get("fair") and fv.get("fade") else "-"],
                 ["Book value a share", _rs(fv["nav"]) if fv.get("nav") else "-"]]
        half = (full - 30) / 2
        ya = p.table(N.M, y, [half * 0.55, half * 0.45], left, size=8.6)
        yb = p.table(N.M + half + 30, y, [half * 0.6, half * 0.4], right, size=8.6)
        y = max(ya, yb)
    note = ("How to read this page: the call counts only signals that beat similar PSX stocks in tests from 2010 to 2026 "
            "(results, value for small and mid caps, the chart as a filter on results, and warnings); everything else is "
            "information. The price range is arithmetic on the company's own figures, not a forecast. "
            "The rest of the report has every figure behind these lines.")
    p.para(N.M, max(y + 10, N.BOTTOM - 70), note, full, size=7.4, color=N.MUTED, lead=1.35, max_y=N.BOTTOM)


# ---------------------------------------------------------------- data + run
def build_data(sym: str, cfg: dict) -> tuple[dict, list[float]]:
    """The Stock of the Day data for one symbol (same steps as sotd.run) + its two-year P/E history."""
    from . import earnings, prices, research, sotd
    from .signals import features
    now = now_pkt()
    raw = prices.update_live(now)
    if raw.empty:
        raise RuntimeError("no price data")
    if sym not in set(raw["sym"]):
        raise RuntimeError(f"{sym} is not in the price list")
    meta = prices.meta(sorted(raw["sym"].unique()))
    df = features(prices.adjust(raw), meta)
    syms = sorted(df["sym"].unique())
    res = earnings.classify(earnings.load_all(syms))
    v = research.valuation(df, res)
    _, sectors = prices.universe()
    kse = prices.index_history(now.replace(tzinfo=None) - timedelta(days=400))
    st = sotd._load()
    try:
        kmi = set(sotd.members(st, "KMI30", set(syms)))
    except RuntimeError:
        kmi = set()
    d = sotd.collect(sym, cfg, df, v, res, kse, sectors, kmi=kmi)
    d["published"] = f"{now:%Y-%m-%d}"
    try:
        from .lab import note_analysis
        d["ta"] = note_analysis(sym, cfg)
    except Exception:  # noqa: BLE001
        log.exception("report: technical analysis for %s failed", sym)
        d["ta"] = {}
    try:  # odds from history (predict.py) + the sector lens (sectorview.py); no AI text in the report
        from . import predict
        kse_gap = float(kse.iloc[-1] / kse.tail(250).max() - 1) if len(kse) else None
        d["pred"] = predict.predict(cfg, sym, (df, res, sectors, kse_gap), ai=False)
    except Exception:  # noqa: BLE001
        log.exception("report: prediction / sector lens for %s failed", sym)
    try:  # Buffett quality rules (longterm.py)
        from . import longterm
        d["longterm"] = longterm.for_stock(sym, d.get("price"), d.get("sector"))
    except Exception:  # noqa: BLE001
        log.exception("report: quality rules for %s failed", sym)
    pe = v[v["sym"] == sym].sort_values("date")["pe"].tail(500).dropna().tolist()
    return d, pe


def run(cfg: dict, sym: str, dry: bool = False) -> None:
    from . import note
    from .telegram import Sender
    s = Sender(dry)
    sym = sym.strip().upper()
    try:
        d, pe = build_data(sym, cfg)
    except Exception as e:  # noqa: BLE001
        log.exception("report for %s failed", sym)
        s.send_admin(f"<b>Report {esc(sym)}</b>\nCould not be built: {esc(str(e))[:300]}")
        return
    a = assess(d, pe)
    d["deep"] = a
    pages, pdf = note.build(d)
    try:
        from pathlib import Path
        out = Path(__file__).resolve().parents[1] / "out" / "report"
        out.mkdir(parents=True, exist_ok=True)
        for old in out.glob(f"{sym}-*.png"):
            old.unlink()
        for i, pg in enumerate(pages, 1):
            (out / f"{sym}-{i}.png").write_bytes(pg)
        (out / f"{sym}.pdf").write_bytes(pdf)
        (out / f"{sym}.txt").write_text(summary_text(d, a, html=False), encoding="utf-8")
        (out / f"{sym}.json").write_text(json.dumps({k: v for k, v in a.items()}, default=str, indent=1), encoding="utf-8")
    except OSError:
        pass
    text = summary_text(d, a)
    from . import houseview
    if hv := houseview.line_for(sym):
        text += f"\n\n<b>{esc(hv)}</b>"
    first = f"<b>{esc(d['name'])} ({esc(sym)})</b>: full research report, {len(pages)} pages. Short version below."
    ok = True
    for i in range(0, len(pages), 10):
        ok = s.send_album(pages[i:i + 10], first if i == 0 else f"{esc(sym)} report, pages {i + 1}-{min(i + 10, len(pages))}",
                          name=f"report_{sym}_{i}", admin_only=True) and ok
    s.send_document(pdf, f"{sym} research report {d['published']}.pdf", f"<b>{esc(d['name'])} ({esc(sym)})</b>: research report (PDF)",
                    admin_only=True)
    s.send_admin(text)
    log.info("report %s: %d pages, %s", sym, len(pages), "sent" if ok else "send failed")
