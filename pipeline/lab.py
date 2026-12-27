"""Research Lab (experiment, private test chat only): one AI call per blue chip per trading day, from a
dossier that puts together everything we can see about the company, then scored against the market.

The question this answers honestly: does an AI that reads ALL the data beat simple rules?
  - the call: Outperform / Neutral / Underperform versus the KSE-100 over the next 20 sessions, confidence 1-5
  - scored automatically after 5 and 20 sessions (entry = next session's open, relative to the KSE-100)
  - compared on the same days with two baselines: SCS's own trading signal and plain 1-month momentum
Nothing here reaches the main channel. Results so far are printed on every card.

Dossier sources (past, present and expected):
  scstrade   snapshot (valuation, expected P/E / dividend / growth, profitability, debt, EPS by year and
             quarter, insiders, announcements), technical report, SCS trading signal + its 3-year record,
             SCS company reports, SCS analyst notes, sector flows (foreign investors, mutual funds),
             price and index history, results history, board meetings, ex-dates
  PSX        latest company filings
  news       Google News (14 days), broker research list (ksealert)
  macro      market context pack of the news pipeline (policy rate, CPI, rupee, reserves, oil, index trend)
"""
from __future__ import annotations

import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from urllib.parse import quote_plus

import numpy as np

from . import analysis, earnings, levels
from .common import ROOT, clean_ws, esc, log, now_pkt
from .sources import scs, scs_deep

LOG_PATH = ROOT / "state" / "lab" / "calls.json"
HORIZONS = (5, 20)
VIEWS = ("Outperform", "Neutral", "Underperform")

PROMPT = """You are the head of research at a Pakistani brokerage. Using ONLY the DOSSIER below (it contains every
fact we have: past, present and what is expected), decide how {sym} is likely to do RELATIVE TO THE KSE-100
INDEX over the next 20 trading sessions (about one month), starting from tomorrow's open.

Think like a professional: weigh valuation (now vs its own history, vs expectations), earnings momentum
(latest quarters vs a year ago), dated catalysts inside the next month (results, ex-dates, policy), price trend
and technical position, who is buying the sector (foreign investors, mutual funds), news flow, and the
market backdrop. Price moves already in the past month may already reflect known news. If the evidence is
mixed or weak, say Neutral: a wrong confident call is worse than an honest Neutral.

Return JSON with exactly these keys:
"view": "Outperform", "Neutral" or "Underperform" (relative to the KSE-100, next 20 sessions).
"confidence": 1 to 5 (5 = several independent strong reasons point the same way).
"prob": a whole number 0 to 100: your probability that {sym} beats the KSE-100 over the next 20 sessions (50 = no
edge either way). Use the full range when the evidence is one-sided, even if the view is Neutral.
"headline": one sentence with the call and the main reason, with numbers from the dossier.
"thesis": 3 short points supporting the call, each with a number from the dossier.
"risks": 2 short points that could make the call wrong.
"catalysts": up to 3 dated events in the next month from the dossier (e.g. "12 Nov: board meeting, 3Q results"); [] if none.
"valuation": one sentence on valuation using the dossier numbers.
"momentum": one sentence on earnings and price momentum.
"technical": one sentence on the technical position (trend, support, resistance, RSI).
"change_view_if": one sentence: what would change this view.

Rules: use only numbers that appear in the dossier; never invent targets, prices or dates; no emojis, no dashes,
no exclamation marks; plain English for investors; do not tell anyone to buy or sell.

DOSSIER:
{dossier}
"""


def _cfg(cfg: dict) -> dict:
    return cfg.get("lab") or {}


def _n(v):
    """NaN / None -> None."""
    try:
        return None if v is None or v != v else float(v)
    except (TypeError, ValueError):
        return None


def _f(v, d=2):
    v = _n(v)
    return "n/a" if v is None else f"{v:,.{d}f}"


# ---------------------------------------------------------------- data
def _history(sym: str, days: int = 420) -> list[tuple]:
    end = datetime.now()
    rows = scs.price_history(sym, end - timedelta(days=days), end)
    out = [(r["date"].strftime("%Y-%m-%d"), r.get("trading_open"), r.get("trading_close"), r.get("trading_vol") or 0,
            r.get("trading_high"), r.get("trading_low"))
           for r in rows if r.get("date") and r.get("trading_close")]
    refs = {r["date"].strftime("%Y-%m-%d"): r["trading_close"] - r["trading_change"] for r in rows
            if r.get("date") and r.get("trading_close") and r.get("trading_change") is not None}
    return adjust_jumps(sorted(out), refs)


def adjust_jumps(px: list[tuple], refs: dict[str, float] | None = None) -> list[tuple]:
    """scstrade prices are not adjusted for bonus issues and splits. PSX limits a day's move to 10% (or Rs 1), so a
    bigger jump between two sessions is a corporate action: earlier prices are scaled by it (BNL fell 96% in a day).
    refs (date -> PSX reference price = close - change), when known, decide: an ex-dividend day plus a limit move
    is not a corporate action (APL 2 Mar 2026: Rs 20 dividend and -9.6%, reference 587.10 after 607.10)."""
    out = list(px)
    refs = refs or {}
    for i in range(len(out) - 1, 0, -1):
        c0, c1 = out[i - 1][2], out[i][2]
        if not c0 or not c1 or abs(c1 - c0) <= max(0.105 * c0, 1.05):
            continue
        f = (out[i][1] or c1) / c0  # the first open after the action is the cleanest ratio
        ref = refs.get(out[i][0])
        if ref:
            if ref / c0 > 0.93:
                continue
            f = ref / c0
        sc = lambda x: x * f if x else x  # noqa: E731
        out[:i] = [(p[0], sc(p[1]), sc(p[2]), (p[3] / f if p[3] else p[3]), *(sc(x) for x in p[4:])) for p in out[:i]]
        log.info("lab: price history adjusted by %.4f before %s (corporate action)", f, out[i][0])
    return out


_IDX_OPEN: dict[str, float] = {}  # KSE-100 opening level by date (filled by _index), for like-for-like scoring


def _index(days: int = 420) -> dict[str, float]:
    rows = scs.index_history(days)
    _IDX_OPEN.update({r["date"].strftime("%Y-%m-%d"): r["kse_index_open"] for r in rows
                      if r.get("date") and r.get("kse_index_open")})
    return {r["date"].strftime("%Y-%m-%d"): r["kse_index_close"] for r in rows
            if r.get("date") and r.get("kse_index_close")}


def _rel(px: list[tuple], idx: dict, n: int) -> tuple[float | None, float | None]:
    """Stock and KSE-100 return over the last n sessions (in %)."""
    if len(px) <= n:
        return None, None
    a, b = px[-n - 1], px[-1]
    s = (b[2] / a[2] - 1) * 100
    i = (idx[b[0]] / idx[a[0]] - 1) * 100 if a[0] in idx and b[0] in idx else None
    return s, i


def _news(query: str, days: int = 14, n: int = 8) -> list[dict]:
    import feedparser

    from .common import http
    url = f"https://news.google.com/rss/search?q={quote_plus(query + f' when:{days}d')}&hl=en-PK&gl=PK&ceid=PK:en"
    try:
        feed = feedparser.parse(http().get(url, timeout=25).content)
    except Exception as e:  # noqa: BLE001
        log.warning("lab news for %s failed: %s", query, e)
        return []
    out = []
    for e in feed.entries[:n]:
        t = clean_ws(e.get("title", ""))
        src = (e.get("source") or {}).get("title", "") if isinstance(e.get("source"), dict) else ""
        out.append({"date": time.strftime("%Y-%m-%d", e.published_parsed) if e.get("published_parsed") else "",
                    "title": re.sub(r"\s+-\s+[^-]{2,60}$", "", t), "source": src})
    return out


def psx_check(snap: dict, pc: dict, ours: dict | None = None) -> dict:
    """Third source: the exchange's own company page. It shows STANDALONE figures, so it is compared only when
    scstrade's are standalone too (its company name then lacks 'Consolidated'). Returns {matched, differ, note}."""
    out = {"matched": [], "differ": [], "note": ""}
    qe = pc.get("quarterly_eps") or {}
    if isinstance(qe, list):
        qe = dict(qe)
    if not qe:
        return out
    if "consolidated" in (snap.get("name") or "").lower():
        out["note"] = "PSX's page shows standalone figures; these are group figures, so they are not compared"
        return out
    ours = dict(ours or snap.get("eps_quarters") or {})
    for k, e in qe.items():
        m = re.match(r"Q(\d)\s+(\d{4})", str(k))
        if not m or e is None:
            continue
        key = f"{m.group(2)} Q{m.group(1)}"
        if key in ours:
            (out["matched"] if abs(ours[key] - e) <= max(0.02, abs(e) * 0.02) else out["differ"]).append(
                (key, ours[key], float(e)))
    return out


