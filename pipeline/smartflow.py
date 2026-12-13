"""Daily smart-money moves: who is buying and who is leaving, by investor type and sector (Umer, 9 Dec 2026:
"trap alerts, when smart money is buying and exiting, I need it daily, the moment of smart money").

Source: NCCPL investor-type flows via scstrade (FIPILIPI.aspx), published after the close, the same data as the
public FIPI / LIPI card. This is the only free daily record of WHO trades; PSX publishes no client-wise or
order-book data, so a flow can be seen once the day is done, not while it happens.
  - types (PKR): Mutual Funds, Banks / DFI, Insurance Companies, Broker Proprietary Trading, Companies, Foreign
    (corporates + overseas Pakistanis + foreign individuals), Individuals, NBFC, Other Organization
  - by sector (USD m): the same types by sector (loadfipisector)
Each day's net per type is kept in state `smart_flow` (60 days). An ENTRY is a smart type (funds, banks, insurance,
brokers' own trading, foreigners) buying $1.8m+ (about Rs 0.5bn) of shares for 3 sessions in a row or $7m+ in one day; an EXIT is the
mirror; a TURN is a sign change after 3+ sessions the other way. Private, bot chat only.

TESTED (docs/smart-money.md, NCCPL weekly 2019-2026): following any group did not work on PSX; foreigners were
contrarian (after heavy foreign selling the market did better: +9.3% vs +3.4% over 12 weeks); retail buying while
institutions sell was not a reliable trap. The alert is information, never a buy or sell call."""
from __future__ import annotations

from .common import esc

SMART = ("Mutual Funds", "Banks / Dfi", "Insurance Companies", "Broker Proprietary Trading", "Foreign")
OTHER = ("Companies", "Nbfc", "Other Organization")
RETAIL = "Individuals"
MIN_DAY = 1.8            # USD m a day (about Rs 0.5bn) that counts as a move
BIG_DAY = 7.0            # USD m in one day (about Rs 2bn) that counts without a streak
STREAK = 3               # sessions in a row
KEEP = 60                # days of history
SECTOR_MIN = 0.3         # USD m by sector worth naming
TESTED = ("Tested 2019-2026: following any group has not worked on PSX; foreigners were if anything contrarian "
          "(after heavy foreign selling the market did better over 12 weeks). Information, not a call.")


def _typ(name: str) -> str:
    n = " ".join(str(name).split()).title()
    return "Foreign" if n.upper() == "FIPI" else n


def is_equity(sector: str) -> bool:
    """The bond market (T-bills, PIBs, sukuk) is in the same table: funds and banks trade it with each other for
    billions (8 Dec: funds -Rs 4.4bn, banks +Rs 5.1bn = the debt market). It is not share buying, so it is left out."""
    s = str(sector).lower()
    return "debt" not in s and "bond" not in s and "sukuk" not in s


def types_of(rows: list[dict]) -> dict[str, float]:
    """One day's net by investor type, USD m, shares only, from loadfipisector rows."""
    out: dict[str, float] = {}
    for r in rows or []:
        v = r.get("FLNetValueUSD")
        if v is None or not is_equity(r.get("FLSectorName") or ""):
            continue
        t = _typ(r.get("FLTypeNew") or "")
        out[t] = out.get(t, 0.0) + float(v)
    return out


def record(state, day: str, rows: list[dict]) -> dict[str, float]:
    """Store the day's type nets (USD m); returns them."""
    t = types_of(rows)
    h = state.data.setdefault("smart_flow", {})
    h[day] = {k: round(v, 3) for k, v in t.items()}
    for k in sorted(h)[:-KEEP]:
        del h[k]
    return t


def streak(series: list[float], min_day: float = MIN_DAY) -> int:
    """Signed count of sessions in a row, ending at the last value, in which the net was at least `min_day` in the
    same direction (+ buying, - selling). 0 when the last day was too small."""
    if not series or abs(series[-1]) < min_day:
        return 0
    sign = 1 if series[-1] > 0 else -1
    n = 0
    for v in reversed(series):
        if v * sign >= min_day:
            n += 1
        else:
            break
    return n * sign


def classify(name: str, series: list[float]) -> tuple[str, str] | None:
    """(kind, text) for one investor type, or None when nothing notable. series = daily nets in USD m, oldest first."""
    if not series:
        return None
    today = series[-1]
    s = streak(series)
    prev = streak(series[:-1])
    bn = lambda v: f"${abs(v):.1f}m (about Rs {abs(v) * 0.28:.1f}bn)"  # noqa: E731
    five = sum(series[-5:])
    tail = f" ({abs(s)} sessions in a row, last 5 sessions {five:+.0f}m $)" if abs(s) >= STREAK else \
        f" (last 5 sessions {five:+.0f}m $)"
    if s >= STREAK or (today >= BIG_DAY and s > 0):
        return "ENTRY", f"{name} bought {bn(today)} today{tail}"
    if s <= -STREAK or (today <= -BIG_DAY and s < 0):
        return "EXIT", f"{name} sold {bn(today)} today{tail}"
    if prev <= -STREAK and today >= MIN_DAY:
        return "TURN", f"{name} turned to buying ({bn(today)}) after {abs(prev)} sessions of selling"
    if prev >= STREAK and today <= -MIN_DAY:
        return "TURN", f"{name} turned to selling ({bn(today)}) after {prev} sessions of buying"
    return None


def sector_rows(rows: list[dict]) -> dict[str, list[tuple[str, float]]]:
    """{type: [(sector, USD m)] sorted by net} from loadfipisector rows (all investor types)."""
    out: dict[str, list[tuple[str, float]]] = {}
    for r in rows:
        v = r.get("FLNetValueUSD")
        sec = " ".join(str(r.get("FLSectorName") or "").replace("(mn$)", "").split())
        if v is None or not sec or "all other" in sec.lower() or not is_equity(sec):
            continue
        typ = _typ(r.get("FLTypeNew") or "")
        out.setdefault(typ, []).append((sec.title(), float(v)))
    for k in out:
        out[k].sort(key=lambda kv: kv[1])
    return out


