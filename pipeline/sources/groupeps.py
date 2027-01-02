"""Second source for quarterly profit per share: stockanalysis.com (S&P Global data, the whole group's profit).

scstrade follows the parent company for some groups, and for one company (seen 29 Dec 2026) its row switched from
parent to group profit in the middle of the year, so four quarters added up to neither. Used only for the company on a
card, one page each, kept for the day. A failure means 'not compared', never an error."""
from __future__ import annotations

import re
import time

from ..common import http, log

URL = "https://stockanalysis.com/quote/psx/{}/financials/?p=quarterly"
_CACHE: dict[str, tuple[float, dict]] = {}
_down = 0.0


def parse(html: str) -> dict[str, float]:
    """{'2026 Q3': 4.53, ...}; {} when the page has no table in the known form."""
    rows: dict[str, list[str]] = {}
    for tr in html.split("<tr")[1:]:
        c = [re.sub(r"\s+", " ", re.sub(r"<[^>]*>", "", x.split(">", 1)[-1])).strip()
             for x in re.split(r"<t[hd]", tr.split("</tr>")[0])[1:]]
        if c:
            rows.setdefault(c[0], c[1:])
    q = rows.get("Fiscal Quarter") or []
    e = next((v for k, v in rows.items() if k.startswith(("Earnings Per Share", "EPS (Basic)"))), [])
    out = {}
    for a, b in zip(q, e):
        m = re.fullmatch(r"Q([1-4]) (\d{4})", a)
        try:
            if m:
                out[f"{m[2]} Q{m[1]}"] = float(b.replace(",", ""))
        except ValueError:
            continue
    return out


def quarters(sym: str) -> dict[str, float]:
    global _down
    t = time.time()
    if sym in _CACHE and t - _CACHE[sym][0] < 43200:
        return _CACHE[sym][1]
    if t < _down:
        return {}
    try:
        r = http().get(URL.format(sym), timeout=12)
        if r.status_code == 404:
            out = {}
        else:
            r.raise_for_status()
            out = parse(r.text)
    except Exception as e:  # noqa: BLE001
        log.warning("group profit check: %s", type(e).__name__)
        _down = t + 900
        return {}
    _CACHE[sym] = (t, out)
    return out


def answered(sym: str) -> bool:
    """The page was reached (also when it has no figures for this company)."""
    return sym in _CACHE


def compare(ours: list[tuple[str, float]], group: dict[str, float], consolidated: bool) -> dict:
    """ours = the last four quarters used. {state, ttm, note}: same / replace (a group row that mixes in parent quarters)
    / differs (our row is the parent company only, or the sources disagree) / none (not comparable)."""
    keys = [k for k, _ in ours]
    if len(keys) != 4 or any(k not in group for k in keys):
        return {"state": "none"}
    a, b = sum(v for _, v in ours), sum(group[k] for k in keys)
    one_off = max(abs(v - group[k]) / max(abs(v), 0.5) for k, v in ours)     # a single parent quarter hides in the total
    if abs(a - b) <= 0.10 * max(abs(a), 0.5) and not (consolidated and one_off > 0.25 and abs(a - b) > 0.04 * max(abs(a), 0.5)):
        return {"state": "same", "ttm": b}
    if consolidated and abs(a - b) > 0.25 * max(abs(a), 0.5):    # which source is right is not known: nothing is replaced
        return {"state": "differs", "ttm": b,
                "note": f"two sources disagree on the group profit of the last 4 quarters: Rs {a:,.2f} and Rs {b:,.2f} a share"}
    if consolidated:
        return {"state": "replace", "ttm": b, "quarters": [(k, group[k]) for k in keys],
                "note": f"group profit of the last 4 quarters is Rs {b:,.2f} a share; our first source mixes in parent-company "
                        f"quarters ({a:,.2f}), so the group figures are used"}
    return {"state": "differs", "ttm": b,
            "note": f"profit here is the parent company's (Rs {a:,.2f} a share); the whole group earned Rs {b:,.2f}"}