def dossier(sym: str, shared: dict, cfg: dict) -> dict | None:
    """Everything about one company, as structured data plus the text the AI reads."""
    from . import flows
    from .sources import psx
    snap = scs_deep.snapshot(sym)
    if not snap:
        return None
    px = _history(sym)
    idx = shared["index"]
    d = {"sym": sym, "name": snap["name"], "sector": snap["sector"], "snap": snap, "px": px,
         "tech": shared["tech"].get(sym) or levels.technicals(px), "signal": scs_deep.signal(sym), "record": scs_deep.signal_record(sym),
         "reports": scs_deep.research(sym)[:4], "opinions": shared["opinions"].get(sym, [])[:2]}
    d["rel"] = {n: _rel(px, idx, n) for n in (5, 20, 60, 120, 250)}
    d["index_map"] = idx
    closes = [p[2] for p in px]
    if len(closes) > 60:
        r = np.diff(np.log(closes[-121:]))
        d["vol"] = float(np.std(r) * np.sqrt(250) * 100)
        d["vol20"] = float(np.mean([p[3] for p in px[-20:]]))
        d["vol120"] = float(np.mean([p[3] for p in px[-120:]]))
    # results history (same quarter last year)
    try:
        h = earnings.company(sym)
        d["results"] = [] if h is None else [
            {"label": r["label"], "date": f"{r['date']:%Y-%m-%d}", "eps": _n(r["eps_q"]), "eps_ly": _n(r["eps_q_ly"]),
             "cum": _n(r["eps_cum"]), "cum_ly": _n(r["eps_cum_ly"]),
             "yoy": None if _n(r["yoy_q"]) is None else round(r["yoy_q"] * 100, 1), "div": _n(r["div"])}
            for _, r in h.sort_values("date").tail(6).iterrows()]
    except Exception as e:  # noqa: BLE001
        log.warning("lab results history %s: %s", sym, e)
        d["results"] = []
    today = now_pkt().strftime("%Y-%m-%d")
    d["meetings"] = [f"{b['date']:%Y-%m-%d}" + (f" ({b.get('bm_quarter_number')})" if b.get("bm_quarter_number") else "")
                     for b in shared["meetings"] if (b.get("company_code") or "").strip() == sym and b.get("date")
                     and f"{b['date']:%Y-%m-%d}" >= today]
    # NOT taken from the snapshot's announcement titles: SCS appends today's date to old board notices
    # ("NOTICE OF BOARD MEETING at <today>"), which would invent a catalyst. The board-meeting list only.
    d["exdates"] = [f"{x['date']:%Y-%m-%d}: " + ", ".join(p for p in (
        f"cash dividend {x['bm_dividend']}" if x.get("bm_dividend") else "", f"bonus {x['bm_bonus']}" if x.get("bm_bonus") else "",
        f"rights {x['bm_right_per']}" if x.get("bm_right_per") else "") if p)
        for x in shared["xdates"] if (x.get("company_code") or "").strip() == sym and x.get("date")
        and f"{x['date']:%Y-%m-%d}" >= today]
    try:
        pc = psx.company(sym) or {}
        d["filings"] = [f"{f['date']}: {f['title'][:110]}" for f in pc.get("filings", [])[:6]]
    except Exception:  # noqa: BLE001
        pc, d["filings"] = {}, []
    terms = (_cfg(cfg).get("news_terms") or {}).get(sym) or f'"{sym}"'
    d["news"] = _news(f"{terms} Pakistan")
    words = [w.lower() for w in re.findall(r"[A-Za-z]{4,}", terms)] + [sym.lower()]
    d["brokers"] = [f"{str(b['date'])[:10]} {b['broker']}: {b['title']}" for b in shared["brokers"]
                    if any(w in b["title"].lower() for w in words)][:4]
    sec = flows.sector_key(snap["sector"])
    d["flows"] = {r["who"]: r["net"] for r in shared["flows"] if r["sector"] == sec}
    from . import fairvalue, underdog
    ver = underdog.verify(sym, snap, ((shared.get("act") or {}).get(sym) or {}).get("trading_close"),
                          shared.get("coe") or fairvalue.coe(cfg, None))
    d["fv"], d["ver"] = ver["fv"], ver
    d["coe_note"] = shared.get("coe_note") or ""
    d["psx_check"] = pck = psx_check(snap, pc, ver.get("all_quarters"))
    if pck["differ"]:
        ver["notes"].append("PSX's own page differs: " + "; ".join(
            f"{k} {a:.2f} here vs {b:.2f} on PSX" for k, a, b in pck["differ"][:2]))
    elif pck["matched"]:
        ver["notes"].append(f"the last {len(pck['matched'])} quarters also match PSX's own company page")
    elif pck["note"]:
        ver["notes"].append(pck["note"])
    d["khi"] = {}
    try:  # Karachi Stocks (Business Recorder): 20+ years of statements, dividends since 1999, positioning
        from .sources import khi
        if khi.enabled("lab"):
            price = _n((snap.get("values") or {}).get("price"))
            d["khi"] = kp = khi.stock_pack(sym, price, shared.get("khi_pos"))
            if not d["filings"] and kp.get("ann"):  # PSX's own page did not answer: the site's list instead
                d["filings"] = [f"{a['date']}: {a['title'][:110]}" for a in kp["ann"][:6]]
            ck = khi.eps_check(snap.get("eps_annual") or {}, kp.get("fin") or {}, "consolidated" in (snap.get("name") or "").lower())
            if ck["differ"]:
                ver["notes"].append("Karachi Stocks' yearly EPS differs: " + "; ".join(
                    f"{y} {a:.2f} here vs {b:.2f} there" for y, a, b in ck["differ"][:2]))
            elif len(ck["matched"]) >= 2:
                ver["notes"].append(f"yearly EPS {', '.join(sorted(ck['matched'])[-3:])} also match Karachi Stocks")
    except Exception:  # noqa: BLE001
        log.exception("Karachi Stocks pack %s failed", sym)
    d["divrec"], d["deals"] = {}, {}
    try:  # dividend record (tested definitions) and deals (PSX filings + news; the annual report is read by SOTD)
        from . import deals, divrecord
        h = earnings.company(sym)
        if h is not None and not h.empty:
            d["divrec"] = divrecord.record(h, _n((snap.get("values") or {}).get("facevalue")))
        d["deals"] = deals.collect(sym, snap.get("name") or sym, None, (pc or {}).get("filings") or [], cfg)
    except Exception:  # noqa: BLE001
        log.exception("dividend record / deals %s failed", sym)
    extra = "\nFAIR VALUE AND BALANCE SHEET: " + " ".join(fairvalue.lines(d["fv"]))
    from . import deals as _deals, divrecord as _divrecord
    if _divrecord.lines(d.get("divrec") or {}):
        extra += "\nDIVIDEND RECORD (results announcements; history from the 2010-2026 test): " + " | ".join(
            _divrecord.lines(d["divrec"]))
    if _deals.lines(d.get("deals") or {}):
        extra += "\nDEALS (PSX filings and news; news not from trusted outlets is unconfirmed): " + " | ".join(
            _deals.lines(d["deals"]))
    if (d.get("khi") or {}).get("lines"):
        extra += ("\nLONG RECORD, POSITIONING AND ANNOUNCEMENTS (Karachi Stocks, Business Recorder; company figures): "
                  + " | ".join(d["khi"]["lines"]))
    if ver["quarters"]:
        extra += "\nTRAILING 4 QUARTERS EPS (checked against the results announcements): " + ", ".join(
            f"{k} {x:.2f}" for k, x in ver["quarters"].items())
    if d["fv"].get("flags"):
        extra += "\nBALANCE SHEET FLAGS: " + "; ".join(d["fv"]["flags"])
    if ver["problems"]:
        extra += "\nDATA CHECK PROBLEMS (do not rely on the affected figures): " + "; ".join(ver["problems"])
    try:
        from . import ta
        d["chart"] = ta.read(px, idx, (shared.get("rs") or {}).get(sym))
        from . import patterns
        try:  # a pattern problem must not take the chart read with it
            d["patterns"] = patterns.read(px, idx)
        except Exception:  # noqa: BLE001
            log.exception("patterns %s failed", sym)
            d["patterns"] = {}
        pl = patterns.lines(d["patterns"])
        if pl:
            extra += ("\nCHART PATTERNS AND PRICE MATHEMATICS: " + " | ".join(pl)
                      + "\nPATTERN EVIDENCE ON PSX 2012-2026: bullish patterns alone had no edge; head and shoulders tops, "
                        "bullish RSI divergences and bull flags or squeezes outside a stage 2 uptrend were followed by underperformance.")
        try:  # similar past cases and the market regime (decision support; see analogs.py)
            from . import analogs
            from .scan import _last_result
            lr = _last_result(sym, shared["session"])
            uni = ta.universe()
            d["tier"] = uni["tier"].get(sym)
            reg = shared.get("regime") or analogs.regime(idx)
            d["analog"] = analogs.read((lr or {}).get("cls"), d["chart"], (d.get("fv") or {}).get("pb"), d["tier"], reg, None)
            d["breadth"] = uni.get("breadth")
            al = analogs.lines(d["analog"], d["breadth"])
            if al:
                extra += "\nSIMILAR PAST CASES AND MARKET (2012-2026 PSX history): " + " | ".join(al)
        except Exception:  # noqa: BLE001
            log.exception("analog read %s failed", sym)
        cl = ta.lines(d["chart"])
        if cl:
            extra += ("\nCHART READ (computed from adjusted daily prices): " + " | ".join(cl)
                      + "\nCHART EVIDENCE ON PSX 2012-2026: " + ta.TESTED["alone"] + "; " + ta.TESTED["confirm"] + "; "
                      + ta.TESTED["cancel"] + "; " + ta.TESTED["stage4"] + "; " + ta.TESTED["spring"]
                      + "\nPRICE MAGNETS: " + ta.MAGNET)
    except Exception:  # noqa: BLE001
        log.exception("chart read %s failed", sym)
        d["chart"] = {}
    d["text"] = _text(d, shared) + extra
    return d


