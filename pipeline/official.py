"""Official data watchers: one infographic each time a publisher releases a new number.

  fuel     petrol / diesel prices (PSO price list)            checked every 20 minutes
  remit    workers' remittances (SBP)                         hourly
  bop      current account and trade (SBP balance of payments) hourly
  trade    exports, imports, trade deficit (PBS monthly summary) hourly
  autos    vehicle sales by company (PAMA)                    every 2 hours
  nepra    power regulator decisions (tariffs, fuel charges)  hourly
  ogra     oil and gas regulator price notices (RLNG, LPG)    hourly

The first time a source is seen its numbers are recorded quietly, unless the file was published in
the last 3 days (then it is still news). After that, every new release is posted once. A source that
keeps failing produces one private note; numbers that fail a sanity check are never posted.
"""
from __future__ import annotations

import re
import time
from datetime import datetime, timedelta

from .common import Alert, esc, link, log, now_utc
from .sources import official as src
from .style import header

CHECK_MINUTES = {"fuel": 20, "remit": 60, "bop": 60, "trade": 60, "autos": 120, "nepra": 60, "ogra": 60}
FRESH_DAYS = 3
FAILS_BEFORE_NOTE = 8
NAMES = {"fuel": "Fuel prices (PSO)", "remit": "Remittances (SBP)", "bop": "Balance of payments (SBP)",
         "trade": "Merchandise trade (PBS)",
         "autos": "Vehicle sales (PAMA)", "nepra": "NEPRA decisions", "ogra": "OGRA price notices"}
FUEL_LABEL = {"petrol": "Petrol", "diesel": "High-speed diesel", "kerosene": "Kerosene", "ldo": "Light diesel oil"}
FUEL_SHORT = {"kerosene": "Kerosene", "ldo": "Light diesel"}


def _usd(m: float) -> str:
    return f"{'-' if m < 0 else ''}${abs(m) / 1000:,.2f}bn" if abs(m) >= 1000 else f"{'-' if m < 0 else ''}${abs(m):,.0f}m"


def _pct(now: float | None, base: float | None) -> float | None:
    if now is None or base is None or base <= 0:
        return None
    return (now / base - 1) * 100


def _p(x: float | None, digits: int = 0) -> str:
    return "" if x is None else f"{x:+.{digits}f}%"


def _fresh(d: dict) -> bool:
    m = d.get("modified")
    return bool(m) and (now_utc() - m).total_seconds() < FRESH_DAYS * 86400


def _note(what: str, detail: str) -> Alert:
    return Alert(f"<b>Data check, not posted to channel</b>\n{esc(what)}: {esc(detail)}", 0, f"od:{what}", admin=True)


# ---------------------------------------------------------------- fuel
MIN_RS = [5.0]  # official_data(): config official_data.fuel_post_min_rs


