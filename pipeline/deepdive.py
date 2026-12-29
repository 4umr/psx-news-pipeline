"""Deeper company research for the Stock of the Day note (Dec 2026, Umer: "industry grade research, include
everything we need to know about a company before investing; it is fine if the report gets large").

Adds, from data that can be checked:
- multi-year statements from the annual report (six-year summary or the two years of the statements), with the
  profit and revenue CROSS-CHECKED against the figures the company filed with PSX (standalone); a table that does
  not agree is not shown;
- ratios per year: margins, return on equity / assets, debt, current ratio, interest cover, cash from operations
  against profit, free cash flow, payout; growth per year over the period;
- dividend record in rupees (dividend % x face value) with payout;
- sector peers (scstrade snapshots: P/E, P/B, ROE, dividend yield, 12-month return);
- P/E against the stock's own 5-year usual and the sector;
- a checklist of facts before investing, each marked OK / Watch / Flag by plain analyst rules of thumb
  (thresholds below; NOT tested on PSX data and never a rating or a call).
"""
from __future__ import annotations

import re

from .common import log

ITEMS = ["Revenue", "Gross profit", "Operating profit", "Finance cost", "Profit before tax", "Profit after tax",
         "Total assets", "Total equity", "Total borrowings", "Current assets", "Current liabilities",
         "Cash from operations", "Capital expenditure", "Dividends paid"]
_ALIAS = [("revenue", "Revenue"), ("net sales", "Revenue"), ("sales", "Revenue"), ("turnover", "Revenue"),
          ("total income", "Revenue"), ("gross profit", "Gross profit"), ("operating profit", "Operating profit"),
          ("profit from operations", "Operating profit"), ("finance cost", "Finance cost"),
          ("profit before tax", "Profit before tax"), ("profit before taxation", "Profit before tax"),
          ("profit after tax", "Profit after tax"), ("profit after taxation", "Profit after tax"),
          ("net profit", "Profit after tax"), ("profit for the year", "Profit after tax"),
          ("total assets", "Total assets"), ("total equity", "Total equity"), ("shareholders' equity", "Total equity"),
          ("shareholders equity", "Total equity"), ("total borrowings", "Total borrowings"),
          ("borrowings", "Total borrowings"), ("current assets", "Current assets"),
          ("current liabilities", "Current liabilities"), ("cash from operations", "Cash from operations"),
          ("cash generated from operations", "Cash from operations"),
          ("net cash generated from operating", "Cash from operations"),
          ("net cash from operating", "Cash from operations"), ("operating activities", "Cash from operations"),
          ("capital expenditure", "Capital expenditure"), ("fixed capital expenditure", "Capital expenditure"),
          ("dividends paid", "Dividends paid"), ("dividend paid", "Dividends paid")]
FINANCIAL = ("BANK", "INSURANCE", "MODARABA", "LEASING", "INV. BANKS", "INVESTMENT", "SECURITIES", "MUTUAL")


def canon(item: str) -> str | None:
    low = (item or "").lower().strip()
    for k in ITEMS:
        if low == k.lower():
            return k
    return next((v for k, v in _ALIAS if low.startswith(k)), None)


def unit_mult(u: str) -> float | None:
    """'Rs in million' -> 1e6, "(Rupees '000)" / 'Rs in thousand' -> 1e3, 'Rs in billion' -> 1e9; unclear -> None."""
    low = (u or "").lower()
    if "billion" in low or re.search(r"\bbn\b", low):
        return 1e9
    if "million" in low or re.search(r"\bmn\b", low):
        return 1e6
    if "thousand" in low or "000" in low:
        return 1e3
    if re.search(r"\brupees\b|\brs\b", low) and not re.search(r"\d", low):
        return 1.0
    return None


def num(v) -> float | None:
    """'(1,234.5)' -> -1234.5; '1,234' -> 1234; '-' / '' / 'n/a' -> None."""
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip().replace(",", "").replace("Rs.", "").replace("Rs", "").strip()
    neg = s.startswith("(") and s.endswith(")") or s.startswith("-")
    m = re.search(r"\d+(?:\.\d+)?", s)
    if not m:
        return None
    x = float(m.group(0))
    return -x if neg else x


def _year(y) -> str:
    m = re.findall(r"(?:19|20)\d{2}", str(y))
    return m[-1] if m else ""