def _text(d: dict, shared: dict) -> str:
    s, v, p = d["snap"], d["snap"]["values"], d["snap"]["period"]
    basis = ("group (consolidated) figures: EPS, book value and ratios include subsidiaries"
             if "consolidated" in (d.get("name") or "").lower() else "company figures")
    L = [f"COMPANY: {d['sym']} {d['name']} | sector: {d['sector']} | as of {shared['session']} | basis: {basis}",
         f"PRICE: Rs {_f(v.get('price'))} ({_f(v.get('chg_pct'))}% today) | market cap Rs {_f(v.get('mktcap'))} bn | "
         f"beta {_f(v.get('beta'))} | free float {_f(v.get('freefloat'))} mn of {_f(v.get('nos'))} mn shares"]
    rel = d["rel"]
    parts = []
    for n, lab in ((5, "1 week"), (20, "1 month"), (60, "3 months"), (120, "6 months"), (250, "12 months")):
        a, b = rel.get(n) or (None, None)
        if a is not None:
            parts.append(f"{lab}: stock {a:+.1f}%" + (f" vs KSE-100 {b:+.1f}%" if b is not None else ""))
    L.append("PERFORMANCE: " + "; ".join(parts))
    L.append(f"RANGES: 52-week Rs {_f(v.get('52low'))} to {_f(v.get('52high'))}; 6-month {_f(v.get('6mlow'))} to "
             f"{_f(v.get('6mhigh'))}; 1-month {_f(v.get('1mlow'))} to {_f(v.get('1mhigh'))}")
    if d.get("vol"):
        L.append(f"RISK: annualised volatility {d['vol']:.0f}%; average volume 20 days {d['vol20']:,.0f} vs 120 days {d['vol120']:,.0f}")
    L.append(f"VALUATION (SCS): P/E {_f(v.get('pe'))}x ({p.get('pe', '')}); expected P/E {_f(v.get('epe'))}x ({p.get('epe', '')}); "
             f"expected earnings growth {_f(v.get('eeg'))}%; price to book {_f(v.get('pbv'))}x, expected {_f(v.get('epbv'))}x; "
             f"EV/EBITDA {_f(v.get('eve'))}x; price to sales {_f(v.get('ps'))}x")
    L.append(f"QUALITY: ROE {_f(v.get('roe'))}%, expected ROE {_f(v.get('eroe'))}%; ROA {_f(v.get('roa'))}%; net margin "
             f"{_f(v.get('npm'))}%; debt to equity {_f(v.get('tde'))}%; current ratio {_f(v.get('cr'))}x")
    L.append(f"DIVIDENDS: last full year Rs {_f(v.get('d'))} (yield {_f(v.get('dy'))}%); year to date Rs {_f(v.get('id'))}; "
             f"expected Rs {_f(v.get('ed'))} (yield {_f(v.get('edy'))}%); payout {_f(v.get('pr'))}%")
    if s.get("eps_annual"):
        L.append("EPS BY YEAR: " + ", ".join(f"{y} {e:.2f}" for y, e in s["eps_annual"].items()))
    allq = (d.get("ver") or {}).get("all_quarters") or s.get("eps_quarters")  # the same quarters the card shows
    if allq:
        q = sorted(allq.items(), key=lambda kv: (kv[0][:4], kv[0][-1]))[-8:]
        L.append("EPS BY QUARTER (fiscal year, quarter): " + ", ".join(f"{k} {e:.2f}" for k, e in q))
    if d["results"]:
        parts = []
        for r in d["results"]:
            if r["eps"] is not None:
                txt = f"{r['date']} {r['label']}: quarter EPS {_f(r['eps'])}"
                if r["eps_ly"] is not None:
                    txt += f" vs {_f(r['eps_ly'])} a year ago" + earnings.change_word(r["eps"], r["eps_ly"])
            elif r["cum"] is not None:
                txt = f"{r['date']} {r['label']}: year-to-date EPS {_f(r['cum'])}" + (
                    f" vs {_f(r['cum_ly'])} a year ago" if r["cum_ly"] is not None else "")
            else:
                continue
            parts.append(txt + (f", dividend {r['div']:.0f}% of face value" if r["div"] else ""))
        if parts:
            L.append("RESULTS ANNOUNCED: " + "; ".join(parts))
    t = d["tech"]
    if t:
        L.append(f"TECHNICALS ({t.get('src', 'SCS')}): MACD daily {t.get('macddaily')}, weekly {t.get('macdweekly')}; RSI {_f(t.get('rsidaily'), 0)}; "
                 f"support {_f(t.get('support1'))} and {_f(t.get('support2'))}; resistance {_f(t.get('resistance1'))} and "
                 f"{_f(t.get('resistance2'))}; 50-day average {_f(t.get('sma50'))}; 100-day average {_f(t.get('sma100'))}")
    if sg := d["signal"]:
        L.append(f"SCS TRADING SIGNAL: {sg['signal']} since {sg['since']} at Rs {_f(sg['at'])}; {sg['flip']}")
    if rc := d["record"]:
        L.append(f"SCS SIGNAL RECORD ON THIS STOCK ({rc['years']} years): {rc['trades']} buy-to-sell trades, "
                 f"{rc['win']}% profitable, average {rc['avg']:+.2f}% per trade")
    if d["flows"]:
        L.append("SECTOR FLOWS LAST 4 WEEKS (USD million, net): " + ", ".join(
            f"{'foreign investors' if k == 'foreign' else 'mutual funds'} {x:+.1f}" for k, x in d["flows"].items()))
    if d["meetings"]:
        L.append("UPCOMING BOARD MEETINGS: " + "; ".join(d["meetings"]))
    if d["exdates"]:
        L.append("UPCOMING EX-DATES (buy before to receive): " + "; ".join(d["exdates"]))
    if s.get("insiders"):
        L.append("INSIDER TRADES: " + "; ".join(f"{i['date']} {i['who']} {i['action']} {i['qty']:,.0f} at {_f(i['rate'])}"
                                                for i in s["insiders"][:4]))
    if d["filings"]:
        L.append("LATEST PSX FILINGS: " + "; ".join(d["filings"]))
    if d["reports"]:
        L.append("SCS COMPANY REPORTS: " + "; ".join(f"{r['date']} {r['title']}" for r in d["reports"]))
    for o in d["opinions"]:
        L.append(f"SCS ANALYST NOTE {o['date']} ({o['title']}): {o['text'][:700]}")
    if d["brokers"]:
        L.append("BROKER RESEARCH TITLES: " + "; ".join(d["brokers"]))
    if d["news"]:
        L.append("NEWS, LAST 14 DAYS (headlines, unverified): " + "; ".join(
            f"{n['date']} {n['title']} ({n['source']})" for n in d["news"]))
    if shared.get("context"):
        L.append("MARKET BACKDROP:\n" + shared["context"])
    return "\n".join(L)


# ---------------------------------------------------------------- the call
def call(d: dict, cfg: dict) -> dict | None:
    if not analysis.available(cfg):
        return None
    out = analysis._call(cfg, PROMPT.format(sym=d["sym"], dossier=d["text"]), timeout=120, research=True)
    if not out:
        return None
    src = d["text"]
    view = out.get("view") if out.get("view") in VIEWS else None
    try:
        conf = max(1, min(5, int(out.get("confidence", 2))))
    except (TypeError, ValueError):
        conf = 2
    chk = lambda s: analysis._checked(s, src)  # noqa: E731  numbers must be in the dossier; advice removed
    try:  # 12 Dec 2026: the top-30 trial gave 19 of 19 Neutral; a probability can still be ranked and scored
        prob = max(0, min(100, int(round(float(out.get("prob"))))))
    except (TypeError, ValueError):
        prob = None
    res = {"view": view, "confidence": conf, "prob": prob, "headline": chk(out.get("headline")),
           "thesis": [x for x in (chk(t) for t in (out.get("thesis") or [])[:3]) if x],
           "risks": [x for x in (chk(t) for t in (out.get("risks") or [])[:2]) if x],
           "catalysts": [x for x in (chk(t) for t in (out.get("catalysts") or [])[:3]) if x],
           "valuation": chk(out.get("valuation")), "momentum": chk(out.get("momentum")),
           "technical": chk(out.get("technical")), "change_view_if": chk(out.get("change_view_if"))}
    if view and not res["headline"] and len(res["thesis"]) >= 2:
        # the AI's one-line headline had a number the dossier does not contain, but its reasons passed: keep the
        # call with a plain headline (19 Nov 2026: OGDC was dropped twice for its headline alone)
        log.info("lab: %s headline failed the number check; plain headline used", d["sym"])
        res["headline"] = f"{view} vs the KSE-100 over the next month"
    if not view or not res["headline"] or len(res["thesis"]) < 2:
        log.warning("lab: %s call dropped (view %s, headline %s, %d thesis points passed the number check)",
                    d["sym"], view, bool(res["headline"]), len(res["thesis"]))
        return None
    return res


# ---------------------------------------------------------------- log and scoring
def _load() -> dict:
    try:
        return json.loads(LOG_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"calls": []}


def _save(st: dict) -> None:
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = LOG_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(st, separators=(",", ":")), encoding="utf-8")
    tmp.replace(LOG_PATH)


def _baselines(d: dict) -> dict:
    sg = (d.get("signal") or {}).get("signal")
    a, b = d["rel"].get(20) or (None, None)
    mom = None if a is None or b is None else ("Outperform" if a - b > 0 else "Underperform")
    return {"scs": {"Buy": "Outperform", "Sell": "Underperform"}.get(sg), "momentum": mom}


def score(st: dict, idx: dict, px_cache: dict, idx_open: dict | None = None) -> None:
    """Fill in 5- and 20-session results for open calls: the stock from the next session's OPEN to the close h
    sessions after the call, minus the KSE-100 over exactly the same span (its open that morning, from scstrade's
    index history). Until 20 Nov 2026 the index leg started at the previous close, so the overnight gap counted
    for the index but not for the stock."""
    idx_open = idx_open if idx_open is not None else _IDX_OPEN
    for c in st["calls"]:
        if all(f"r{h}" in c for h in HORIZONS) and c.get("sv") == 2:
            continue
        if c.get("sv") != 2 and (c.get("r5") is not None or c.get("r20") is not None):
            if not (px_cache.get(c["sym"]) and c["date"] in [p[0] for p in px_cache[c["sym"]]]):
                continue  # cannot re-score it now: keep the old figures
            for h in HORIZONS:  # scored before 20 Nov 2026 (index from the previous close): score again
                c.pop(f"r{h}", None)
        px = px_cache.get(c["sym"]) or []
        dates = [p[0] for p in px]
        if c["date"] not in dates:
            continue
        i = dates.index(c["date"])
        if i + 1 >= len(px) or c["date"] not in idx:
            continue
        entry = px[i + 1][1] or px[i + 1][2]
        for h in HORIZONS:
            if f"r{h}" in c or i + h >= len(px):
                continue
            ex = px[i + h]
            if ex[0] not in idx:
                continue
            stock = (ex[2] / entry - 1) * 100
            base = idx_open.get(px[i + 1][0]) or idx[c["date"]]  # the open of the entry day (else the close before)
            market = (idx[ex[0]] / base - 1) * 100
            c[f"r{h}"] = round(stock - market, 2)
            c["sv"] = 2


def _hit(view: str | None, rel: float, band: float = 2.0) -> bool | None:
    if view == "Outperform":
        return rel > 0
    if view == "Underperform":
        return rel < 0
    if view == "Neutral":
        return abs(rel) <= band
    return None