def _fuel(now: datetime, st: dict) -> list[Alert] | None:
    d = src.fuel_prices()
    if d is None:
        return None
    old = st.get("data")
    if not old:
        st["data"] = d
        return []
    if d["effective"] == old["effective"] and d["prices"] == old["prices"]:
        return []
    if d["effective"] < old["effective"]:
        return []  # the page briefly showed an older list
    chg = {k: d["prices"][k] - old["prices"][k] for k in d["prices"] if k in old["prices"]}
    if any(abs(c) > 0.3 * old["prices"][k] for k, c in chg.items()):
        if st.get("sus") == d["effective"]:
            return []
        st["sus"] = d["effective"]
        return [_note(NAMES["fuel"], f"price change above 30% ({old['prices']} -> {d['prices']})")]
    st["data"] = d
    if not any(chg.values()):
        return []  # only the page's date moved on: nothing to tell
    st["chg"] = chg  # for the morning card's fuel line (briefs.fuel_line)
    eff = datetime.strptime(d["effective"], "%Y-%m-%d")
    if d["effective"] == old["effective"]:
        # PSO changed the prices before the date on its page (25 Dec 2026 00:04: 'from 24 Dec' was posted for the
        # 25 December price). Prices change at midnight: seen late in the evening = tomorrow's
        eff = datetime(now.year, now.month, now.day) + timedelta(days=1 if now.hour >= 21 else 0)
    day = f"{eff.day} {eff:%b}"
    was = datetime.strptime(old["effective"], "%Y-%m-%d")

    def move(k: str) -> str:
        c = chg.get(k)
        return "unchanged" if not c else f"{'up' if c > 0 else 'down'} Rs {abs(c):,.2f}"

    p, hsd = d["prices"]["petrol"], d["prices"]["diesel"]
    if not any(chg.values()):
        title = f"Petrol and diesel prices unchanged from {day}: petrol Rs {p:,.2f}, diesel Rs {hsd:,.2f}"
    else:
        title = f"Petrol Rs {p:,.2f} ({move('petrol')}), diesel Rs {hsd:,.2f} ({move('diesel')}) from {day}"
    why = ("Fuel prices feed into transport costs and inflation. A price rise usually brings inventory gains for "
           "oil marketing companies and refineries in the short run; a cut does the opposite.")
    rows = [(FUEL_SHORT[k], f"Rs {d['prices'][k]:,.2f} per litre (was Rs {old['prices'][k]:,.2f})",
             f"{chg[k]:+,.2f}" if chg.get(k) else "same", None)
            for k in ("kerosene", "ldo") if k in d["prices"] and k in old["prices"]]
    card = {"theme": "commodity", "kicker": f"Fuel prices · effective {day} {eff:%Y}", "title": title,
            "stats": [("Petrol, per litre", f"Rs {p:,.2f}", None, move("petrol")),
                      ("Diesel, per litre", f"Rs {hsd:,.2f}", None, move("diesel")),
                      ("Previous list", f"{was.day} {was:%b}", None,
                       f"petrol Rs {old['prices']['petrol']:,.2f}")],
            "rows_title": "Other products", "rows": rows, "why": why,
            "sectors": ["Oil marketing", "Refineries", "Transport", "Autos"],
            "source": "Pakistan State Oil price list (before freight)"}
    text = (header("⛽", title, f"Fuel prices · effective {day} {eff:%Y}") + "\n"
            + "\n".join(f"{FUEL_LABEL[k]}: <b>Rs {v:,.2f}</b> per litre ({move(k)})" for k, v in d["prices"].items())
            + f"\n\n💡 {why}\n🔗 {link(src.FUEL_URL, 'Pakistan State Oil')}")
    # Pipeline 2.0 (16 of 40 channel news posts in Nov were fuel prices; PSO now changes prices almost daily):
    # a separate channel post only when petrol or diesel moves by fuel_post_min_rs (Rs 5) or more; smaller
    # changes go to the owner and appear as one line in the next morning card.
    big = max(abs(chg.get("petrol") or 0), abs(chg.get("diesel") or 0)) >= float(MIN_RS[0])
    return [Alert(text, 9, f"fuel:{eff:%Y-%m-%d}", tags=["FuelPrices"], extra={"card": card}, admin=not big)]


