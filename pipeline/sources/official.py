"""Official monthly and fortnightly data, read straight from the publishers (hours before the papers):

- fuel_prices()   petrol / diesel / kerosene / LDO prices from Pakistan State Oil's price page
- remittances()   workers' remittances by month and country (SBP spreadsheet)
- bop()           balance of payments summary: current account, trade, remittances, FDI (SBP PDF)
- auto_link() + auto_sales()   PAMA monthly production and sales of vehicles (PDF table)

Every reader returns None when the page cannot be fetched or does not look as expected, and applies
its own sanity checks, so a changed layout can never put a wrong number on the channel.
"""
from __future__ import annotations

import io
import re
from datetime import datetime
from email.utils import parsedate_to_datetime

from bs4 import BeautifulSoup

from ..common import clean_ws, http, log

FUEL_URL = "https://psopk.com/en/fuels/fuel-prices"
REMIT_URL = "https://www.sbp.org.pk/assets/document/Homeremit_Arch.xlsx"
BOP_URL = "https://www.sbp.org.pk/assets/document/Balancepayment_BPM6.pdf"
SBP_DATA_PAGE = "https://www.sbp.org.pk/ecodata/index2.asp"
PAMA_PAGE = "https://pama.org.pk/monthly-production-sales-of-vehicles/"

MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}
MONTH_NAMES = ["", "January", "February", "March", "April", "May", "June", "July", "August", "September",
               "October", "November", "December"]


def _get(url: str, timeout: int = 45):
    try:
        r = http().get(url, timeout=timeout)
        r.raise_for_status()
        return r
    except Exception as e:  # noqa: BLE001
        log.warning("official data: %s failed: %s", url.split("/")[2], e)
        return None


def _modified(r) -> datetime | None:
    try:
        return parsedate_to_datetime(r.headers["Last-Modified"])
    except Exception:  # noqa: BLE001
        return None


def _num(s) -> float | None:
    s = str(s).replace(",", "").replace("−", "-").replace("–", "-").strip()
    try:
        return float(s)
    except ValueError:
        return None


def _mon(s: str) -> int | None:
    return MONTHS.get(str(s).strip().lower()[:3])


# ---------------------------------------------------------------- fuel prices (PSO)
FUEL_PRODUCTS = {"petrol": r"PREMIER EURO 5", "diesel": r"HI-?CETANE DIESEL EURO 5", "kerosene": r"SKO",
                 "ldo": r"LDO"}


def parse_fuel(text: str) -> dict | None:
    i = text.find("Effective From")
    if i < 0:
        return None
    j = text.find("Archives", i)
    block = text[i: j if j > 0 else i + 700]
    m = re.search(r"Effective From:?\s*([A-Za-z]+)\.? (\d{1,2}),? (\d{4})", block)
    if not m or not _mon(m.group(1)):
        return None
    prices = {}
    for key, pat in FUEL_PRODUCTS.items():
        p = re.search(pat + r"\s*Rs\.?\s*([\d,]*\d(?:\.\d+)?)\s*/\s*Ltr", block, re.I)
        if p and (v := _num(p.group(1))) and 50 <= v <= 2000:
            prices[key] = v
    if "petrol" not in prices or "diesel" not in prices:
        return None
    return {"effective": f"{int(m.group(3)):04d}-{_mon(m.group(1)):02d}-{int(m.group(2)):02d}", "prices": prices}


def fuel_prices() -> dict | None:
    r = _get(FUEL_URL)
    if r is None:
        return None
    return parse_fuel(clean_ws(BeautifulSoup(r.text, "lxml").get_text(" ")))


# ---------------------------------------------------------------- workers' remittances (SBP)
def _col_month(v) -> tuple[int, int] | None:
    """Column label -> (year, month): real dates, or text such as 'Oct-26', 'Sep-26R', 'June-26'."""
    if hasattr(v, "year") and hasattr(v, "month"):
        return v.year, v.month
    m = re.match(r"^\s*([A-Za-z]{3,9})[-' ]?(\d{2})\s*[RP]?\s*$", str(v))
    if m and _mon(m.group(1)):
        return 2000 + int(m.group(2)), _mon(m.group(1))
    return None