def scoreboard(st: dict, h: int = 20) -> dict:
    done = [c for c in st["calls"] if f"r{h}" in c]
    out = {"n": len(done), "h": h}
    if not done:
        return out
    for who, key in (("ai", "view"), ("scs", "scs"), ("momentum", "momentum")):
        hits = [_hit(c.get(key) if who == "ai" else (c.get("base") or {}).get(key), c[f"r{h}"]) for c in done]
        hits = [x for x in hits if x is not None]
        out[who] = round(sum(hits) / len(hits) * 100) if hits else None
    ow = [c[f"r{h}"] for c in done if c["view"] == "Outperform"]
    uw = [c[f"r{h}"] for c in done if c["view"] == "Underperform"]
    out["ow_avg"] = round(float(np.mean(ow)), 2) if ow else None
    out["uw_avg"] = round(float(np.mean(uw)), 2) if uw else None
    out["spread"] = round(out["ow_avg"] - out["uw_avg"], 2) if ow and uw else None
    out["first"] = min(c["date"] for c in done)
    return out


def record_line(sb: dict) -> str:
    if not sb.get("n"):
        return "Scoring starts once the first calls are 20 sessions old."
    s = f"{sb['n']} calls scored over 20 sessions: AI right {sb.get('ai')}%"
    if sb.get("scs") is not None:
        s += f" · SCS signals {sb['scs']}%"
    if sb.get("momentum") is not None:
        s += f" · momentum {sb['momentum']}%"
    if sb.get("spread") is not None:
        s += f" · Outperform minus Underperform {sb['spread']:+.1f}%"
    return s


# ---------------------------------------------------------------- run
def _call_retry(d: dict, cfg: dict) -> dict | None:
    """Gemini's free tier is shared with the news pipeline: wait and retry when it is busy or a reply fails
    the number check (a second reading usually passes)."""
    for attempt in range(3):
        c = call(d, cfg)
        if c or not analysis.available(cfg):
            return c
        time.sleep(30 * (attempt + 1))
    return None


def _sessions_until(day: str, session: str) -> int:
    from datetime import date
    a, b = date.fromisoformat(session), date.fromisoformat(day)
    return sum(1 for k in range((b - a).days) if (a + timedelta(days=k + 1)).weekday() < 5)


def _bluechip_reasons(d: dict, c: dict, prev: dict | None, session: str) -> list[str]:
    """Why this card is worth sending today ([] = stay quiet)."""
    why = []
    if not prev:
        why.append("first view")
    elif prev.get("view") != c["view"]:
        why.append(f"view changed from {prev['view']} to {c['view']}")
    elif c["confidence"] >= 4 and (prev.get("conf") or 0) < 4:
        why.append(f"confidence rose to {c['confidence']}/5")
    sent_ev = set((prev or {}).get("events", []))
    for m in d.get("meetings") or []:
        day = m[:10]
        if 0 <= _sessions_until(day, session) <= 5 and f"bm:{day}" not in sent_ev:
            why.append(f"board meeting on {day}")
    for x in d.get("exdates") or []:
        day = x[:10]
        if 0 <= _sessions_until(day, session) <= 5 and f"ex:{day}" not in sent_ev:
            why.append(f"ex-date on {day}")
    return why


def _underdog_reasons(w: dict, prev: dict | None) -> list[str]:
    from .underdog import zone_state
    why = []
    z = zone_state(w)
    if w.get("trigger"):
        why.append("tested trigger: good results, up 3%+, at 1.2x book or less")
    if not prev:
        why.append("added to the watch list")
    elif prev.get("zone") != z and z != "none":
        why.append(f"asset zone: {prev.get('zone')} -> {z}")
    if (w.get("ignition") or {}).get("on"):
        why.append(f"volume burst: {w['ignition']['x']:.1f}x normal value traded, price up 3%+")
    if prev and w.get("ttm") is not None and prev.get("ttm") is not None and abs(w["ttm"] - prev["ttm"]) > 1e-6:
        why.append("new quarterly results")
    return why


NO_CALL = {"view": "No view", "confidence": 0, "thesis": [], "risks": [], "catalysts": [],
           "headline": "AI view not available today; the levels and the tested checks on this card are rule-based."}
PAUSED_CALL = dict(NO_CALL, headline="AI view paused: its live record has not separated winners from losers; "
                                     "the levels and the tested checks on this card are rule-based.")
AI_GUARD_MIN = 40   # calls scored at 20 sessions before the guard may pause an AI family


def ai_guard(rows: list[dict], h: int = 20, min_n: int = AI_GUARD_MIN) -> str:
    """Automatic switch-off for an AI call family (5 Dec 2026, from the live record review): once min_n calls are
    scored at h sessions with 8+ Outperform and 8+ Underperform calls, the view is PAUSED (not shown, no vote in the
    setup) when its Outperform calls did no better than its Underperform calls AND it was right no more often than
    plain 1-month momentum. Calls are still made and logged, so the record can recover; '' = keep showing it."""
    sb = scoreboard({"calls": rows}, h)
    done = [c for c in rows if f"r{h}" in c]
    ow = sum(c.get("view") == "Outperform" for c in done)
    uw = sum(c.get("view") == "Underperform" for c in done)
    if sb["n"] < min_n or ow < 8 or uw < 8 or sb.get("spread") is None:
        return ""
    if sb["spread"] <= 0 and (sb.get("momentum") is None or (sb.get("ai") or 0) <= sb["momentum"]):
        return (f"over {sb['n']} calls scored at {h} sessions its Outperform calls did {sb['spread']:+.1f}% vs its "
                f"Underperform calls, and it was right {sb.get('ai')}% (1-month momentum {sb.get('momentum')}%)")
    return ""


def _guard_notes(st: dict) -> tuple[str, str, list[str]]:
    """(blue-chip reason, scan reason, notes about changes since the last run)."""
    g = {"bluechip": ai_guard(st.get("calls") or []), "scan": ai_guard(st.get("calls_scan_ai") or [])}
    old = st.get("ai_guard") or {}
    notes = []
    for k, label in (("bluechip", "Blue-chip AI views"), ("scan", "AI views on scan stocks")):
        if g[k] and not old.get(k):
            notes.append(f"<b>{label} paused</b> (still logged): {g[k]}.")
        elif old.get(k) and not g[k]:
            notes.append(f"<b>{label} back on</b>: the live record no longer fails the guard.")
    st["ai_guard"] = g
    return g["bluechip"], g["scan"], notes


def _scan_picks(sc: dict, st: dict, sessions: list[str], skip: list[str], n: int) -> list[dict]:
    """Stocks of today's scan that get the full research card: best-tested sections first, warnings last;
    a stock researched in the last 5 sessions for the same reason is not repeated (it stays in Following)."""
    from .scan import TESTED
    done = st.setdefault("scan_research", {})
    recent = set(sessions[-6:-1])
    queues = []
    for key in ("breakouts", "backed", "volume", "warnings"):
        if key in (sc.get("hidden") or []):
            continue  # logged and scored, not researched or shown (lab.underdog.scan_hide)
        q = [x for x in sorted(sc.get(key) or [], key=lambda x: x["kind"] != "breakout_backed")
             if x["sym"] not in skip and not ((done.get(x["sym"]) or {}).get("date") in recent
                                               and (done.get(x["sym"]) or {}).get("kind") == x["kind"])]
        queues.append(q)
    out: list[dict] = []
    while len(out) < n and any(queues):  # take turns, so every section is researched, breakouts first
        for q in queues:
            while q and any(o["sym"] == q[0]["sym"] for o in out):
                q.pop(0)
            if q and len(out) < n:
                x = q.pop(0)
                out.append({**x, "tested": TESTED.get(x["kind"], "")})
    return out


def _regime(idx: dict) -> dict:
    from . import analogs
    return analogs.regime(idx)


def _size(d: dict) -> None:
    """After the setup: the position size for the analog panel."""
    from . import analogs
    if d.get("analog") is not None and d.get("setup"):
        su = d["setup"]
        d["analog"]["size"] = analogs.size(su.get("price"), su.get("risk"), (d["analog"].get("regime") or {}).get("name", "mixed"),
                                           su.get("side", "buy"))


def _rs_ranks() -> dict:
    from . import ta
    return ta.rs_ranks()


def _khi_positions() -> dict | None:
    from .sources import khi
    return khi.positions() if khi.enabled("lab") else None


def _khi_market() -> list[str] | None:
    from .sources import khi
    return khi.market_pack().get("lines") if khi.enabled("lab") else None


def _try(fn, *a):
    try:
        return fn(*a)
    except Exception:  # noqa: BLE001
        log.exception("lab: %s(%s) failed", fn.__name__, a[0] if a else "")
        return None


def _levels_line(su: dict) -> str:
    parts = [f"setup {su['label']} ({su['score']:+d})"]
    if su.get("side") == "sell":
        if su.get("sell_zone"):
            parts.append(f"sell zone Rs {su['sell_zone'][0]:,.2f} to {su['sell_zone'][1]:,.2f}")
        if su.get("exit"):
            parts.append(f"support breaks below {su['exit']:,.2f}")
        return ", ".join(parts)
    if su.get("zone"):
        parts.append(f"buy zone Rs {su['zone'][0]:,.2f} to {su['zone'][1]:,.2f}")
    if su.get("risk"):
        parts.append(f"fails below {su['risk']:,.2f}")
    if su.get("r1"):
        parts.append(f"target {su['r1']:,.2f}" + (f" / {su['r2']:,.2f}" if su.get("r2") else ""))
    return ", ".join(parts)


