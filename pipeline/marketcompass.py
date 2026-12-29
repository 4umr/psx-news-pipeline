"""Market Compass: once a week, where the PSX stands, what followed such phases before, valuation, index levels and the last
12 months of every main asset. No share names, no buy or sell words. PUBLIC only when `market_compass.public` is on
(28 Dec 2026: built on Umer's request for tested phase research; a preview goes to his bot chat first).

THE FOUR PHASES use two published facts only: the KSE-100 against its 200-day average, and the 3-month T-bill yield (PKRV)
against its level 124 sessions (about six months) earlier, half a point or more counting as a move.
  falling  yields down                      steady  yields little changed, index above the average
  hard     yields up AND index under it     mixed   everything else

TESTED 28 Dec 2026 (research/market_compass/: index_rules, phase_check, phase_uses). KSE-100 total return, daily:
  next 6 months, 2006-26: falling +21% (middle), up on 89% of days, all 19 starts up (87-100% with other ways of
  counting); hard -4%, up on 31% of days, ahead of T-bills in 4 of 12 starts (7 of 12 still ended higher). Same picture with 7 other settings and in both halves. Yields moved in time by chance
  (400 tries): 'hard' as weak in 3.2%, 'falling' as strong in none.
  Limits: about 12 to 19 cases a phase (hard: mainly 2008-09, 2018-19, 2021-23), one country, chosen after looking at several rules. It describes odds.
  Our swing calls (211, 2012-26) by phase at the call: falling 89% won, steady 84%, mixed 85%, hard 69% (36 calls, average
  still +6.8%). Leaving the hard phase out did not raise the account, so calls are not stopped, the odds are said.
  Old lows and highs of the index: no better than any dip or rise. They are shown as a map and the post says so.
The figures in T are fixed; they change only with a new test. State: state/market_compass.json (every week kept)."""
from __future__ import annotations

import json
from datetime import date, timedelta

import pandas as pd

from .common import ROOT, log, now_pkt

PATH = ROOT / "state" / "market_compass.json"
LOOK, STEP, MA = 124, 0.5, 200
NAMES = {"falling": "T-bill yields falling", "steady": "Steady yields, up-trend", "mixed": "Mixed signals", "hard": "Down-trend, yields rising"}
TITLES = {"falling": "Interest rates are coming down: so far the best phase for shares",
          "steady": "The trend is up and rates are steady",
          "mixed": "Mixed signals: the trend and interest rates do not agree",
          "hard": "The trend is down and rates are up: so far the hardest phase for shares"}
# since January 2008, next six months: (KSE-100 middle, share of days it was higher, gold in rupees middle, share up, T-bills)
T = {"falling": (21, 89, 9, 64, 5), "steady": (7, 65, 6, 69, 5), "mixed": (7, 68, 10, 76, 6), "hard": (-4, 31, 17, 95, 7)}
CALLS = {"falling": 89, "steady": 84, "mixed": 85, "hard": 69}
MEANT = {
    "falling": ["In all 19 cases since 2006, counted six months apart, the KSE-100 was higher six months after T-bill yields had dropped by half a point.",
                "Three of those 19 cases began while the index was still under its 200-day average, before the trend had turned."],
    "steady": ["The usual phase: shares gained a little more than T-bills over six months, but were lower about one time in three.",
               "Gold in rupees rose in about two of three such periods, by about as much as shares."],
    "mixed": ["Shares did about as well as in an ordinary period. Neither rushing in nor staying out had an advantage.",
              "Gold in rupees rose in about three of four such periods."],
    "hard": ["Since 2006 the KSE-100 beat T-bills over the next six months in 4 of 12 cases like this, counted six months apart. In 7 of the 12 it still ended higher.",
             "Gold in rupees did well in this phase mainly because the rupee was losing value. A steady rupee would change that.",
             "It says little about long holdings: since 2002, five-year holdings of the KSE-100 lost money in 6% of cases, seven-year holdings in none."]}
LEVEL_NOTE = ("Use the levels as a map, not a signal. When the index came down to an old turning point it rose 4% before it fell 4% in 49% of "
              "71 cases since 2003; after similar dips with no such level, 51%.")
HOW = "Tested on PSX data since 2006. Few separate cases, so these are odds, not a forecast."