def parse_remittances(data: bytes) -> dict | None:
    import pandas as pd
    xl = pd.ExcelFile(io.BytesIO(data))
    sheet = next((s for s in xl.sheet_names if "onward" in s.lower()), xl.sheet_names[-1])
    df = xl.parse(sheet, header=None)
    head = next((i for i in range(min(12, len(df))) if any(str(x).strip() == "Country" for x in df.iloc[i, :4])), None)
    if head is None:
        return None
    cols = {c: ym for c in range(df.shape[1]) if (ym := _col_month(df.iat[head, c]))}
    if len(cols) < 24:
        return None

    def series(row: int) -> dict:
        out = {}
        for c, ym in cols.items():
            v = _num(df.iat[row, c])
            if v is not None and v == v:
                out[ym] = v
        return out

    total = series(head + 1)  # the first row under the header is the total ("Cash")
    if len(total) < 24:
        return None
    y, m = max(total)
    val = total[(y, m)]
    if not 500 <= val <= 15000:
        return None
    prev = total.get((y, m - 1) if m > 1 else (y - 1, 12))
    fy_start = (y, 7) if m >= 7 else (y - 1, 7)
    months = [(yy, mm) for (yy, mm) in total if fy_start <= (yy, mm) <= (y, m)]
    fytd = sum(total[k] for k in months)
    fytd_ly = sum(total.get((yy - 1, mm), float("nan")) for yy, mm in months)
    countries = []
    for row in range(head + 2, min(head + 45, len(df))):
        name = next((str(df.iat[row, c]).strip() for c in (2, 1) if isinstance(df.iat[row, c], str)
                     and df.iat[row, c].strip()), "")
        if not name or name.lower().startswith(("dubai", "abu dhabi", "sharjah", "other", "of which", "total")):
            continue
        s = series(row)
        if (y, m) in s and s[(y, m)] > 0:
            countries.append({"name": name, "value": s[(y, m)], "ly": s.get((y - 1, m))})
    countries.sort(key=lambda c: -c["value"])
    return {"year": y, "month": m, "label": f"{MONTH_NAMES[m]} {y}", "value": val, "prev": prev,
            "ly": total.get((y - 1, m)), "fytd": fytd, "fytd_ly": None if fytd_ly != fytd_ly else fytd_ly,
            "fy": f"FY{(fy_start[0] + 1) % 100:02d}", "n_months": len(months), "countries": countries[:6]}


def remittances() -> dict | None:
    r = _get(REMIT_URL)
    if r is None:
        return None
    try:
        d = parse_remittances(r.content)
    except Exception as e:  # noqa: BLE001
        log.warning("remittances file could not be read: %s", e)
        return None
    if d:
        d["modified"] = _modified(r)
    return d


# ---------------------------------------------------------------- merchandise trade (PBS)
PBS_HOME = "https://www.pbs.gov.pk/"
TRADE_POST = "https://www.pbs.gov.pk/monthly-summary-on-foreign-trade-statistics-for-{mon}-{year}/"


def parse_trade(data: bytes) -> dict | None:
    """PBS 'Summary on merchandise trade statistics' workbook: month, and for exports / imports / balance the
    rupee and dollar values this month, last month, the same month last year and fiscal year to date."""
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(data), data_only=True, read_only=True)
    rows = [[c for c in r if c is not None] for ws in wb for r in ws.iter_rows(values_only=True)]
    rows = [r for r in rows if r]
    month = year = None
    for r in rows[:12]:
        if m := re.fullmatch(r"([A-Za-z]+),?\s*(20\d\d)", str(r[0]).strip()):
            month, year = _mon(m.group(1)), int(m.group(2))
            break
    if not month:
        return None
    tables, cur = {}, None
    for r in rows:
        t = str(r[0]).strip()
        if t.startswith("Table-1"):
            cur = "mom"
        elif t.startswith("Table-2"):
            cur = "yoy"
        elif t.startswith("Table-3"):
            cur = "ytd"
        elif cur and len(r) >= 7 and re.match(r"(Exports|Imports|Balance of Trade)", t):
            key = {"E": "exports", "I": "imports", "B": "balance"}[t[0]]
            vals = [_num(x) for x in r[1:7]]
            if None in vals:
                return None
            tables.setdefault(cur, {})[key] = {"now": vals[1], "base": vals[3], "pct": vals[5]}
    if set(tables) != {"mom", "yoy", "ytd"} or any(len(v) != 3 for v in tables.values()):
        return None
    for t in tables.values():  # exports - imports must equal the balance (rounding: $2m)
        for k in ("now", "base"):
            if abs(t["exports"][k] - t["imports"][k] - t["balance"][k]) > 2:
                log.warning("PBS trade: exports - imports != balance (%s)", t)
                return None
    y = tables["yoy"]
    if not (500 <= y["exports"]["now"] <= 10000 and 1000 <= y["imports"]["now"] <= 20000):
        log.warning("PBS trade: values out of range %s", y)
        return None
    if tables["mom"]["exports"]["now"] != y["exports"]["now"]:
        return None
    fy = year + 1 if month >= 7 else year
    return {"month": month, "year": year, "label": f"{MONTH_NAMES[month]} {year}", "fy": f"FY{fy % 100:02d}",
            "n_months": (month - 7) % 12 + 1, "mom": tables["mom"], "yoy": y, "ytd": tables["ytd"]}