def note_analysis(sym: str, cfg: dict) -> dict:
    """The Lab engine for one stock, for the Stock of the Day note: verified fair value, chart read, patterns and the
    setup with its levels (rule-based; no AI view). Same formulas and evidence as the Lab cards."""
    from . import fairvalue, patterns
    from .scan import _last_result
    from .state import State
    sbp_snap = State().snap("sbp")
    if not (sbp_snap or {}).get("pib"):
        try:  # the Stock of the Day workflow has no news-pipeline state: read the 10-year PIB yield from SBP
            from .sources import sbp
            sbp_snap = sbp.fetch()[0] or sbp_snap
        except Exception:  # noqa: BLE001
            pass
    sbp_snap = fairvalue.with_market_rf(sbp_snap)  # SBP's PIB missing: the 10-year PKRV yield (labelled)
    idx = _index(500)
    act = {r["company_code"].strip(): r for r in scs.daily_activity() if r.get("company_code")}
    shared = {"index": idx, "session": max(idx) if idx else now_pkt().strftime("%Y-%m-%d"), "tech": scs_deep.technicals(),
              "opinions": {}, "meetings": scs.board_meetings(), "xdates": scs.book_closures(), "brokers": [], "flows": [],
              "act": act, "context": "", "coe": fairvalue.coe(cfg, fairvalue.risk_free(sbp_snap)),
              "coe_note": fairvalue.rf_source(sbp_snap, cfg), "rs": _try(_rs_ranks) or {},
              "regime": _try(_regime, idx) or {}}
    d = dossier(sym, shared, cfg)
    if not d:
        return {}
    if not d.get("patterns"):
        d["patterns"] = patterns.read(d["px"], idx)
    su = levels.setup(d, None, None, _last_result(sym, shared["session"]))
    d["setup"] = su
    _size(d)
    fv = d.get("fv") or {}
    if (d.get("ver") or {}).get("problems"):
        fv = {k: v for k, v in fv.items() if k not in ("fair", "methods", "low", "high", "upside", "fade", "fade_upside")}
    pt = dict(d.get("patterns") or {})
    long_px = _history(sym, 720) or d["px"]   # enough sessions for the 150 / 200-day averages over the whole chart
    return {"setup": su, "fv": fv, "chart": d.get("chart") or {}, "patterns": pt, "px": long_px[-460:],
            "analog": d.get("analog") or {}, "breadth": d.get("breadth"),
            "problems": (d.get("ver") or {}).get("problems", []), "text": d.get("text") or ""}


def chunks(text: str, limit: int = 3900) -> list[str]:
    """Telegram refuses messages over 4096 characters: split at blank lines, then at lines."""
    if not text:
        return []
    out, cur = [], ""
    for block in text.split("\n\n"):
        parts = [block] if len(block) <= limit else block.split("\n")
        for part in parts:
            part = part[:limit]
            sep = "\n\n" if part is block else "\n"
            if cur and len(cur) + len(sep) + len(part) > limit:
                out.append(cur)
                cur = part
            else:
                cur = cur + sep + part if cur else part
    if cur:
        out.append(cur)
    return out


LEVEL_NAMES = {"in_zone": "in the buy zone", "target1": "target 1 reached", "target2": "target 2 reached",
               "failed": "fails-below line broken", "sell_zone": "in the sell zone", "broke": "support broken"}


LEVEL_RISK = ("failed", "sell_zone", "broke")


def level_stats(idx: dict, lg: list[dict] | None = None) -> tuple[int, dict[str, list[tuple[str, float]]]]:
    """(alerts logged, {kind: [(alert date, stock minus KSE-100 % after 5 sessions)]}) for the level alerts."""
    from .state import State
    lg = (lg if lg is not None else (State().data.get("level_log") or []))[-300:]
    out: dict[str, list[tuple[str, float]]] = {}
    if not lg or not idx:
        return len(lg or []), out
    days = sorted(idx)
    hist = {}
    for e in lg:
        later = [d for d in days if d > e["d"]]
        if len(later) < 5 or e["d"] not in idx:
            continue
        if e["sym"] not in hist:
            hist[e["sym"]] = {r[0]: r[2] for r in _history(e["sym"], 120)}
        exit_d = later[4]
        px = hist[e["sym"]].get(exit_d)
        if not px:
            continue
        rel = (px / e["px"] - 1) * 100 - (idx[exit_d] / (e.get("kse") or idx[e["d"]]) - 1) * 100
        out.setdefault(e["ev"], []).append((e["d"], rel))
    return len(lg), out


def level_record(idx: dict) -> str:
    """The level alerts' own record (news pipeline state, read only): for each kind of alert, how the stock did
    against the KSE-100 from the alert price to the close 5 sessions later. Buy-side alerts are right when the
    stock beat the index; failed / sell-side ones when it lagged."""
    from .state import State
    lg = (State().data.get("level_log") or [])[-120:]
    if not lg or not idx:
        return ""
    days = sorted(idx)
    hist = {}
    res: dict[str, list[float]] = {}
    for e in lg:
        later = [d for d in days if d > e["d"]]
        if len(later) < 5 or e["d"] not in idx:
            continue
        if e["sym"] not in hist:
            hist[e["sym"]] = {r[0]: r[2] for r in _history(e["sym"], 120)}
        exit_d = later[4]
        px = hist[e["sym"]].get(exit_d)
        if not px:
            continue
        # the index from the moment of the alert (stored since 20 Nov 2026), else from that day's close
        rel = (px / e["px"] - 1) * 100 - (idx[exit_d] / (e.get("kse") or idx[e["d"]]) - 1) * 100
        res.setdefault(e["ev"], []).append(rel)
    if not res:
        return f"Level alerts: {len(lg)} sent so far; the first are scored 5 sessions after they fire."
    parts = []
    for ev, xs in res.items():
        good = sum((x < 0) if ev in ("failed", "sell_zone", "broke") else (x > 0) for x in xs)
        parts.append(f"{LEVEL_NAMES.get(ev, ev)} {len(xs)}, {np.mean(xs):+.1f}% vs KSE-100 after 5 sessions, {good / len(xs) * 100:.0f}% right")
    return "Level alerts so far: " + "; ".join(parts) + "."


def scan_record(st: dict) -> str:
    """The daily scan's own record so far: every flag scored against the KSE-100 after 20 sessions
    (5 sessions until the first ones are 20 sessions old). Warnings are right when the stock lagged."""
    calls = st.get("calls_scan", [])
    for h in (20, 5):
        done = [c for c in calls if f"r{h}" in c]
        if done:
            break
    else:
        first = min((c["date"] for c in calls), default=None)
        return (f"Record: the first flags ({datetime.strptime(first, '%Y-%m-%d'):%d %b}) are scored after 5 and 20 sessions."
                if first else "Record: scoring starts with the first flags.")
    names = {"breakout": "breakouts", "breakout_backed": "breakouts at 1.2x book", "backed": "asset-backed",
             "volume": "volume with results", "warning": "warnings"}
    parts = []
    for k, nm in names.items():
        xs = [c[f"r{h}"] for c in done if c["kind"] == k]
        if not xs:
            continue
        right = sum((x < 0) if k == "warning" else (x > 0) for x in xs) / len(xs) * 100
        parts.append(f"{nm} {len(xs)}, average {np.mean(xs):+.1f}% vs KSE-100, {right:.0f}% right")
    return f"Record so far ({h} sessions after each flag): " + "; ".join(parts) + "."


def _report_item(d: dict, c: dict | None, it: dict | None) -> dict:
    su = d.get("setup") or {}
    return {"sym": d["sym"], "name": d.get("name", ""), "kind": (it or {}).get("kind", "bluechip"),
            "close": d["snap"]["values"].get("price"), "label": su.get("label"), "score": su.get("score"),
            "side": su.get("side"), "zone": su.get("zone"), "risk": su.get("risk"), "r1": su.get("r1"),
            "r2": su.get("r2"), "sell_zone": su.get("sell_zone"), "exit": su.get("exit"),
            "view": (c or {}).get("view"), "conf": (c or {}).get("confidence"),
            "fair": (d.get("fv") or {}).get("fair"), "fade": (d.get("fv") or {}).get("fade")}


def _next_session(now: datetime) -> datetime:
    """The next trading day after today: Monday to Friday, skipping PSX's fixed holidays (marketcal)."""
    from .marketcal import holiday
    d = now + timedelta(days=1)
    while d.weekday() >= 5 or holiday(d.date()):
        d += timedelta(days=1)
    return d


def night_due(now: datetime) -> bool:
    """The 22:00 levels message goes out only on the evening right before a session (Umer, 14 Dec 2026: Monday's
    levels came on Friday night and were missed). Sunday night covers Monday; Friday night and a night before a
    holiday send nothing (the evening before the next session does)."""
    return _next_session(now).date() == (now + timedelta(days=1)).date()


# Calendar facts for the timing note (research/patterns/seasonal_calendar.out, KSE-100 2007-2026, both halves)
TIMING_MONDAY = ("Next session is a Monday: the weakest day of the week for the KSE-100 since 2007 (average -0.15%, "
                 "up on 47% of Mondays, both halves). No need to rush a planned buy at the open.")
TIMING_TURN = ("Next session is in the turn of the month (last trading day and the first 3): the KSE-100's best "
               "stretch since 2007 (average +0.23% a day, up 61%, both halves). A planned sell can wait for it.")


def _sessions_since(day: str, target: datetime) -> int:
    """Weekdays from `day` (exclusive) to `target` (inclusive): session count of an open call."""
    try:
        d = datetime.strptime(day, "%Y-%m-%d")
    except (TypeError, ValueError):
        return 0
    n = 0
    t = target.replace(tzinfo=None)
    while d.date() < t.date():
        d += timedelta(days=1)
        if d.weekday() < 5:
            n += 1
    return n


