"""Long-term checks: Warren Buffett's quality rules set for Pakistan, the yearly Buffett 10 list and its paper record,
and a weekly check of the owner's saved holdings (plan of 14 Dec 2026, Umer: "use Buffett's methods if they work on
PSX"; "make sure we make money").

THE RULES (each one point; banks, insurers and other financials are exempt from the debt, cash and cover rules):
  1 steady high returns   5-year average ROE >= 15% and its worst year >= 12% (the required return is ~17.85%)
  2 little debt           interest-bearing debt <= 0.5x equity
  3 steady profits        no loss in 5 years and profit up in at least 3 of the 5
  4 profits are cash      operating cash flow >= 0.8x profit after tax
  5 interest covered      operating profit (EBIT) >= 5x finance cost
  PRICE: owner-earnings yield = (operating cash flow - capital spending) / market value; banks: earnings yield.

TESTED (research/five_year, 1,139 company cases: bought every December 2010-2021, held 5 years, Karachi Stocks
statements point in time, liquid Rs 2m+ a day):
  4-5 rules AND the cheaper half by price: x2.68 on average vs x2.08 for the market (size-weighted), ahead in 12 of
  12 starting years; 4-5 rules at any price x2.51, 12 of 12, 22% of cases lost money; cheap stocks failing the rules
  ("a fair company at a wonderful price") ahead in only 5 of 12. Limits: companies that went bust are missing from the
  data (flatters every list), the 5-year windows overlap (2-3 truly separate tests), the market's starting P/E
  differs (about 5 in 2021, 7.6 now).

Statements: distress.statements (state/lab/fin, Karachi Stocks, refreshed weekly, cached in the Lab cache).
"""
from __future__ import annotations

import json
import time
from datetime import datetime

from .common import ROOT, esc, log, now_pkt

PATH = ROOT / "state" / "lab" / "buffett.json"
FINANCIAL = ("bank", "insurance", "modaraba", "leasing", "invest", "mutual")
TESTED = ("Tested on PSX (company cases bought each December 2010-2021, held 5 years): companies passing 4-5 of these "
          "rules AND in the cheaper half by price made x2.68 on average vs x2.08 for the market, ahead in 12 of 12 "
          "years; cheap companies failing them were ahead in only 5 of 12.")
LIMITS = ("Companies that went bust are missing from the data, which flatters every list; the 5-year windows overlap, "
          "so there are only 2-3 truly separate tests. Expect less than the test.")
RULE_NAMES = {"roe": "steady high returns", "debt": "little debt", "steady": "steady profits",
              "cash": "profits are cash", "cover": "interest covered"}


def _num(x):
    try:
        v = float(x)
        return None if v != v else v
    except (TypeError, ValueError):
        return None


def is_financial(sector: str | None) -> bool:
    s = (sector or "").lower()
    return any(w in s for w in FINANCIAL)


def features(f: dict, price: float | None, shares_now: float | None = None, fin: bool = False) -> dict | None:
    """The five rules and the price measure from yearly statements (newest year first, as Karachi Stocks gives them).
    shares_now (count) replaces the statement's share count when a bonus or split happened since (> 5% apart)."""
    if not f or not f.get("years") or not price:
        return None

    def v(k, i):
        a = f.get(k) or []
        return _num(a[i]) if i < len(a) else None
    n = min(len(f["years"]), 6)
    pat = [v("PAT", i) for i in range(n)]
    eq = [v("Shareholder Equity", i) for i in range(n)]
    if pat[0] is None or eq[0] is None:
        return None
    roe = [p / e for p, e in zip(pat[:5], eq[:5]) if p is not None and e and e > 0]
    if len(roe) < 4:
        return None
    sh = v("Number of Shares", 0)
    if not sh or sh <= 0:
        return None
    sh_now = shares_now if shares_now and abs(shares_now / sh - 1) > 0.05 else sh
    mcap = price * sh_now
    ibd = (v("Interest Bearing Long Term Liability", 0) or 0) + (v("Interest Bearing Short Term Liability", 0) or 0)
    ocf, capex, ebit, fc = v("Operating Cash Flow", 0), v("Captial Expenditure", 0), v("EBIT", 0), v("Financial Charges", 0)
    dps = v("Annual Dividend per Share", 0)
    pats5 = [p for p in pat[:5] if p is not None]
    ups = [1 for a, b in zip(pat[:5], pat[1:6]) if a is not None and b is not None and a > b]
    x = {"year": f["years"][0], "roe5": sum(roe) / len(roe), "roe5min": min(roe), "roe": roe[0],
         "de": ibd / eq[0] if eq[0] > 0 else None,
         "loss_yrs5": sum(1 for p in pats5 if p < 0), "pat_up5": len(ups),
         "ocf_pat": (ocf / pat[0]) if ocf is not None and pat[0] > 0 else None,
         "cover": (ebit / fc) if fc and fc > 0 and ebit is not None else 50.0,
         "mcap": mcap, "ey": pat[0] / mcap,
         "oey": ((ocf - abs(capex or 0)) / mcap) if ocf is not None else None,
         "dy": (dps or 0) * sh / mcap, "pe": mcap / pat[0] if pat[0] > 0 else None, "fin": fin}
    g3 = pat[3] if len(pat) > 3 else None
    x["g3"] = (pat[0] / g3) ** (1 / 3) - 1 if g3 and g3 > 0 and pat[0] > 0 else None
    r = {"roe": x["roe5"] >= 0.15 and x["roe5min"] >= 0.12,
         "debt": fin or (x["de"] is not None and x["de"] <= 0.5),
         "steady": x["loss_yrs5"] == 0 and x["pat_up5"] >= 3,
         "cash": fin or (x["ocf_pat"] is not None and x["ocf_pat"] >= 0.8),
         "cover": fin or x["cover"] >= 5}
    x["rules"], x["checks"] = r, sum(r.values())
    x["val"] = x["ey"] if fin else x["oey"]
    return x


