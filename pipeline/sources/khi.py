"""Karachi Stocks (www.khistocks.com, Business Recorder's market data site): readers for every data family the
site offers. Mapped 7 Dec 2026 (docs/khistocks.md lists every section, endpoint, field and how we use it).

The site is CodeIgniter behind Cloudflare; pages load their data with small AJAX calls that answer plain JSON:
DataTables POST endpoints (/ajax/<name>) take `from` / `to` (YYYY-MM-DD) and a filter whose "everything" value
is the word 'all' (an empty filter returns nothing); chart endpoints (/<page>/chartdata) return [{rate, dt}].
Everything here is public market data. Always credited as CREDIT where it is shown.

Rules (same as our other sources):
- one session (common.http), browser headers, timeouts; one shared breaker key: 3 failures in a row pause the
  whole site 30 minutes; a 403 (Cloudflare refusing us, as ksealert does since Nov 2026) pauses it 6 hours.
- a short gap between requests (polite; the site is a small Business Recorder property).
- memo per (endpoint, arguments) with a time-to-live, so a run never asks twice for the same thing.
- every reader returns None / [] / {} when the site or its layout fails; callers never crash on it.
- numbers are parsed with num() ("1,234.50", "(12.3)", "-", "" -> float / None); values that fail a sanity check
  are dropped, never guessed.
"""
from __future__ import annotations

import json
import re
import threading
import time
from datetime import date, datetime, timedelta
from html import unescape

from ..common import BREAKER, http, log

BASE = "https://www.khistocks.com/"
CREDIT = "Karachi Stocks (Business Recorder)"
KEY = "khistocks"
GAP = 0.8          # seconds between two requests to the site
_LOCK = threading.Lock()
_LAST = [0.0]
_MEMO: dict[tuple, tuple[float, object]] = {}

HEADERS = {"X-Requested-With": "XMLHttpRequest", "Referer": BASE, "Accept": "application/json, text/javascript, */*"}


# ---------------------------------------------------------------- plumbing
_CFG: dict = {}


def enabled(part: str = "") -> bool:
    """config.yaml `khistocks:` switches: enabled (the whole site) and one per use (brokers, context, lab, sotd,
    archive, fair_value, portfolio). Missing = on."""
    if not _CFG:
        try:
            from ..common import load_config
            _CFG.update(load_config().get("khistocks") or {"enabled": True})
        except Exception:  # noqa: BLE001
            _CFG["enabled"] = True
    return bool(_CFG.get("enabled", True)) and (not part or bool(_CFG.get(part, True)))


def _fetch(path: str, data: dict | None = None, timeout: float = 30) -> str | None:
    if BREAKER.paused(KEY):
        return None
    with _LOCK:  # polite: one request at a time, a short gap between them
        wait = GAP - (time.time() - _LAST[0])
        if wait > 0:
            time.sleep(wait)
        _LAST[0] = time.time()
    try:
        s = http()
        r = (s.post(BASE + path, data=data, headers=HEADERS, timeout=timeout) if data is not None
             else s.get(BASE + path, headers=HEADERS, timeout=timeout))
        if r.status_code == 403:
            BREAKER.bad(KEY, fails=1, pause=6 * 3600)
            log.warning("khistocks refused us (403): paused 6 hours")
            return None
        r.raise_for_status()
    except Exception as e:  # noqa: BLE001
        BREAKER.bad(KEY, pause=1800)
        log.warning("khistocks %s failed: %s", path.split("?")[0], e)
        return None
    BREAKER.ok(KEY)
    return r.text


def _memo(ttl: float):
    def deco(fn):
        def wrap(*a, **k):
            key = (fn.__name__, a, tuple(sorted(k.items())))
            hit = _MEMO.get(key)
            if hit and time.time() - hit[0] < ttl:
                return hit[1]
            out = fn(*a, **k)
            if out:  # failures are not remembered: the next call may succeed
                _MEMO[key] = (time.time(), out)
            return out
        wrap.__name__ = fn.__name__
        wrap.__doc__ = fn.__doc__
        return wrap
    return deco


def _json(path: str, data: dict | None = None, timeout: float = 30):
    t = _fetch(path, data, timeout)
    if not t:
        return None
    try:
        return json.loads(t)
    except ValueError:
        log.warning("khistocks %s: not JSON (%s)", path.split("?")[0], t[:80].replace("\n", " "))
        return None


def _table(path: str, timeout: float = 40, **filters) -> list:
    """A DataTables endpoint: all rows (length -1) for the given filters."""
    body = {"draw": 1, "start": 0, "length": -1, "search[value]": "", "search[regex]": "false"}
    body.update(filters)
    j = _json(path, body, timeout)
    if isinstance(j, dict):
        return j.get("data") or []
    return j if isinstance(j, list) else []


def num(v) -> float | None:
    """'1,234.50' -> 1234.5; '(12.3)' -> -12.3; '', '-', 'N/A', None -> None."""
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = unescape(str(v)).replace(",", "").replace("\xa0", " ").strip()
    neg = s.startswith("(") and s.endswith(")")
    s = s.strip("()% ")
    try:
        x = float(s)
    except ValueError:
        return None
    return -x if neg else x


def text(v) -> str:
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", str(v or "")))).strip()


def sym_of(html: str) -> str:
    """Ticker from a company-profile link ('.../company-profile/FFC.html')."""
    m = re.search(r"company-profile/([A-Z0-9.&-]+)\.html", html or "")
    return m.group(1) if m else ""


_DATE_FORMATS = ("%Y-%m-%d", "%b %d, %Y", "%a, %b %d, %Y", "%B %d, %Y", "%b %d, %y", "%d %b %Y", "%b, %Y", "%b %d %Y")


def day(v) -> date | None:
    """'2026-12-04', 'Dec 04, 2026', 'Tue, Nov 17th, 2026', 'Dec 7th, 2026', 'Nov 10, 26' -> date."""
    s = re.sub(r"(\d)(st|nd|rd|th)\b", r"\1", text(v))
    for f in _DATE_FORMATS:
        try:
            return datetime.strptime(s, f).date()
        except ValueError:
            continue
    return None


def _ymd(d) -> str:
    return d if isinstance(d, str) else f"{d:%Y-%m-%d}"


# ---------------------------------------------------------------- research reports (broker PDFs)
def _report(r: dict) -> dict | None:
    d = day(r.get("filedate"))
    if not d or not r.get("headline"):
        return None
    url = (f"{BASE}assets/research_reports/sectorwise/{r.get('sectorid')}/{r.get('filedate')}/"
           f"{r.get('pubid')}-{r.get('filename')}")
    title = text(r["headline"])
    low = title.lower()
    kind = ("technical" if "technical" in low else "daily" if re.search(r"highlight|morning|daily|investor watch|market wrap", low)
            else "economy" if re.search(r"economy|monetary|cpi|inflation|budget|current account", low) else "company")
    return {"date": datetime(d.year, d.month, d.day), "broker": text(r.get("pubname")), "title": title,
            "url": url, "kind": kind, "sector_id": r.get("sectorid"), "source": CREDIT}


