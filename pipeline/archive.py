"""Daily archive of the data that disappears if it is not saved on the day (Umer, 4 Dec 2026: "collect the
history you need for accuracy and the best predictions").

  archive-news-YYYY-MM-DD.csv.gz     every headline the pipeline saw that day (time, publication time, source,
                                     link, topic, score) + what the editor did with it (posted / admin, reason,
                                     AI materiality, kind, level). state keeps only 36 h of headlines and the last
                                     400 decisions, so without this the news history is gone within days.
  archive-filings-YYYY-MM-DD.csv.gz  PSX company filings logged that day (time, symbol, kind, title, price then).
  archive-psx-YYYY-MM-DD.csv.gz      PSX's official closing file (every listed symbol: open, high, low, close,
                                     volume, reference price). Includes companies that may be delisted later:
                                     price history without survivorship bias from now on.
  archive-snap-YYYY-MM-DD.csv.gz     (Research Lab run, lab.yml) the scstrade snapshot of ~380 liquid stocks:
                                     price, EPS, book value, P/E, P/B, ROE, dividend yield, margins, debt...
                                     point-in-time fundamentals, which cannot be downloaded for past dates.

  archive-khi-YYYY-MM-DD.csv.gz      Karachi Stocks (Business Recorder) data that is only shown for the latest day:
                                     MTS / MFS positions, futures open interest, delivery %, market leverage, index
                                     P/E, breadth, PKRV curve, KIBOR, commodities, mutual fund NAVs and returns,
                                     broker research titles. Long format: kind, sym, date, key, value (`khi_rows`).

  archive-index-YYYY-MM-DD.csv.gz    PSX's KSE-100 table (free-float shares, weight) joined to the all-share table
                                     (total shares, price, cap): data for testing index recompositions (rebalance.py).
  archive-flow-YYYY-MM-DD.csv.gz     order flow of the day for the KSE-30 stocks from Karachi Stocks' tick feed (quote-
                                     rule buyer share, VWAP, volume by hour, closing queue); untested, kept for later.

News / filings / PSX / Karachi Stocks are written by the news loop after 23:30 (`daily`), index + flow after the close (`after_close`); files sit in state/intraday (already
cached by pipeline.yml) and are uploaded to the PUBLIC release 'archive' by the workflow (public data only;
nothing private goes in). Kept locally for KEEP_DAYS. Snapshots: `snapshots`, state/lab/archive, lab.yml.
"""
from __future__ import annotations

import csv
import gzip
import io
from datetime import datetime, timedelta
from pathlib import Path

from .common import PKT, ROOT, log

DIR = ROOT / "state" / "intraday"
LAB_DIR = ROOT / "state" / "lab" / "archive"
KEEP_DAYS = 10


def _write(path: Path, rows: list[dict], cols: list[str]) -> None:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=cols, extrasaction="ignore")
    w.writeheader()
    w.writerows(rows)
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt", encoding="utf-8", newline="") as f:
        f.write(buf.getvalue())


def _clean(folder: Path, prefix: str, now: datetime) -> None:
    cut = f"{now - timedelta(days=KEEP_DAYS):%Y-%m-%d}"
    for p in folder.glob(prefix + "*.csv.gz"):
        if p.name[len(prefix):len(prefix) + 10] < cut:
            p.unlink()


def _ts(t) -> str:
    return datetime.fromtimestamp(t, PKT).strftime("%Y-%m-%d %H:%M:%S") if t else ""  # Pakistan time