def fin_table(rp: dict | None, prof: dict | None) -> dict | None:
    """Parsed multi-year statements in rupees: {years, rows {item: [values]}, basis, unit, check, p}.
    None if missing, unclear units, or the figures fail the checks (logged)."""
    f = (rp or {}).get("financials") or {}
    mult = unit_mult(f.get("unit", ""))
    years = [_year(y) for y in f.get("years") or []]
    if not f or not mult or len(years) < 2 or not all(years) or len(set(years)) != len(years):
        return None
    rows: dict[str, list] = {}
    for r in f.get("rows") or []:
        item = canon(r.get("item", ""))
        vals = r.get("values") or []
        if not item or item in rows or len(vals) != len(years):
            continue
        xs = [num(v) for v in vals]
        if sum(x is not None for x in xs) < 2:
            continue
        rows[item] = [x * mult if x is not None else None for x in xs]
    if years != sorted(years):  # oldest first
        order = sorted(range(len(years)), key=lambda i: years[i])
        years = [years[i] for i in order]
        rows = {k: [v[i] for i in order] for k, v in rows.items()}
    for k in ("Finance cost", "Capital expenditure", "Dividends paid"):  # shown as outflows: keep the size
        if k in rows:
            rows[k] = [abs(x) if x is not None else None for x in rows[k]]
    if "Profit after tax" not in rows:
        return None

    def pair(a, b):
        return [(x, y) for x, y in zip(rows.get(a) or [], rows.get(b) or []) if x is not None and y is not None]
    problems = []
    if any(e > t * 1.001 for e, t in pair("Total equity", "Total assets") if t > 0):
        problems.append("equity above total assets")
    if any(g > r * 1.001 for g, r in pair("Gross profit", "Revenue") if r > 0):
        problems.append("gross profit above revenue")
    if any(c > t * 1.001 for c, t in pair("Current assets", "Total assets") if t > 0):
        problems.append("current assets above total assets")
    # cross-check with the PSX filing (standalone, Rs thousands)
    ann = (prof or {}).get("annual") or {}
    checked, off = 0, []
    for i, y in enumerate(years):
        a = ann.get(y) or {}
        for item, key in (("Profit after tax", "Profit after Taxation"), ("Revenue", "Sales")):
            ours, psx = (rows.get(item) or [None] * len(years))[i], a.get(key)
            if ours is None or psx is None or not psx:
                continue
            psx_rs = psx * 1000
            if abs(ours - psx_rs) <= abs(psx_rs) * 0.03 + 1e6:
                checked += 1
            else:
                off.append(f"{item} {y}: {ours / 1e9:,.2f} bn vs PSX {psx_rs / 1e9:,.2f} bn")
    basis = (f.get("basis") or "").lower()
    group = "consolidat" in basis
    if off and not group:
        problems.append("does not match PSX: " + "; ".join(off[:2]))
    if problems:
        log.warning("annual report financials not shown: %s", "; ".join(problems))
        return None
    return {"years": years, "rows": rows, "unit": f.get("unit", ""), "group": group and bool(off),
            "basis": "group (consolidated)" if group else "standalone", "checked": checked,
            "p": int(f.get("p") or 0) if str(f.get("p") or "0").isdigit() else 0}


KHI_MAP = (("Revenue", ("Sales",)), ("Gross profit", ("Gross Profit",)), ("Operating profit", ("EBIT",)),
           ("Finance cost", ("Financial Charges",)), ("Profit before tax", ("EBT",)), ("Profit after tax", ("PAT",)),
           ("Total assets", ("Total Assets",)), ("Total equity", ("Shareholder Equity",)),
           ("Total borrowings", ("Interest Bearing Long Term Liability", "Interest Bearing Short Term Liability")),
           ("Current assets", ("Current Assets",)), ("Current liabilities", ("Total Current Liabilities",)),
           ("Cash from operations", ("Operating Cash Flow",)), ("Capital expenditure", ("Captial Expenditure",)),
           ("Dividends paid", ("Cash Dividend",)))