def verdict(x: dict | None, median_val: float | None = None) -> str:
    if not x:
        return "no long statements"
    q = x["checks"] >= 4
    cheap = None if median_val is None or x.get("val") is None else x["val"] >= median_val
    if q and cheap:
        return "Quality at a fair price (the tested group)"
    if q and cheap is False:
        return "Quality, but in the dearer half"
    if q:
        return "Quality company"
    if x["checks"] <= 2:
        return "Fails the quality rules"
    return "Mixed quality"


def lines(x: dict | None, median_val: float | None = None) -> list[str]:
    """Plain lines for cards and the AI facts."""
    if not x:
        return []
    r = x["rules"]
    failed = [RULE_NAMES[k] for k in r if not r[k]]
    out = [f"Buffett checks (FY{x['year']} statements): {x['checks']} of 5 passed, {verdict(x, median_val)}."]
    bits = [f"ROE 5-year average {x['roe5'] * 100:.0f}%, worst year {x['roe5min'] * 100:.0f}%"]
    if not x["fin"]:
        if x["de"] is not None:
            bits.append(f"debt {x['de']:.2f}x equity")
        if x["ocf_pat"] is not None:
            bits.append(f"cash {x['ocf_pat']:.1f}x profit")
        bits.append(f"interest cover {x['cover']:.0f}x" if x["cover"] < 50 else "interest cover 50x or more")
    bits.append(f"profit up {x['pat_up5']} of 5 years" + (f", {x['loss_yrs5']} loss years" if x["loss_yrs5"] else ""))
    out.append("; ".join(bits) + ".")
    if failed:
        out.append("Failed: " + ", ".join(failed) + ".")
    if x.get("val") is not None:
        lab = "earnings yield" if x["fin"] else "owner-earnings yield (cash flow minus capital spending, vs market value)"
        med = f"; today's median {median_val * 100:.1f}%" if median_val is not None else ""
        out.append(f"Price: {lab} {x['val'] * 100:.1f}%{med}.")
    return out


def load() -> dict:
    try:
        return json.loads(PATH.read_text(encoding="utf-8")) if PATH.exists() else {}
    except (OSError, ValueError):
        return {}


def save(st: dict) -> None:
    PATH.parent.mkdir(parents=True, exist_ok=True)
    PATH.write_text(json.dumps(st, separators=(",", ":")), encoding="utf-8")


def median_val() -> float | None:
    v = (load().get("universe") or {}).get("median_val")
    return float(v) if v is not None else None


def for_stock(sym: str, price: float | None, sector: str | None = None, shares_now: float | None = None,
              refresh: bool = True) -> dict | None:
    """One stock now (cached statements, fetched when missing or a week old)."""
    from . import distress
    try:
        f = distress.statements(sym, refresh=refresh)
    except Exception:  # noqa: BLE001
        log.exception("longterm: statements %s", sym)
        return None
    x = features(f or {}, price, shares_now, is_financial(sector))
    if x:
        x["sym"] = sym
    return x


