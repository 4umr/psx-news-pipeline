"""Google Sheets mirror of our data (Umer, 12 Dec 2026: "fill these sheets in the background, past 10 years,
everything"). Folder "PSX research data" in Umer's Drive; the spreadsheets are made once (config `sheets.books`)
and shared with a Google service account, whose key is the GitHub secret GOOGLE_SERVICE_ACCOUNT (JSON).

What goes where (one tab per year in the price books; every book has a hidden-ish '_meta' tab with progress):
  prices_YYYY-YYYY  daily prices of every listed stock: date, symbol, sector, open, high, low, close, volume,
                    previous close (PSX reference price, after dividends / bonus) and change %. Backfill from the
                    public price history file (scstrade 2010+), then PSX's own closing file every evening.
  market            Market daily (KSE-100 OHLC + volume, breadth, value traded, policy rate in force),
                    Investor flows (weekly NCCPL by investor type 2019+, then daily from scstrade),
                    Policy rate (every SBP change since 2007).
  company           Results (every announcement since 2010: EPS quarter / year to date, dividend, bonus, class).
  calls (private)   every call family with its outcome (rewritten each night from the call logs).
  news              every headline the pipeline saw and what the editor did (public daily archive, from 4 Dec 2026).

Run: python -m pipeline sheets [--backfill] [--only market,prices,...] (workflow sheets.yml, nightly 23:50).
No secret -> logs one line and does nothing. Writes are chunked (20k rows) and paced (Sheets: 60 writes/min)."""
from __future__ import annotations

import gzip
import io
import json
import os
import time
from datetime import date, datetime, timedelta

import pandas as pd
import requests

from .common import ROOT, log, now_pkt

API = "https://sheets.googleapis.com/v4/spreadsheets"
ARCHIVE = "https://github.com/4umr/psx-news-pipeline/releases/download/archive/"
CHUNK = 20000
PRICE_HEAD = ["Date", "Symbol", "Sector", "Open", "High", "Low", "Close", "Volume", "Previous close", "Change %"]


