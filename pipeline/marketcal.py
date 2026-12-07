"""Market calendar: one list of dated events for the morning card, the Sunday week ahead and the website.

Exact dates, from the publisher:
  - SBP monetary policy decisions (SBP's advance MPC calendar, kept in state snap 'mpc')
  - government securities auctions (SBP's 'Upcoming Auction' panel, snap 'sbp')
  - board meetings = results expected, and payout ex-dates (scstrade)
  - US Federal Reserve decisions (federalreserve.gov meeting calendar; the statement comes at 14:00 New York
    time, about midnight in Pakistan, so PSX reacts the next morning)
  - PSX closed on the fixed national holidays (5 Feb, 23 Mar, 1 May, 14 Aug, 9 Nov, 25 Dec). Eid and other
    moon-sighted holidays are announced nearer the date and are not shown.
Regular releases on their usual day, marked "expected" (checked against our own records, Nov-Dec 2026):
  SBP reserves Thursday evening (19, 26 Nov, 3 Dec), PBS weekly SPI Friday afternoon (20, 27 Nov), PBS CPI the
  first working day of the month (1 Dec), PBS trade summary the first working days (2 Dec), SBP current account
  around the 17th (17 Nov), petrol and diesel price revision announced the 15th and the last day of the month.
"""
from __future__ import annotations

import re
import time
from datetime import date, datetime, timedelta

from .common import clean_ws, http, log

FED_URL = "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm"
# Decision days (second day of each meeting) as published on 4 Dec 2026; used when the page cannot be read.
FED_KNOWN = ["2026-01-28", "2026-03-18", "2026-04-29", "2026-06-17", "2026-07-29", "2026-09-16", "2026-10-28",
             "2026-12-09", "2027-01-27", "2027-03-17", "2027-04-28", "2027-06-09", "2027-07-28", "2027-09-15",
             "2027-10-27", "2027-11-17"]
HOLIDAYS = {(2, 5): "Kashmir Day", (3, 23): "Pakistan Day", (5, 1): "Labour Day", (8, 14): "Independence Day",
            (11, 9): "Iqbal Day", (12, 25): "Quaid-e-Azam Day"}
MONTHS = {m: i for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august",
                                      "september", "october", "november", "december"], 1)}
# importance order on cards: policy and holidays first, then auctions, data, global, company events
ORDER = {"holiday": 0, "policy": 1, "global": 2, "data": 3, "fuel": 4, "auction": 5, "results": 6, "payout": 7}


def parse_fed(html: str) -> list[str]:
    """Decision days (YYYY-MM-DD) from the Fed's meeting calendar page: one panel per year, rows of
    month ('March', 'Apr/May') and days ('17-18*', '30-1')."""
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(html, "lxml")
    out = []
    for p in soup.select("div.panel"):
        head = p.find(class_=re.compile("panel-heading"))
        m = re.search(r"(20\d\d) FOMC Meetings", head.get_text(" ", strip=True) if head else "")
        if not m:
            continue
        year = int(m.group(1))
        for row in p.select("div.fomc-meeting"):
            mo = row.select_one(".fomc-meeting__month")
            dd = row.select_one(".fomc-meeting__date")
            if not mo or not dd:
                continue
            mon = clean_ws(mo.get_text(" ")).lower().split("/")[-1].strip()
            days = re.findall(r"\d{1,2}", dd.get_text(" "))
            mi = next((v for k, v in MONTHS.items() if k.startswith(mon[:3])), None)
            if not mi or not days or "notation" in dd.get_text(" ").lower() or "cancel" in dd.get_text(" ").lower():
                continue
            try:
                out.append(date(year, mi, int(days[-1])).isoformat())
            except ValueError:
                continue
    return sorted(set(out))


def fed_dates(state=None) -> list[str]:
    """Fed decision days; read from the Fed's page at most once a week (kept in state['fomc'])."""
    keep = (state.data.setdefault("fomc", {}) if state is not None else {})
    if keep.get("dates") and time.time() - keep.get("t", 0) < 7 * 86400:
        return keep["dates"]
    try:
        r = http().get(FED_URL, timeout=20)
        r.raise_for_status()
        got = parse_fed(r.text)
        if len(got) >= 6:
            keep.update(t=int(time.time()), dates=got)
            return got
        log.warning("calendar: Fed page read %d meeting dates only", len(got))
    except Exception as e:  # noqa: BLE001
        log.warning("calendar: Fed calendar not read: %s", e)
    return keep.get("dates") or FED_KNOWN