@_memo(3600)
def research_day(d: str) -> list[dict]:
    """Broker research notes filed on one day (AHL, JS Global, Topline, Next Capital, ...)."""
    rows = _table("ajax/getresearchreport", id="", report_date=d, sectorid="")
    return [x for x in (_report(r) for r in rows) if x]


def research_reports(days: int = 7, today: date | None = None) -> list[dict]:
    """[{date, broker, title, url, kind, sector_id, source}] newest first, the last `days` calendar days."""
    t = today or date.today()
    out = []
    for i in range(days):
        d = t - timedelta(days=i)
        if d.weekday() == 6:  # nothing is filed on Sundays
            continue
        out += research_day(f"{d:%Y-%m-%d}")
        if BREAKER.paused(KEY):
            break
    return sorted(out, key=lambda r: r["date"], reverse=True)


# ---------------------------------------------------------------- leverage: MTS, MFS, futures open interest
def parse_leverage(html: str) -> dict:
    t = text(html)
    out: dict = {"source": CREDIT}
    if m := re.search(r"Updated on:\s*([A-Z][a-z]{2} \d{1,2}, \d{4})", t):
        out["as_of"] = f"{day(m.group(1)):%Y-%m-%d}"
    for key, lab in (("mts_bn", "MTS"), ("mfs_bn", "MFS"), ("foi_bn", "Futures Open interest"), ("total_bn", "Total")):
        if m := re.search(rf"(?<![A-Za-z]){lab}\s+([\d,.]+)\s", t):
            out[key] = num(m.group(1))
    for key, lab in (("top_mts", "Top 5 MTS Companies"), ("top_mfs", "Top 5 MFS Companies"),
                     ("top_foi", "Top 5 Futures Open Interest")):
        i = t.rfind(lab)
        if i < 0:
            continue
        seg = t[i + len(lab):].split("Detailed View")[0]
        out[key] = [(s, num(v)) for s, v in re.findall(r"\b([A-Z][A-Z0-9]{1,9}(?: - [A-Z]{3}[A-Z]?)?)\s+([\d,]+\.\d+)", seg)][:5]
    return out


@_memo(1800)
def leverage() -> dict:
    """Market leverage (PKR bn): MTS, MFS, futures open interest, total; top 5 names each; as_of date."""
    t = _fetch("ajax/leverageMarket")
    out = parse_leverage(t) if t else {}
    if out.get("total_bn") and out.get("mts_bn") is not None and not 0 < out["total_bn"] < 2000:
        return {}
    return out if out.get("total_bn") else {}


def _mts_row(r: dict) -> dict:
    return {"sym": text(r.get("ksecode")), "date": f"{day(r.get('d_date')):%Y-%m-%d}" if day(r.get("d_date")) else "",
            "open_amt": num(r.get("open_mst_amt_before_rel")), "net_amt": num(r.get("net_open_mts_amt")),
            "net_vol": num(r.get("net_open_mts_vol")), "new_amt": num(r.get("cur_day_mts_amt")),
            "released_amt": num(r.get("cur_day_rel_amt")), "pct": num(r.get("mts_open_percentage")),
            "rate": num(r.get("weighted_avg"))}


@_memo(3600)
def mts(sym: str = "", frm: str = "", to: str = "") -> list[dict]:
    """Margin Trading System open positions (amount financed, % of the market's MTS book, financing rate %).
    No dates = the latest day. sym = one stock's history."""
    return [_mts_row(r) for r in _table("ajax/mts_rates", kseid=sym, **{"from": frm, "to": to})]


@_memo(3600)
def mfs(sym: str = "", frm: str = "", to: str = "") -> list[dict]:
    """Margin Financing System positions: net open value and the % of free float financed."""
    return [{"sym": sym_of(r.get("company")) or text(r.get("ksecode")),
             "date": f"{day(r.get('d_date')):%Y-%m-%d}" if day(r.get("d_date")) else "",
             "net_val": num(r.get("net_open_pos_val")), "pct": num(r.get("percentage")),
             "pct_ff": num(r.get("per_of_free_float_financed")), "rate": num(r.get("markup_weighted_avg"))}
            for r in _table("ajax/mfs_rates", kseid=sym, **{"from": frm, "to": to})]


@_memo(3600)
def futures_oi(sym: str = "", frm: str = "", to: str = "") -> list[dict]:
    """Deliverable futures open interest by contract: contracts, shares, Rs, % of free float."""
    out = []
    for r in _table("ajax/future_open_rates", kseid=sym, **{"from": frm, "to": to}):
        code = text(r.get("ksecode"))
        out.append({"sym": code.split("-")[0].strip(), "contract": code.replace(" ", ""),
                    "date": f"{day(r.get('ddate')):%Y-%m-%d}" if day(r.get("ddate")) else "",
                    "contracts": num(r.get("noofcontract")), "shares": num(r.get("no_of_share")),
                    "oi_rs": num(r.get("open_interest_rs")), "free_float": num(r.get("free_float")),
                    "pct_ff": num(r.get("percentage_free_float"))})
    return out


def by_stock(rows: list[dict], field: str) -> dict[str, float]:
    """Sum a field per stock over futures contracts / MTS rows of ONE day (the latest date in rows)."""
    if not rows:
        return {}
    last = max(r["date"] for r in rows)
    out: dict[str, float] = {}
    for r in rows:
        if r["date"] == last and r.get(field) is not None:
            out[r["sym"]] = out.get(r["sym"], 0.0) + r[field]
    return out


# ---------------------------------------------------------------- clearing: delivery (settlement) %
@_memo(3600)
def settlement(frm: str = "", to: str = "") -> list[dict]:
    """Per stock per day: traded vs settled (delivered) volume and value, % delivered. No dates = last 20 days."""
    out = []
    for r in _table("ajax/clearance_settlmnt/", timeout=60, **{"from": frm, "to": to, "index": "all"}):
        s = sym_of(r.get("company"))
        if not s:
            continue
        out.append({"sym": s, "date": r.get("date") or "", "vol": num(r.get("tradevolume")), "value": num(r.get("tradedvalue")),
                    "set_vol": num(r.get("settlmntvolume")), "set_value": num(r.get("settlmntvalue")),
                    "pct_vol": num(r.get("percvolume")), "pct_value": num(r.get("percvalue"))})
    return out


