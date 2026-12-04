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

News / filings / PSX are written by the news loop after 23:30 (`daily`); files sit in state/intraday (already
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