def night_extras(target: datetime, rep_: dict | None = None) -> list[str]:
    """Extra sections for the 22:00 levels message (plan 14 Dec 2026): the tested calls that are open, the
    tested warnings, and a timing note. Reads the evening scan's files (the Lab job restores them read only);
    a missing file just leaves its line out."""
    from .moneysys import month_end_session

    def _j(path):
        try:
            return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        except (OSError, ValueError):
            return {}
    sw, pr, c20 = (_j(ROOT / "state" / "swing.json"), _j(ROOT / "state" / "predict.json"),
                   _j(ROOT / "state" / "core20.json"))
    buys, warns = [], []
    if c20.get("filter"):
        f = c20["filter"]
        state_ = "invested" if c20.get("in") else "in T-bills"
        buys.append(f"Core 20: {state_} (KSE-100 month-end {f.get('close', 0):,.0f} vs its 10-month average "
                    f"{f.get('avg', 0):,.0f}); next check on the last session of the month")
    for e in sorted(sw.get("conviction") or [], key=lambda x: x.get("date", ""), reverse=True):
        if e.get("grade") == "A" and e.get("status") == "open":
            n = _sessions_since(e.get("date"), target)
            note = "; market-trend exit given" if e.get("mx") else ""
            buys.append(f"Conviction A {e['sym']} (called {e['date']}): day {n} of 60{note}")
    res = [e for e in sw.get("log") or [] if e.get("status") == "open" and e.get("sig") in
           ("results_momentum", "results_reaction", "earn_accel") and e.get("chart") != "weak"]
    res.sort(key=lambda x: x.get("date", ""), reverse=True)
    names = {"results_momentum": "good results + up 3%", "results_reaction": "up 5% on results",
             "earn_accel": "profit growth speeding up"}
    for e in res[:6]:
        buys.append(f"{e['sym']}: {names[e['sig']]} ({e['date']}), day {_sessions_since(e['date'], target)} of "
                    f"{e.get('h', 60)}")
    if len(res) > 6:
        buys.append(f"... and {len(res) - 6} more open results ideas")
    for it in (rep_ or {}).get("items") or []:
        if it.get("side") == "sell":
            warns.append(f"{it['sym']}: sell setup ({it.get('label') or 'sell side'}); sell-zone alerts lagged the "
                         "KSE-100 by about 15% over 5 sessions live (78% right)")
    cut = (target - timedelta(days=16)).strftime("%Y-%m-%d")
    locks = sorted({e["sym"] for e in sw.get("log") or [] if e.get("sig") == "lower_lock" and e.get("date", "") >= cut})
    if locks:
        warns.append(f"Closed at the lower limit in the last 2 weeks: {', '.join(locks[:10])} (lagged similar "
                     "stocks over the next 2 weeks in 72% of live cases: do not buy the drop)")
    smart = sorted({e["sym"] for e in sw.get("smart") or [] if e.get("date", "") >= cut})
    if smart:
        warns.append(f"Rally on rising futures positions: {', '.join(smart[:8])} (tested -1.3% over 3 months, "
                     "a weak warning)")
    lists = pr.get("lists") or []
    if lists and not lists[-1].get("paused"):
        L = lists[-1]
        warns.append(f"Avoid 20 ({L['date'][:7]}): {', '.join(L['avoid'])} (the model's bottom group beat the market "
                     "only 36% of the time over 3 months in tests)")
    timing = []
    if target.weekday() == 0:
        timing.append(TIMING_MONDAY)
    d = target.date()
    first3 = 0
    k = d.replace(day=1)
    while k <= d:
        if k.weekday() < 5:
            first3 += 1
        k += timedelta(days=1)
    if month_end_session(d) or first3 <= 3:
        timing.append(TIMING_TURN)
    out = []
    if buys:
        out += ["<b>Tested calls open</b> (hold to the end of the period; no target exit)"] + [esc(x) for x in buys]
    if warns:
        out += ["", "<b>Warnings (tested)</b>"] + [esc(x) for x in warns]
    if timing:
        out += ["", "<b>Timing</b>"] + [esc(x) for x in timing]
    return out


def morning(cfg: dict, dry: bool = False, force: bool = False, night: bool = False) -> None:
    """Pre-open levels for every stock researched + what is new since the close: PSX filings, headlines, board
    meetings and ex-dates. No AI call, nothing is re-valued: the evening report stays the analysis.

    night=True (22:00, Umer 9 Dec 2026: he often misses 08:40): the full message for the NEXT session (card +
    levels + news so far). The 08:40 run then only sends what is new since that night message (overnight filings
    or headlines, board meeting / ex-date of the day already listed at night are not repeated); quiet if nothing."""
    import os

    from .sources import psx
    from .telegram import Sender
    from .underdogcard import preopen_card
    st = _load()
    rep_ = st.get("report") or {}
    today = now_pkt().strftime("%Y-%m-%d")
    target = _next_session(now_pkt()) if night else now_pkt()
    tday = target.strftime("%Y-%m-%d")
    sent_key = "night_sent" if night else "morning_sent"
    followup = (not night) and st.get("night_for") == today   # last night's message already covered this session
    if not rep_.get("items"):
        # never stay silent: say why there are no levels this morning (13 Nov 2026 the owner got nothing and no reason)
        log.info("morning: no evening report to follow up")
        if not dry and not followup and st.get(sent_key) != today:
            s0 = Sender(dry)
            chat0 = os.environ.get("TELEGRAM_RESEARCH_CHAT_ID", "").strip() or s0.admin
            if chat0:
                s0._post(chat0, f"<b>Pre-open · {target:%a %d %b}</b>\nNo levels for this session: the evening Research Lab "
                                "run did not save a levels report. The next full research arrives after the close (about 18:20).",
                         False)
                st[sent_key] = today
                _save(st)
        return
    if rep_["session"] < (now_pkt() - timedelta(days=5)).strftime("%Y-%m-%d"):
        log.info("morning: the last report (%s) is too old", rep_["session"])
        return
    if st.get(sent_key) == today and not force:
        log.info("%s: already sent today", "night" if night else "morning")
        return
    if night and not force and not night_due(now_pkt()):
        log.info("night: the next session is %s; its levels go out the evening before it", f"{target:%a %d %b}")
        return
    meetings = {(b.get("company_code") or "").strip(): b for b in scs.board_meetings()
                if b.get("date") and f"{b['date']:%Y-%m-%d}" == tday}
    xdates = {(x.get("company_code") or "").strip(): x for x in scs.book_closures()
              if x.get("date") and tday <= f"{x['date']:%Y-%m-%d}" <= (target + timedelta(days=1)).strftime("%Y-%m-%d")}
    told = set(st.get("night_items") or []) if followup else set()
    news_lines: list[str] = []
    for it in rep_["items"]:
        sym, new = it["sym"], []
        try:
            new += [f"PSX filing {f['date']}: {f['title'][:90]}" for f in (psx.company(sym) or {}).get("filings", [])
                    if str(f.get("date", "")) > rep_["session"]][:2]
        except Exception:  # noqa: BLE001
            pass
        core = " ".join(w for w in re.sub(r"\b(Ltd|Limited|Company|Co|Corporation|Corp)\b\.?", "", it.get("name") or "").split()[:2])
        terms = (_cfg(cfg).get("news_terms") or {}).get(sym) or (f'"{core}"' if core else f'"{sym}"')
        for n in _news(terms + " Pakistan", days=1, n=4):
            words = [w.lower() for w in re.findall(r"[A-Za-z]{4,}", core)]
            seen = {re.sub(r"[^a-z]", "", x.lower())[:30] for x in new}
            key = re.sub(r"[^a-z]", "", n["title"].lower())[:30]
            if n["date"] >= rep_["session"] and key not in seen and not any(
                    len(set(n["title"].lower().split()) & set(x.lower().split())) >= 4 for x in new) and (
                    sym in n["title"] or (words and all(w in n["title"].lower() for w in words))):
                new.append(f"News {n['date']}: {n['title'][:100]} ({n['source']}, unverified)")
        if sym in meetings:
            b = meetings[sym]
            new.append(("Board meeting tomorrow" if night else "Board meeting today")
                       + (f" ({b.get('bm_quarter_number')})" if b.get("bm_quarter_number") else "")
                       + ": results can move the price; the levels were set before them")
        if sym in xdates:
            new.append(f"Ex-date {xdates[sym]['date']:%d %b}: the price drops by about the payout; levels are before it")
        it["new"] = new[:3]
        if night:
            st.setdefault("_told", []).extend(f"{sym}|{x[:60]}" for x in new)
        new = [x for x in new if f"{sym}|{x[:60]}" not in told and not (followup and x.startswith(("Board meeting", "Ex-date")))]
        if new:
            news_lines.append(f"<b>{sym}</b>: " + "; ".join(esc(x) for x in new[:3]))
    if followup:  # 08:40 after the night message: only what is new overnight, else nothing at all
        s = Sender(dry)
        chat = os.environ.get("TELEGRAM_RESEARCH_CHAT_ID", "").strip() or s.admin
        if news_lines and chat and not dry:
            s._post(chat, f"<b>Pre-open update · {now_pkt():%a %d %b}</b>\nNew since last night's levels message:\n"
                    + "\n".join(news_lines) + "\n\n<i>The levels themselves have not changed. Not investment advice.</i>", False)
        st["morning_sent"] = today
        _save(st)
        log.info("morning: follow-up of last night's message, %d stocks with something new", len(news_lines))
        return
    told_now = st.pop("_told", [])
    head = (f"<b>Levels for {target:%a %d %b}</b> (sent the night before)\nFrom this evening's research (close of {rep_['session']}):"
            if night else f"<b>Pre-open · {now_pkt():%a %d %b}</b>\nLevels from last night's research (close of {rep_['session']}):")
    rows = []
    for it in rep_["items"]:
        lv = (f"sell zone {it['sell_zone'][0]:,.2f} to {it['sell_zone'][1]:,.2f}, breaks below {it['exit']:,.2f}"
              if it.get("side") == "sell" and it.get("sell_zone") and it.get("exit") else
              (f"buy {it['zone'][0]:,.2f} to {it['zone'][1]:,.2f}, fails below {it['risk']:,.2f}"
               + (f", target {it['r1']:,.2f}" if it.get("r1") else "") if it.get("zone") and it.get("risk") else "no levels"))
        rows.append(f"<b>{it['sym']}</b> {it.get('label') or ''} (closed {it['close']:,.2f}): {lv}")
    extra = []
    if night:
        try:
            extra = night_extras(target, rep_)
        except Exception:  # noqa: BLE001
            log.exception("night: extra sections failed")
    text = (head + "\n" + "\n".join(rows) + "\n\n<b>New since the close</b>\n"
            + ("\n".join(news_lines) if news_lines else "No new PSX filing, headline, board meeting or ex-date for these stocks.")
            + ("\n\n" + "\n".join(extra) if extra else "")
            + "\n\n<i>Levels are from chart support and resistance (not tested); the setup comes from tested signals. "
              "Not investment advice.</i>")
    card = preopen_card(cfg, rep_, tday)
    s = Sender(dry)
    chat = os.environ.get("TELEGRAM_RESEARCH_CHAT_ID", "").strip() or s.admin
    if dry or not chat:
        out = ROOT / "out" / "lab"
        out.mkdir(parents=True, exist_ok=True)
        (out / "preopen.png").write_bytes(card)
        (out / "preopen.txt").write_text(text, encoding="utf-8")
        log.info("morning (dry run): written to %s", out)
    else:
        s._photo(chat, card, f"{'Levels for' if night else 'Pre-open levels ·'} {target:%a %d %b}", "lab_preopen")
        for part in chunks(text):
            s._post(chat, part, False)
        st[sent_key] = today
        if night:
            st["night_for"], st["night_items"] = tday, told_now
        _save(st)
    log.info("morning: %d stocks, %d with news since the close", len(rows), len(news_lines))