# ---------------------------------------------------------------- remittances
def _remit(now: datetime, st: dict) -> list[Alert] | None:
    d = src.remittances()
    if d is None:
        return None
    key = f"{d['year']}-{d['month']:02d}"
    old = st.get("key")
    if old == key:
        return []
    if old and key < old:
        return []
    mom = _pct(d["value"], d["prev"])
    if mom is not None and abs(mom) > 45:
        if st.get("sus") == key:
            return []
        st["sus"] = key
        return [_note(NAMES["remit"], f"{d['label']} is {mom:+.0f}% on the previous month ({d['value']:,.0f}m)")]
    st["key"] = key
    if not old and not _fresh(d):
        return []
    yoy, ytd = _pct(d["value"], d["ly"]), _pct(d["fytd"], d["fytd_ly"])
    title = f"Remittances {_usd(d['value'])} in {d['label']}" + (
        f", {'up' if yoy >= 0 else 'down'} {abs(yoy):.0f}% on last year" if yoy is not None else "")
    why = ("Remittances are Pakistan's largest source of dollars after exports. Strong inflows support the "
           "rupee, SBP reserves and the current account.")
    stats = [(d["label"], _usd(d["value"]), None, f"{_usd(d['ly'])} a year ago" if d["ly"] else ""),
             ("On last year", _p(yoy, 1) or "n/a", yoy, f"{_p(mom, 1)} on last month" if mom is not None else ""),
             (f"{d['fy']} so far ({d['n_months']} months)", _usd(d["fytd"]), None,
              f"{_p(ytd, 1)} on last year" if ytd is not None else "")]
    rows = []
    for c in d["countries"][:5]:
        g = _pct(c["value"], c["ly"])
        rows.append((c["name"][:14], f"{_usd(c['value'])}" + (f" vs {_usd(c['ly'])} a year ago" if c["ly"] else ""),
                     _p(g), g))
    card = {"theme": "economy", "kicker": f"Workers' remittances · {d['label']}", "title": title, "stats": stats,
            "rows_title": "Where it came from", "rows": rows, "why": why, "source": "State Bank of Pakistan"}
    text = (header("💵", title, f"Workers' remittances · {d['label']}") + "\n"
            + f"{d['label']}: <b>{_usd(d['value'])}</b>" + (f" ({_p(yoy, 1)} on last year)" if yoy is not None else "")
            + f"\n{d['fy']} so far: <b>{_usd(d['fytd'])}</b>" + (f" ({_p(ytd, 1)})" if ytd is not None else "")
            + f"\n\n💡 {why}\n🔗 {link(src.SBP_DATA_PAGE, 'State Bank of Pakistan')}")
    return [Alert(text, 9, f"remit:{key}", tags=["Remittances"], extra={"card": card})]


# ---------------------------------------------------------------- merchandise trade (PBS)
def _trade(now: datetime, st: dict) -> list[Alert] | None:
    d = src.trade()
    if d is None:
        return None
    key = f"{d['year']}-{d['month']:02d}"
    old = st.get("key")
    if old == key or (old and key < old):
        return []
    st["key"] = key
    m = d.get("modified")
    if not old and not (m and (now_utc() - m).total_seconds() < 86400):  # first sighting: only a same-day file
        return []
    y, ytd, mom = d["yoy"], d["ytd"], d["mom"]
    gap, gap_ly = -y["balance"]["now"], -y["balance"]["base"]
    title = (f"Trade deficit {_usd(gap)} in {d['label']}, "
             f"{'wider' if gap > gap_ly else 'narrower'} than {_usd(gap_ly)} a year ago")
    why = ("Exports earn dollars and imports spend them. A wider goods deficit means more demand for dollars, which "
           "weighs on the rupee and reserves unless remittances cover it. PBS figures are provisional and come about "
           "two weeks before SBP's balance of payments.")
    ex, im = y["exports"], y["imports"]
    stats = [("Exports", _usd(ex["now"]), ex["pct"], f"{_p(ex['pct'], 1)} on last year"),
             ("Imports", _usd(im["now"]), None, f"{_p(im['pct'], 1)} on last year"),
             ("Trade deficit", _usd(gap), None, f"{_usd(gap_ly)} a year ago")]
    rows = [(f"{name} {d['fy']}", f"{_usd(abs(ytd[k]['now']))} vs {_usd(abs(ytd[k]['base']))} a year earlier",
             _p(ytd[k]["pct"]), ytd[k]["pct"] if k == "exports" else None)
            for k, name in (("exports", "Exports"), ("imports", "Imports"), ("balance", "Deficit"))]
    rows.append((f"Vs {src.MONTH_NAMES[(d['month'] - 2) % 12 + 1]}", f"exports {_p(mom['exports']['pct'], 1)}, imports {_p(mom['imports']['pct'], 1)}", "", None))
    card = {"theme": "economy", "kicker": f"Merchandise trade · {d['label']}", "title": title, "stats": stats,
            "rows_title": f"Fiscal year to date ({d['n_months']} months)", "rows": rows, "why": why,
            "source": "Pakistan Bureau of Statistics (provisional)"}
    text = (header("🚢", title, f"Merchandise trade · {d['label']}") + "\n"
            + f"Exports: <b>{_usd(ex['now'])}</b> ({_p(ex['pct'], 1)} on last year)\n"
            + f"Imports: <b>{_usd(im['now'])}</b> ({_p(im['pct'], 1)} on last year)\n"
            + f"Trade deficit: <b>{_usd(gap)}</b> ({_usd(gap_ly)} a year ago)\n"
            + f"{d['fy']} so far: deficit <b>{_usd(-ytd['balance']['now'])}</b> ({_p(ytd['balance']['pct'], 1)})"
            + f"\n\n💡 {why}\n🔗 {link(d['url'], 'Pakistan Bureau of Statistics')}")
    return [Alert(text, 9, f"trade:{key}", tags=["Trade"], extra={"card": card})]