def auctions(sbp_snap: dict) -> list[tuple[date, str]]:
    """[(day, label)] from SBP's upcoming-auction panel text ('MTB 09-Dec-26 PIB Auction (Fixed Rate) 16-Dec-26')."""
    out = []
    for name, d in re.findall(r"(.+?)\s+(\d{1,2}-[A-Za-z]{3}-\d{2})\s*", (sbp_snap or {}).get("upcoming_auctions") or ""):
        try:
            when = datetime.strptime(d, "%d-%b-%y").date()
        except ValueError:
            continue
        n = name.strip()
        label = {"MTB": "T-bill auction", "PIB": "Fixed-rate PIB auction", "PFL": "Floating-rate PIB auction"}.get(
            n.upper(), n)
        if re.search(r"sukuk|gis|ijara", n, re.I):
            label = f"Govt Ijara Sukuk auction ({n})"
        elif re.search(r"\bPIB\b", n) and "fixed" in n.lower():
            label = "Fixed-rate PIB auction"
        elif re.search(r"\bPIB\b", n) and "float" in n.lower():
            label = "Floating-rate PIB auction"
        out.append((when, label))
    return out


def holiday(d: date) -> str | None:
    return HOLIDAYS.get((d.month, d.day)) if d.weekday() < 5 else None


def _working(d: date) -> bool:
    return d.weekday() < 5 and not holiday(d)


def _first_working(y: int, m: int, n: int = 1) -> list[date]:
    d, out = date(y, m, 1), []
    while len(out) < n:
        if _working(d):
            out.append(d)
        d += timedelta(days=1)
    return out


def _month_end(d: date) -> bool:
    return (d + timedelta(days=1)).day == 1


def regular(d: date) -> list[dict]:
    """Releases due on day d by their usual pattern (all marked expected)."""
    out = []
    if not _working(d):
        return out
    if d.weekday() == 3:
        out.append(_ev(d, "data", "SBP foreign exchange reserves (weekly, evening)", True))
    if d.weekday() == 4:
        out.append(_ev(d, "data", "PBS weekly SPI inflation (afternoon)", True))
    first = _first_working(d.year, d.month, 2)
    if d == first[0]:
        out.append(_ev(d, "data", "CPI inflation for last month (PBS)", True))
    if d in first:
        out.append(_ev(d, "data", "Trade figures for last month (PBS, first working days)", True))
    mid = next(x for x in (date(d.year, d.month, 17) + timedelta(days=i) for i in range(5)) if _working(x))
    if d == mid:
        out.append(_ev(d, "data", "Current account for last month (SBP, around the 17th)", True))
    if d.day == 15 or _month_end(d):
        out.append(_ev(d, "fuel", "Petrol and diesel price revision (announced in the evening)", True))
    return out


def _ev(d: date, kind: str, what: str, expected: bool = False, items: list[str] | None = None) -> dict:
    return {"d": d, "kind": kind, "what": what, "expected": expected, "items": items or []}