# ------------------------------------------------------------------ Sheets API (service account)
class Book:
    """One spreadsheet: tabs, full rewrite, append, and a small key/value '_meta' tab for progress."""

    def __init__(self, sid: str, token: str):
        self.sid, self.h = sid, {"Authorization": f"Bearer {token}"}
        self._tabs: dict[str, int] | None = None

    def _req(self, method: str, path: str = "", **kw) -> dict:
        for attempt in range(6):
            r = requests.request(method, f"{API}/{self.sid}{path}", headers=self.h, timeout=120, **kw)
            if r.status_code in (429, 500, 502, 503):
                time.sleep(min(60, 5 * 2 ** attempt))
                continue
            if not r.ok:
                raise RuntimeError(f"Sheets {method} {path[:60]}: {r.status_code} {r.text[:200]}")
            time.sleep(1.1)   # stay under 60 writes a minute
            return r.json() if r.content else {}
        raise RuntimeError(f"Sheets {method} {path[:60]}: still refused after retries")

    def tabs(self) -> dict[str, int]:
        if self._tabs is None:
            d = self._req("GET", "?fields=sheets.properties(sheetId,title)")
            self._tabs = {s["properties"]["title"]: s["properties"]["sheetId"] for s in d.get("sheets", [])}
        return self._tabs

    def _batch(self, reqs: list[dict]) -> dict:
        out = self._req("POST", ":batchUpdate", json={"requests": reqs})
        self._tabs = None
        return out

    def fresh_tab(self, title: str, head: list[str]) -> None:
        """Delete and recreate a tab (much faster than clearing 100k rows), header row frozen and bold."""
        t = self.tabs()
        reqs = []
        if title in t:
            if len(t) == 1:  # a spreadsheet must keep one tab: add a placeholder first
                reqs.append({"addSheet": {"properties": {"title": "_tmp"}}})
            reqs.append({"deleteSheet": {"sheetId": t[title]}})
        reqs.append({"addSheet": {"properties": {"title": title, "gridProperties": {
            "rowCount": 2, "columnCount": max(len(head), 2), "frozenRowCount": 1}}}})
        self._batch(reqs)
        self.append(title, [head])
        t = self.tabs()
        self._batch([{"repeatCell": {"range": {"sheetId": t[title], "startRowIndex": 0, "endRowIndex": 1},
                                     "cell": {"userEnteredFormat": {"textFormat": {"bold": True}}},
                                     "fields": "userEnteredFormat.textFormat.bold"}}]
                    + ([{"deleteSheet": {"sheetId": t["_tmp"]}}] if "_tmp" in t else [])
                    + ([{"deleteSheet": {"sheetId": t["Sheet1"]}}] if "Sheet1" in t and len(t) > 1 else []))

    def ensure_tab(self, title: str, head: list[str]) -> bool:
        """True when the tab was just made (caller then writes everything, not only new rows)."""
        if title in self.tabs():
            return False
        self.fresh_tab(title, head)
        return True

    def append(self, title: str, rows: list[list]) -> int:
        for i in range(0, len(rows), CHUNK):
            self._req("POST", f"/values/{requests.utils.quote(title)}!A1:append",
                      params={"valueInputOption": "RAW", "insertDataOption": "INSERT_ROWS"},
                      json={"values": rows[i:i + CHUNK]})
        return len(rows)

    def meta(self) -> dict:
        if "_meta" not in self.tabs():
            return {}
        d = self._req("GET", "/values/_meta!A1:B200")
        return {r[0]: r[1] for r in d.get("values", []) if len(r) >= 2}

    def set_meta(self, m: dict) -> None:
        if "_meta" not in self.tabs():
            self._batch([{"addSheet": {"properties": {"title": "_meta"}}}])
        rows = [[k, str(v)] for k, v in sorted(m.items())]
        self._req("PUT", "/values/_meta!A1", params={"valueInputOption": "RAW"},
                  json={"values": rows or [["", ""]]})


def token() -> str | None:
    raw = os.environ.get("GOOGLE_SERVICE_ACCOUNT", "").strip()
    if not raw:
        return None
    from google.auth.transport.requests import Request
    from google.oauth2 import service_account
    creds = service_account.Credentials.from_service_account_info(
        json.loads(raw), scopes=["https://www.googleapis.com/auth/spreadsheets"])
    creds.refresh(Request())
    return creds.token


# ------------------------------------------------------------------ helpers
def _v(x):
    """A cell value: NaN / None -> '', numpy numbers -> plain numbers, rounded."""
    if x is None:
        return ""
    try:
        if pd.isna(x):
            return ""
    except (TypeError, ValueError):
        pass
    if hasattr(x, "item"):
        x = x.item()
    if isinstance(x, float):
        return round(x, 4)
    if isinstance(x, (datetime, date)):
        return x.strftime("%Y-%m-%d")
    if isinstance(x, (list, dict)):
        return json.dumps(x, separators=(",", ":"))[:500]
    return x


def _download(url: str) -> bytes | None:
    try:
        r = requests.get(url, timeout=120)
        return r.content if r.ok else None
    except requests.RequestException:
        return None


def _history() -> tuple[pd.DataFrame, dict]:
    """The long price history: data/history_2010.csv.gz when present (local research copy), else downloaded from
    scstrade for every listed stock since 1 Jan of `first_year` (about 10 minutes on GitHub)."""
    global _HIST
    if _HIST is not None:
        return _HIST
    p = ROOT / "data" / "history_2010.csv.gz"
    sp = ROOT / "data" / "history_2010.sectors.json"
    if p.exists():
        df = pd.read_csv(p, parse_dates=["date"])
        sectors = json.loads(sp.read_text()) if sp.exists() else {}
    else:
        from . import prices
        syms, sectors = prices.universe()
        log.info("sheets: downloading price history of %d stocks since %d", len(syms), _FIRST)
        df = prices.fetch(syms, datetime(_FIRST, 1, 1), now_pkt().replace(tzinfo=None), workers=6)
    import html
    sectors = {k: html.unescape(v) for k, v in sectors.items()}
    _HIST = (df, sectors)
    return _HIST