def phase(closes: pd.Series, y3m: float, y3m_before: float) -> str:
    """closes: daily index closes, oldest first; yields in %."""
    under = float(closes.iloc[-1]) < float(closes.tail(MA).mean())
    d = round(y3m - y3m_before, 4)
    if d <= -STEP:
        return "falling"
    if d >= STEP:
        return "hard" if under else "mixed"
    return "mixed" if under else "steady"


def levels(closes: pd.Series, n: int = 2) -> tuple[list[float], list[float]]:
    """Old turning points of the last 250 sessions (highest or lowest close of 41 sessions around it), nearest first: (below, above)."""
    v = [float(x) for x in closes]
    now, pts = v[-1], []
    for i in range(max(20, len(v) - 251), len(v) - 20):
        w = v[i - 20:i + 21]
        if v[i] in (max(w), min(w)):
            pts.append(v[i])
    keep: list[float] = []
    for p in sorted(pts, key=lambda p: abs(p - now)):
        if abs(p / now - 1) > 0.005 and all(abs(p / k - 1) > 0.015 for k in keep):
            keep.append(p)
    return [p for p in keep if p < now][:n], [p for p in keep if p > now][:n]


def index_closes(days: int = 620) -> pd.Series:
    """Official KSE-100 closes, oldest first."""
    from .sources import scs
    return clean(pd.Series({pd.Timestamp(str(r["date"])[:10]): float(r["kse_index_close"]) for r in scs.index_history(days)}).sort_index())


def clean(s: pd.Series) -> pd.Series:
    """A day that jumps 9%+ and comes straight back is a wrong entry (7 Jan 2024: 78,824) and is dropped."""
    bad = [s.index[i] for i in range(1, len(s) - 1)
           if abs(s.iloc[i] / s.iloc[i - 1] - 1) > 0.09 and abs(s.iloc[i + 1] / s.iloc[i - 1] - 1) < 0.05]
    return s.drop(bad)


def _near(rows: list[dict], day: date, key) -> float | None:
    """Value of the last row on or before `day` (at most 12 days older)."""
    ok = [(r["date"][:10], key(r)) for r in rows if r.get("date") and str(day - timedelta(days=12)) <= r["date"][:10] <= str(day) and key(r)]
    return float(max(ok)[1]) if ok else None


def _yield(day: date, tenor: str) -> float | None:
    from .sources import khi
    v = _near(khi.pkrv(str(day - timedelta(days=14)), str(day)), day, lambda r: r.get(tenor))
    return v if v and 2 < v < 35 else None


def _gold(day: date) -> float | None:
    from .sources import khi
    v = _near([r for r in khi.commodities(str(day - timedelta(days=12)), str(day)) if r["name"] == "Gold" and "$" in r["unit"]], day, lambda r: r.get("close"))
    return v if v and 500 < v < 20000 else None


def _dollar(day: date) -> float | None:
    from .sources import khi
    v = _near(khi.interbank(str(day - timedelta(days=14)), str(day)), day, lambda r: r.get("offer") or r.get("bid"))
    return v if v and 100 < v < 1000 else None


def gather(closes: pd.Series | None = None) -> dict | None:
    """Everything the post needs. None when the index or the T-bill yields cannot be read: no post is better than a guess."""
    c = index_closes() if closes is None else closes
    if len(c) < 380:
        log.warning("market compass: only %d index closes, no post", len(c))
        return None
    day, before = c.index[-1].date(), c.index[-1 - LOOK].date()
    y, y0 = _yield(day, "3m"), _yield(before, "3m")
    if not y or not y0:
        log.warning("market compass: T-bill yields not read, no post")
        return None
    ago = day - timedelta(days=365)
    c0 = c[:pd.Timestamp(ago)].iloc[-1]
    below, above = levels(c)
    out = {"day": str(day), "close": float(c.iloc[-1]), "ma": float(c.tail(MA).mean()), "high": float(c.tail(250).max()), "y": y, "y0": y0,
           "before": str(before), "phase": phase(c, y, y0), "below": below, "above": above, "last12": [("KSE-100 with dividends", float(c.iloc[-1] / c0 - 1) * 100)]}

    def opt(name, f):
        try:
            return f()
        except Exception:  # noqa: BLE001
            log.warning("market compass: %s not read", name)
            return None
    from .sources import khi
    g1, g0, u1, u0 = (opt("gold", lambda: _gold(day)), opt("gold a year ago", lambda: _gold(ago)), opt("dollar", lambda: _dollar(day)),
                      opt("dollar a year ago", lambda: _dollar(ago)))
    if g1 and g0 and u1 and u0:
        out["last12"].append(("Gold in rupees", (g1 * u1 / (g0 * u0) - 1) * 100))
    if u1 and u0:
        out["last12"].append(("US dollar", (u1 / u0 - 1) * 100))
    if t0 := opt("12-month T-bill a year ago", lambda: _yield(ago, "12m")):
        out["last12"].append(("T-bill, bought a year ago", t0))
    infl = opt("inflation", lambda: khi.economics(str(day - timedelta(days=150))).get("Inflation Rate")) or []
    if infl and 0 < infl[-1][1] < 60 and (day - date.fromisoformat(infl[-1][0][:10])).days < 70:
        out["infl"] = float(infl[-1][1])
        out["infl_m"] = f"{date.fromisoformat(infl[-1][0][:10]):%B}"
    out["pe"] = opt("P/E", lambda: khi.pe_summary(khi.index_pe())) or None
    if out["pe"] and ((day - date.fromisoformat(out["pe"]["date"])).days > 7 or not 2 < out["pe"]["pe"] < 40):
        out["pe"] = None
    out["y12"], out["y10"] = opt("12-month yield", lambda: _yield(day, "12m")), opt("10-year yield", lambda: _yield(day, "10y"))
    return out


