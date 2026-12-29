"""The stored fair value model: one rule for every share, a tested grade for every sector, and the accumulation zone.

The rules and their test record live in fairmodel.json (version, locked date) and change only with a new test and a new
version. Nothing in the value depends on the share price or on today's interest rate, so a company's value moves only when
the company reports new profit, dividend or book value. docs/fair-value-model.md explains it in plain words.

  EARNING POWER  book value + 10 years of usual profit above the 16% a share must earn, fading to it.
                 Usual profit = average of the last 4 quarters and the 5-year return on book value
  DIVIDENDS      last 12 months' dividend growing 5 years at (usual return x profit kept), at most 8%, then 6%, at 16%
  FAIR VALUE     half and half; fertilizer companies: dividends alone (the only rule that passed its test there)
  ZONES          accumulation zone 70% to 85% of value (buy in steps), deep zone below 70%, 85% to 100% fair but no margin
Grades (research/fair_value/zones.py): A = passed in 2012-18 and again in 2019-26, B = right direction in both but few
cases, C = failed: only a guide number is given, no buy price, and cards show no value."""
from __future__ import annotations

import json
from pathlib import Path

MODEL = json.loads((Path(__file__).parent / "fairmodel.json").read_text(encoding="utf-8"))
R, G_CAP, G_LONG, YEARS = (MODEL["rules"][k] for k in ("required_return", "growth_cap", "later_growth", "fade_years"))
BUY, DEEP = MODEL["rules"]["buy"], MODEL["rules"]["deep"]
SECTOR = {p: k for k, v in MODEL["sectors"].items() for p in v["psx"]}


def rule(sector: str | None) -> dict:
    return MODEL["sectors"][SECTOR.get((sector or "").upper().strip(), "Other")]


def dividends(dps: float, g: float, r: float = R, long_g: float = G_LONG) -> float:
    d, v = dps, 0.0
    for t in range(1, 6):
        d *= 1 + g
        v += d / (1 + r) ** t
    return v + d * (1 + long_g) / (r - long_g) / (1 + r) ** 5


def earning_power(bv: float, roe: float, pay: float, r: float = R) -> float:
    g = min(max(roe * (1 - pay), 0.0), G_CAP, r - 0.04)
    x, a, b = roe * (1 + g), bv, bv
    for t in range(1, YEARS + 1):
        a += (x + (r - x) * (t - 1) / YEARS - r) * b / (1 + r) ** t
        b *= 1 + g
    return a


def of(sector: str | None, price: float | None, bv: float | None, eps: float | None, dps: float | None, roe5: float | None,
       pay3: float | None = None) -> dict:
    """{fair, buy, deep, low, high, zone, ...}, or {why[, guide]} when no value may be used for buying."""
    m = rule(sector)
    if not eps or eps <= 0:
        return {"why": "no profit over the last 4 quarters", "grade": m["grade"]}
    if not bv or bv <= 0:
        return {"why": "no positive book value", "grade": m["grade"]}
    paid = min(max(dps or 0.0, 0.0), eps)            # a dividend above profit cannot last: counted up to the profit
    roe = eps / bv
    q = (min(max(roe, -0.2), 0.6) + min(max(roe if roe5 is None else roe5, -0.2), 0.6)) / 2
    pay = min(max(paid / eps if pay3 is None else pay3, 0.0), 1.0)
    g = min(max(q * (1 - pay), 0.0), G_CAP)

    def at(shift: float) -> float:
        d = dividends(paid, g, R + shift)
        return d if m["method"] == "dividends" else (earning_power(bv, q, pay, R + shift) + d) / 2
    fair = float(at(0.0))
    if fair <= 0 or (m["method"] == "dividends" and not paid):
        return {"why": "the formula gives no positive value", "grade": m["grade"]}
    base = {"grade": m["grade"], "group": m["name"], "usual": m["usual_price"], "version": MODEL["version"]}
    if m["grade"] == "C":
        return {"why": f"this model did not work in our tests for {m['name']}", "guide": fair, "price": price, **base}
    out = {**base, "fair": fair, "buy": fair * BUY, "deep": fair * DEEP, "low": at(0.01), "high": at(-0.01),
           "method": "dividends" if m["method"] == "dividends" else "profit and dividends", "sector_record": m["buy"], "dps": paid,
           "cut": (dps or 0) > eps, "pay": pay, "grower": m["method"] == "dividends" and q * (1 - pay) > 0.12}
    if price:
        c = price / fair
        out.update(price=price, gap=c - 1, zone="deep" if c <= DEEP else "buy" if c <= BUY else "fair" if c <= 1 else "above" if c <= 1.5 else "far")
    return out


ZONE = {"deep": "in the deep zone, below the accumulation zone", "buy": "in the accumulation zone", "fair": "below fair value, but without a safety margin",
        "above": "above fair value, so no safety margin", "far": "more than 1.5 times fair value"}