_HIST: tuple | None = None
_FIRST = 2016


def _flows_week(fri: date) -> list[list]:
    """NCCPL flows by investor type and sector for the week ending on this Friday (USD m), from scstrade."""
    from .flows import sector_key
    from .sources import scs
    mon = fri - timedelta(days=4)
    for _ in range(3):
        try:
            rows = scs._post("FIPILIPI.aspx/loadfipisector", {"date1": mon.strftime("%m/%d/%Y"), "date2": fri.strftime("%m/%d/%Y")})
            break
        except Exception:  # noqa: BLE001
            time.sleep(3)
    else:
        return []
    return [[fri.isoformat(), (r.get("FLTypeNew") or "").strip(), sector_key(r.get("FLSectorName") or ""),
             _v(r.get("FLNetValueUSD")), _v(r.get("FLBuyValue")), _v(r.get("FLSellValue")), "", "weekly (week ending)"]
            for r in rows]


def _price_rows(df: pd.DataFrame, sectors: dict) -> list[list]:
    df = df.sort_values(["date", "sym"])
    chg = (df["c"] / df["ref"] - 1) * 100
    return [[d.strftime("%Y-%m-%d"), s, sectors.get(s, ""), _v(o), _v(h), _v(lo), _v(c), _v(v), _v(r), _v(round(x, 2) if pd.notna(x) else None)]
            for d, s, o, h, lo, c, v, r, x in zip(df["date"], df["sym"], df["o"], df["h"], df["l"], df["c"], df["v"],
                                                  df["ref"], chg)]


def _psx_day(day: date) -> pd.DataFrame | None:
    """PSX's official closing file for one day as a history-shaped frame (None = not a trading day / not out)."""
    from .sources import psxfile
    rows = psxfile.closing(day)
    if not rows:
        return None
    df = pd.DataFrame(rows)
    ren = {"symbol": "sym", "open": "o", "high": "h", "low": "l", "close": "c", "volume": "v", "ldcp": "ref"}
    df = df.rename(columns={k: v for k, v in ren.items() if k in df.columns})
    if "sym" not in df or "c" not in df:
        return None
    df["date"] = pd.Timestamp(day)
    # shares only: government bills / bonds (sector 36: '3 Month GHS', PIBs, sukuk, TFCs) are in the same file
    debt = df.get("name", pd.Series("", index=df.index)).astype(str).str.contains(
        r"\bGHS\b|SUKUK|\bTFC\b|\bPIB\b|T-BILL|IJARA", case=False, regex=True)
    return df[(df.get("sector", "").astype(str) != "36") & ~debt]


def _book_for_year(cfg: dict, year: int) -> str | None:
    for name, sid in (cfg.get("books") or {}).items():
        if name.startswith("prices_"):
            a, b = (int(x) for x in name.split("_")[1].split("-"))
            if a <= year <= b:
                return sid
    return None