def trade_link() -> str | None:
    """The newest monthly trade summary workbook: from PBS's home page, else the post for last month."""
    from datetime import date, timedelta
    posts = []
    r = _get(PBS_HOME, timeout=40)
    if r is not None:
        posts = re.findall(r'href="(https://www\.pbs\.gov\.pk/monthly-summary-on-foreign-trade-statistics-for-[a-z]+-\d{4}/?)"',
                           r.text)
    if not posts:
        last = date.today().replace(day=1) - timedelta(days=1)
        posts = [TRADE_POST.format(mon=f"{last:%b}".lower(), year=last.year)]
    for post in dict.fromkeys(posts):
        p = _get(post, timeout=40)
        if p is None:
            continue
        for href in re.findall(r'href="([^"]+?Summary_[A-Za-z]+\d{4}\.xlsx)"', p.text):
            if "services" not in href.lower():
                return href
    return None


def trade() -> dict | None:
    url = trade_link()
    if not url:
        return None
    r = _get(url)
    if r is None:
        return None
    try:
        d = parse_trade(r.content)
    except Exception as e:  # noqa: BLE001
        log.warning("PBS trade workbook could not be read: %s", e)
        return None
    if d:
        d["modified"] = _modified(r)
        d["url"] = url
    return d


# ---------------------------------------------------------------- balance of payments (SBP)
BOP_ROWS = {"ca": r"Current Account Balance", "exports": r"Exports of Goods FOB", "imports": r"Imports of Goods FOB",
            "trade": r"Balance on Trade in Goods", "remit": r"Workers' Remittances",
            "fdi": r"Direct Investment in Pakistan"}
_N = r"[-−–]?\s?[\d,]+(?:\.\d+)?"