CHEAP = ("deep", "buy")
GROWER = "It keeps a good part of its profit and earns a high return on it, so this method probably puts the value too low"


def normal_note(v: dict) -> str:
    """Profit of the last year is far above its usual level (5-year return on book, or one unusual quarter): the price on usual profit."""
    n = v.get("normal")
    if not n or (n.get("fair") and n["fair"] > 0.95 * v["fair"]):
        return ""
    return "Profit is above its usual level now. " + (
        f"On a usual year's profit the right price would be {rs(n['buy'])} or less" if n.get("fair") else "On a usual year's profit there would be no fair value")


def rs(x: float) -> str:
    return f"Rs {x:,.0f}" if x >= 100 else f"Rs {x:,.2f}"


def headline(v: dict | None) -> str:
    """One line for a card or caption."""
    if not v:
        return ""
    if not v.get("fair"):
        return f"No fair value shown: {v['why']}"
    s = f"Right price to buy: {rs(v['buy'])} or less. Fair value {rs(v['fair'])}, accumulation zone {rs(v['deep'])} to {rs(v['buy'])}"
    return s + (f"; the price of {rs(v['price'])} is {ZONE[v['zone']]}" if v.get("zone") else "")


def short(v: dict) -> str:
    """The same for a narrow card row."""
    return headline(v) if not v.get("fair") else f"{rs(v['buy'])} or less (fair value {rs(v['fair'])}), accumulation zone {rs(v['deep'])} to {rs(v['buy'])}"


def record(v: dict) -> str:
    a, bad = MODEL["record"]["buy"]["all"], MODEL["bad_years"]
    return (f"Worked out from {v['method']}. Shares at or below the buy price made money over the next year in {a['won']}% of {a['cases']:,} monthly "
            f"cases since 2011, against {MODEL['record']['any']['won']}% for any share in these sectors (companies still listed today), but only in "
            f"{bad['2018']}% of those bought in 2018. An estimate, not a promise")


def lines(v: dict | None) -> list[str]:
    if not v:
        return []
    out = [headline(v)]
    if v.get("fair"):
        out += [x for x in (normal_note(v), record(v), GROWER if v.get("grower") else "",
                            "The dividend was larger than the profit, so only the part covered by profit is counted" if v.get("cut") else "") if x]
    return out


def dps12(sym: str, face: float | None) -> float | None:
    """Rupees of cash dividend declared with the last four results."""
    import pandas as pd

    from . import earnings
    h = earnings.company(sym)
    if h is None or not len(h):
        return None
    h = h.sort_values("date").drop_duplicates("label", keep="last").tail(4)
    return float(pd.to_numeric(h["div"], errors="coerce").fillna(0).sum()) / 100 * (face or 10.0)


def payout3(sym: str, face: float | None) -> float | None:
    """Share of profit paid out, average of the last 3 years (each year = 4 results in a row); None when it cannot be read."""
    import pandas as pd

    from . import earnings
    h = earnings.company(sym)
    if h is None or len(h) < 4:
        return None
    h = h.sort_values("date").drop_duplicates("label", keep="last").tail(12)
    e, d = pd.to_numeric(h["eps_q"], errors="coerce"), pd.to_numeric(h["div"], errors="coerce").fillna(0) / 100 * (face or 10.0)
    out = [min(max(ds / es, 0.0), 1.0) for i in range(len(h), 3, -4) if (es := e.iloc[i - 4:i].sum(min_count=4)) > 0 and (ds := d.iloc[i - 4:i].sum()) >= 0]
    return sum(out) / len(out) if out else None


def too_old(quarters, today=None) -> bool:
    """The newest quarter ('2026 Q3') is more than 3 quarters behind the calendar: no value from it."""
    from .common import now_pkt
    ks = [k for k in dict(quarters) if len(k) == 7]
    if not ks:
        return False
    d, k = today or now_pkt().date(), max(ks)
    return d.year * 4 + (d.month + 2) // 3 - (int(k[:4]) * 4 + int(k[-1])) > 3


def attach(fv: dict, v: dict) -> dict:
    """Puts the value on a fair value record: the old model's numbers no longer reach any card."""
    for k in ("fade", "fade_upside", "fair_reported", "fade_from_normal", "g_zero_why", "price_linked"):
        fv.pop(k, None)
    p = fv.get("price")
    fv.update(right=v, fair=v.get("fair"), low=v.get("low"), high=v.get("high"), agree=True,
              methods={v["method"].capitalize(): v["fair"]} if v.get("fair") else {},
              upside=(v["fair"] / p - 1) * 100 if v.get("fair") and p else None)
    return fv