# ------------------------------------------------------------------ datasets
def prices(cfg: dict, tok: str, backfill: bool) -> str:
    global _FIRST
    first = _FIRST = int(cfg.get("first_year", 2016))
    df, sectors = _history() if backfill else (None, {})
    done = []
    if backfill:
        for year in range(first, now_pkt().year + 1):
            sid = _book_for_year(cfg, year)
            part = df[df["date"].dt.year == year]
            if not sid or part.empty:
                continue
            b = Book(sid, tok)
            b.fresh_tab(str(year), PRICE_HEAD)
            n = b.append(str(year), _price_rows(part, sectors))
            m = b.meta()
            m[f"prices_{year}_last"] = part["date"].max().strftime("%Y-%m-%d")
            b.set_meta(m)
            done.append(f"{year}: {n:,} rows")
    # every session after the last one written, from PSX's own closing file (fills gaps, then the daily row)
    year = now_pkt().year
    sid = _book_for_year(cfg, year)
    if not sid:
        return "prices: no book for " + str(year)
    b = Book(sid, tok)
    made = b.ensure_tab(str(year), PRICE_HEAD)
    m = b.meta()
    last = m.get(f"prices_{year}_last") or ("" if made else m.get("prices_last", ""))
    start = date.fromisoformat(last) + timedelta(days=1) if last else date(year, 1, 1)
    if not sectors:
        from . import prices as _px
        import html
        sectors = {k: html.unescape(v) for k, v in _px.universe()[1].items()}
    new = 0
    d = start
    while d <= now_pkt().date():
        if d.weekday() < 5:
            day = _psx_day(d)
            if day is not None and not day.empty:
                new += b.append(str(year), _price_rows(day, sectors))
                m[f"prices_{year}_last"] = d.isoformat()
                b.set_meta(m)
        d += timedelta(days=1)
    done.append(f"{year} daily: {new:,} new rows since {start}")
    return "prices: " + "; ".join(done)


def market(cfg: dict, tok: str, backfill: bool) -> str:
    from .pf.data import POLICY
    from .sources import scs
    b = Book(cfg["books"]["market"], tok)
    days = 7300 if backfill else 20
    idx = scs.index_history(days)
    sched = sorted((d, r) for d, r in POLICY)

    def rate_on(d: str):
        r = None
        for dd, rr in sched:
            if dd <= d:
                r = rr
        return r
    m = b.meta()
    last = "" if backfill else m.get("market_last", "")
    breadth: dict[str, tuple] = {}
    if backfill:
        df, _ = _history()
        df = df[df["ref"] > 0]
        g = df.assign(up=df["c"] > df["ref"], dn=df["c"] < df["ref"], val=df["c"] * df["v"]).groupby("date")
        breadth = {d.strftime("%Y-%m-%d"): (int(u), int(n), int(t - u - n), float(val))
                   for d, u, n, t, val in zip(g.size().index, g["up"].sum(), g["dn"].sum(), g.size(), g["val"].sum())}
    head = ["Date", "KSE-100 open", "High", "Low", "Close", "Volume", "Change %", "Advancers", "Decliners",
            "Unchanged", "Value traded (Rs)", "SBP policy rate %"]
    if backfill:
        b.fresh_tab("Market daily", head)
    else:
        b.ensure_tab("Market daily", head)
    rows, prev = [], None
    for r in idx:
        d = r["date"].strftime("%Y-%m-%d")
        c = r.get("kse_index_close")
        if d > last:
            if not breadth.get(d):
                day = _psx_day(r["date"].date()) if not backfill else None
                if day is not None and not day.empty:
                    day = day[day["ref"] > 0]
                    u, n = int((day["c"] > day["ref"]).sum()), int((day["c"] < day["ref"]).sum())
                    breadth[d] = (u, n, len(day) - u - n, float((day["c"] * day["v"]).sum()))
            br = breadth.get(d) or ("", "", "", "")
            rows.append([d, _v(r.get("kse_index_open")), _v(r.get("kse_index_high")), _v(r.get("kse_index_low")), _v(c),
                         _v(r.get("kse_index_value")), _v(round((c / prev - 1) * 100, 2) if prev and c else None),
                         *[_v(x) for x in br], _v(rate_on(d))])
        prev = c or prev
    b.append("Market daily", rows)
    if rows:
        m["market_last"] = rows[-1][0]
    out = [f"market daily: {len(rows)} rows"]
    # SBP policy rate changes
    if backfill or "Policy rate" not in b.tabs():
        b.fresh_tab("Policy rate", ["Effective date", "SBP policy rate %", "Change (points)"])
        pr, pv = [], None
        for d, r in sched:
            pr.append([d, r, "" if pv is None else round(r - pv, 2)])
            pv = r
        b.append("Policy rate", pr)
    # investor flows: weekly NCCPL by type (research file), then daily from scstrade
    fh = ["Date", "Investor type", "Sector", "Net (USD m)", "Buy (USD m)", "Sell (USD m)", "Net (Rs m)", "Basis"]
    if backfill:
        b.fresh_tab("Investor flows", fh)
    else:
        b.ensure_tab("Investor flows", fh)
    # weekly by investor type and sector (2019+ at backfill, then each finished week)
    wk_last = "" if backfill else m.get("flows_week_last", "")
    fri = date.fromisoformat(wk_last) + timedelta(days=7) if wk_last else date(2019, 1, 4)
    from concurrent.futures import ThreadPoolExecutor
    fris = []
    while fri <= now_pkt().date() - timedelta(days=1):
        fris.append(fri)
        fri += timedelta(days=7)
    with ThreadPoolExecutor(4) as ex:
        parts = list(ex.map(_flows_week, fris))
    wr = [r for p in parts for r in p]
    b.append("Investor flows", wr)
    for f_, p_ in zip(fris, parts):  # stop at the first week scstrade did not answer: it is asked again next run
        if not p_ and not backfill:
            break
        m["flows_week_last"] = f_.isoformat()
    out.append(f"flows weekly {len(wr):,}")
    fl_last = m.get("flows_daily_last", "")
    d = (date.fromisoformat(fl_last) + timedelta(days=1)) if fl_last else now_pkt().date() - timedelta(days=7)
    fr = []
    while d <= now_pkt().date():
        if d.weekday() < 5:
            x = scs.fipi(datetime.combine(d, datetime.min.time()))
            if x:
                for who, v in (x.get("summary") or {}).items():
                    if isinstance(v, dict):
                        fr.append([d.isoformat(), who, "All", _v(v.get("net")), _v(v.get("buy")), _v(v.get("sell")), "", "daily"])
                for grp in ("fipi", "lipi"):
                    for who, v in (x.get(grp) or {}).items():
                        if isinstance(v, (int, float)):
                            fr.append([d.isoformat(), who, "All", "", "", "", round(v / 1e6, 2), "daily"])
                m["flows_daily_last"] = d.isoformat()
        d += timedelta(days=1)
    b.append("Investor flows", fr)
    out.append(f"flows daily {len(fr)}")
    b.set_meta(m)
    return "market: " + ", ".join(out)