@_memo(3600)
def settlement_hist(sym: str, frm: str, to: str) -> list[tuple[str, float]]:
    """[(date 'Nov 10, 26', % of traded volume delivered)] for one stock."""
    j = _json("clearance_settlement/chartdata", {"ksecode": sym, "uinvalper": "cns_uin_pervolume", "from": frm, "to": to})
    out = []
    for r in j or []:
        d, v = day(r.get("dtt")), num(r.get("rate"))
        if d and v is not None and 0 <= v <= 100:
            out.append((f"{d:%Y-%m-%d}", v))
    return sorted(set(out))


def delivery_line(sym: str, rows: list[dict]) -> str:
    """'Delivered 57% of traded volume on 4 Dec (20-day average 71%)' from settlement history rows."""
    h = [(d, v) for d, v in rows]
    if len(h) < 5:
        return ""
    last, avg = h[-1], sum(v for _, v in h[-21:-1]) / len(h[-21:-1])
    word = "below" if last[1] < avg - 10 else "above" if last[1] > avg + 10 else "near"
    return (f"Delivered {last[1]:.0f}% of traded volume on {datetime.strptime(last[0], '%Y-%m-%d'):%d %b} "
            f"({word} its {len(h[-21:-1])}-day average of {avg:.0f}%; low delivery = more same-day trading)")


# ---------------------------------------------------------------- index valuation and market breadth
@_memo(6 * 3600)
def index_pe(index: str = "Brindex100", frm: str = "2010-01-01", to: str = "") -> list[tuple[str, float, float]]:
    """[(date, index close, trailing P/E)] daily since Aug 2020. BRIndex100 / BRIndex30 (Business Recorder's indices,
    free-float weighted, close to KSE-100 / KSE-30 in make-up)."""
    j = _json("ajax/index_pe", {"id": index, "from": frm, "to": to or f"{date.today():%Y-%m-%d}"}, timeout=60)
    rows = (j or {}).get("data") if isinstance(j, dict) else None
    out = []
    for r in rows or []:
        pe, c = num(r.get("pe")), num(r.get("close"))
        if r.get("date") and pe and 1 < pe < 60:
            out.append((r["date"], c, pe))
    return sorted(out)


