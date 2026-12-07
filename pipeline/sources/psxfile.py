"""PSX's own end-of-day file: the second price source next to scstrade.

dps.psx.com.pk > Downloads > Market Summary (Closing): one zip per session (YYYY-MM-DD.Z), published after the
close, one line per symbol: date|symbol|sector code|name|open|high|low|close|volume|LDCP|||. LDCP is the
reference price PSX sets for the session, already adjusted on ex-dates. Checked 4 Dec 2026: for 3 Dec, 490 of
490 closes and reference prices were identical to scstrade's; on the SNGP (19 Nov), ZAL (23 Nov) and FASM
(1 Dec) ex-dates LDCP equalled scstrade's reference price. Futures (sector code 40, 'AGP-DEC') are left out.
No file (weekend, holiday, not yet published) = 404 -> None.
"""
from __future__ import annotations

import io
import zipfile
from datetime import date, datetime

from ..common import http, log

URL = "https://dps.psx.com.pk/download/mkt_summary/{d}.Z"
_CACHE: dict[str, list[dict] | None] = {}


def _f(x: str) -> float | None:
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def parse(data: bytes, day: date | None = None) -> list[dict]:
    """Rows of the closing file; lines of another day than `day` are dropped."""
    z = zipfile.ZipFile(io.BytesIO(data))
    text = z.read(z.namelist()[0]).decode("latin-1")
    want = day.strftime("%d%b%Y").upper() if day else None
    out = []
    for ln in text.splitlines():
        p = [x.strip() for x in ln.split("|")]
        if len(p) < 10 or not p[1] or "-" in p[1] or p[2] == "40":
            continue
        if want and p[0].upper() != want:
            continue
        o, h, lo, c, v, ref = (_f(x) for x in p[4:10])
        if not c or c <= 0:
            continue
        out.append({"sym": p[1], "sector": p[2], "name": p[3], "o": o or None, "h": h or None, "l": lo or None,
                    "c": c, "v": int(v or 0), "ref": ref or None})
    return out


def closing(day: date | datetime) -> list[dict] | None:
    """Every symbol's prices for one session from PSX, or None when the file is not there / not readable."""
    d = day.date() if isinstance(day, datetime) else day
    key = d.isoformat()
    if key in _CACHE:
        return _CACHE[key]
    rows = None
    try:
        r = http().get(URL.format(d=key), timeout=30)
        if r.status_code == 200 and r.content[:2] == b"PK":
            rows = parse(r.content, d) or None
        elif r.status_code != 404:
            log.warning("PSX closing file %s: HTTP %s", key, r.status_code)
    except Exception as e:  # noqa: BLE001
        log.warning("PSX closing file %s not read: %s", key, e)
    _CACHE[key] = rows
    return rows


def compare(ours: dict[str, float], day: date, tol: float = 0.005) -> tuple[int, list[tuple[str, float, float]]]:
    """(stocks compared, [(sym, our close, PSX close)] that differ by more than tol) for one session."""
    rows = closing(day)
    if not rows:
        return 0, []
    psx = {r["sym"]: r["c"] for r in rows}
    n, bad = 0, []
    for s, c in ours.items():
        p = psx.get(s)
        if p is None or not c:
            continue
        n += 1
        if abs(c / p - 1) > tol:
            bad.append((s, c, p))
    return n, bad