def change(b: dict) -> str:
    """What would move the market into another phase, in figures."""
    ma, y0 = f"{b['ma']:,.0f}", b["y0"]
    return {"hard": f"It changes when the KSE-100 closes above its 200-day average (now {ma}), or when T-bill yields are no longer half a point above their level of six months earlier.",
            "falling": "It changes when T-bill yields are no longer half a point below their level of six months earlier.",
            "steady": f"It changes when the KSE-100 closes under its 200-day average (now {ma}), or when T-bill yields move half a point from {y0:.1f}%.",
            "mixed": f"The two signs to watch: the 200-day average (now {ma}) and a half-point move in T-bill yields from {y0:.1f}%."}[b["phase"]]


def stand(b: dict) -> list[tuple[str, str]]:
    """Exhibit 1: the facts."""
    gap, off = (b["close"] / b["ma"] - 1) * 100, (b["close"] / b["high"] - 1) * 100
    L = [("KSE-100", f"{b['close']:,.0f}, " + ("at its highest close in a year" if off > -0.05 else f"{-off:.0f}% under its one-year high")),
         ("200-day average", f"{b['ma']:,.0f}, index {abs(gap):.1f}% {'above' if gap >= 0 else 'under'} it"),
         ("3-month T-bill yield", f"{b['y']:.1f}%, against {b['y0']:.1f}% six months ago")]
    if p := b.get("pe"):
        L.append(("Price to earnings", f"{p['pe']:.1f} times (middle since {p['since'][:4]}: {p['median']:.1f})"))
        L.append(("Earnings yield", f"{100 / p['pe']:.1f}%" + (f", 12-month T-bill {b['y12']:.1f}%" if b.get("y12") else "") + (f", 10-year bond {b['y10']:.1f}%" if b.get("y10") else "")))
    lv = lambda v: " and ".join(f"{x:,.0f}" for x in v)  # noqa: E731
    if b["below"]:
        L.append(("Old levels below", lv(b["below"])))
    if b["above"]:
        L.append(("Old levels above", lv(b["above"])))
    return L


def card(cfg: dict, b: dict) -> bytes:
    from .notecard import Note
    d = date.fromisoformat(b["day"])
    n = Note(cfg, "Market Compass", f"{d.day} {d:%B %Y}")
    n.h1(TITLES[b["phase"]])
    n.exhibit("Where the market stands")
    n.table(["", ""], stand(b), [30, 70], "ll")
    n.exhibit("The six months after each phase, since 2008", "middle result")
    order = list(T)
    n.table(["Phase", "KSE-100", "Was higher", "Gold in Rs", "T-bills"],
            [(NAMES[k], (f"{T[k][0]:+d}%", T[k][0]), f"{T[k][1]}% of days", f"{T[k][2]:+d}%", f"{T[k][4]:+d}%") for k in order], [36, 15, 19, 16, 14], "lrrrr",
            tint=order.index(b["phase"]))
    n.points(f"What the phase has meant: {NAMES[b['phase']].lower().replace('t-bill', 'T-bill')}", MEANT[b["phase"]] + [change(b)])
    n.exhibit("The last 12 months", f"inflation {b['infl']:.1f}%" if b.get("infl") else "")
    n.bars(sorted(b["last12"], key=lambda r: -r[1]), "{:+.0f}%")
    n.source("PSX, Karachi Stocks (T-bill yields, P/E of the BRIndex100, gold, dollar), our tests. " + HOW)
    return n.png("", True)