# ---------------------------------------------------------------- balance of payments
def _bop(now: datetime, st: dict) -> list[Alert] | None:
    d = src.bop()
    if d is None:
        return None
    key = f"{d['year']}-{d['month']:02d}"
    old = st.get("key")
    if old == key or (old and key < old):
        return []
    st["key"] = key
    if not old and not _fresh(d):
        return []
    r = d["rows"]
    ca = r["ca"]
    word = "surplus" if ca["now"] >= 0 else "deficit"
    title = f"Current account {word} {_usd(abs(ca['now']))} in {d['label']}"
    if ca["ly"] is not None:
        title += f" ({'surplus' if ca['ly'] >= 0 else 'deficit'} {_usd(abs(ca['ly']))} a year ago)"
    why = ("The current account is the country's dollar income minus its dollar spending. A deficit draws on "
           "reserves and can pressure the rupee; a surplus does the opposite.")

    def signed(v):
        return "n/a" if v is None else (f"+{_usd(v)}" if v >= 0 else _usd(v))

    def worded(v):
        return f"{'surplus' if v >= 0 else 'deficit'} {_usd(abs(v))}"

    stats = [(d["label"], signed(ca["now"]), ca["now"], f"{worded(ca['ly'])} a year ago" if ca["ly"] is not None else "")]
    if ca["fytd"] is not None:
        stats.append(("Fiscal year so far", signed(ca["fytd"]), ca["fytd"],
                      f"{worded(ca['fytd_ly'])} last year" if ca["fytd_ly"] is not None else ""))
    if tr := r.get("trade"):
        stats.append(("Trade gap (goods)", _usd(abs(tr["now"])), None,
                      f"{_usd(abs(tr['ly']))} a year ago" if tr["ly"] is not None else ""))
    rows = []
    for k, name, good_up in (("exports", "Exports", True), ("imports", "Imports", None),
                             ("remit", "Remittances", True), ("fdi", "FDI", True)):
        x = r.get(k)
        if not x:
            continue
        g = _pct(x["now"], x["ly"])
        rows.append((name, f"{_usd(x['now'])}" + (f" vs {_usd(x['ly'])} a year ago" if x["ly"] is not None else ""),
                     _p(g), g if good_up else None))
    card = {"theme": "economy", "kicker": f"Balance of payments · {d['label']}", "title": title, "stats": stats,
            "rows_title": "The main flows", "rows": rows, "why": why, "source": "State Bank of Pakistan"}
    text = (header("🌍", title, f"Balance of payments · {d['label']}") + "\n"
            + "\n".join(f"{a}: <b>{b}</b> {c}" for a, b, c, _ in rows)
            + f"\n\n💡 {why}\n🔗 {link(src.SBP_DATA_PAGE, 'State Bank of Pakistan')}")
    return [Alert(text, 9, f"bop:{key}", tags=["CurrentAccount"], extra={"card": card})]