RES_HEAD = ["Announced", "Time", "Symbol", "Period", "Kind", "Year", "EPS (period)", "EPS (year to date)",
            "Dividend %", "Bonus %", "Right %", "Ex-date", "Restated", "Same period a year earlier (EPS)", "Change %", "Class"]
DIV_HEAD = ["Announced", "Symbol", "Period", "Ex-date (buy before it)", "Cash dividend % of face value", "Face value (Rs)",
            "Dividend (Rs per share)", "Bonus shares %", "Right shares %", "Close on announcement (Rs)",
            "Dividend yield on that close %"]
YEAR_HEAD = ["Symbol", "Year", "Cash dividend % of face value", "Face value (Rs)", "Dividends in the year (Rs per share)",
             "Bonus shares %", "Right shares %"]


def _res_row(r: dict, sym: str) -> dict | None:
    from . import earnings
    if not r.get("date"):
        return None
    lab = (r.get("bm_quarter_number") or "").strip().upper()
    mm = earnings._LABEL.match(lab)
    try:
        ex = datetime.strptime((r.get("bm_bc_exp") or "").strip(), "%d %b %Y").strftime("%Y-%m-%d")
    except ValueError:
        ex = ""
    q, c = r.get("bm_eps_quarter"), r.get("bm_eps_cum")
    import re
    return {"sym": sym, "date": r["date"].strftime("%Y-%m-%d"), "time": (r.get("bm_time") or "").strip().upper(),
            "label": lab, "kind": mm.group(1) if mm else "", "yy": int(mm.group(2)) if mm else None,
            "eps_q": earnings._num(q), "eps_cum": earnings._num(c), "div": earnings._pct(r.get("bm_dividend")),
            "bonus": earnings._pct(r.get("bm_bonus")), "right": earnings._pct(r.get("bm_right_per")), "ex": ex,
            "restated": bool(re.search(r"rest|retat", f"{q} {c}", re.I))}