def wide_universe(n: int = 30, skip: list[str] | None = None) -> list[str]:
    """The n largest KSE-100 members by index weight (PSX's own table), minus the ones already in the Lab."""
    from .sources import psx
    rows = [r for r in psx.index_table("KSE100") if r.get("wtg")]
    rows.sort(key=lambda r: -r["wtg"])
    skip = set(skip or [])
    return [r["sym"] for r in rows[:n] if r["sym"] not in skip]


def wide(cfg: dict, dry: bool = False, force: bool = False) -> None:
    """AI views on trial for the 30 largest KSE-100 stocks (11 Dec 2026): five blue chips give the AI too
    little evidence to judge it in months, so every trading day it also makes and LOGS a call for the rest of
    the top 30 (calls.json -> calls_wide), scored at 5 / 20 sessions like the blue chips. Nothing is sent: the
    record (lab --record, monthly scorecard) shows whether its views separate winners from losers."""
    from . import selftest
    from .state import State
    from .telegram import Sender
    conf = _cfg(cfg)
    wc = conf.get("wide") or {}
    if not wc.get("enabled", True):
        log.info("lab wide: switched off")
        return
    if selftest.run():  # first: _index() below loads real index opens that the scoring test must not see
        log.error("lab wide: self-test failed, nothing logged")
        return
    st = _load()
    idx = _index()
    if not idx:
        log.warning("lab wide: no index data")
        return
    session = max(idx)
    if st.get("wide_last") == session and not force:
        log.info("lab wide: session %s already done", session)
        return
    if session < (now_pkt() - timedelta(days=4)).strftime("%Y-%m-%d") and not force:
        log.info("lab wide: latest session %s is old (holiday?)", session)
        return
    rows = st.setdefault("calls_wide", [])
    open_w = [x for x in rows if not all(f"r{h}" in x for h in HORIZONS)]
    if open_w:
        cache = {sym: _history(sym) for sym in {x["sym"] for x in open_w}}
        score({"calls": open_w}, idx, cache)
    syms = wide_universe(int(wc.get("n", 30)), conf.get("symbols") or [])
    if not syms:
        log.warning("lab wide: PSX index table did not answer; nothing to do")
        _save(st)
        return
    analysis.init(State(), cfg)
    shared, _, _ = _shared(cfg, idx, session, scs.kse100_view())
    with ThreadPoolExecutor(3) as ex:
        dossiers = dict(zip(syms, ex.map(lambda x: _try(dossier, x, shared, cfg), syms)))
    made, failed = [], []
    for sym in syms:
        d = dossiers.get(sym)
        c = _call_retry(d, cfg) if d else None
        if not c:
            failed.append(sym)
            continue
        cid = f"W:{sym}:{session}"
        if not any(x["id"] == cid for x in rows):
            rows.append({"id": cid, "sym": sym, "date": session, "price": d["snap"]["values"].get("price"),
                         "view": c["view"], "conf": c["confidence"], "prob": c.get("prob"), "base": _baselines(d)})
        made.append(f"{sym} {c['view'][0]}{c['confidence']}" + (f" p{c['prob']}" if c.get("prob") is not None else ""))
    st["calls_wide"] = rows[-6000:]
    if made:  # no view at all (AI down): not marked done, so a later run the same evening can try again
        st["wide_last"] = session
    _save(st)
    log.info("lab wide %s: %d views logged (%s), %d without a view (%s)", session, len(made), ", ".join(made),
             len(failed), ", ".join(failed))
    if failed and len(failed) > len(syms) // 2 and not dry:
        s = Sender(dry)
        if s.admin:
            s.send_admin(f"<b>AI trial on the top 30</b>: only {len(made)} of {len(syms)} views made today "
                         f"(AI busy or data missing). Nothing is affected; the record just grows slower.")


def _shared(cfg: dict, idx: dict, session: str, view: dict | None) -> tuple[dict, float, dict]:
    """Market-wide inputs every dossier uses (shared, 10-year required-return base, SBP snapshot)."""
    from . import context, fairvalue, flows
    from .sources import brokers
    from .state import State
    sbp_snap = State().snap("sbp")
    if not (sbp_snap or {}).get("pib"):
        try:  # no news-pipeline state (or no PIB in it): read the 10-year PIB yield from SBP directly
            from .sources import sbp
            sbp_snap = sbp.fetch()[0] or sbp_snap
        except Exception:  # noqa: BLE001
            pass
    sbp_snap = fairvalue.with_market_rf(sbp_snap)  # SBP's PIB missing: the 10-year PKRV yield (labelled)
    policy = fairvalue.risk_free(sbp_snap)  # 10-year PIB yield, else the policy rate
    end = now_pkt().replace(tzinfo=None)
    act = {r["company_code"].strip(): r for r in scs.daily_activity() if r.get("company_code")}
    shared = {"index": idx, "session": session, "tech": scs_deep.technicals(), "opinions": scs_deep.opinions(),
              "meetings": scs.board_meetings(), "xdates": scs.book_closures(), "brokers": brokers.reports(),
              "flows": flows.week(end - timedelta(days=28), end), "act": act,
              "context": context.build(State(), view, (State().snap("mk_last") or {})),
              "coe": fairvalue.coe(cfg, policy), "coe_note": fairvalue.rf_source(sbp_snap, cfg),
              "rs": _try(_rs_ranks), "regime": _try(_regime, idx), "khi_pos": _try(_khi_positions)}
    if "Karachi Stocks" not in (shared["context"] or ""):  # the state copy had no recent market pack: read it now
        km = _try(_khi_market)
        if km:
            shared["context"] = (shared["context"] or "") + "\nMarket data from Karachi Stocks (Business Recorder):\n" + "\n".join(
                f"- {x}" for x in km)
    return shared, policy, sbp_snap