# ---------------------------------------------------------------- vehicle sales
# Autos pilot (6 Dec 2026, scratch nowcast/autos_test.py; 44 PAMA files 2022-2026, 6 listed makers, ~16 quarters):
# a quarter's units vs a year earlier and the same quarter's EPS vs a year earlier, rank correlation 0.67 (69 results).
AUTO_TESTED = ("Tested 2022-2026 on the 6 listed makers (PAMA's monthly files vs their results): quarterly EPS moved "
               "the same way as units about 4 times in 5 (units up: EPS up 84%; units down: EPS down 77%). From PAMA's "
               "quarter-end file to the results day the stock beat liquid stocks by 4.3% on average when the quarter's "
               "units were up (42 cases, 69% beat) and lagged by 2.1% when they fell (26 cases, 35% beat). Before "
               "costs, a small sample, and the gains did not last after the results: information, not a call.")
_QNAMES = ("Jul-Sep", "Oct-Dec", "Jan-Mar", "Apr-Jun")
_QEND = ((9, 30), (12, 31), (3, 31), (6, 30))


def auto_quarters(d: dict) -> dict:
    """Listed makers' units in the calendar quarter of PAMA's latest month (so far) vs the same months a year
    earlier. Months are fiscal (July = 0); a company with any month 'awaited' is left out."""
    n = int(d.get("months") or 0)
    if n < 1:
        return {}
    i = n - 1
    q = i // 3
    fy0 = d["year"] if d["month"] >= 7 else d["year"] - 1
    yr = fy0 if q < 2 else fy0 + 1
    end = f"{yr}-{_QEND[q][0]:02d}-{_QEND[q][1]:02d}"
    out = {}
    for g in d.get("groups") or []:
        if not g.get("sym") or not g.get("m_now") or not g.get("m_ly"):
            continue
        idx = range(q * 3, i + 1)
        try:
            now, ly = [g["m_now"][j] for j in idx], [g["m_ly"][j] for j in idx]
        except IndexError:
            continue
        if any(v is None for v in now + ly):
            continue
        if any(x == 0 and y >= 100 for x, y in zip(now, ly)):
            continue   # '-' in a month a maker sold 100+ a year earlier = not reported (Sazgar Aug 2026), not zero
        a, b = sum(now), sum(ly)
        out[g["sym"]] = {"q": f"{_QNAMES[q]} {yr}", "end": end, "months": len(idx), "now": a, "ly": b,
                         "yoy": _pct(a, b), "file": d.get("label", "")}
    return out


def units_line(u: dict) -> str:
    """'PAMA units Jul-Sep 2026: 12,345 vs 9,100 a year earlier (+36%)' (+ 'so far, 2 of 3 months')."""
    part = "" if u.get("months") == 3 else f" so far ({u.get('months')} of 3 months)"
    ch = f" ({_p(u['yoy'])})" if u.get("yoy") is not None else ""
    return f"PAMA units {u['q']}{part}: {u['now']:,.0f} vs {u['ly']:,.0f} a year earlier{ch}"


def units_for(state, sym: str, day) -> dict | None:
    """The completed quarter's units for a results meeting on `day` (within 80 days after the quarter end)."""
    from datetime import date as _date
    u = (((state.data.get("official") or {}).get("autos") or {}).get("units") or {}).get(sym)
    if not u or u.get("months") != 3:
        return None
    gap = (day - _date.fromisoformat(u["end"])).days
    return u if 0 <= gap <= 80 else None