def fin_from_khi(kf: dict, prof: dict | None, years: int = 8) -> dict | None:
    """The same table as fin_table, built from Karachi Stocks' yearly statements (company figures, Rs) when the
    annual report gave none or failed its check. Same checks: equity <= assets, gross <= revenue, current <= total
    assets, and profit / sales within 3% of the company's own filings with PSX; disagreement = not shown."""
    if not kf or not kf.get("years"):
        return None
    idx = [i for i, y in enumerate(kf["years"]) if y not in (kf.get("bad_years") or [])][:years]
    if len(idx) < 2:
        return None
    ys = [kf["years"][i] for i in idx]
    rows: dict[str, list] = {}
    for item, keys in KHI_MAP:
        cols = [kf.get(k) for k in keys]
        if not all(cols):
            continue
        vals = []
        for i in idx:
            xs = [c[i] for c in cols]
            vals.append(None if any(x is None for x in xs) else sum(xs))
        if sum(v is not None for v in vals) >= 2:
            rows[item] = vals
    if "Profit after tax" not in rows:
        return None
    order = sorted(range(len(ys)), key=lambda i: ys[i])
    ys = [ys[i] for i in order]
    rows = {k: [v[i] for i in order] for k, v in rows.items()}
    for k in ("Finance cost", "Capital expenditure", "Dividends paid"):
        if k in rows:
            rows[k] = [abs(x) if x is not None else None for x in rows[k]]

    def pair(a, b):
        return [(x, y) for x, y in zip(rows.get(a) or [], rows.get(b) or []) if x is not None and y is not None]
    problems = []
    if any(e > t * 1.001 for e, t in pair("Total equity", "Total assets") if t > 0):
        problems.append("equity above total assets")
    if any(g > r * 1.001 for g, r in pair("Gross profit", "Revenue") if r > 0):
        problems.append("gross profit above revenue")
    if any(c > t * 1.001 for c, t in pair("Current assets", "Total assets") if t > 0):
        problems.append("current assets above total assets")
    ann = (prof or {}).get("annual") or {}
    checked, off = 0, []
    for i, y in enumerate(ys):
        a = ann.get(y) or {}
        for item, key in (("Profit after tax", "Profit after Taxation"), ("Revenue", "Sales")):
            ours, psx = (rows.get(item) or [None] * len(ys))[i], a.get(key)
            if ours is None or not psx:
                continue
            if abs(ours - psx * 1000) <= abs(psx * 1000) * 0.03 + 1e6:
                checked += 1
            else:
                off.append(f"{item} {y}: {ours / 1e9:,.2f} bn vs PSX {psx * 1000 / 1e9:,.2f} bn")
    if off:
        problems.append("does not match PSX: " + "; ".join(off[:2]))
    if problems:
        log.warning("Karachi Stocks financials not shown: %s", "; ".join(problems))
        return None
    return {"years": ys, "rows": rows, "unit": "Rs", "group": False, "basis": "standalone", "checked": checked, "p": 0,
            "src": "khi"}


def _div(a, b):
    return a / b if a is not None and b not in (None, 0) else None


def ratios(fin: dict) -> dict[str, list]:
    """Per year (same order as fin['years']); None where a figure is missing. Fractions, not %."""
    r, n = fin["rows"], len(fin["years"])
    g = lambda k: r.get(k) or [None] * n  # noqa: E731
    rev, gp, op, fc, pat = g("Revenue"), g("Gross profit"), g("Operating profit"), g("Finance cost"), g("Profit after tax")
    ta, eq, debt, ca, cl = g("Total assets"), g("Total equity"), g("Total borrowings"), g("Current assets"), g("Current liabilities")
    ocf, capex, dp = g("Cash from operations"), g("Capital expenditure"), g("Dividends paid")
    out = {
        "Gross margin": [_div(a, b) for a, b in zip(gp, rev)],
        "Operating margin": [_div(a, b) for a, b in zip(op, rev)],
        "Net margin": [_div(a, b) for a, b in zip(pat, rev)],
        "Return on equity": [_div(a, b) if b and b > 0 else None for a, b in zip(pat, eq)],
        "Return on assets": [_div(a, b) for a, b in zip(pat, ta)],
        "Debt to equity": [_div(a, b) if b and b > 0 else None for a, b in zip(debt, eq)],
        "Current ratio": [_div(a, b) for a, b in zip(ca, cl)],
        "Interest cover": [_div(a, b) if b and b > 0 else None for a, b in zip(op, fc)],
        "Cash from operations / profit": [_div(a, b) if b and b > 0 else None for a, b in zip(ocf, pat)],
        "Free cash flow (Rs bn)": [(a - b) / 1e9 if a is not None and b is not None else None for a, b in zip(ocf, capex)],
        "Payout (dividends paid / profit)": [_div(a, b) if b and b > 0 else None for a, b in zip(dp, pat)],
    }
    return {k: v for k, v in out.items() if sum(x is not None for x in v) >= 1}