# ---------------------------------------------------------------- the yearly Buffett 10 (December)
def pick(rows: list[dict], n: int = 10, sector_cap: int = 2, fin_cap: int = 3) -> list[dict]:
    """The tested group = 4-5 rules AND the cheaper half by the price measure (median of all liquid stocks today),
    a sane dividend (<= 25%: one-offs). Within it, quality first (5 rules before 4, then the steadiest worst-year
    ROE), at most `sector_cap` a sector and `fin_cap` financials, so no single cycle dominates."""
    vals = sorted(x["val"] for x in rows if x.get("val") is not None)
    if not vals:
        return []
    med = vals[len(vals) // 2]
    ok = [x for x in rows if x["checks"] >= 4 and x.get("val") is not None and x["val"] >= med and x["dy"] <= 0.25]
    ok.sort(key=lambda x: (-x["checks"], -x["roe5min"]))
    out, sec, nfin = [], {}, 0
    for x in ok:
        s = x.get("sector") or "?"
        if sec.get(s, 0) >= sector_cap or (x["fin"] and nfin >= fin_cap):
            continue
        out.append(x)
        sec[s] = sec.get(s, 0) + 1
        nfin += x["fin"]
        if len(out) >= n:
            break
    return out


def screen(r: dict, budget_s: float = 300, min_adtv: float = 2e6) -> list[dict]:
    """Every liquid stock of the radar: statements (cached; new fetches within the time budget) and the rules."""
    from . import distress
    snaps = r.get("snaps") or {}
    rows = [x for x in r.get("rows") or [] if (x.get("adtv") or 0) >= min_adtv and (x.get("close") or x.get("price"))]
    t0, out = time.time(), []
    for x in sorted(rows, key=lambda x: -(x.get("adtv") or 0)):
        s = x["sym"]
        f = distress.statements(s, refresh=time.time() - t0 < budget_s)
        nos = _num(((snaps.get(s) or {}).get("values") or {}).get("nos"))
        y = features(f or {}, x.get("close") or x.get("price"), nos * 1e6 if nos else None, is_financial(x.get("sector")))
        if not y:
            continue
        if y["pe"] is not None and y["pe"] > 500 or y["dy"] > 0.6:
            continue  # unit slips, as in the study
        y.update(sym=s, sector=x.get("sector"), name=x.get("name"), price=x.get("close") or x.get("price"),
                 adtv=x.get("adtv"))
        out.append(y)
    log.info("longterm: %d liquid stocks with statements", len(out))
    return out


def yearly(cfg: dict, r: dict, session: str, force: bool = False) -> tuple[bytes | None, str] | None:
    """December (from the 15th), once a year, or on force: the Buffett 10 + the universe median of the price measure.
    Returns (card, text) to send, or None. Every list is kept and followed (record_line)."""
    conf = cfg.get("longterm") or {}
    if not conf.get("enabled", True):
        return None
    st = load()
    d = datetime.strptime(session, "%Y-%m-%d").date()
    due = force or (d.month == 12 and d.day >= 15 and st.get("year") != d.year)
    if not due and d.weekday() != 4 and (st.get("universe") or {}).get("date"):
        return None  # the price median is refreshed on Fridays; the list is made once a year
    rows = screen(r, float(conf.get("budget_s", 300)))
    vals = sorted(x["val"] for x in rows if x.get("val") is not None)
    if vals:
        st["universe"] = {"date": session, "n": len(rows), "median_val": vals[len(vals) // 2]}
    if not due or len(rows) < 60:
        save(st)
        if due:
            log.warning("longterm: only %d stocks with statements, list not made", len(rows))
        return None
    top = pick(rows, int(conf.get("n", 10)))
    if len(top) < 8:
        save(st)
        log.warning("longterm: only %d stocks qualify, list not made", len(top))
        return None
    lists = st.setdefault("lists", [])
    lists.append({"date": session, "kse": _kse_close(session),
                  "list": [{"sym": x["sym"], "price": round(x["price"], 2), "checks": x["checks"],
                            "val": round(x["val"], 4), "dy": round(x["dy"], 4), "roe5": round(x["roe5"], 4),
                            "sector": x.get("sector")} for x in top]})
    st["year"] = d.year
    save(st)
    text = list_text(top, session, st)
    try:
        card = list_card(cfg, top, session, st)
    except Exception:  # noqa: BLE001
        log.exception("longterm: list card failed")
        card = None
    return card, text


def _kse_close(session: str) -> float | None:
    try:
        from .sources import scs
        rows = scs.index_history(days=10)
        for x in sorted(rows, key=lambda x: x["date"], reverse=True):
            if f"{x['date']:%Y-%m-%d}" <= session:
                return float(x["kse_index_close"])
    except Exception:  # noqa: BLE001
        log.exception("longterm: KSE-100 close")
    return None


def list_text(top: list[dict], session: str, st: dict) -> str:
    med = (st.get("universe") or {}).get("median_val")
    out = [f"<b>Buffett 10 · {session[:4]}</b> (once a year; private research, model list)",
           esc("Liquid PSX companies passing 4-5 of 5 quality rules and in the cheaper half by owner-earnings yield "
               "(banks: earnings yield" + (f"; today's median {med * 100:.1f}%" if med else "") + "), steadiest first, "
               "at most 2 per sector."), ""]
    for i, x in enumerate(top, 1):
        out.append(esc(f"{i}. {x['sym']} ({(x.get('sector') or '')[:22].strip().title()}): {x['checks']}/5 rules, price yield "
                       f"{x['val'] * 100:.1f}%, ROE {x['roe5'] * 100:.0f}% (worst {x['roe5min'] * 100:.0f}%), dividend "
                       f"{x['dy'] * 100:.1f}%" + (f", P/E {x['pe']:.1f}" if x.get("pe") else "")))
    out += ["", esc("How to hold it: equal amounts, bought in 2-3 steps; reinvest the dividends; review next December "
                    "and replace a company only if it fails 2 or more rules. Not a trading list."),
            esc(TESTED), esc(LIMITS)]
    rec = record_line(st)
    if rec:
        out.append(esc(rec))
    out.append("<i>Model list for research. For information only, not investment advice.</i>")
    return "\n".join(out)


def list_card(cfg: dict, top: list[dict], session: str, st: dict) -> bytes:
    from .cards import alert_card
    rows = [(x["sym"], f"{x['checks']}/5 rules · ROE {x['roe5'] * 100:.0f}% · div {x['dy'] * 100:.1f}%",
             f"{x['val'] * 100:.1f}%", None) for x in top]
    med = (st.get("universe") or {}).get("median_val")
    spec = {"theme": "psx", "kicker": "Model list · long term", "title": f"Buffett 10 for {session[:4]}: quality companies at a fair price",
            "stats": [("Companies", str(len(top)), None, "equal amounts"),
                      ("Average price yield", f"{sum(x['val'] for x in top) / len(top) * 100:.1f}%", None,
                       f"median stock {med * 100:.1f}%" if med else "cash flow vs value"),
                      ("Average dividend", f"{sum(x['dy'] for x in top) / len(top) * 100:.1f}%", None, "before tax")],
            "rows_title": "The list (rules passed · 5-year ROE · dividend | price yield)", "rows": rows,
            "why": TESTED + " Review once a year; replace a company only if it fails 2+ rules.",
            "source": "Karachi Stocks (Business Recorder) statements, scstrade prices; own screen"}
    return alert_card(cfg, spec, now_pkt())


def record_line(st: dict | None = None) -> str:
    """Each list's equal-weight price return since it was made vs the KSE-100 (dividends not counted: about 7-9%
    a year more for these names)."""
    st = st if st is not None else load()
    lists = st.get("lists") or []
    if not lists:
        return ""
    try:
        from .sources import scs
        out = []
        last = {}
        rows = scs.index_history(days=5)
        kse_now = float(sorted(rows, key=lambda x: x["date"])[-1]["kse_index_close"]) if rows else None
        for L in lists[-3:]:
            for x in L["list"]:
                if x["sym"] not in last:
                    last[x["sym"]] = _last_close(x["sym"])
            rets = [last[x["sym"]] / x["price"] - 1 for x in L["list"] if last.get(x["sym"])]
            if len(rets) < len(L["list"]) * 0.7:
                continue
            k = f" vs KSE-100 {kse_now / L['kse'] - 1:+.1%}" if kse_now and L.get("kse") else ""
            out.append(f"list of {L['date']}: {sum(rets) / len(rets):+.1%} (price only){k}")
        return ("Buffett 10 record: " + "; ".join(out) + ".") if out else ""
    except Exception:  # noqa: BLE001
        log.exception("longterm: record")
        return ""


def _last_close(sym: str) -> float | None:
    try:
        import pandas as pd
        p = ROOT / "state" / "prices.csv.gz"
        if not p.exists():
            return None
        global _PX
        if "_PX" not in globals():
            _PX = pd.read_csv(p, usecols=["date", "sym", "c"])
        g = _PX[_PX["sym"] == sym]
        if g.empty:
            return None
        return float(g.sort_values("date")["c"].iloc[-1])
    except Exception:  # noqa: BLE001
        return None


# ---------------------------------------------------------------- weekly check of the saved holdings
class _masked:
    """The holdings' symbols replaced by *** in every log line while they are checked (Actions logs are public)."""

    def __init__(self, pf_mod, syms):
        import logging
        self.mask, self.handlers = pf_mod._Mask(syms), logging.getLogger().handlers

    def __enter__(self):
        for h in self.handlers:
            h.addFilter(self.mask)
        return self

    def __exit__(self, *a):
        for h in self.handlers:
            h.removeFilter(self.mask)
        return False


def holdings_flags(sym: str, x: dict | None, pred: dict | None, last_res: str | None, chart: dict | None) -> list[str]:
    """Tested warning signs for one holding. 2 or more = review it."""
    fl = []
    if x and x["checks"] <= 2:
        fl.append(f"fails {5 - x['checks']} of 5 quality rules")
    if pred and pred.get("decile") is not None and pred["decile"] <= 2:
        fl.append(f"prediction model's bottom group (tenth {pred['decile']}: beat the market 36-40% of the time)")
    if last_res in ("big_down", "to_loss"):
        fl.append("weak last result (" + ("turned to a loss" if last_res == "to_loss" else "profit down sharply") + ")")
    if chart and bool(chart.get("stage4")):
        fl.append("stage 4 downtrend (tested -1.1% vs similar stocks over 3 months)")
    return fl


def holdings_check(cfg: dict, session: str, force: bool = False) -> str | None:
    """Fridays (or force): every saved /portfolio holding through the tested checks. Text for the bot chat, or None."""
    conf = cfg.get("longterm") or {}
    if not conf.get("holdings_watch", True):
        return None
    if not force and datetime.strptime(session, "%Y-%m-%d").weekday() != 4 and now_pkt().weekday() != 4:
        return None
    from . import pf
    if not pf.SAVED.exists():
        return None
    try:
        from .pf import holdings as ph
        hold = ph.parse(pf.decrypt(pf.SAVED.read_text(encoding="utf-8")))[0]
    except Exception:  # noqa: BLE001
        log.warning("longterm: saved holdings could not be read")
        return None
    syms = sorted({h["sym"] for h in hold if h.get("sym") and h["sym"] != "CASH"})
    if not syms:
        return None
    from . import predict, scan, ta
    uni = raw = df = None
    st = load()
    prev = st.get("hold_flags") or {}
    rows, review = [], []
    with _masked(pf, syms):
        try:
            df, res, _sec, _gap = predict.load()
            uni, raw = predict.table(df, res)
        except Exception:  # noqa: BLE001
            log.exception("longterm: prediction data")
            df = None
        for s in syms:
            px = None
            if df is not None:
                g = df[df["sym"] == s]
                px = float(g.sort_values("date")["c"].iloc[-1]) if not g.empty else None
            if px is None:
                px = _last_close(s)
            if px is None:
                try:
                    from .sources import scs_deep
                    px = _num(((scs_deep.snapshot(s) or {}).get("values") or {}).get("price"))
                except Exception:  # noqa: BLE001
                    px = None
            x = for_stock(s, px)
            pred = predict.score_one(s, uni, raw) if uni is not None else None
            lr = (scan._last_result(s, session) or {}).get("cls")
            chart = None
            if df is not None:
                try:
                    g = ta.features(df[df["sym"] == s].copy())
                    chart = g.sort_values("date").iloc[-1].to_dict() if len(g) else None
                except Exception:  # noqa: BLE001
                    chart = None
            fl = holdings_flags(s, x, pred, lr, chart)
            line = (f"{s}: " + (f"{x['checks']}/5 quality rules" if x else "no statements")
                    + (f", model tenth {pred['decile']}" if pred and pred.get("decile") else ""))
            if len(fl) >= 2:
                review.append((s, fl))
            rows.append(line + (f" | {'; '.join(fl)}" if fl else ""))
    st["hold_flags"] = {s: fl for s, fl in review}
    save(st)
    new = [s for s, _ in review if s not in prev]
    out = [f"<b>Holdings check · {session}</b> (weekly, private)"]
    if review:
        out.append("<b>Review these</b> (2 or more tested warning signs):")
        out += [esc(f"{s}: {'; '.join(fl)}" + (" (new this week)" if s in new else "")) for s, fl in review]
    else:
        out.append("No holding shows 2 or more tested warning signs.")
    out += ["", "<b>All holdings</b>"] + [esc(r_) for r_ in rows]
    out.append("<i>Warning signs: fails 3+ quality rules, the model's bottom group, a weak last result, a stage 4 "
               "downtrend. One sign alone is not a reason to sell. Not investment advice.</i>")
    return "\n".join(out)