def _faces() -> dict[str, float]:
    p = ROOT / "state" / "meta.json"
    try:
        m = json.loads(p.read_text(encoding="utf-8"))
        return {k: v.get("face_value") for k, v in m.items() if isinstance(v, dict) and v.get("face_value")}
    except (OSError, json.JSONDecodeError):
        return {}


def company(cfg: dict, tok: str, backfill: bool) -> str:
    """Results (every announcement since ~2010, with ex-date), Dividends paid (every payout: % of face value,
    Rs per share, bonus, rights, yield on the announcement-day close) and Dividends by year (Karachi Stocks, 1999+)."""
    from concurrent.futures import ThreadPoolExecutor

    from . import earnings, prices
    from .sources import scs
    b = Book(cfg["books"]["company"], tok)
    m = b.meta()
    faces = _faces()
    if backfill:
        syms, _ = prices.universe()
        with ThreadPoolExecutor(6) as ex:
            parts = list(ex.map(lambda x: [_res_row(r, x) for r in scs.results_history(x)], syms))
        res = pd.DataFrame([r for p in parts for r in p if r])
        seen: set = set()
        hist, _ = _history()
        closes = {(s, d.strftime("%Y-%m-%d")): c for s, d, c in zip(hist["sym"], hist["date"], hist["c"])}
    else:
        syms = []
        seen = set(json.loads(m.get("results_seen", "[]")))
        res = pd.DataFrame([x for x in (_res_row(r, (r.get("company_code") or "").strip()) for r in scs.results()
                                        if (r.get("company_code") or "").strip()) if x])
        closes = {}
    if res.empty:
        return "company: nothing new"
    res["key"] = res["sym"] + "|" + res["date"] + "|" + res["label"].astype(str)
    res = res[~res["key"].isin(seen)].drop_duplicates("key")
    if res.empty:
        return "company: nothing new"
    if not closes:  # daily: the announcement-day close from PSX's file
        for d in sorted(set(res["date"])):
            day = _psx_day(date.fromisoformat(d))
            if day is not None:
                closes.update({(s, d): c for s, c in zip(day["sym"], day["c"])})
    if backfill:  # same period a year earlier, change and class, from the whole history at once
        try:
            res = earnings.classify(res)
            res["date"] = res["date"].dt.strftime("%Y-%m-%d")
            res["ly"] = res["eps_cum_ly"].where(res["kind"].isin(["FY", "CY"]), res["eps_q_ly"])
            g = res["yoy_cum"].where(res["kind"].isin(["FY", "CY"]), res["yoy_q"])
            res["chg"] = (g * 100).round(1)
        except Exception:  # noqa: BLE001  the plain figures still go in
            log.exception("sheets: results classify failed")
    else:  # a few new results: compare each with the company's own history
        extra = []
        for r in res.to_dict("records"):
            try:
                a = earnings.assess(r["sym"], r["label"]) or {}
            except Exception:  # noqa: BLE001
                a = {}
            extra.append((a.get("eps_ly"), None if a.get("yoy") is None else round(a["yoy"] * 100, 1), a.get("cls")))
        res["ly"], res["chg"], res["cls"] = [e[0] for e in extra], [e[1] for e in extra], [e[2] for e in extra]
    ly, yoy, cls = "ly", "chg", "cls"
    res = res.sort_values(["date", "sym"])
    out, divs = [], []
    for r in res.to_dict("records"):
        out.append([r["date"], _v(r.get("time")), r["sym"], _v(r.get("label")), _v(r.get("kind")), _v(r.get("yy")),
                    _v(r.get("eps_q")), _v(r.get("eps_cum")), _v(r.get("div")), _v(r.get("bonus")), _v(r.get("right")),
                    _v(r.get("ex")), _v(bool(r.get("restated"))), _v(r.get(ly)), _v(r.get(yoy)), _v(r.get(cls))])
        if (r.get("div") or 0) > 0 or (r.get("bonus") or 0) > 0 or (r.get("right") or 0) > 0:
            fv = faces.get(r["sym"]) or 10.0
            rs = round((r.get("div") or 0) * fv / 100, 4) if r.get("div") else ""
            c = closes.get((r["sym"], r["date"]))
            divs.append([r["date"], r["sym"], _v(r.get("label")), _v(r.get("ex")), _v(r.get("div")), fv, rs,
                         _v(r.get("bonus")), _v(r.get("right")), _v(c), _v(round(rs / c * 100, 2) if rs and c else None)])
    for tab, head, rows in (("Results", RES_HEAD, out), ("Dividends paid", DIV_HEAD, divs)):
        if backfill:
            b.fresh_tab(tab, head)
        else:
            b.ensure_tab(tab, head)
        b.append(tab, rows)
    m["results_seen"] = json.dumps((list(seen) + list(res["key"]))[-3000:])
    msg = [f"{len(out):,} results", f"{len(divs):,} payouts"]
    # dividends by calendar year since 1999 (Karachi Stocks): full refresh at backfill and once a month
    month = now_pkt().strftime("%Y-%m")
    if backfill or m.get("div_years_month") != month:
        from .sources import khi
        syms = syms or prices.universe()[0]
        yr = []
        for sym in syms:
            try:
                for r in khi.dividends(sym):
                    fv = faces.get(sym) or 10.0
                    yr.append([sym, r["year"], r["cash_pct"], fv, round(r["cash_pct"] * fv / 100, 4),
                               r["bonus_pct"], r["rights_pct"]])
            except Exception:  # noqa: BLE001
                continue
        if yr:
            b.fresh_tab("Dividends by year", YEAR_HEAD)
            b.append("Dividends by year", yr)
            m["div_years_month"] = month
            msg.append(f"{len(yr):,} company-years of dividends")
    b.set_meta(m)
    return "company: " + ", ".join(msg)