def parse_bop(text: str) -> dict | None:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    t = next((ln for ln in lines if "Balance of Payments" in ln), "")
    m = re.search(r"([A-Za-z]+)\s+(\d{4})\s*$", t)
    if not m or not _mon(m.group(1)):
        return None
    mon, year = _mon(m.group(1)), int(m.group(2))
    h = next((i for i, ln in enumerate(lines) if ln.startswith("Items")), None)
    if h is None:
        return None
    periods = lines[h].split()[1:]               # e.g. Jul-Jun, Sep, Jul-Jun, Aug, Sep, Jul-Sep
    fy = [int(x) for x in re.findall(r"FY(\d{2})", lines[h + 1])] if h + 1 < len(lines) else []
    n = len(fy)                                  # one fiscal-year label per column
    if len(periods) == n - 1:                    # the year-to-date heading spans the last two columns
        periods.append(periods[-1])
    if len(periods) != n:
        return None
    is_m = [bool(_mon(p)) and "-" not in p for p in periods]
    same = [i for i, p in enumerate(periods) if is_m[i] and _mon(p) == mon]
    ytd = [i for i, p in enumerate(periods) if "-" in p and not p.lower().startswith("jul-jun")]
    if not same or n < 4:
        return None
    latest, ly = same[-1], (same[0] if len(same) > 1 else None)
    if ly is not None and fy[ly] != fy[latest] - 1:  # the two month columns must be a year apart
        return None
    prev_m = mon - 1 if mon > 1 else 12
    prev = next((i for i, p in enumerate(periods) if is_m[i] and _mon(p) == prev_m and i != latest), None)
    if mon == 7:  # in July the month itself is the year to date
        fytd, fytd_ly = latest, ly
    else:
        fytd = ytd[-1] if ytd else None
        fytd_ly = ytd[-2] if len(ytd) > 1 else None
    out = {"year": year, "month": mon, "label": f"{MONTH_NAMES[mon]} {year}", "rows": {}}
    for key, lab in BOP_ROWS.items():
        ln = next((x for x in lines if re.match(lab + r"\s+" + _N, x)), None)
        if not ln:
            continue
        nums = [_num(x.replace(" ", "")) for x in re.findall(_N, ln[len(re.match(lab, ln).group(0)):])]
        if len(nums) != n:
            continue
        pick = lambda i: None if i is None else nums[i]  # noqa: E731
        out["rows"][key] = {"now": nums[latest], "ly": pick(ly), "prev": pick(prev), "fytd": pick(fytd),
                            "fytd_ly": pick(fytd_ly)}
    ca = out["rows"].get("ca")
    if not ca or ca["now"] is None or abs(ca["now"]) > 8000:
        return None
    ex, im, tr = (out["rows"].get(k) for k in ("exports", "imports", "trade"))
    if ex and im and tr and abs((ex["now"] - im["now"]) - tr["now"]) > 5:  # the table must add up
        return None
    return out


def bop() -> dict | None:
    r = _get(BOP_URL)
    if r is None:
        return None
    try:
        import pypdf
        text = pypdf.PdfReader(io.BytesIO(r.content)).pages[0].extract_text(extraction_mode="layout")
        d = parse_bop(text)
    except Exception as e:  # noqa: BLE001
        log.warning("balance of payments PDF could not be read: %s", e)
        return None
    if d:
        d["modified"] = _modified(r)
    return d


# ---------------------------------------------------------------- vehicle sales (PAMA)
def auto_link() -> str | None:
    """The newest 'Production-Sales-<Month>-<Year>.pdf' on PAMA's page."""
    r = _get(PAMA_PAGE)
    if r is None:
        return None
    best = None
    for a in BeautifulSoup(r.text, "lxml").find_all("a", href=True):
        href = a["href"].replace("%20", "").strip()
        m = re.search(r"/uploads/(\d{4})/(\d{2})/Production-?Sales-?([A-Za-z]+)-?(\d{4})\.pdf$", href, re.I)
        if m and _mon(m.group(3)):
            key = (int(m.group(4)), _mon(m.group(3)))
            if best is None or key > best[0]:
                best = (key, href)
    return best[1] if best else None


_CELL = re.compile(r"^(-|Awaited|[\d,]+)$", re.I)
GROUPS = [  # (name shown, PSX symbol or "", pages, keyword in the row label)
    ("Toyota (Indus Motor)", "INDU", (0, 1), "toyota"),
    ("Honda Atlas Cars", "HCAR", (0, 1), "honda"),
    ("Pak Suzuki", "", (0, 1), "suzuki"),
    ("Hyundai Nishat", "", (0, 1), "hyundai"),
    ("Sazgar (Haval, BAIC)", "SAZEW", (0, 1), "sazgar"),
    ("Millat Tractors", "MTL", (2,), "millat"),
    ("Al-Ghazi Tractors", "AGTL", (2,), "al-ghazi"),
    ("Atlas Honda (bikes)", "ATLH", (3,), "honda"),
]
TOTALS = {"cars": r"TOTAL.*\bCARS\b", "suv": r"TOTAL.*JEEPS", "trucks_buses": r"TOTAL TRUCKS.*BUSES",
          "tractors": r"TOTAL.*TRACTORS", "bikes": r"TOTAL.*Wheelers"}