def lookup(sym: str, close: float | None = None) -> tuple[dict | None, str, list[str]]:
    """(value, company name, data notes) for one company now, after every data check the Lab uses."""
    from . import fairvalue, underdog
    from .sources import scs_deep
    sn = scs_deep.snapshot(sym)
    if not sn:
        return None, sym, []
    ver = underdog.verify(sym, sn, close, fairvalue.coe({}, None))
    v = ver["fv"].get("right")
    if v and ver["quarters"]:
        v["inputs"] = {"q": max(ver["quarters"]), "eps": round(ver["ttm"], 2), "bv": round(ver["bv_now"] or 0, 2), "dps": round(v.get("dps") or 0, 2)}
    return v, sn.get("name") or sym, [n for n in ver["notes"] if "group" in n]


def remember(store: dict, sym: str, v: dict, day: str) -> str:
    """Keeps every value we gave (sealed state, 'fair_log'). Same model and same company figures = the same value as last time, to the
    paisa. Returns the sentence that says why a value is new."""
    if not v.get("fair") or not v.get("inputs"):
        return ""
    log = store.setdefault(sym, [])
    last, now = (log[-1] if log else None), {"d": day, "ver": v["version"], "fair": round(v["fair"], 2), **v["inputs"]}
    close = lambda a, b: abs((a or 0) - (b or 0)) <= 0.01 * max(abs(a or 0), abs(b or 0), 0.5)  # noqa: E731
    if last and last["ver"] == now["ver"] and last["q"] == now["q"] and all(close(last[k], now[k]) for k in ("eps", "bv", "dps")):
        v["fair"], v["buy"], v["deep"] = last["fair"], last["fair"] * BUY, last["fair"] * DEEP
        if v.get("price"):
            v["gap"] = v["price"] / v["fair"] - 1
        return ""
    log.append(now)
    del log[:-12]
    if not last or close(last["fair"], now["fair"]):
        return ""
    why = [f"{n} a share {rs(last[k])} to {rs(now[k])}" for k, n in (("eps", "profit"), ("dps", "dividend"), ("bv", "book value")) if not close(last[k], now[k])]
    if last["ver"] != now["ver"]:
        why.append(f"model version {last['ver']} to {now['ver']}")
    return f"It was {rs(last['fair'])} on {last['d']}. What changed: {', '.join(why) or 'small changes in the figures'}"


def message(syms: list[str], store: dict | None = None, day: str = "") -> str:
    """/fair FFC, MEBL: fair value, the right price to buy and the accumulation zone."""
    from concurrent.futures import ThreadPoolExecutor

    from .common import esc, log
    from .valuewatch import short_name

    def one(s):
        try:
            return lookup(s)
        except Exception as e:  # noqa: BLE001
            log.warning("fair value request failed (%s)", type(e).__name__)
            return None, s, []
    out, tested = [], False
    with ThreadPoolExecutor(3) as ex:
        got = list(ex.map(one, syms))
    for s, (v, name, notes) in zip(syms, got):
        nm = short_name(name)
        L = [f"<b>{esc(s)}</b>" + (f" · {esc(nm)}" if nm.upper() != s else "")]
        if not v:
            L.append("The company's page did not answer. Try again in a few minutes.")
        elif v.get("guide"):
            L.append(f"No price to buy: {esc(v['why'])}. As a guide only, the formula gives {rs(v['guide'])}, but the market usually pays about "
                     f"{v['usual']:.1f} times that for them.")
        elif not v.get("fair"):
            L.append(esc(headline(v)) + ".")
        else:
            tested = True
            new = remember(store, s, v, day) if store is not None else ""
            L += [f"Fair value: <b>{rs(v['fair'])}</b>", f"Right price to buy: <b>{rs(v['buy'])} or less</b>",
                  f"Accumulation zone: {rs(v['deep'])} to {rs(v['buy'])}, bought in steps",
                  f"Range: {rs(v['low'])} to {rs(v['high'])} if investors ask for one point more or less a year"]
            if v.get("zone"):
                L.append(f"Price now: {rs(v['price'])}, {v['gap'] * 100:+.0f}% from fair value, {ZONE[v['zone']]}")
            if x := v.get("sector_record"):
                L.append(f"Test for {v['group']}: buying at or below that price made money in a year in {x['won']}% of {x['cases']} monthly cases"
                         + (", few companies, so less certain" if v["grade"] == "B" else ""))
            L += [x for x in (normal_note(v), GROWER if v.get("grower") else "", new) if x]
        out.append("\n".join(L + [esc(n[:1].upper() + n[1:]) for n in notes]))
    if tested:
        out.append(f"<i>Model {MODEL['version']}. The value changes only when the company reports new figures. An estimate, not a promise: only "
                   f"{MODEL['bad_years']['2018']}% of the cheap shares bought in 2018 made money in a year. Check the latest news before buying.</i>")
    return "\n\n".join(out)