CALL_TABS = [  # (tab, file, key or None = the whole list)
    ("Blue-chip AI views", "state/lab/calls.json", "calls"),
    ("Top-30 AI trial", "state/lab/calls.json", "calls_wide"),
    ("Scan AI views", "state/lab/calls.json", "calls_scan_ai"),
    ("Scan flags", "state/lab/calls.json", "calls_scan"),
    ("Underdog triggers", "state/lab/calls.json", "underdog"),
    ("Swing signals", "state/swing.json", "log"),
    ("Trade cards", "state/swing.json", "trade_cards"),
    ("Conviction calls", "state/swing.json", "conviction"),
    ("Smart money alerts", "state/swing.json", "smart"),
    ("Predictions", "state/lab/predict_log.json", None),
]


def _flat(rows: list) -> tuple[list[str], list[list]]:
    rows = [r for r in rows if isinstance(r, dict)]
    keys: list[str] = []
    for r in rows:
        for k, v in r.items():
            if not isinstance(v, dict) and k not in keys:
                keys.append(k)
            elif isinstance(v, dict):
                for k2, v2 in v.items():
                    if not isinstance(v2, (dict, list)) and f"{k}.{k2}" not in keys:
                        keys.append(f"{k}.{k2}")
    first = [k for k in ("date", "sym", "id") if k in keys]
    keys = first + [k for k in keys if k not in first]

    def get(r, k):
        if "." in k and k not in r:
            a, b = k.split(".", 1)
            return (r.get(a) or {}).get(b) if isinstance(r.get(a), dict) else None
        return r.get(k)
    return keys, [[_v(get(r, k)) for k in keys] for r in rows]