def _units_note(units: dict, label: str) -> Alert | None:
    """Private note: each listed maker's quarter so far, with the tested record."""
    if not units:
        return None
    lines = []
    for s, u in sorted(units.items(), key=lambda kv: -(kv[1]["yoy"] if kv[1]["yoy"] is not None else -999)):
        tag = ""
        if u["months"] == 3 and u["yoy"] is not None:
            tag = " <b>(up)</b>" if u["yoy"] > 0 else (" <b>(down)</b>" if u["yoy"] < 0 else "")
        lines.append(f"<b>{esc(s)}</b>: {esc(units_line(u))}{tag}")
    done = next(iter(units.values()))["months"] == 3
    head = ("Quarter complete: results for it come in the next weeks." if done
            else "Quarter still running: the full quarter is what was tested.")
    text = (f"<b>Auto units this quarter</b> (PAMA {esc(label)})\n{head}\n\n" + "\n".join(lines)
            + f"\n\n{esc(AUTO_TESTED)}")
    return Alert(text, 0, f"autounits:{label}", admin=True)


def _autos(now: datetime, st: dict) -> list[Alert] | None:
    url = src.auto_link()
    if url is None:
        return None
    old = st.get("key")
    if url == old:
        return []
    d = src.auto_sales(url)
    if d is None:
        return None
    st["key"] = url
    try:   # quarter units for the results-due list and the owner's note (information only)
        units = auto_quarters(d)
        if units:
            st["units"] = units
            hist = st.setdefault("units_hist", {})
            for s, u in units.items():
                if u["months"] == 3:
                    hist[f"{s}:{u['end']}"] = {"yoy": u["yoy"], "now": u["now"], "ly": u["ly"],
                                               "seen": f"{now:%Y-%m-%d}"}
            for k in sorted(hist, key=lambda k: k.split(":")[-1])[:-60]:
                hist.pop(k, None)
    except Exception:  # noqa: BLE001
        units = {}
    if not old and not _fresh(d):
        return []
    t = d["totals"]
    cars = t["cars"]
    yoy, mom = _pct(cars["now"], cars["ly"]), _pct(cars["now"], cars["prev"])
    title = f"Car sales {cars['now']:,.0f} units in {d['label']}" + (
        f", {'up' if yoy >= 0 else 'down'} {abs(yoy):.0f}% on last year" if yoy is not None else "")
    stats = [("Cars", f"{cars['now']:,.0f}", yoy, f"{_p(yoy)} on last year" if yoy is not None else "")]
    for k, lab in (("suv", "SUVs, pickups, vans"), ("tractors", "Tractors")):
        if k in t:
            g = _pct(t[k]["now"], t[k]["ly"])
            stats.append((lab, f"{t[k]['now']:,.0f}", g, f"{_p(g)} on last year" if g is not None else ""))
    rows = []
    for g in d["groups"]:
        ch = _pct(g["now"], g["ly"])
        left = g["sym"] or g["name"].split()[0 if g["name"].startswith("Hyundai") else -1]
        if g["now"] is None:   # the company has not reported this month yet (PAMA: 'Awaited')
            rows.append((left, f"{g['name']}: awaited (not reported to PAMA yet)", "", None))
            continue
        ly = f"{g['ly']:,.0f}" if g["ly"] is not None else "n/a"
        rows.append((left, f"{g['name']}: {g['now']:,.0f} vs {ly} a year ago", _p(ch), ch))
    for k, lab, left in (("bikes", "All makers", "Bikes"), ("trucks_buses", "Trucks and buses", "Trucks")):
        if k in t:
            ch = _pct(t[k]["now"], t[k]["ly"])
            rows.append((left, f"{lab}: {t[k]['now']:,.0f} vs {t[k]['ly']:,.0f} a year ago", _p(ch), ch))
    ytd = _pct(cars["fytd"], cars["fytd_ly"])
    fy = f"FY{(d['year'] + (1 if d['month'] >= 7 else 0)) % 100:02d}"
    why = ((f"Car sales {'rose' if mom >= 0 else 'fell'} {abs(mom):.0f}% from the month before. " if mom is not None else "")
           + f"{fy} so far ({d['months']} months): {cars['fytd']:,.0f} cars vs {cars['fytd_ly']:,.0f} last year"
           + (f" ({_p(ytd)})" if ytd is not None else "") + ". PAMA members only: Kia, Changan and MG are not included.")
    card = {"theme": "psx", "kicker": f"Vehicle sales · {d['label']}", "title": title, "stats": stats[:3],
            "rows_title": "By company · units sold · on last year", "rows": rows[:11], "why": why,
            "sectors": ["Autos", "Auto parts", "Tractors"], "source": "Pakistan Automotive Manufacturers Association"}
    text = (header("🚗", title, f"Vehicle sales · {d['label']}") + "\n"
            + "\n".join(f"{m}: <b>{right}</b>" for _, m, right, _ in rows)
            + f"\n\n💡 {why}\n🔗 {link(url, 'PAMA')}")
    out = [Alert(text, 8, f"autos:{url}", tags=["AutoSales"], extra={"card": card})]
    if note := _units_note(units, d.get("label", "")):
        out.append(note)
    return out