def cagr(vals: list, years: list[str]) -> float | None:
    """Yearly growth from the first to the last value (both positive)."""
    pts = [(int(y), v) for y, v in zip(years, vals) if v is not None]
    if len(pts) < 2:
        return None
    (y0, a), (y1, b) = pts[0], pts[-1]
    if a <= 0 or b <= 0 or y1 <= y0:
        return None
    return (b / a) ** (1 / (y1 - y0)) - 1


def jumps(fin: dict | None) -> list[tuple[str, float, float | None]]:
    """Years where equity rose 60%+ in one year (a merger, acquisition or new shares: more than profits can add):
    [(year, equity change, sales change)]."""
    if not fin:
        return []
    eq, rev, ys = fin["rows"].get("Total equity") or [], fin["rows"].get("Revenue") or [], fin["years"]
    out = []
    for i in range(1, len(eq)):
        a, b = eq[i - 1], eq[i]
        if a and b and a > 0 and b / a - 1 >= 0.6:
            r = rev[i] / rev[i - 1] - 1 if len(rev) > i and rev[i] and rev[i - 1] and rev[i - 1] > 0 else None
            out.append((ys[i], b / a - 1, r))
    return out


def jump_note(fin: dict | None) -> str:
    j = jumps(fin)
    if not j:
        return ""
    y, e, r = j[-1]
    return (f"In {_fy(y)} equity rose {e * 100:.0f}%" + (f" and sales {r * 100:+.0f}%" if r is not None else "")
            + " in one year: usually a merger, an acquisition or new shares, so growth over the period is not all "
              "from the same business.")


def dividends(d: dict) -> list[dict]:
    """Dividend record by year: % of face value, rupees per share, EPS and payout (PSX figures)."""
    fv = (d.get("profile") or {}).get("face_value")
    ann = (d.get("profile") or {}).get("annual") or {}
    out = []
    for y, pct in d.get("divs") or []:
        dps = pct / 100 * fv if fv else None
        eps = (ann.get(str(y)) or {}).get("EPS")
        out.append({"year": y, "pct": pct, "dps": dps, "eps": eps,
                    "partial": bool(ann) and str(y) not in ann and y > max((int(k) for k in ann if k.isdigit()), default=9999),
                    "payout": dps / eps if dps is not None and eps and eps > 0 else None})
    return out


def peers(sym: str, sector: str, sectors: dict[str, str], mcaps: dict[str, float], n: int = 5) -> list[dict]:
    """The company and its largest listed sector peers, each from its scstrade snapshot."""
    from .sources import scs_deep
    key = (sector or "").strip().upper()
    same = [s for s, sec in sectors.items() if (sec or "").strip().upper() == key and s != sym and mcaps.get(s)]
    same = sorted(same, key=lambda s: -mcaps[s])[:n]
    out = []
    for s in [sym] + same:
        try:
            snap = scs_deep.snapshot(s)
        except Exception:  # noqa: BLE001
            snap = None
        if not snap:
            continue
        v = snap.get("values") or {}
        out.append({"sym": s, "name": snap.get("name", s), "mcap": mcaps.get(s), "pe": v.get("pe"), "pb": v.get("pbv"),
                    "roe": v.get("roe"), "dy": v.get("dy"), "r12": v.get("12mperf"), "npm": v.get("npm"),
                    "self": s == sym, "values": v if s == sym else None})
    return out if len(out) >= 2 or (out and out[0]["self"]) else []


def _mark(x, ok, watch, higher=True):
    if x is None:
        return None
    if higher:
        return "OK" if x >= ok else "Watch" if x >= watch else "Flag"
    return "OK" if x <= ok else "Watch" if x <= watch else "Flag"