def events(start: date, days: int, state=None, sbp_snap: dict | None = None, mpc: list[str] | None = None,
           boards: list[dict] | None = None, payouts: list[dict] | None = None, company: bool = True) -> list[dict]:
    """Every event in [start, start + days), sorted by day then importance.

    state gives the SBP snapshot and MPC dates (the news pipeline); without it (website build) pass sbp_snap /
    mpc, or they are read from SBP. boards / payouts default to scstrade's lists; company=False leaves them out."""
    from .sources import scs
    end = start + timedelta(days=days)
    if sbp_snap is None:
        if state is not None:
            sbp_snap = state.snap("sbp") or {}
        else:
            from .sources import sbp
            sbp_snap = sbp.fetch()[0]
    if mpc is None:
        mpc = ((state.snap("mpc") or {}).get("dates") if state is not None else None) or []
        if not mpc and state is None:
            from .sources import sbp
            mpc = sbp.mpc_calendar()
    out: list[dict] = []
    for s in mpc:
        d = date.fromisoformat(s)
        if start <= d < end:
            out.append(_ev(d, "policy", "SBP monetary policy decision (MPC)"))
    for d, label in auctions(sbp_snap):
        if start <= d < end:
            out.append(_ev(d, "auction", label))
    for s in fed_dates(state):
        d = date.fromisoformat(s)
        if start <= d < end:
            out.append(_ev(d, "global", "US Fed rate decision (about midnight PKT)"))
    d = start
    while d < end:
        if h := holiday(d):
            out.append(_ev(d, "holiday", f"PSX closed: {h}"))
        out += regular(d)
        d += timedelta(days=1)
    if company:
        try:
            by_day: dict[date, list[str]] = {}
            for r in (boards if boards is not None else scs.board_meetings()):
                if r.get("date") and start <= r["date"].date() < end:
                    c = (r.get("company_code") or "").strip()
                    if c and c not in by_day.setdefault(r["date"].date(), []):
                        by_day[r["date"].date()].append(c)
            for d, codes in by_day.items():
                out.append(_ev(d, "results", f"Results expected ({len(codes)} board meeting{'s' if len(codes) > 1 else ''})",
                               items=codes))
            pay: dict[date, list[str]] = {}
            for r in (payouts if payouts is not None else scs.book_closures()):
                if r.get("date") and start <= r["date"].date() < end:
                    c = (r.get("company_code") or "").strip()
                    what = " ".join(x for x in (f"div {r['bm_dividend']}" if r.get("bm_dividend") else "",
                                                f"bonus {r['bm_bonus']}" if r.get("bm_bonus") else "",
                                                f"right {r['bm_right_per']}" if r.get("bm_right_per") else "") if x)
                    if c:
                        pay.setdefault(r["date"].date(), []).append(f"{c} ({what})" if what else c)
            for d, codes in pay.items():
                out.append(_ev(d, "payout", f"Payout ex-dates ({len(codes)}): buy before this day to receive it",
                               items=codes))
        except Exception:  # noqa: BLE001  the economic calendar must still show if scstrade fails
            log.exception("calendar: company events not read")
    out.sort(key=lambda e: (e["d"], ORDER.get(e["kind"], 9), e["what"]))
    return out


def line(e: dict, n_items: int = 8, with_day: bool = True) -> str:
    """One plain line for text posts: 'Tue 09 Dec: T-bill auction' / 'results expected: FFC, UBL +3 more'."""
    txt = e["what"]
    if e["items"]:
        shown = ", ".join(e["items"][:n_items]) + (f" +{len(e['items']) - n_items} more" if len(e["items"]) > n_items else "")
        txt = f"{txt.split(' (')[0]}: {shown}"
    if e["expected"] and "expected" not in txt.lower():
        txt = txt[:-1] + ", expected)" if txt.endswith(")") else txt + " (expected)"
    return f"{e['d']:%a %d %b}: {txt}" if with_day else txt


def rows(evs: list[dict], n_items: int = 6, with_day: bool = True) -> list[tuple[str, str]]:
    """(left, right) pairs for the card panels."""
    out = []
    for e in evs:
        right = line(e, n_items, with_day=False)
        if not with_day and e["items"]:  # the left column already says 'Results' / 'Ex-dates'
            right = right.split(": ", 1)[-1]
        out.append((f"{e['d']:%a %d %b}" if with_day else _kind_label(e), right))
    return out


def _kind_label(e: dict) -> str:
    return {"policy": "SBP", "auction": "Auction", "results": "Results", "payout": "Ex-dates", "data": "Data",
            "fuel": "Fuel", "global": "Global", "holiday": "Holiday"}.get(e["kind"], "")


def today_groups(evs: list[dict], d: date) -> list[tuple[str, list[tuple[str, str]]]]:
    """Card groups for the morning: what happens today, then the next few market events."""
    today = [e for e in evs if e["d"] == d]
    later = [e for e in evs if e["d"] > d and (e["kind"] in ("policy", "auction", "global", "holiday")
                                               or (e["kind"] == "data" and (e["d"] - d).days <= 4))]
    groups = [("Today", rows(today, 9, with_day=False))] if today else [("Today", [("", "No scheduled events today")])]
    if later:
        groups.append(("Coming up", rows(later[:7])))
    return groups