# ---------------------------------------------------------------- regulators
# NEPRA (power) and OGRA (oil and gas) publish decisions as PDFs; OGRA's are scanned images, so the card shows
# exactly what the regulator published (title, date, link to the official PDF) and never a number we did not read.
_NEPRA_KEEP = re.compile(r"fuel charges? adjustment|\bfca\b|quarterly adjustment|tariff|s\.?\s?r\.?\s?o\b|"
                         r"notification|uniform|incremental|capacity|k-?\s?electric|base rate|determination|"
                         r"power purchase|indexation|net[- ]?metering|wheeling|circular debt", re.I)
_NEPRA_DROP = re.compile(r"job|vacanc|recruit|intern|tender|procurement|workshop|seminar|webinar|training|"
                         r"licen[cs]e|show cause|draft .*regulation|consultation|regulations?, 20|housing|"
                         r"complaint|anniversary|newsletter", re.I)
_NEPRA_LEAD = re.compile(r"^(decision of the authority in the matter of|nepra hereby notifies the|"
                         r"order of the authority in the matter of)\s*", re.I)


_TIDY = ((r"\s*along[- ]with .*?(?=in the matter of)", " "),                        # dissent notes etc.
          (r"NEPRA hereby notifies the (following )?Decisions? of the Authority", "decision of the Authority"),
          (r"Determination of\s+", ""),
          (r"Re-?\s?Gasified Liquefied Natural Gas \(RLNG\)", "RLNG"),
          (r"Weighted Average Sale Provisional Price", "provisional sale price"),
          (r"Weighted Average Sale Price", "sale price"),
          (r"for the Month of", "for"),
          (r"\s+Dated\s+", ", dated "))


def _short(t: str, n: int = 170) -> str:
    t = _NEPRA_LEAD.sub("", t).strip(" -")
    for a, b in _TIDY:
        t = re.sub(a, b, t, flags=re.I)
    t = re.sub(r"\s{2,}", " ", t).strip()
    t = t[0].upper() + t[1:] if t else t
    return t if len(t) <= n else t[:n].rsplit(" ", 1)[0] + "..."