def calls(cfg: dict, tok: str, backfill: bool) -> str:
    """Private: every call family and its outcome, rewritten in full each night (rows are updated as scored)."""
    b = Book(cfg["books"]["calls"], tok)
    out = []
    for tab, path, key in CALL_TABS:
        p = ROOT / path
        if not p.exists():
            continue
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        rows = d if key is None and isinstance(d, list) else (d.get(key) if isinstance(d, dict) and key else
                                                                (d.get("log") if isinstance(d, dict) else None))
        if not rows:
            continue
        if isinstance(rows, dict):
            rows = [dict(v, key=k) if isinstance(v, dict) else {"key": k, "value": v} for k, v in rows.items()]
        head, body = _flat(rows)
        if not head:
            continue
        b.fresh_tab(tab, head)
        b.append(tab, body)
        out.append(f"{tab} {len(body)}")
    # level alerts and live call alerts live in the news state (sealed with the bot token)
    try:
        from .state import State
        sp = ROOT / "state" / "news_state.json"
        if sp.exists():
            st = State(sp)
            for tab, key in (("Level alerts", "level_log"), ("Live call alerts", "call_log")):
                rows = st.data.get(key)
                if isinstance(rows, dict):
                    rows = [dict(v, key=k) if isinstance(v, dict) else {"key": k, "value": v} for k, v in rows.items()]
                if rows:
                    head, body = _flat(rows)
                    b.fresh_tab(tab, head)
                    b.append(tab, body)
                    out.append(f"{tab} {len(body)}")
    except Exception:  # noqa: BLE001
        log.exception("sheets: level alerts not written")
    return "calls: " + (", ".join(out) or "no call logs found")


def news(cfg: dict, tok: str, backfill: bool) -> str:
    b = Book(cfg["books"]["news"], tok)
    m = b.meta()
    last = "" if backfill else m.get("news_last", "")
    head = None
    start = date(2026, 12, 4)
    d = max(start, date.fromisoformat(last) + timedelta(days=1)) if last else start
    n = 0
    if backfill and "News" in b.tabs():
        b.fresh_tab("News", ["(filling)"])
    while d < now_pkt().date():
        raw = _download(ARCHIVE + f"archive-news-{d.isoformat()}.csv.gz")
        if raw:
            f = pd.read_csv(io.BytesIO(gzip.decompress(raw)))
            if head is None:
                head = list(f.columns)
                if backfill or "News" not in b.tabs() or b.tabs().get("News") is None:
                    b.fresh_tab("News", head)
                elif m.get("news_head") and json.loads(m["news_head"]) != head:
                    log.warning("sheets: news archive columns changed")
            b.append("News", [[_v(x) for x in row] for row in f[head if set(head) <= set(f.columns) else f.columns].itertuples(index=False)])
            n += len(f)
            m["news_last"], m["news_head"] = d.isoformat(), json.dumps(head)
        d += timedelta(days=1)
    b.set_meta(m)
    return f"news: {n:,} headlines"


PARTS = {"prices": prices, "market": market, "company": company, "calls": calls, "news": news}


def run(cfg_all: dict, backfill: bool = False, only: list[str] | None = None) -> list[str]:
    cfg = cfg_all.get("sheets") or {}
    if not cfg.get("enabled", True):
        log.info("sheets: switched off")
        return []
    tok = token()
    if not tok:
        log.info("sheets: no GOOGLE_SERVICE_ACCOUNT secret yet; nothing written")
        return []
    out = []
    for name, fn in PARTS.items():
        if only and name not in only:
            continue
        try:
            msg = fn(cfg, tok, backfill)
        except Exception as e:  # noqa: BLE001  one dataset failing must not stop the others
            log.exception("sheets %s failed", name)
            msg = f"{name}: FAILED ({str(e)[:150]})"
        log.info("sheets %s", msg)
        out.append(msg)
    return out