def news_rows(state, start: float, end: float) -> list[dict]:
    """Headlines of [start, end) with the editor's decision attached (by title)."""
    dec = {}
    for r in state.data.get("news_log", []):
        if start <= (r.get("ts") or 0) < end:
            dec[r.get("t", "")] = r
    rows, seen = [], set()
    for h in state.data.get("headlines", []):
        if not start <= (h.get("ts") or 0) < end:
            continue
        t = h.get("t", "")
        seen.add(t)
        d = dec.get(t, {})
        rows.append({"time": _ts(h.get("ts")), "published": _ts(d.get("pub")), "title": t, "source": h.get("s", ""),
                     "link": h.get("u", ""), "topic": h.get("topic", ""), "score": h.get("sc", ""),
                     "decision": d.get("d", ""), "reason": d.get("why", ""), "materiality": d.get("mat", ""),
                     "confirmed": d.get("conf", ""), "kind": d.get("kind", ""), "level": d.get("lvl", "")})
    for t, d in dec.items():  # decisions whose headline already left the 36-hour list
        if t not in seen:
            rows.append({"time": _ts(d.get("ts")), "published": _ts(d.get("pub")), "title": t, "source": d.get("s", ""),
                         "link": "", "topic": d.get("topic", ""), "score": d.get("sc", ""), "decision": d.get("d", ""),
                         "reason": d.get("why", ""), "materiality": d.get("mat", ""), "confirmed": d.get("conf", ""),
                         "kind": d.get("kind", ""), "level": d.get("lvl", "")})
    return sorted(rows, key=lambda r: r["time"])


NEWS_COLS = ["time", "published", "title", "source", "link", "topic", "score", "decision", "reason", "materiality",
             "confirmed", "kind", "level"]
FILING_COLS = ["time", "sym", "kind", "title", "price", "link"]
PSX_COLS = ["sym", "sector", "name", "o", "h", "l", "c", "v", "ref"]


KHI_COLS = ["kind", "sym", "date", "key", "value"]
INDEX_COLS = ["sym", "member", "price", "ldcp", "vol", "ff_m", "shares_m", "cap_m", "wtg"]
FLOW_COLS = ["sym", "vwap", "last", "prev", "volume", "trades", "buy_pct", "classified_pct", "bid", "bid_qty", "ask",
             "ask_qty", "h09", "h10", "h11", "h12", "h13", "h14", "h15", "time"]
FLOW_SECONDS = 170  # stop reading tick files after this long (30 files of ~3 MB at 0.8 s apart)


def khi_rows(khi, now: datetime) -> list[dict]:
    """One long table of everything Karachi Stocks shows only for the latest day (see module docstring)."""
    rows: list[dict] = []

    def add(kind, sym, d, key, value):
        if value is not None and value != "":
            rows.append({"kind": kind, "sym": sym, "date": d, "key": key, "value": value})
    for r in khi.mts():
        for k in ("net_amt", "net_vol", "new_amt", "released_amt", "pct", "rate"):
            add("mts", r["sym"], r["date"], k, r.get(k))
    for r in khi.mfs():
        for k in ("net_val", "pct", "pct_ff", "rate"):
            add("mfs", r["sym"], r["date"], k, r.get(k))
    for r in khi.futures_oi():
        for k in ("contracts", "shares", "oi_rs", "free_float", "pct_ff"):
            add("futures_oi", r["contract"], r["date"], k, r.get(k))
    today = f"{now:%Y-%m-%d}"
    st = khi.settlement()  # published with a lag (the latest day is usually the previous session): keep the newest day
    last = max((r["date"] for r in st), default="")
    for r in (x for x in st if x["date"] == last):
        for k in ("vol", "value", "set_vol", "set_value", "pct_vol", "pct_value"):
            add("settlement", r["sym"], r["date"], k, r.get(k))
    lv = khi.leverage()
    for k in ("mts_bn", "mfs_bn", "foi_bn", "total_bn"):
        add("leverage", "", lv.get("as_of", ""), k, lv.get(k))
    for idx in ("Brindex100", "Brindex30"):
        pe = khi.index_pe(idx, f"{now - timedelta(days=10):%Y-%m-%d}")
        if pe:
            add("index_pe", idx, pe[-1][0], "pe", pe[-1][2])
            add("index_pe", idx, pe[-1][0], "close", pe[-1][1])
    b = khi.breadth()
    if b:
        for k in ("trades", "up", "down", "same", "traded"):
            add("breadth", "", b[-1]["date"], k, b[-1].get(k))
    c = khi.pkrv()
    if c:
        for k, v in c[-1].items():
            if k != "date":
                add("pkrv", "", c[-1]["date"], k, v)
    for t, r in khi.kibor().items():
        add("kibor", t, r.get("date", ""), "bid", r.get("bid"))
        add("kibor", t, r.get("date", ""), "ask", r.get("ask"))
    for r in khi.commodities():
        add("commodity", r["name"], r["date"], r["unit"], r["close"])
    for r in khi.grain():
        add("grain", r["name"], r["date"], "high", r["high"])
    for r in khi.mutual_funds():
        for k in ("nav", "ytd", "d30", "d365", "y3"):
            add("fund", r["fund"], r["date"], k, r.get(k))
    for r in khi.research_day(today):
        add("research", r["broker"], today, r["title"], r["url"])
    return rows