def shown(name: str) -> str:
    return name.replace("Dfi", "DFI").replace("Nbfc", "NBFC")


def _secline(by: list[tuple[str, float]], buying: bool) -> str:
    pick = [(n, v) for n, v in (reversed(by[-2:]) if buying else by[:2]) if (v > SECTOR_MIN if buying else v < -SECTOR_MIN)]
    return ", ".join(f"{esc(n)} {v:+.2f}m $" for n, v in pick)


def build(day: str, hist: dict, sectors: dict[str, list[tuple[str, float]]] | None = None) -> str:
    """The day's message. hist = state smart_flow (dates oldest first by key), today included."""
    days = sorted(hist)
    series = {k: [hist[d].get(k, 0.0) for d in days] for k in set().union(*[set(hist[d]) for d in days])}
    ev, quiet = [], []
    for name in SMART:
        c = classify(name, series.get(name, []))
        (ev if c else quiet).append(c or (name, ""))
    lines = [f"<b>Smart money today</b> · {day} (private, after the close)", ""]
    order = {"ENTRY": 0, "EXIT": 1, "TURN": 2}
    for kind, text in sorted([e for e in ev if e[1]], key=lambda e: order.get(e[0], 9)):
        who = text.split(" bought")[0].split(" sold")[0].split(" turned")[0]
        sec = ""
        if sectors and who in sectors:
            sec = _secline(sectors[who], buying=kind in ("ENTRY",) or "turned to buying" in text)
            sec = (" Mostly in: " + sec + ".") if sec else ""
        lines.append(f"<b>{kind}</b>: {esc(shown(text))}.{sec}")
    if not [e for e in ev if e[1]]:
        lines.append("No smart-money entry or exit today: no group has bought or sold $1.8m+ (about Rs 0.5bn) of shares for 3 "
                     "sessions in a row, or $7m+ in one day.")
    today = {k: v[-1] for k, v in series.items() if v}
    rows = []
    for name in SMART + (RETAIL,) + OTHER:
        if name in today:
            rows.append(f"{shown(name)} {today[name]:+.1f}")
    lines += ["", "Net today, shares only, USD m: " + " · ".join(rows)]
    smart_net = sum(today.get(n, 0) for n in ("Mutual Funds", "Banks / Dfi", "Insurance Companies"))
    retail = today.get(RETAIL, 0)
    if retail > MIN_DAY and smart_net < -MIN_DAY:
        lines.append(f"Retail-in, institutions-out: individuals bought ${retail:.1f}m while funds, banks and "
                     f"insurers sold ${-smart_net:.1f}m net. Watch it; it was not a reliable trap in our tests.")
    elif retail < -MIN_DAY and smart_net > MIN_DAY:
        lines.append(f"Institutions-in, retail-out: funds, banks and insurers bought ${smart_net:.1f}m net while "
                     f"individuals sold ${-retail:.1f}m.")
    if sectors and sectors.get("Foreign"):
        b, s = _secline(sectors["Foreign"], True), _secline(sectors["Foreign"], False)
        if b or s:
            lines.append("Foreigners by sector: " + (f"bought {b}" if b else "") + ("; " if b and s else "") +
                         (f"sold {s}" if s else "") + ".")
    lines += ["", "<i>" + TESTED + " The stock-level trap watch (rally + futures build-up) runs after the close "
              "and is sent separately.</i>"]
    return "\n".join(lines)


def _rows(d) -> list[dict]:
    from .sources import scs
    return scs._post("FIPILIPI.aspx/loadfipisector", {"date1": d.strftime("%m/%d/%Y"), "date2": d.strftime("%m/%d/%Y")})


def check(now, state, cfg: dict) -> str | None:
    """Runner hook: once a trading day, as soon as the investor-type data for today is out (the public FIPI / LIPI
    card has set `fipi_last`). Returns the message or None."""
    if not (cfg.get("smart_flow") or {}).get("enabled", True) or now.weekday() > 4 or now.hour < 16:
        return None
    day = f"{now:%Y-%m-%d}"
    key = f"smartflow:{day}"
    if state.flag(key) or (state.snap("fipi_last") or {}).get("date") != day:
        return None
    rows = _rows(now)
    if not rows or not types_of(rows):
        return None            # not out yet: asked again next pass
    state.set_flag(key)
    record(state, day, rows)
    _backfill(state, now)
    days = (cfg.get("smart_flow") or {}).get("send_days")
    if days is not None and now.weekday() not in days:
        return None  # recorded, not sent: following these groups did not work on PSX (docs/smart-money.md)
    return build(day, state.data["smart_flow"], sector_rows(rows))


def _backfill(state, now, per_pass: int = 12) -> None:
    """Fill the history from earlier sessions (12 requests a pass) until about 20 sessions are stored."""
    from datetime import timedelta
    h = state.data.setdefault("smart_flow", {})
    if len(h) >= 20:
        return
    d, got = now - timedelta(days=1), 0
    for _ in range(45):
        if got >= per_pass or len(h) >= 20:
            break
        k = f"{d:%Y-%m-%d}"
        if d.weekday() < 5 and k not in h:
            try:
                t = types_of(_rows(d))
            except Exception:  # noqa: BLE001
                t = {}
            if t:                                # holidays and failures leave no entry (tried again next day)
                h[k] = {a: round(b, 3) for a, b in t.items()}
            got += 1
        d -= timedelta(days=1)