def _fill_cumulative(vals: list, k: int) -> list:
    """A row one number short: one of its two cumulative totals was printed on a line of its own (PAMA 2024-25
    files). Put the missing total back from its months (the other total must still match its months)."""
    s = lambda xs: sum(x or 0 for x in xs)  # noqa: E731
    if (vals[k - 1] is not None and abs(s(vals[:k - 1]) - vals[k - 1]) <= 1 and vals[-1] is not None
            and k >= 3 and abs(s(vals[k:2 * k - 2]) - vals[-1]) <= 1):
        # the LATEST month is blank (an 'Awaited' printed only on the Prod row; Sazgar, Oct 2026): unknown
        return vals[:2 * k - 2] + [None, vals[-1]]
    if vals[k - 1] is not None and abs(s(vals[:k - 1]) - vals[k - 1]) <= 1:   # last year's total is there
        return vals + [s(vals[k:2 * k - 1])]
    if vals[-1] is not None and abs(s(vals[k - 1:2 * k - 2]) - vals[-1]) <= 1:  # this year's total is there
        return vals[:k - 1] + [s(vals[:k - 1])] + vals[k - 1:]
    return vals


def parse_autos(pages: list[str]) -> dict | None:
    """pages = layout-mode text of each PDF page. Every company has a 'Prod' row and a 'Sale' row with the
    months of last fiscal year so far + cumulative, then the same for this year."""
    k = None
    rows = []  # (page, kind, label, values)
    for pi, text in enumerate(pages):
        pend_label, pend_kind = [], None
        for ln in text.splitlines():
            toks = [t for t in re.split(r"\s{2,}", ln.strip()) if t]
            if not toks:
                continue
            if "Cumulative" in toks:
                if k is None:
                    k = toks.index("Cumulative") - (0 if _mon(toks[0][:3]) else 1) + 1
                pend_label, pend_kind = [], None
                continue
            if "Page" in ln and "Association" in ln or "PRODUCTION & SALE" in ln:
                pend_label, pend_kind = [], None
                continue
            cells = [t for t in toks if _CELL.match(t)]
            words = [t for t in toks if not _CELL.match(t) and t not in ("Prod", "Sale")]
            kind = "Prod" if "Prod" in toks else ("Sale" if "Sale" in toks else None)
            if len(cells) >= 4:
                kind = kind or pend_kind
                label = " ".join(pend_label + words)
                vals = [None if c.lower() == "awaited" else (0.0 if c == "-" else _num(c)) for c in cells]
                if k and len(vals) == 2 * k - 1:
                    vals = _fill_cumulative(vals, k)
                rows.append((pi, kind, label, vals))
                pend_label, pend_kind = [], None
            else:
                pend_label += words
                pend_kind = kind or pend_kind
    if not k or k < 2:
        return None
    ents = []
    i = 0
    while i < len(rows) - 1:
        a, b = rows[i], rows[i + 1]
        if a[1] == "Prod" and b[1] == "Sale" and len(a[3]) == len(b[3]) == 2 * k and a[0] == b[0]:
            ents.append({"page": a[0], "label": clean_ws(f"{a[2]} {b[2]}"), "prod": a[3], "sale": b[3]})
            i += 2
        else:
            i += 1

    def view(sale: list) -> dict:
        return {"now": sale[2 * k - 2], "ly": sale[k - 2], "prev": sale[2 * k - 3] if k >= 3 else None,
                "fytd": sale[2 * k - 1], "fytd_ly": sale[k - 1]}

    totals = {}
    for key, pat in TOTALS.items():
        e = next((e for e in ents if re.search(pat, e["label"], re.I)), None)
        if e and None not in (e["sale"][2 * k - 2], e["sale"][k - 2]):
            totals[key] = view(e["sale"])
    if "cars" not in totals:
        return None
    # the company rows of the passenger car page must add up to PAMA's own total
    parts = [e for e in ents if e["page"] == 0 and not re.search(r"total", e["label"], re.I)]
    s = sum(e["sale"][2 * k - 2] or 0 for e in parts)
    if abs(s - totals["cars"]["now"]) > max(2, 0.01 * totals["cars"]["now"]):
        log.warning("PAMA table does not add up: company rows %s vs total %s", s, totals["cars"]["now"])
        return None
    groups = []
    for name, sym, pgs, kw in GROUPS:
        hit = [e for e in ents if e["page"] in pgs and kw in e["label"].lower()
               and not re.search(r"total", e["label"], re.I)]
        if not hit:
            continue
        # 'Awaited' (the company has not reported yet) is unknown, not zero: one missing row = no figure
        add = lambda j: None if any(e["sale"][j] is None for e in hit) else sum(e["sale"][j] for e in hit)  # noqa: E731
        groups.append({"name": name, "sym": sym, "now": add(2 * k - 2), "ly": add(k - 2),
                       "fytd": add(2 * k - 1), "fytd_ly": add(k - 1),
                       # every month of this fiscal year so far (July first) and the same months a year earlier
                       "m_now": [add(j) for j in range(k, 2 * k - 1)], "m_ly": [add(j) for j in range(0, k - 1)]})
    return {"totals": totals, "groups": groups, "months": k - 1}