def index_rows() -> list[dict]:
    """PSX's KSE-100 table (free-float shares, weight) + the all-share table (total shares, price, cap), one row per
    listed stock: the point-in-time data a future test of index recompositions needs (see rebalance.py)."""
    from .sources import psx
    k, a = psx.index_table("KSE100"), psx.index_table("ALLSHR")
    if len(k) < 90 or len(a) < 400:
        return []
    kk = {r["sym"]: r for r in k}
    out = []
    for r in a:
        m = kk.get(r["sym"])
        out.append({"sym": r["sym"], "member": 1 if m else 0, "price": r["price"], "ldcp": r["ldcp"], "vol": r["vol"],
                    "ff_m": m["ff_m"] if m else "", "shares_m": r.get("shares_m"), "cap_m": r.get("cap_m"),
                    "wtg": m["wtg"] if m else ""})
    return out


def flow_rows(khi, now: datetime) -> list[dict]:
    """Order flow of today's session for the KSE-30 stocks (quote-rule buyer share, VWAP, volume by hour, closing
    queue): one compact row per stock instead of ~3 MB of ticks. NOT tested yet: collected to be tested later."""
    import time as _t
    from .sources import psx
    syms = psx.index_members("KSE30")
    if len(syms) < 20:
        return []
    out, t0 = [], _t.time()
    for s in syms:
        if _t.time() - t0 > FLOW_SECONDS:
            log.warning("archive: order flow stopped after %d stocks (time limit)", len(out))
            break
        try:
            of = khi.orderflow(khi.ticks(s))
        except Exception:  # noqa: BLE001
            continue
        if not of:
            continue
        row = {"sym": s, "time": of.get("time", "")}
        for k in ("vwap", "last", "prev", "volume", "trades", "buy_pct", "classified_pct", "bid", "bid_qty", "ask", "ask_qty"):
            v = of.get(k)
            row[k] = round(v, 4) if isinstance(v, float) else v
        for h in range(9, 16):
            row[f"h{h:02d}"] = of.get("by_hour", {}).get(f"{h:02d}", 0)
        out.append(row)
    return out


def _flow(now: datetime) -> list[dict]:
    from .sources import khi
    return flow_rows(khi, now) if khi.enabled("archive") else []


def after_close(state, now: datetime) -> list[str]:
    """Weekdays from 16:45 PKT (after Friday's later close too), once: PSX's index tables and the KSE-30 order flow
    of the session. Written soon after the close because the tick feed is only certain to hold today's session then;
    skipped on a day PSX did not trade (no official closing file by 22:00 = holiday, then given up)."""
    if now.weekday() > 4 or (now.hour, now.minute) < (16, 45):
        return []
    day = f"{now:%Y-%m-%d}"
    if state.flag(f"archive2:{day}"):
        return []
    from .sources import psxfile
    last = state.data.get("archive2_try") or 0
    if now.timestamp() - last < 600:   # the closing file is asked at most every 10 minutes
        return []
    state.data["archive2_try"] = now.timestamp()
    if psxfile._CACHE.get(now.date().isoformat(), 0) is None:
        psxfile._CACHE.pop(now.date().isoformat())  # a 'not out yet' answer is cached per process: ask again
    if not psxfile.closing(now.date()):
        if now.hour >= 22:
            state.set_flag(f"archive2:{day}")  # no session today (holiday): nothing to save
        return []                              # file not out yet: asked again next pass
    state.set_flag(f"archive2:{day}")
    out = []
    for name, fn, cols in (("index", index_rows, INDEX_COLS), ("flow", lambda: _flow(now), FLOW_COLS)):
        try:
            rows = fn()
        except Exception:  # noqa: BLE001
            log.exception("archive: %s failed", name)
            rows = []
        if rows:
            p = DIR / f"archive-{name}-{day}.csv.gz"
            _write(p, rows, cols)
            out.append(p.name)
    log.info("archive after close: %s", ", ".join(out) or "nothing")
    return out