def run(cfg: dict, dry: bool = False, force: bool = False, symbols: list[str] | None = None,
        only: bool = False) -> None:
    """Daily (after the close): calls for the blue chips and the underdog scan every trading day, logged and
    scored; a card is SENT only when something matters (see _bluechip_reasons / _underdog_reasons), plus a
    Friday roundup. only=True with symbols: full analysis of those stocks now, always sent."""
    import os

    from . import selftest, underdog
    from .labcard import lab_card
    from .state import State
    from .telegram import Sender
    from .underdogcard import radar_card, watch_card
    conf = _cfg(cfg)
    s = Sender(dry)
    chat = os.environ.get("TELEGRAM_RESEARCH_CHAT_ID", "").strip() or s.admin

    def send(text: str | None, cards: list[tuple[str, bytes, str]]) -> None:
        if s.dry or not chat:
            out = ROOT / "out" / "lab"
            out.mkdir(parents=True, exist_ok=True)
            for name, png, _ in cards:
                (out / f"{name}.png").write_bytes(png)
            if text:
                (out / "summary.txt").write_text(text, encoding="utf-8")
            log.info("lab (dry run): %d cards in %s", len(cards), out)
            return
        for part in chunks(text or ""):
            s._post(chat, part, False)
        for name, png, cap in cards:
            s._photo(chat, png, cap[:1000], f"lab_{name}")

    bad = selftest.run()
    if bad:
        log.error("lab: self-test failed, nothing sent")
        if not dry and s.admin:
            s.send_admin("<b>Research Lab paused today: self-test failed</b>\n" + "\n".join(esc(b) for b in bad[:8])
                         + "\nNothing was sent, so no wrong number reached you.")
        return
    st = _load()
    idx = _index()
    if not idx:
        log.warning("lab: no index data")
        return
    session = max(idx)
    if only:  # on request: dated today only if PSX trades today (at night or at the weekend: the last session)
        from . import watchers
        if watchers.view_session(scs.kse100_view(), State(), now_pkt()) == "today":
            session = now_pkt().strftime("%Y-%m-%d")
    if not only:
        if st.get("last") == session and not force:
            log.info("lab: session %s already done", session)
            return
        if session < (now_pkt() - timedelta(days=4)).strftime("%Y-%m-%d") and not force:
            log.info("lab: latest session %s is old (holiday?)", session)
            return
    syms = symbols or conf.get("symbols") or ["FFC", "UBL", "MEBL", "ENGROH", "OGDC"]
    view = scs.kse100_view()
    analysis.init(State(), cfg)
    shared, policy, sbp_snap = _shared(cfg, idx, session, view)
    with ThreadPoolExecutor(3) as ex:
        dossiers = dict(zip(syms, ex.map(lambda x: _try(dossier, x, shared, cfg), syms)))
    if not only:
        score(st, idx, {x: d["px"] for x, d in dossiers.items() if d})
        try:  # first run of a new month: last month's public scorecard on the channel
            from . import scorecard
            scorecard.monthly(cfg, st, s, session)
        except Exception:  # noqa: BLE001
            log.exception("scorecard failed")
    sb = scoreboard(st)
    sent = st.setdefault("sent", {})
    out_cards: list[tuple[str, bytes, str]] = []
    notes: list[str] = []
    views: list[str] = []
    report: list[dict] = []
    if only:
        g_bc = ai_guard(st.get("calls") or [])
    else:
        g_bc, _, gnotes = _guard_notes(st)
        notes += gnotes
    for sym in syms:
        d = dossiers.get(sym)
        if not d:
            notes.append(f"{sym}: data could not be collected")
            continue
        c = _call_retry(d, cfg)
        if not c:
            notes.append(f"{sym}: no view (AI unavailable or its text failed the number check)")
            if only:  # on request the card still goes out, with every rule-based part
                try:
                    from .scan import _last_result
                    d["fv_rank"], d["kicker"] = None, "Research Lab · on request"
                    d["setup"] = levels.setup(d, None, None, _last_result(sym, session))
                    _size(d)
                    out_cards.append((sym, lab_card(cfg, d, NO_CALL, sb, session), f"{sym} · on request (no AI view)"))
                except Exception:  # noqa: BLE001
                    log.exception("lab card %s failed", sym)
            continue
        entry = {"id": f"{sym}:{session}", "sym": sym, "date": session, "price": d["snap"]["values"].get("price"),
                 "view": c["view"], "conf": c["confidence"], "prob": c.get("prob"), "headline": c["headline"],
                 "base": _baselines(d)}
        if only:
            entry["on_demand"] = True
        if not any(x["id"] == entry["id"] for x in st["calls"]):
            st["calls"].append(entry)
        views.append(f"<b>{sym}</b>: {c['view']} ({c['confidence']}/5). {esc(c['headline'])}")
        try:
            from .scan import _last_result
            d["setup"] = levels.setup(d, None if g_bc else c, None, _last_result(sym, session))
            _size(d)
            report.append(_report_item(d, None if g_bc else c, None))
        except Exception:  # noqa: BLE001
            log.exception("lab setup %s failed", sym)
        why = ["on request"] if only else _bluechip_reasons(d, c, sent.get(sym), session)
        if g_bc:   # a paused view is not a reason to send a card (events still are)
            why = [w for w in why if not w.startswith(("first view", "view changed", "confidence"))]
        if not why or not d.get("setup"):
            continue
        d["fv_rank"] = None
        try:
            out_cards.append((sym, lab_card(cfg, d, PAUSED_CALL if g_bc else c, sb, session), f"{sym} · {'; '.join(why)}"))
        except Exception:  # noqa: BLE001
            log.exception("lab card %s failed", sym)
            continue
        if not only:
            prev = sent.get(sym) or {}
            evs = set(prev.get("events", [])) | {f"bm:{w.split()[-1]}" for w in why if w.startswith("board meeting")} | {
                f"ex:{w.split()[-1]}" for w in why if w.startswith("ex-date")}
            sent[sym] = {"view": c["view"], "conf": c["confidence"], "date": session, "events": sorted(evs)[-10:]}
        notes.append(f"<b>{sym}</b>: {c['view']} ({c['confidence']}/5), {'; '.join(why)}"
                     + (f". {_levels_line(d['setup'])}" if d.get("setup") else ""))
    # ---- underdogs: scan every day, send only on a trigger or a change in a watched stock
    ud_conf = conf.get("underdog") or {}
    scan_text = None
    friday = now_pkt().weekday() == 4
    if ud_conf.get("enabled", True):
        try:
            if only:
                r = {"watch": underdog.details_for(cfg, session, policy, syms), "skipped": {}}
            else:
                r = underdog.radar(cfg, session, policy)
            ud = st.setdefault("ud_state", {})
            for w in r["watch"]:
                why = ["on request"] if only else _underdog_reasons(w, ud.get(w["sym"]))
                if w.get("trigger"):
                    st.setdefault("underdog", []).append({"id": f"UD:{w['sym']}:{session}", "sym": w["sym"], "date": session,
                                                          "price": w["price"], "view": "Outperform", "pb": w["fv"].get("pb")})
                if not only:
                    ud[w["sym"]] = {"zone": underdog.zone_state(w), "ttm": w.get("ttm"), "date": session}
                if why:
                    out_cards.append((f"ud_{w['sym']}", watch_card(cfg, w, session), f"{w['sym']} · {'; '.join(why)}"))
                    notes.append(f"<b>{w['sym']}</b> (underdog): {'; '.join(why)}")
            if (friday or force) and not only:
                out_cards.append(("radar", radar_card(cfg, r), "Underdog radar · weekly"))
            dconf = conf.get("distress") or {}
            if (not only and dconf.get("enabled", True)
                    and (force or dconf.get("every", "day") != "month" or st.get("distress_month") != session[:7])):
                st["distress_month"] = session[:7]
                try:  # distressed asset-heavy watch: a few names a day, every figure checked (distress.py)
                    from . import distress
                    from .underdogcard import distress_card
                    dr = distress.scan(cfg, r, st, session)
                    if dr["list"]:
                        out_cards.append(("distress", distress_card(cfg, dr), f"Distressed asset-heavy watch · {session}"))
                        notes.append(distress.text(dr))
                except Exception:  # noqa: BLE001
                    log.exception("distressed asset watch failed")
            if not only:
                try:  # long term: the December Buffett 10 (once a year) and the Friday check of saved holdings
                    from . import longterm
                    made = longterm.yearly(cfg, r, session, force=os.environ.get("LAB_BUFFETT") == "1")
                    if made:
                        card_, text_ = made
                        if card_:
                            out_cards.append(("buffett10", card_, f"Buffett 10 · {session[:4]}"))
                        notes.append(text_)
                    hc = longterm.holdings_check(cfg, session, force=force)
                    if hc:
                        notes.append(hc)
                except Exception:  # noqa: BLE001
                    log.exception("long-term checks failed")
            if not only:
                try:  # Value Watch for the community: weekly on the channel, and when a share newly passes every check
                    from . import valuewatch
                    valuewatch.run(cfg, r, session, sbp_snap.get("policy_rate") if sbp_snap else None, idx.get(session), s)
                except Exception:  # noqa: BLE001
                    log.exception("value watch failed")
            if not only and ud_conf.get("daily_scan", True):
                from . import scan
                from .underdogcard import scan_card
                open_sc = [x for x in st.get("calls_scan", []) + st.get("calls_scan_ai", [])
                           if not all(f"r{h}" in x for h in HORIZONS)]
                if open_sc:
                    score({"calls": open_sc}, idx, {x["sym"]: _history(x["sym"]) for x in open_sc[-40:]})
                sc = scan.build(cfg, session, r, st, idx)
                sc["record"] = scan_record(st)
                lvl = _try(level_record, idx)
                if lvl:
                    sc["record"] += " " + lvl
                out_cards.insert(0, ("scan", scan_card(cfg, sc), f"Daily stock scan · {session}"))
                scan_text = scan.text(sc) + f"\n\n<i>{esc(sc['record'])}</i>"
                picks = _scan_picks(sc, st, sorted(idx), syms, int(ud_conf.get("research_max", 6)))
                g_sc = ai_guard(st.get("calls_scan_ai") or [])   # after today's scoring of open scan calls
                if bool(g_sc) != bool((st.get("ai_guard") or {}).get("scan")):
                    notes.append(f"<b>AI views on scan stocks paused</b> (still logged): {g_sc}." if g_sc else
                                 "<b>AI views on scan stocks back on</b>: the live record no longer fails the guard.")
                st.setdefault("ai_guard", {})["scan"] = g_sc
                if picks:
                    def _safe_dossier(x):  # one stock's bad data must not stop the others
                        try:
                            return dossier(x["sym"], shared, cfg)
                        except Exception:  # noqa: BLE001
                            log.exception("scan research dossier %s failed", x["sym"])
                            return None
                    with ThreadPoolExecutor(3) as ex:
                        sd = dict(zip([x["sym"] for x in picks], ex.map(_safe_dossier, picks)))
                    rlines, pos = [], 1
                    for it in picks:
                        sym, d = it["sym"], sd.get(it["sym"])
                        if not d:
                            rlines.append(f"{sym}: data could not be collected")
                            continue
                        c = _call_retry(d, cfg) if ud_conf.get("scan_ai", True) else None
                        # paused, or switched off (live record 30% right, 11 Dec 2026): logged, not shown, no vote
                        shown = None if (g_sc or not ud_conf.get("scan_ai_show", True)) else c
                        d["kicker"], d["fv_rank"] = "Research Lab · daily scan", None
                        d["setup"] = levels.setup(d, shown, it, scan._last_result(sym, session))
                        _size(d)
                        try:
                            card = lab_card(cfg, d, shown or (PAUSED_CALL if c else NO_CALL), sb, session)
                        except Exception:  # noqa: BLE001
                            log.exception("scan research card %s failed", sym)
                            continue
                        out_cards.insert(pos, (f"scan_{sym}", card, f"{sym} · {levels.SECTION.get(it['kind'])}"))
                        pos += 1
                        st["scan_research"][sym] = {"date": session, "kind": it["kind"]}
                        report.append(_report_item(d, shown, it))
                        if c:
                            st.setdefault("calls_scan_ai", []).append(
                                {"id": f"SA:{sym}:{session}", "sym": sym, "date": session, "price": d["snap"]["values"].get("price"),
                                 "view": c["view"], "conf": c["confidence"], "prob": c.get("prob"), "kind": it["kind"], "setup": d["setup"]["score"],
                                 "base": _baselines(d)})
                        rlines.append(f"<b>{sym}</b> ({levels.SECTION.get(it['kind'])}): "
                                      + ("AI view logged, not shown; " if c and not shown else f"AI {c['view']} {c['confidence']}/5; " if c else "no AI view; ")
                                      + _levels_line(d["setup"]))
                    if rlines:
                        scan_text += "\n\n<b>Full research on today's scan stocks</b> (one card each)\n" + "\n".join(rlines)
            open_ud = [x for x in st.get("underdog", []) if not all(f"r{h}" in x for h in HORIZONS)]
            if open_ud and not only:
                score({"calls": open_ud}, idx, {x["sym"]: _history(x["sym"]) for x in open_ud})
            if r["skipped"]:
                log.info("lab: %d stocks not shown because a data check failed", len(r["skipped"]))
        except Exception:  # noqa: BLE001  the blue-chip part must still go out
            log.exception("lab: underdog radar failed")
            notes.append("Underdog scan could not be completed today.")
    if not only:
        st["last"] = session
        st["report"] = {"session": session, "made": now_pkt().strftime("%Y-%m-%d %H:%M"), "items": report}
    # ---- what goes out: only the cards that matter; Friday adds the roundup
    head = f"<b>Research Lab · {session}</b>" + (" · on request" if only else "")
    if (friday or force) and not only:
        text = (head + " · weekly roundup\nOne-month views versus the KSE-100 (made every day, sent when they change):\n\n"
                + ("\n\n".join(views) or "No views could be made today (the AI was unavailable).")
                + f"\n\n<i>{record_line(sb)}</i>"
                + ("\n\nToday: " + "\n".join(notes) if notes else ""))
    elif out_cards or only:
        text = head + "\n" + "\n".join(notes) if notes else head
    else:
        text = None
    if scan_text:  # the daily scan goes out every trading day; other cards only when something matters
        text = scan_text + ("\n\n" + text if text and text != head else "")
    if text or out_cards:
        send(text, out_cards)
        log.info("lab: sent %d cards", len(out_cards))
    else:
        log.info("lab: nothing changed today, nothing sent (views logged for scoring)")
    if not only and not dry:
        try:  # the brokers' new notes are read every evening; their track record goes out on Fridays
            from . import brokercalls
            brokercalls.daily(cfg, s, session, st)
        except Exception:  # noqa: BLE001
            log.exception("broker track record failed")
    if not dry:
        _save(st)