def auto_sales(url: str) -> dict | None:
    r = _get(url, timeout=60)
    if r is None:
        return None
    m = re.search(r"Production-?Sales-?([A-Za-z]+)-?(\d{4})\.pdf", url, re.I)
    try:
        import pypdf
        pages = [p.extract_text(extraction_mode="layout") for p in pypdf.PdfReader(io.BytesIO(r.content)).pages]
        d = parse_autos(pages)
    except Exception as e:  # noqa: BLE001
        log.warning("PAMA PDF could not be read: %s", e)
        return None
    if d and m and _mon(m.group(1)):
        d.update(year=int(m.group(2)), month=_mon(m.group(1)), label=f"{MONTH_NAMES[_mon(m.group(1))]} {m.group(2)}",
                 url=url, modified=_modified(r))
        return d
    return None


# ---------------------------------------------------------------- regulators (NEPRA, OGRA)
NEPRA_HOME = "https://nepra.org.pk/"
OGRA_PAGES = {  # page -> what its notices are about
    "https://www.ogra.org.pk/rlng-notified-prices-3": "RLNG price",
    "https://www.ogra.org.pk/lpg-notified-prices": "LPG price",
    "https://www.ogra.org.pk/consumer-gas-prices": "Gas price",
}


def parse_nepra(html: str) -> list[dict]:
    """NEPRA's home page tables: date (dd-mm-yyyy) | what was decided or notified | 'view' link to the PDF.
    Returns [{date, title, url}] newest first (as listed)."""
    from urllib.parse import urljoin
    soup = BeautifulSoup(html, "lxml")
    out, seen = [], set()
    for tr in soup.find_all("tr"):
        tds = tr.find_all("td", recursive=False)
        if len(tds) < 3:
            continue
        m = re.search(r"(\d{2})-(\d{2})-(\d{4})", tds[0].get_text(" "))
        a = tr.find("a", href=True)
        title = clean_ws(tds[1].get_text(" "))
        if not (m and a and len(title) > 15):
            continue
        url = urljoin(NEPRA_HOME, a["href"].strip())
        if url in seen:
            continue
        seen.add(url)
        try:
            d = datetime(int(m.group(3)), int(m.group(2)), int(m.group(1)))
        except ValueError:
            continue
        out.append({"date": d, "title": title, "url": url})
    return out


def nepra_items() -> list[dict] | None:
    r = _get(NEPRA_HOME)
    if r is None:
        return None
    items = parse_nepra(r.text)
    return items or None  # an empty list means the layout changed


def parse_ogra(html: str) -> list[dict]:
    """OGRA download lists: <li><div class="dowload-title"><p>title</p></div><a href=".../download/ID">."""
    soup = BeautifulSoup(html, "lxml")
    out = []
    for li in soup.select("li"):
        t = li.select_one(".dowload-title, .download-title")
        a = li.find("a", href=re.compile(r"/download/\d+"))
        if t and a:
            out.append({"title": clean_ws(t.get_text(" ")), "url": a["href"].split("?")[0]})
    return out


def ogra_items() -> list[dict] | None:
    out = []
    for page, kind in OGRA_PAGES.items():
        r = _get(page)
        if r is None:
            return None
        got = parse_ogra(r.text)
        if not got:
            return None
        have = {x["url"] for x in out}
        for g in got:  # the page nests lists, so the same notice can appear twice
            if g["url"] not in have and len([x for x in out if x["page"] == page]) < 12:
                have.add(g["url"])
                out.append({**g, "kind": kind, "page": page})
    return out