def checklist(d: dict) -> list[tuple[str, str, str]]:
    """(topic, finding, mark) with mark OK / Watch / Flag / Info. Facts first; the mark is a plain rule of thumb."""
    out: list[tuple[str, str, str]] = []
    prof = d.get("profile") or {}
    fin = d.get("fin")
    rat = ratios(fin) if fin else {}
    fv = (d.get("ta") or {}).get("fv") or {}
    financial = any(k in (d.get("sector") or "").upper() for k in FINANCIAL) or fv.get("financial")
    ann = prof.get("annual") or {}
    ys = sorted(ann)
    pat = [(y, ann[y].get("Profit after Taxation")) for y in ys if ann[y].get("Profit after Taxation") is not None]
    if pat:
        loss = [y for y, x in pat if x < 0]
        mk = "OK" if not loss else ("Flag" if len(loss) >= 2 or loss[-1] == pat[-1][0] else "Watch")
        out.append(("Profit record", f"Profit in {len(pat) - len(loss)} of the last {len(pat)} years"
                    + (f" (loss in {', '.join(_fy(y) for y in loss)})" if loss else ""), mk))
    # growth: annual report table when it has more years, else the PSX years
    src_y, rev, prf = (fin["years"], fin["rows"].get("Revenue"), fin["rows"].get("Profit after tax")) if fin and len(fin["years"]) > len(ys) \
        else (ys, [ann[y].get("Sales") or ann[y].get("Total Income") for y in ys], [ann[y].get("Profit after Taxation") for y in ys])
    gr, gp = cagr(rev or [], src_y), cagr(prf or [], src_y)
    if gr is not None or gp is not None:
        span = f"{_fy(src_y[0])}-{_fy(src_y[-1])}"
        txt = ", ".join(x for x in (f"sales {gr * 100:+.0f}% a year" if gr is not None else "",
                                    f"profit {gp * 100:+.0f}% a year" if gp is not None else "") if x)
        jn = [j for j in jumps(fin) if str(j[0]) in {str(x) for x in src_y[1:]}]
        if jn:
            txt += f"; includes a jump in {_fy(jn[-1][0])} (equity {jn[-1][1] * 100:+.0f}% in one year: merger, acquisition or new shares)"
        out.append(("Growth", f"{txt} ({span})", "Info" if jn else _mark(gp if gp is not None else gr, 0.0, -0.05) or "Info"))
    roe = (rat.get("Return on equity") or [None])[-1]
    snapv = next((p_["values"] for p_ in d.get("peers") or [] if p_.get("self")), None) or {}
    if roe is None and snapv.get("roe") is not None:
        roe = snapv["roe"] / 100
    coe = fv.get("coe")
    if roe is not None:
        if coe:
            out.append(("Return on equity", f"{roe * 100:.1f}% against a required return of {coe * 100:.1f}% "
                        "(what shareholders could expect elsewhere for the risk)",
                        "OK" if roe >= coe else "Watch" if roe >= coe - 0.05 else "Flag"))
        else:
            out.append(("Return on equity", f"{roe * 100:.1f}%", "Info"))
    ocf = (fin or {}).get("rows", {}).get("Cash from operations")
    pat_r = (fin or {}).get("rows", {}).get("Profit after tax")
    if ocf and pat_r:
        pairs = [(a, b) for a, b in zip(ocf[-3:], pat_r[-3:]) if a is not None and b is not None]
        so, sp = sum(a for a, _ in pairs), sum(b for _, b in pairs)
        if pairs and sp > 0:
            c = so / sp
            out.append(("Cash backing of profit", f"Cash from operations was {c * 100:.0f}% of profit over the last "
                        f"{len(pairs)} years", "OK" if c >= 0.8 else "Watch" if c >= 0.5 else "Flag"))
    if not financial:
        de = (rat.get("Debt to equity") or [None])[-1]  # borrowings only (scstrade's ratio counts all liabilities)
        if de is not None:
            out.append(("Debt", f"Borrowings are {de:.2f}x equity", _mark(de, 0.5, 1.5, higher=False)))
        ic = (rat.get("Interest cover") or [None])[-1]
        if ic is not None:
            out.append(("Interest cover", f"Operating profit covers finance cost {ic:.1f} times", _mark(ic, 4, 1.5)))
        cr = (rat.get("Current ratio") or [None])[-1]
        if cr is None and snapv.get("cr") is not None:
            cr = snapv["cr"]
        if cr is not None:
            out.append(("Short-term liquidity", f"Current assets are {cr:.2f}x current liabilities", _mark(cr, 1.2, 1.0)))
    dv = dividends(d)
    if len(dv) >= 3:
        paid = sum(1 for x in dv if x["pct"] > 0)
        last = dv[-1]
        txt = f"Paid in {paid} of the last {len(dv)} years"
        if last.get("dps"):
            txt += f"; {last['year']}{' so far' if last.get('partial') else ''}: Rs {last['dps']:,.2f} a share"
            if last.get("payout"):
                txt += f" ({last['payout'] * 100:.0f}% of EPS)"
        out.append(("Dividends", txt, "OK" if paid >= len(dv) - 1 else "Watch" if paid else "Flag"))
    vh = d.get("val_hist") or {}
    pe = vh.get("now") or d.get("pe")
    if pe and (vh.get("usual") or vh.get("sector")):
        bits = [f"Trailing P/E {pe:.1f}" if vh.get("now") else f"P/E {pe:.1f}"]
        if vh.get("usual"):
            bits.append(f"its own 5-year usual {vh['usual']:.1f}")
        if vh.get("sector"):
            bits.append(f"sector median {vh['sector']:.1f}")
        out.append(("Valuation", ", ".join(bits), "Info"))
    if fv.get("right"):
        from . import rightprice
        out.append(("Fair value", rightprice.headline(fv["right"]), {"deep": "OK", "buy": "OK", "above": "Watch", "far": "Watch"}.get(fv["right"].get("zone"), "Info")))
    elif fv.get("fair"):
        txt = f"Model value {fv['fair']:,.2f} if returns stay ({fv['upside']:+.0f}% vs price)"
        if fv.get("fade") is not None:
            txt += f", {fv['fade']:,.2f} if returns fade ({fv['fade_upside']:+.0f}%)"
        out.append(("Fair value (model)", txt, "Info"))
    rp = d.get("report") or {}
    bg = rp.get("background") or {}
    op = ((bg.get("audit") or {}).get("text") or "").lower()
    if op:
        bad = re.search(r"\b(qualified|adverse|disclaimer)\b", op) and "unqualified" not in op and "unmodified" not in op
        gc = "going concern" in op and not re.search(r"no (material )?uncertaint", op)
        emph = "emphasis" in op and not re.search(r"\bno emphasis\b", op)
        out.append(("Auditor's opinion", clean_text((bg.get("audit") or {}).get("text")),
                    "Flag" if bad or gc else "Watch" if emph else "OK"))
    cont = bg.get("contingencies") or []
    if rp:
        out.append(("Claims and contingencies", f"{len(cont)} material item(s) listed in the report pages read"
                    if cont else "None found in the report pages read", "Watch" if cont else "Info"))
    sh = rp.get("shareholding") or {}
    names = [x for x in ((rp.get("parent") or {}).get("text"), ) if x]
    spons = sponsor_share(sh, names)
    if spons is None:
        m_ = re.search(r"(\d+(?:\.\d+)?)\s*%", ((bg.get("sponsors") or {}).get("text") or ""))
        spons = float(m_.group(1)) if m_ and 0 < float(m_.group(1)) <= 100 else None
    if spons is not None:
        out.append(("Sponsor / group holding", f"{spons:.1f}% held by the sponsor, parent or associated companies",
                    "Info"))
    ff = prof.get("free_float_pct")
    if ff:
        out.append(("Free float", f"{ff:.1f}% of shares are available to trade", _mark(ff, 20, 10)))
    if d.get("adtv"):
        a = d["adtv"]
        out.append(("Trading liquidity", f"Rs {a / 1e6:,.0f} m traded a day (20-day average)",
                    "OK" if a >= 10e6 else "Watch" if a >= 2e6 else "Flag"))
    ch = (d.get("ta") or {}).get("chart") or {}
    if ch.get("stage"):
        txt = str(ch["stage"])
        if ch.get("sma200") and ch.get("price"):
            txt += f"; price {(ch['price'] / ch['sma200'] - 1) * 100:+.0f}% vs its 200-day average"
        out.append(("Price trend", txt, "OK" if ch.get("stage2") else "Flag" if ch.get("stage4") else "Info"))
    out.append(("PSX defaulter list", "On the defaulter list" if d.get("defaulter") else "Not on the list",
                "Flag" if d.get("defaulter") else "OK"))
    probs = (d.get("ta") or {}).get("problems") or []
    if probs:
        out.append(("Data checks", "; ".join(str(p_) for p_ in probs[:2]), "Watch"))
    return [(t, f, m or "Info") for t, f, m in out]


def sponsor_share(sh: dict, names: list[str] | None = None) -> float | None:
    """Sum of the sponsor-type categories in the pattern of shareholding (associated companies, parent,
    sponsors, related parties, or the parent named in the report); None if none can be read."""
    tot, seen = 0.0, False
    keys = [n.lower().strip() for n in names or [] if len((n or "").strip()) >= 6]
    for r in sh.get("rows") or []:
        cat = (r.get("category") or "").lower()
        if re.search(r"associated compan|sponsor|parent|holding compan|related part", cat)                 or any(k in cat or cat in k for k in keys if len(cat) >= 6):
            x = num(r.get("percent"))
            if x is not None and 0 <= x <= 100:
                tot += x
                seen = True
    return tot if seen and tot <= 100 else None


def clean_text(s) -> str:
    from .cards import clean
    return clean(s or "")


def _fy(y) -> str:
    return f"FY{str(y)[-2:]}" if y else ""