def pe_summary(rows: list[tuple[str, float, float]]) -> dict:
    """Latest P/E vs its own history: median, percentile (share of days it was cheaper), min, max, since."""
    if len(rows) < 120:
        return {}
    pes = sorted(p for _, _, p in rows)
    last = rows[-1][2]
    below = sum(1 for p in pes if p < last) / len(pes) * 100
    return {"date": rows[-1][0], "pe": last, "median": pes[len(pes) // 2], "pct": below, "min": pes[0], "max": pes[-1],
            "since": rows[0][0], "n": len(pes)}


@_memo(3600)
def breadth(frm: str = "", to: str = "") -> list[dict]:
    """Exchange statistics per day: trades, advancers, decliners, unchanged, traded. No dates = last 20 days."""
    out = []
    for r in _table("ajax/exchange_statistics/", **{"from": frm, "to": to}):
        if r.get("date"):
            out.append({"date": r["date"], "trades": num(r.get("trades")), "up": num(r.get("up")),
                        "down": num(r.get("down")), "same": num(r.get("static")), "traded": num(r.get("traded"))})
    return sorted(out, key=lambda r: r["date"])


@_memo(1800)
def sector_summary(trade_date: str = "", sid: str = "") -> dict:
    """One sector on one day: up / down / unchanged, volume vs previous, and its companies (sid from sectors())."""
    j = _json(f"ajax/sectors_companies/?trade_date={trade_date}&sid={sid}")
    return j if isinstance(j, dict) and j.get("sector") else {}


@_memo(86400)
def index_weights() -> list[dict]:
    """BRIndex30 members: weight % and beta (Business Recorder's index page)."""
    j = _json("ajax/weightage_beta")
    out = []
    for r in (j or {}).get("data") or []:
        if len(r) >= 5:
            out.append({"sym": r[1], "name": r[2], "weight": num(r[3]), "beta": num(r[4])})
    return out


# ---------------------------------------------------------------- company data
@_memo(7 * 86400)
def company_info(sym: str) -> dict:
    """brcode (site id), listing year, year-end month, paid-up capital, face value, board, CEO, website, address."""
    j = _json(f"company/getcompinfo/{sym}")
    r = (j or [None])[0] if isinstance(j, list) else None
    if not r:
        return {}
    return {"brcode": r.get("brcode"), "sym": r.get("ksecode"), "name": r.get("fullname") or r.get("company_name"),
            "listing_year": r.get("listing_year"), "year_end": r.get("year_end"), "paid_up": num(r.get("paidupcapital")),
            "face_value": num(r.get("paidupvalue")), "board": r.get("board_name"), "ceo": text(r.get("representative_name")),
            "ceo_title": text(r.get("representative_designation")), "website": text(r.get("website")),
            "address": text(r.get("address")), "email": text(r.get("email"))}


@_memo(86400)
def financials(sym: str) -> dict:
    """Up to ~23 years of yearly statements (company / standalone figures, Rs; newest first, as the site gives them):
    {'years': ['2025', ...], 'Sales': [...], 'PAT': [...], 'EPS': [...], 'Shareholder Equity': [...], ratios ...}.
    Sections: balance sheet, income statement, cash flow, equity (dividends), ratios."""
    j = _json("company/financial_data_br", {"iksecode": sym}, timeout=45)
    if not isinstance(j, dict):
        return {}
    out: dict = {}
    for sec in ("balance_sheet", "income_statement", "cash_flow", "equity", "ratio"):
        data = ((j.get(sec) or {}).get("data") or {})
        years = data.get("Year") or []
        if years and not out.get("years"):
            out["years"] = [str(y) for y in years]
        for k, vals in data.items():
            if k == "Year" or not isinstance(vals, list):
                continue
            if len(vals) != len(years) or len(vals) != len(out["years"]):
                continue  # a section with a different set of years (SYS, 9 Dec 2026) would misalign the columns
            name = re.sub(r"\s+", " ", k.replace("*", "")).strip()
            out[name] = [num(v) for v in vals]
    if not out.get("years"):
        return {}
    return check_financials(out)


def check_financials(f: dict) -> dict:
    """Drop years whose statements contradict themselves (equity > assets, EPS sign vs PAT sign); note it."""
    yrs, bad = f["years"], []

    def at(k, i):
        v = f.get(k) or []
        return v[i] if i < len(v) else None
    for i, y in enumerate(yrs):
        a, e = at("Total Assets", i), at("Shareholder Equity", i)
        p, eps = at("PAT", i), at("EPS", i)
        if a and e and e > a * 1.001:
            bad.append(y)
        elif p and eps and (p > 0) != (eps > 0) and abs(eps) > 0.05:
            bad.append(y)
    f["bad_years"] = bad
    return f


def fin_series(f: dict, name: str, n: int = 10) -> list[tuple[str, float]]:
    """[(year, value)] oldest first for the last n good years."""
    if not f or name not in f:
        return []
    out = [(y, v) for y, v in zip(f["years"], f[name]) if v is not None and y not in f.get("bad_years", [])]
    return list(reversed(out[:n]))


def fin_lines(f: dict, price: float | None = None) -> list[str]:
    """Long-run facts from the yearly statements (10 years): ROE range, payout, debt, cash vs profit, growth."""
    if not f:
        return []
    L = []
    roe = fin_series(f, "Return on Equity (%)")
    if len(roe) >= 5:
        vals = [v for _, v in roe]
        L.append(f"ROE over {len(roe)} years ({roe[0][0]}-{roe[-1][0]}): median {sorted(vals)[len(vals) // 2]:.0f}%, "
                 f"lowest {min(vals):.0f}%, highest {max(vals):.0f}%, latest {vals[-1]:.0f}%")
    pat = fin_series(f, "PAT")
    if len(pat) >= 6 and pat[0][1] and pat[0][1] > 0 and pat[-1][1] and pat[-1][1] > 0:
        yrs = len(pat) - 1
        g = ((pat[-1][1] / pat[0][1]) ** (1 / yrs) - 1) * 100
        losses = sum(1 for _, v in pat if v < 0)
        L.append(f"Profit after tax grew {g:+.1f}% a year over {yrs} years (Rs {pat[0][1] / 1e9:,.1f} bn in {pat[0][0]} to "
                 f"Rs {pat[-1][1] / 1e9:,.1f} bn in {pat[-1][0]}); loss years: {losses}")
    pay = fin_series(f, "Payout (%)")
    if len(pay) >= 5:
        vals = [v for _, v in pay if 0 <= v <= 300]
        if vals:
            L.append(f"Dividend payout: median {sorted(vals)[len(vals) // 2]:.0f}% of profit over {len(vals)} years")
    ocf, pat10 = dict(fin_series(f, "Operating Cash Flow")), dict(fin_series(f, "PAT"))
    common = [y for y in ocf if y in pat10 and pat10[y]]
    if len(common) >= 5:
        tot_c, tot_p = sum(ocf[y] for y in common[-5:]), sum(pat10[y] for y in common[-5:])
        if tot_p > 0:
            L.append(f"Cash from operations was {tot_c / tot_p * 100:.0f}% of profit over the last 5 years "
                     f"({common[-5]}-{common[-1]}; above 80% = profits turn into cash)")
    # borrowings only (interest-bearing long + short term) over equity; the site's own "debt to equity" counts
    # every liability, as scstrade's does, which makes cash-rich companies with payables look indebted
    lt, st_, eq = (dict(fin_series(f, k, 3)) for k in ("Interest Bearing Long Term Liability",
                                                         "Interest Bearing Short Term Liability", "Shareholder Equity"))
    if eq:
        y = max(eq)
        if eq[y] and eq[y] > 0 and (y in lt or y in st_):
            debt = (lt.get(y) or 0) + (st_.get(y) or 0)
            L.append(f"Borrowings Rs {debt / 1e9:,.1f} bn = {debt / eq[y] * 100:.0f}% of equity ({y} year end)")
    bv = fin_series(f, "Book Value per Share", 1)
    if bv and price:
        L.append(f"Book value per share Rs {bv[-1][1]:,.2f} at the {bv[-1][0]} year end (price / book {price / bv[-1][1]:.2f}x)")
    if f.get("bad_years"):
        L.append("Years left out (statements did not add up): " + ", ".join(f["bad_years"][:4]))
    return L


@_memo(86400)
def quarter_eps(sym: str) -> list[dict]:
    """[{year, term ('3m' '6m' '9m' 'Yr'), eps}] cumulative EPS by period, newest first (company figures)."""
    j = _json(f"company/getcompeps/{sym}")
    out = []
    for r in j or []:
        e = num(r.get("eps"))
        if e is not None and r.get("term") in ("3m", "6m", "9m", "Yr") and str(r.get("year", "")).isdigit():
            out.append({"year": int(r["year"]), "term": r["term"], "eps": e})
    return sorted(out, key=lambda r: (r["year"], ("3m", "6m", "9m", "Yr").index(r["term"])), reverse=True)


def single_quarters(rows: list[dict]) -> dict[str, float]:
    """Cumulative EPS -> single quarters {'2026 Q3': 15.51, ...} (Q2 = 6m - 3m, Q4 = Yr - 9m)."""
    cum = {(r["year"], r["term"]): r["eps"] for r in rows}
    out = {}
    order = ("3m", "6m", "9m", "Yr")
    for (y, t), v in cum.items():
        i = order.index(t)
        if i == 0:
            out[f"{y} Q1"] = round(v, 2)
        elif (y, order[i - 1]) in cum:
            out[f"{y} Q{i + 1}"] = round(v - cum[(y, order[i - 1])], 2)
    return dict(sorted(out.items()))


@_memo(86400)
def dividends(sym: str) -> list[dict]:
    """[{year, cash_pct, bonus_pct, rights_pct}] since 1999, oldest first (cash % of face value)."""
    rows = _table("ajax/dividend_data/", id=sym, **{"from": "1999", "to": str(date.today().year)})
    out = []
    for r in rows:
        if str(r.get("year", "")).isdigit():
            out.append({"year": int(r["year"]), "cash_pct": num(r.get("XD")) or 0.0, "bonus_pct": num(r.get("XB")) or 0.0,
                        "rights_pct": num(r.get("XR")) or 0.0})
    return sorted(out, key=lambda r: r["year"])


def dividend_line(rows: list[dict], face: float | None = None) -> str:
    """'Paid a cash dividend in 26 of 27 years since 2000; last 5 years 370, 365, 155, ... % of face value'."""
    if not rows:
        return ""
    paid = [r for r in rows if r["cash_pct"] > 0]
    last5 = rows[-5:]
    fv = (f" (Rs {face:g} face value: Rs " + ", ".join(f"{r['cash_pct'] * face / 100:g}" for r in last5) + ")"
          if face and any(r["cash_pct"] for r in last5) else "")
    bonus = [str(r["year"]) for r in rows if r["bonus_pct"] > 0]
    return (f"Cash dividend in {len(paid)} of {len(rows)} years since {rows[0]['year']}; last 5 years "
            + ", ".join(f"{r['year']} {r['cash_pct']:g}%" for r in last5) + fv
            + (f"; bonus shares in {', '.join(bonus[-4:])}" if bonus else ""))


@_memo(1800)
def announcements(sym: str = "", frm: str = "", to: str = "") -> list[dict]:
    """PSX announcements as listed by the site: [{date, time, company, title}] newest first. Results announcements
    come with their detail lines (profit after tax, EPS, dividend)."""
    t = to or f"{date.today():%Y-%m-%d}"
    f = frm or f"{date.today() - timedelta(days=30):%Y-%m-%d}"
    j = _json("ajax/announcements", {"draw": 1, "company": sym, "from": f, "to": t}, timeout=45)
    rows = j.get("data") if isinstance(j, dict) else j
    out = []
    for r in rows or []:
        d = day(r.get("dt"))
        if d and r.get("txt"):
            out.append({"date": f"{d:%Y-%m-%d}", "time": r.get("tm") or "", "company": text(r.get("company")),
                        "title": text(r["txt"])})
    return sorted(out, key=lambda r: (r["date"], r["time"]), reverse=True)


@_memo(86400)
def beta(sym: str, index_id: str = "1") -> float | None:
    """The site's beta of a stock against an index (1 = KSE-100)."""
    b = (company_info(sym) or {}).get("brcode")
    if not b:
        return None
    t = _fetch(f"ajax/getBeta/?brcode={b}&index={index_id}")
    v = num((t or "").strip())
    return v if v is not None and -3 < v < 5 else None


@_memo(7 * 86400)
def annual_reports(sym: str) -> list[tuple[str, str]]:
    """[(year, url)] annual reports archived on the site (PDF from ~2015, HTML summaries before), newest first."""
    j = _json("annual_reports/get_company_report", {"ksecode": sym})
    if not isinstance(j, dict) or not isinstance(j.get("annual_report"), list) or not j["annual_report"]:
        return []
    b = j["annual_report"][0].get("brcode")
    out = [(y.split(".")[0], f"{BASE}assets/annual_reports/{b}/{y}") for y in j.get("yearurl") or [] if re.match(r"\d{4}\.", y)]
    return sorted(out, reverse=True)


@_memo(7 * 86400)
def company_briefs(sym: str, years: int = 2) -> list[dict]:
    """Business Recorder's company briefs (its write-ups of results): [{year, quarter, url}] newest first."""
    j = _json("company/get_companybriefs_years", {"ksecode": sym})
    out = []
    for y in [r.get("year") for r in (j or []) if isinstance(r, dict)][:years]:
        for r in _json("company/get_companybriefs_urls", {"ksecode": sym, "year": y}) or []:
            if isinstance(r, dict) and r.get("url"):
                out.append({"year": y, "quarter": r.get("quarter", ""), "url": r["url"]})
    return out


@_memo(1800)
def latest_briefs() -> list[tuple[str, str, str]]:
    """The site's 'Latest company briefs' box: [(company, quarter, year)]."""
    t = _fetch("ajax/cbriefs_rsection")
    rows = re.findall(r"<tr[^>]*>(.*?)</tr>", t or "", re.S)
    out = []
    for r in rows:
        c = [text(x) for x in re.findall(r"<td[^>]*>(.*?)</td>", r, re.S)]
        c = [x for x in c if x]
        if len(c) >= 3 and c[0] != "Company":
            out.append((c[0], c[1], c[2]))
    return out


# ---------------------------------------------------------------- price history and live market
@_memo(3600)
def prices(sym: str, frm: str, to: str = "") -> list[dict]:
    """Daily OHLC + average + turnover + LDCP (previous close, adjusted reference) for one stock."""
    j = _json("ajax/getDailyChart", {"from": frm, "to": to or f"{date.today():%Y-%m-%d}", "kseid": sym, "term": "1",
                                     "term_table": "company_rates"}, timeout=60)
    out = []
    for r in j or []:
        c = num(r.get("close"))
        if r.get("sdate") and c:
            out.append({"date": r["sdate"], "o": num(r.get("open")), "h": num(r.get("high")), "l": num(r.get("low")),
                        "c": c, "avg": num(r.get("average")), "v": num(r.get("turnover")), "ref": num(r.get("ldcp"))})
    return sorted(out, key=lambda r: r["date"])


@_memo(60)
def glance() -> dict:
    """Market status (Open / Close / Pre-open) and the KSE-100 at a glance with the site's last update time."""
    j = _json("ajax/call/?v[]=status&v[]=glance")
    if not isinstance(j, dict):
        return {}
    g = (j.get("glance") or [{}])[0]
    return {"status": ((j.get("status") or [{}])[0]).get("status"), "updated": g.get("lastupdate"),
            "index": num(g.get("current_index")), "change": num(g.get("net_change")),
            "volume": num(g.get("volume_traded")), "value": num(g.get("value_traded"))}


@_memo(60)
def constituents(index: str = "KSE100") -> list[dict]:
    """Live quotes of an index's members WITH volume and trades (KSE100, KSE30, KMI30, cement, ...)."""
    j = _json(f"kse_indices/getconst/{index}")
    out = []
    for r in j or []:
        p = num(r.get("last_trade_price"))
        if r.get("ksecode") and p:
            out.append({"sym": r["ksecode"], "price": p, "prev": num(r.get("last_day_close_price")),
                        "chg": num(r.get("net_change")), "pct": num(r.get("per_change")), "vol": num(r.get("total_traded_volume")),
                        "trades": num(r.get("total_trades")), "high": num(r.get("high_price")), "low": num(r.get("low_price")),
                        "avg": num(r.get("average_price"))})
    return out


@_memo(60)
def ticker() -> dict[str, tuple[float, float]]:
    """Every symbol's last price and change: {sym: (price, change)}."""
    j = _json("ajax/myticker")
    out = {}
    for r in j or []:
        p = num(r.get("value"))
        if r.get("ksecode") and p:
            out[r["ksecode"]] = (p, num(r.get("chng")) or 0.0)
    return out


@_memo(300)
def ticks(sym: str) -> list[dict]:
    """Today's tick-by-tick snapshots of one stock (~7,000 rows for FFC): time, last price and size, bid / ask with
    sizes, cumulative volume and trades. About 3 MB for a liquid stock: on request only, never for a whole list."""
    j = _json(f"company/getintra/{sym}", timeout=60)
    out = []
    for r in j or []:
        if r.get("ksecode") != sym:
            continue
        out.append({"t": r.get("last_trade_time") or "", "p": num(r.get("last_trade_price")), "q": num(r.get("last_trade_volume")),
                    "bid": num(r.get("bid_price")), "bq": num(r.get("bid_volume")), "ask": num(r.get("ask_price")),
                    "aq": num(r.get("ask_volume")), "cum": num(r.get("total_traded_volume")), "n": num(r.get("total_trades")),
                    "prev": num(r.get("last_day_close_price")), "open": num(r.get("day_open_price")),
                    "high": num(r.get("high_price")), "low": num(r.get("low_price")), "mkt": r.get("market_code")})
    return sorted((x for x in out if x["p"] and x["cum"] is not None and x.get("mkt", "REG") == "REG"),
                  key=lambda x: (x["t"], x["cum"]))


def orderflow(rows: list[dict]) -> dict:
    """Order flow of one session from tick snapshots (information only, NOT back-tested):
    VWAP; buyer-initiated share of volume by the quote rule (trade at or above the ask = buyer, at or below the bid =
    seller, in between = tick rule vs the previous trade); volume by hour; closing bid / ask sizes."""
    if len(rows) < 20:
        return {}
    buy = sell = 0.0
    val = vol = 0.0
    by_hour: dict[str, float] = {}
    prev_cum, prev_p, prev_bid, prev_ask = None, None, None, None
    for r in rows:
        if prev_cum is None:
            prev_cum, prev_p, prev_bid, prev_ask = r["cum"], r["p"], r["bid"], r["ask"]
            continue
        dv = r["cum"] - prev_cum
        if dv > 0 and r["p"]:
            val += dv * r["p"]
            vol += dv
            by_hour[r["t"][:2]] = by_hour.get(r["t"][:2], 0.0) + dv
            if prev_ask and r["p"] >= prev_ask:
                buy += dv
            elif prev_bid and r["p"] <= prev_bid:
                sell += dv
            elif prev_p and r["p"] > prev_p:
                buy += dv
            elif prev_p and r["p"] < prev_p:
                sell += dv
        prev_cum, prev_p, prev_bid, prev_ask = r["cum"], r["p"], r["bid"], r["ask"]
    if vol <= 0:
        return {}
    last = rows[-1]
    return {"vwap": val / vol, "last": last["p"], "prev": last["prev"], "volume": last["cum"], "trades": last["n"],
            "buy_pct": buy / (buy + sell) * 100 if buy + sell else None, "classified_pct": (buy + sell) / vol * 100,
            "by_hour": by_hour, "bid": last["bid"], "bid_qty": last["bq"], "ask": last["ask"], "ask_qty": last["aq"],
            "time": last["t"]}


def orderflow_line(of: dict) -> str:
    if not of:
        return ""
    s = f"Today's trading: VWAP Rs {of['vwap']:,.2f} vs last Rs {of['last']:,.2f}"
    if of.get("buy_pct") is not None:
        s += (f"; {of['buy_pct']:.0f}% of the volume we could classify was bought at the offer "
              f"(buyer-initiated), {100 - of['buy_pct']:.0f}% sold at the bid")
    if of.get("bid_qty") and of.get("ask_qty"):
        s += f"; last quote {of['bid_qty']:,.0f} bid at {of['bid']:,.2f} / {of['ask_qty']:,.0f} offered at {of['ask']:,.2f}"
    return s + " (order flow is information only, not tested)"


# ---------------------------------------------------------------- investor flows by sector (NCCPL via the site)
@_memo(3600)
def fipi_sectors(frm: str, to: str = "") -> list[dict]:
    """Foreign investors by client type, sector and market (REG / FUT / ...): buy, sell, net (Rs) and net USD."""
    return [{"date": r.get("date"), "who": text(r.get("ctype_name")), "sector": text(r.get("smallname")),
             "market": text(r.get("mtype_name")), "net_rs": num(r.get("net_value")), "net_usd": num(r.get("usd")),
             "buy_rs": num(r.get("buy_value")), "sell_rs": num(r.get("sell_value"))}
            for r in _table("ajax/fipi_sectors", sectorname="all", ctype="all", mtype="all", **{"from": frm, "to": to or frm})]


@_memo(3600)
def lipi_sectors(frm: str, to: str = "") -> list[dict]:
    """Local investors (individuals, companies, banks, mutual funds, brokers, insurance, ...) by sector."""
    return [{"date": r.get("date"), "who": text(r.get("ctype_name")), "sector": text(r.get("smallname")),
             "market": text(r.get("mtype_name")), "net_rs": num(r.get("net_value")), "net_usd": num(r.get("usd")),
             "buy_rs": num(r.get("buy_value")), "sell_rs": num(r.get("sell_value"))}
            for r in _table("ajax/lipi_sectors/", sectorname="all", ctype="all", mtype="all", **{"from": frm, "to": to or frm})]


# ---------------------------------------------------------------- rates, currency, economy
@_memo(3600)
def kibor() -> dict[str, dict]:
    """{tenor: {bid, ask, chg, date}} today's KIBOR (1W ... 1Y)."""
    j = _json("ajax/kibor_home_rates")
    out = {}
    for r in j or []:
        b, a = num(r.get("bid")), num(r.get("ask"))
        if r.get("tenor") and a and 0 < a < 60:
            out[r["tenor"]] = {"bid": b, "ask": a, "chg": num(r.get("chg")), "date": r.get("date")}
    return out


@_memo(3600)
def pkrv(frm: str = "", to: str = "") -> list[dict]:
    """PKRV government yield curve per day: {date, '1w' ... '10y', '15y', '20y'} in %. No dates = last 20 days."""
    rows = _table("ajax/pkrv_rates", **{"from": frm, "to": to}) if (frm or to) else ((_json("ajax/pkrv_rates") or {}).get("data") or [])
    out = []
    for r in rows:
        if not r.get("date"):
            continue
        c = {k: num(v) for k, v in r.items() if re.fullmatch(r"\d+[wmy]", k)}
        c = {k: v for k, v in c.items() if v and 0 < v < 60}
        if c:
            out.append({"date": r["date"], **c})
    return sorted(out, key=lambda r: r["date"])


def pkrv_10y() -> tuple[float, str] | None:
    """Latest 10-year PKRV yield (%) and its date: the market's 10-year government rate (fair value fallback)."""
    rows = pkrv()
    for r in reversed(rows):
        if r.get("10y") and 3 < r["10y"] < 40:
            return r["10y"], r["date"]
    return None


@_memo(3600)
def interbank(frm: str = "", to: str = "") -> list[dict]:
    rows = _table("ajax/interbank_rates", curname=1, **{"from": frm, "to": to})
    return [{"date": f"{day(r.get('date2')):%Y-%m-%d}", "bid": num(r.get("bid")), "offer": num(r.get("offer"))}
            for r in rows if day(r.get("date2"))]


@_memo(6 * 3600)
def economics(frm: str = "2000-01-01") -> dict[str, list[tuple[str, float, str]]]:
    """19 Pakistan indicators (GDP, growth, inflation, policy rate, reserves, current account, debt to GDP, ...):
    {name: [(date, value, unit)] oldest first}."""
    out: dict[str, list] = {}
    for r in _table("ajax/geteconomicsindicatorsrates", id="", timeout=60, **{"from": frm, "to": f"{date.today():%Y-%m-%d}"}):
        v = num(r.get("rate"))
        if r.get("indicator_name") and r.get("date") and v is not None:
            out.setdefault(text(r["indicator_name"]), []).append((r["date"], v, text(r.get("unit"))))
    return {k: sorted(v) for k, v in out.items()}


@_memo(3600)
def commodities(frm: str = "", to: str = "") -> list[dict]:
    """PMEX / international commodity closes (crude, gold, silver, copper, cotton, corn, ...) per day. No dates = latest."""
    rows = _table("ajax/commodity/", id="all", **{"from": frm, "to": to})
    return [{"date": r.get("date"), "name": text(r.get("name")).title(), "unit": text(r.get("quotation")),
             "open": num(r.get("open")), "close": num(r.get("close"))} for r in rows if num(r.get("close"))]


@_memo(3600)
def grain(frm: str = "", to: str = "") -> list[dict]:
    """Lahore Akbari Mandi wholesale prices (sugar, wheat, rice, pulses, ghee ...; Rs per 100 kg). No dates = latest."""
    rows = _table("ajax/grainmarketall/", comid="all", **{"from": frm, "to": to})
    return [{"date": r.get("date"), "name": text(r.get("com_name")), "high": num(r.get("high")), "low": num(r.get("low"))}
            for r in rows if num(r.get("high"))]


@_memo(3600)
def cotton(frm: str = "", to: str = "") -> list[dict]:
    """Karachi Cotton Association spot rates (Ex-Gin, Upcountry). Often empty on the site: [] then."""
    rows = _table("ajax/cotton_spot_rates", id="all", **{"from": frm, "to": to})
    return [{k: (num(v) if k not in ("date", "date2") else v) for k, v in r.items()} for r in rows]


def mutual_funds(d: str = "") -> list[dict]:
    """Every open-end fund: category, NAV, returns (YTD, MTD, 1 / 15 / 30 / 90 / 180 / 270 / 365 days, 2 and 3 years).
    No date = the latest of the last 5 weekdays (an empty date makes the site fail)."""
    if d:
        return _funds(d)
    t, best = date.today(), []
    for i in range(7):  # today's list fills up during the day (24 funds by the evening of 7 Dec): want a full day
        x = t - timedelta(days=i)
        if x.weekday() < 5:
            rows = _funds(f"{x:%Y-%m-%d}")
            if len(rows) >= 200:
                return rows
            best = max(best, rows, key=len)
    return best


@_memo(6 * 3600)
def _funds(d: str) -> list[dict]:
    rows = _table("ajax/mutualfunds/", timeout=60, mutualfund="all", mutualfundcategory="all", **{"from": d, "to": d})
    out = []
    for r in rows:
        nav = num(r.get("nav"))
        if r.get("mf_name") and nav:
            out.append({"fund": text(r["mf_name"]), "category": text(r.get("type_name")), "nav": nav, "date": r.get("validity"),
                        "ytd": num(r.get("ytd")), "mtd": num(r.get("mtd")), "d30": num(r.get("30day")),
                        "d90": num(r.get("90day")), "d365": num(r.get("365day")), "y2": num(r.get("2years")),
                        "y3": num(r.get("3years")), "rating": text(r.get("rating"))})
    return out


# ---------------------------------------------------------------- one-stock and market packs used by the research
def positions() -> dict:
    """Market-wide positioning, read ONCE per run and shared by every stock: futures open interest (latest day),
    MFS positions (latest day) and 20 days of delivery % for every traded stock. Three requests."""
    out: dict = {}
    try:
        out["foi"] = futures_oi()
        out["mfs"] = mfs()
        st: dict[str, list] = {}
        for r in settlement():
            if r.get("pct_vol") is not None and r["date"]:
                st.setdefault(r["sym"], []).append((r["date"], r["pct_vol"]))
        out["settle"] = {k: sorted(set(v)) for k, v in st.items()}
    except Exception:  # noqa: BLE001
        log.exception("khistocks positions")
    return out


def stock_pack(sym: str, price: float | None = None, pos: dict | None = None, docs: bool = False) -> dict:
    """Everything the site knows about one stock, read safely (each part on its own): info, yearly financials,
    quarterly EPS, dividends, announcements (90 days), MTS history (45 days), futures / MFS / delivery % (from
    `pos` = positions() when given, else one request each), and with docs=True the Business Recorder company
    briefs and the annual report archive."""
    pack: dict = {"sym": sym, "source": CREDIT}

    def part(name, fn, *a):
        try:
            v = fn(*a)
        except Exception:  # noqa: BLE001
            log.exception("khistocks %s %s", name, sym)
            v = None
        if v:
            pack[name] = v
    today = date.today()
    t, frm = f"{today:%Y-%m-%d}", f"{today - timedelta(days=45):%Y-%m-%d}"
    part("info", company_info, sym)
    part("fin", financials, sym)
    part("qeps", quarter_eps, sym)
    part("div", dividends, sym)
    part("ann", announcements, sym, f"{today - timedelta(days=90):%Y-%m-%d}", t)
    part("mts", mts, sym, frm, t)
    if pos is not None:
        pack["foi"] = [r for r in pos.get("foi") or [] if r["sym"] == sym]
        pack["mfs"] = [r for r in pos.get("mfs") or [] if r["sym"] == sym]
        if (pos.get("settle") or {}).get(sym):
            pack["settle"] = pos["settle"][sym]
    else:
        part("foi", futures_oi, sym, f"{today - timedelta(days=7):%Y-%m-%d}", t)
        part("settle", settlement_hist, sym, frm, t)
    if docs:
        part("briefs", company_briefs, sym)
        part("reports", annual_reports, sym)
    pack["lines"] = stock_lines(pack, price)
    return pack


def stock_lines(p: dict, price: float | None = None) -> list[str]:
    """Plain facts for the AI dossier and the cards. Numbers only from the site's own data."""
    L = []
    face = (p.get("info") or {}).get("face_value")
    L += fin_lines(p.get("fin") or {}, price)
    if p.get("div"):
        L.append(dividend_line(p["div"], face))
    m = p.get("mts") or []
    if m:
        last = max(m, key=lambda r: r["date"])
        series = sorted((r["date"], r["net_amt"] or 0) for r in m)
        old = series[0][1] if len(series) > 1 else None
        s = (f"Margin trading (MTS) on {last['date']}: Rs {last['net_amt'] / 1e6:,.0f} m financed"
             f" ({last['pct']:.2f}% of the whole market's MTS book) at {last['rate']:.1f}% a year"
             if last.get("net_amt") and last.get("pct") is not None and last.get("rate") else "")
        if s and old:
            s += f"; {'up' if last['net_amt'] >= old else 'down'} {abs(last['net_amt'] / old - 1) * 100:.0f}% since {series[0][0]}"
        if s:
            L.append(s + " (borrowed money in the stock: forced selling risk if it falls)")
    oi = by_stock(p.get("foi") or [], "oi_rs")
    pct = by_stock(p.get("foi") or [], "pct_ff")
    if oi.get(p["sym"]):
        L.append(f"Futures open interest Rs {oi[p['sym']] / 1e6:,.0f} m = {pct.get(p['sym'], 0):.2f}% of free float")
    mf = [r for r in p.get("mfs") or [] if r.get("net_val")]
    if mf:
        r = max(mf, key=lambda r: r["date"])
        L.append(f"Margin financing (MFS) on {r['date']}: Rs {r['net_val'] / 1e6:,.0f} m open"
                 + (f" = {r['pct_ff']:.2f}% of free float" if r.get("pct_ff") is not None else ""))
    if p.get("settle"):
        if dl := delivery_line(p["sym"], p["settle"]):
            L.append(dl)
    if p.get("ann"):
        L.append("PSX announcements (site list): " + "; ".join(f"{a['date']} {a['title'][:90]}" for a in p["ann"][:5]))
    if p.get("briefs"):
        b = p["briefs"][0]
        L.append(f"Business Recorder company brief ({b['quarter']} {b['year']}): {b['url']}")
    return [x for x in L if x]


def market_pack() -> dict:
    """Market-wide picture: leverage, index P/E vs history, breadth (20 days), PKRV curve, KIBOR, commodities."""
    pack: dict = {"source": CREDIT}
    for name, fn in (("leverage", leverage), ("pe", lambda: pe_summary(index_pe("Brindex100"))),
                     ("pe30", lambda: pe_summary(index_pe("Brindex30"))), ("breadth", breadth), ("pkrv", pkrv),
                     ("kibor", kibor), ("comm", commodities), ("grain", grain)):
        try:
            v = fn()
        except Exception:  # noqa: BLE001
            log.exception("khistocks %s", name)
            v = None
        if v:
            pack[name] = v
    pack["lines"] = market_lines(pack)
    return pack


def market_lines(p: dict) -> list[str]:
    L = []
    if pe := p.get("pe"):
        L.append(f"Market valuation: BRIndex100 trailing P/E {pe['pe']:.2f}x on {pe['date']} vs a median of {pe['median']:.2f}x "
                 f"since {pe['since'][:4]} (cheaper than now on {pe['pct']:.0f}% of days; range {pe['min']:.1f}-{pe['max']:.1f}x)")
    if lv := p.get("leverage"):
        L.append(f"Market leverage on {lv.get('as_of', '')}: Rs {lv['total_bn']:.1f} bn (MTS {lv.get('mts_bn', 0):.1f}, "
                 f"MFS {lv.get('mfs_bn', 0):.1f}, futures open interest {lv.get('foi_bn', 0):.1f})"
                 + (f"; most MTS-financed: {', '.join(s for s, _ in lv['top_mts'][:5])}" if lv.get("top_mts") else ""))
    b = p.get("breadth") or []
    if len(b) >= 5:
        last = b[-1]
        up5, dn5 = sum(r["up"] or 0 for r in b[-5:]), sum(r["down"] or 0 for r in b[-5:])
        L.append(f"Breadth {last['date']}: {last['up']:.0f} up, {last['down']:.0f} down of {last['traded']:.0f} traded; last 5 "
                 f"sessions {up5:.0f} up vs {dn5:.0f} down; trades {last['trades']:,.0f}")
    c = p.get("pkrv") or []
    if c:
        r = c[-1]
        tenors = [t for t in ("3m", "6m", "12m", "3y", "5y", "10y") if r.get(t)]
        L.append(f"Government yield curve (PKRV {r['date']}): " + ", ".join(f"{t} {r[t]:.2f}%" for t in tenors))
    k = p.get("kibor") or {}
    if k.get("6M"):
        L.append(f"KIBOR {k['6M']['date']}: 3M {k.get('3M', {}).get('ask', 0):.2f}%, 6M {k['6M']['ask']:.2f}%, 1Y {k.get('1Y', {}).get('ask', 0):.2f}% (offer)")
    # dollar prices only: rupee gold (per tola / 10 g) is left out on purpose (local sources disagree)
    com = {x["name"]: x for x in p.get("comm") or [] if "$" in x["unit"] or "Cents" in x["unit"]}
    names = (("Brent Crude Oil", "Brent USD/bbl"), ("Wti Crude Oil", "WTI USD/bbl"), ("Gold", "Gold USD/oz"),
             ("Silver", "Silver USD/oz"), ("Copper", "Copper USD/lb"), ("Aluminum", "Aluminium USD/t"),
             ("Icotton", "Cotton US cents/lb"), ("Iwheat", "Wheat US cents/bu"))
    keep = [(n, lab) for n, lab in names if n in com]
    if keep:
        L.append(f"Commodities ({com[keep[0][0]]['date']}, PMEX): " + ", ".join(f"{lab} {com[n]['close']:,.2f}" for n, lab in keep))
    g = {x["name"]: x for x in p.get("grain") or []}
    gk = [n for n in ("Sugar", "Wheat", "Atta (Flour)", "Ghee") if n in g]
    if gk:
        L.append("Lahore wholesale (Rs per 100 kg, ghee per 16 kg): " + ", ".join(f"{n} {g[n]['high']:,.0f}" for n in gk))
    return L


def eps_check(snap_annual: dict, f: dict, consolidated: bool = False) -> dict:
    """Cross-check scstrade's yearly EPS (snapshot eps_annual {'2025': 51.69}) with the site's company figures for
    the same years. Group (consolidated) names are skipped: the site's statements are the company's own."""
    if consolidated or not snap_annual or not f:
        return {"matched": [], "differ": [], "note": "group figures: not compared" if consolidated else ""}
    site = dict(fin_series(f, "EPS", 8))
    matched, differ = [], []
    for y, e in snap_annual.items():
        y = str(y)[:4]
        if y in site and e is not None and site[y] is not None:
            if abs(e - site[y]) <= max(0.03 * abs(site[y]), 0.02):
                matched.append(y)
            else:
                differ.append((y, e, site[y]))
    return {"matched": matched, "differ": differ, "note": ""}