def daily(state, now: datetime) -> list[str]:
    """Once a day after 23:30 PKT: write today's news, filings and PSX closing file. Returns the files written."""
    if (now.hour, now.minute) < (23, 30):
        return []
    day = f"{now:%Y-%m-%d}"
    if state.flag(f"archive:{day}"):
        return []
    state.set_flag(f"archive:{day}")
    start = now.replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
    out = []
    news = news_rows(state, start, start + 86400)
    if news:
        p = DIR / f"archive-news-{day}.csv.gz"
        _write(p, news, NEWS_COLS)
        out.append(p.name)
    fil = [{"time": e.get("t", ""), "sym": e.get("sym", ""), "kind": e.get("kind", ""), "title": e.get("title", ""),
            "price": e.get("px", ""), "link": e.get("url", "")} for e in state.data.get("events", []) if e.get("d") == day]
    if fil:
        p = DIR / f"archive-filings-{day}.csv.gz"
        _write(p, fil, FILING_COLS)
        out.append(p.name)
    if now.weekday() < 5:
        try:
            from .sources import psxfile
            rows = psxfile.closing(now.date())
        except Exception:  # noqa: BLE001
            log.exception("archive: PSX closing file failed")
            rows = None
        if rows:
            p = DIR / f"archive-psx-{day}.csv.gz"
            _write(p, rows, PSX_COLS)
            out.append(p.name)
    if now.weekday() < 5:
        try:
            from .sources import khi
            rows = khi_rows(khi, now) if khi.enabled("archive") else []
        except Exception:  # noqa: BLE001
            log.exception("archive: Karachi Stocks failed")
            rows = []
        if rows:
            p = DIR / f"archive-khi-{day}.csv.gz"
            _write(p, rows, KHI_COLS)
            out.append(p.name)
    _clean(DIR, "archive-", now)
    log.info("archive: %s written (%d headlines, %d filings)", ", ".join(out) or "nothing", len(news), len(fil))
    return out


def snapshots(session: str, snaps: dict, act: dict) -> Path | None:
    """Research Lab: one row per stock with every snapshot value (columns = scs_deep.FIELDS keys + chg_pct)."""
    if not snaps:
        return None
    keys = sorted({k for sn in snaps.values() for k in (sn.get("values") or {})})
    rows = []
    for s, sn in sorted(snaps.items()):
        a = act.get(s) or {}
        row = {"sym": s, "name": sn.get("name", ""), "sector": sn.get("sector", ""),
               "close": a.get("trading_close", ""), "volume": a.get("trading_vol", "")}
        row.update({k: v for k, v in (sn.get("values") or {}).items() if k in keys})
        q = sn.get("eps_quarters") or {}
        row["eps_quarters"] = ";".join(f"{k}={v}" for k, v in q.items())
        rows.append(row)
    p = LAB_DIR / f"snap-{session}.csv.gz"
    _write(p, rows, ["sym", "name", "sector", "close", "volume"] + keys + ["eps_quarters"])
    _clean(LAB_DIR, "snap-", datetime.fromisoformat(session[:10]))
    log.info("archive: %s (%d stocks)", p.name, len(rows))
    return p