def _regulator(name: str, items: list[dict] | None, now: datetime, st: dict) -> list[Alert] | None:
    if items is None:
        return None
    known = set(st.get("seen", []))
    first = not known
    new = [x for x in items if x["url"] not in known]
    st["seen"] = (list(st.get("seen", [])) + [x["url"] for x in new])[-800:]
    if first:
        return []  # first sighting: record quietly
    if name == "nepra":
        cut = now.replace(tzinfo=None) - timedelta(days=4)
        new = [x for x in new if x["date"] >= cut and _NEPRA_KEEP.search(x["title"])
               and not _NEPRA_DROP.search(x["title"])]
    if not new:
        return []
    new = new[:6]
    if name == "nepra":
        org, kicker = "NEPRA", "Power regulator · NEPRA"
        rows = [(f"{x['date']:%d %b}", ("Hearing, not yet decided: " if re.search(r"hearing", x["title"], re.I)
                                        else "") + _short(x["title"], 112), "", None) for x in new]
        fca = any(re.search(r"fuel charges? adjustment|\bfca\b", x["title"], re.I) for x in new)
        why = ("NEPRA decisions set electricity prices. A fuel charges adjustment changes next month's bills, which "
               "feeds inflation and the cash flows of power distribution companies; tariff decisions also move costs "
               "for industry (textiles, cement, steel)." if fca else
               "NEPRA decisions set electricity prices and power-sector payments: they move costs for industry "
               "(textiles, cement, steel) and the cash flows of power producers and distributors.")
        sectors = ["Power generation", "Power distribution (KEL)", "Textiles", "Cement"]
    else:
        org, kicker = "OGRA", "Oil and gas regulator · OGRA"
        rows = [(x["kind"].split()[0], _short(x["title"], 112), "", None) for x in new]
        why = ("OGRA sets regulated gas, RLNG and LPG prices. RLNG and gas prices move costs for fertilizer, power "
               "and industry and the revenue of SNGP and SSGC; LPG prices matter for LPG marketers.")
        sectors = ["Gas utilities (SNGP, SSGC)", "Fertilizer", "Power", "LPG"]
    title = (f"{org}: {rows[0][1]}" if len(rows) == 1 else f"{org}: {len(rows)} new decisions and notices")
    title = title if len(title) <= 150 else title[:150].rsplit(" ", 1)[0] + "..."
    card = {"theme": "economy", "kicker": kicker, "title": title, "rows_title": "Date or type · what was published",
            "rows": rows, "why": why + " Open the official document for the figures.", "sectors": sectors,
            "source": f"{org} website", "links": [(org, x["url"]) for x in new[:4]]}
    text = (header("⚡" if name == "nepra" else "🔥", title, kicker) + "\n"
            + "\n".join(f"{esc(a)}: {esc(b)}" for a, b, _, _ in rows)
            + f"\n\n💡 {why}\n" + "\n".join(f"🔗 {link(x['url'], org)}" for x in new[:4]))
    return [Alert(text, 8, f"{name}:{new[0]['url']}", tags=[org], extra={"card": card})]


def _nepra(now: datetime, st: dict) -> list[Alert] | None:
    return _regulator("nepra", src.nepra_items(), now, st)


def _ogra(now: datetime, st: dict) -> list[Alert] | None:
    return _regulator("ogra", src.ogra_items(), now, st)


WATCHERS = (("fuel", _fuel), ("remit", _remit), ("bop", _bop), ("trade", _trade), ("autos", _autos), ("nepra", _nepra), ("ogra", _ogra))


def official_data(now: datetime, state, cfg: dict) -> list[Alert]:
    conf = cfg.get("official_data") or {}
    if not conf.get("enabled", True):
        return []
    od = state.data.setdefault("official", {})
    MIN_RS[0] = float(conf.get("fuel_post_min_rs", 5))
    alerts: list[Alert] = []
    for name, fn in WATCHERS:
        if not conf.get(name, True):
            continue
        st = od.setdefault(name, {})
        if time.time() - st.get("checked", 0) < CHECK_MINUTES[name] * 60:
            continue
        st["checked"] = int(time.time())
        try:
            got = fn(now, st)
        except Exception:  # noqa: BLE001  one source must never stop the others
            log.exception("official data: %s crashed", name)
            got = None
        if got is None:
            st["fails"] = st.get("fails", 0) + 1
            if st["fails"] == FAILS_BEFORE_NOTE:
                alerts.append(Alert(f"<b>Source problem:</b> {esc(NAMES[name])} could not be read {FAILS_BEFORE_NOTE} "
                                    "times in a row. Its card is paused; everything else continues. The page may "
                                    "have changed its layout.", 0, f"od:fail:{name}", admin=True))
            continue
        if st.get("fails", 0) >= FAILS_BEFORE_NOTE:
            alerts.append(Alert(f"<b>Recovered:</b> {esc(NAMES[name])} can be read again.", 0, f"od:ok:{name}", admin=True))
        st["fails"] = 0
        if got:
            log.info("official data: %s -> %d alert(s)", name, len(got))
        alerts += got
    return alerts