def text(b: dict) -> str:
    """WhatsApp-ready."""
    from .common import esc
    L = [f"<b>Market Compass: {TITLES[b['phase']]}</b>", "", "<b>Where the market stands</b>"] + [f"{k}: {v}" for k, v in stand(b)]
    L += ["", "<b>The six months after each phase, since 2008</b>"]
    L += [f"{NAMES[k]}{' (now)' if k == b['phase'] else ''}: KSE-100 {v[0]:+d}% (higher on {v[1]}% of days), gold in rupees {v[2]:+d}%, T-bills {v[4]:+d}%" for k, v in T.items()]
    L += ["", "<b>What the phase now has meant</b>"] + MEANT[b["phase"]] + [change(b)]
    L += ["", "<b>The last 12 months</b>"] + [f"{k}: {v:+.0f}%" for k, v in sorted(b["last12"], key=lambda r: -r[1])]
    if b.get("infl"):
        L.append(f"Inflation in {b['infl_m']}: {b['infl']:.1f}%")
    if b["below"] or b["above"]:
        L += ["", "<b>About the levels</b>", LEVEL_NOTE]
    L += ["", HOW + " For information only, not investment advice."]
    return "\n".join(x if x.startswith("<b>") else esc(x) for x in L)


def odds_line(p: str | None) -> str:
    """For the private swing call messages: how such calls did in the phase of today."""
    if p not in CALLS:
        return ""
    if p == "hard":
        return ("Market phase now: down-trend with T-bill yields rising. Past swing calls made in it won 69% of the time (36 calls, average +6.8%), "
                "against 86% in other phases. They still earned on average, so calls continue; expect more losing ones.")
    return f"Market phase now: {NAMES[p].lower().replace('t-bill', 'T-bill')}. Past swing calls made in it won {CALLS[p]}% of the time."


def now_phase() -> str | None:
    """The phase of today for other modules; None when it cannot be worked out."""
    try:
        c = index_closes()
        y, y0 = _yield(c.index[-1].date(), "3m"), _yield(c.index[-1 - LOOK].date(), "3m")
        return phase(c, y, y0) if y and y0 and len(c) >= MA else None
    except Exception:  # noqa: BLE001
        log.warning("market compass: phase not worked out")
        return None


def load() -> dict:
    try:
        return json.loads(PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def run(cfg: dict, sender, force: bool = False, preview: bool = False) -> bool:
    """Sunday evening, after the weekly cards. preview = to the owner's bot chat, nothing saved."""
    mc = cfg.get("market_compass") or {}
    if not preview and not mc.get("enabled", True):
        return False
    st, week = load(), f"{now_pkt():%G-W%V}"
    if not preview and not force and st.get("week") == week:
        return False
    b = gather()
    if not b:
        return False
    if (now_pkt().date() - date.fromisoformat(b["day"])).days > 9:
        log.warning("market compass: the last index close is %s, no post", b["day"])
        return False
    log.info("market compass: phase %s, index %.0f, average %.0f, yield %.2f against %.2f", b["phase"], b["close"], b["ma"], b["y"], b["y0"])
    png, txt = card(cfg, b), text(b)
    head = f"<b>Market Compass: {TITLES[b['phase']]}</b>"
    if preview or not mc.get("public"):
        ok = bool(sender.send_admin_photo(png, ("[Preview, not posted] " if preview else "[For you, not posted] ") + head, name="market_compass"))
        sender.send_admin(txt)
    else:
        from .style import to_whatsapp
        ok = bool(sender.send_photo(png, head, name="market_compass"))
        if ok:
            sender.send(txt)
            if sender.admin and (cfg.get("brand") or {}).get("whatsapp_copy", "important") != "off":
                sender.send_admin_plain("WhatsApp-ready copy (long-press, copy, paste):\n\n" + to_whatsapp(txt, cfg))
    if ok and not preview and not getattr(sender, "dry", False):
        st.setdefault("log", []).append([b["day"], b["phase"], round(b["close"], 2), b["y"], b["y0"]])   # live record of the phases
        st["week"], st["log"] = week, st["log"][-300:]
        PATH.parent.mkdir(parents=True, exist_ok=True)
        PATH.write_text(json.dumps(st), encoding="utf-8")
    return ok
