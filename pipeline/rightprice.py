"""One fair value and one right price to buy per share, from the method that worked for its kind of company.

Tested month by month on 2012 to April 2026, point in time (docs/fair-value-formula.md, research/fair_value/by_sector.py,
banks.py, buy_price.py). Sectors where no formula worked get NO value: a wrong number is worse than none.
  dividends: last 12 months' dividend grows 5 years at (normal ROE x profit kept), at most 8%, then 6% (oil and gas
             producers 3% throughout: their fields run down); required return fixed at 16% = the 11% average policy rate
             since 2010 plus 5
  profit fades: book value + 10 years of profit above the required return (policy rate + 5), fading to it
  both: the average of 'profit fades' and dividends at today's rate (valuewatch.value)
RIGHT PRICE TO BUY = value less a safety margin: 15% for fertilizer, banks, oil and gas producers, 30% for power, fuel
sellers, cement. At or below it: made money over 12 months in 87% of 1,039 cases (83% in 2012-18, 88% in 2019-26; but 1
of 20 in 2018). Between it and value 67%, above value 60%, above 1.5 x value 47%. The sector table and the margins were
picked after seeing the results, and only companies still listed today are in the test."""
from __future__ import annotations

R_LONG, G5_CAP = 0.16, 0.08
LOW_PAYOUT = 0.25
RULES = {  # sector: (plain name, method, buy at this share of value, made money at or below the buy price, cases)
    "FERTILIZER": ("fertilizer companies", "div6", 0.85, 98, 141),
    "COMMERCIAL BANKS": ("banks", "div6", 0.85, 85, 364),
    "OIL & GAS EXPLORATION COMPANIES": ("oil and gas producers", "div3", 0.85, 100, 44),
    "POWER GENERATION & DISTRIBUTION": ("power companies", "both", 0.70, 87, 170),
    "OIL & GAS MARKETING COMPANIES": ("fuel and gas sellers", "fade", 0.70, 83, 174),
    "CEMENT": ("cement companies", "fade", 0.70, 84, 146),
}
METHOD = {"div6": "dividends", "div3": "dividends", "fade": "profit and assets", "both": "profit and dividends"}
policy_now: float | None = None                      # set by the Lab from the day's SBP data


def _policy(policy: float | None) -> float:
    if policy or policy_now:
        return float(policy or policy_now)
    from .pf.data import POLICY
    return float(max(POLICY)[1])


def dividends(dps: float, g: float, r: float, long_g: float) -> float:
    d, v = dps, 0.0
    for t in range(1, 6):
        d *= 1 + g
        v += d / (1 + r) ** t
    return v + d * (1 + long_g) / (r - long_g) / (1 + r) ** 5


def fades(bv: float, eps: float, pay: float, r: float) -> float:
    roe = eps / bv
    g = min(max(roe * (1 - pay), 0.0), G5_CAP, r - 0.04)
    x, a, b = roe * (1 + g), bv, bv
    for t in range(1, 11):
        a += (x + (r - x) * (t - 1) / 10 - r) * b / (1 + r) ** t
        b *= 1 + g
    return a


def of(sector: str, price: float | None, bv: float | None, eps: float | None, dps: float | None, roe5: float | None,
       policy: float | None = None) -> dict:
    """{fair, buy, low, high, zone, ...} or {why} when no honest value can be given."""
    rule = RULES.get((sector or "").upper().strip())
    if not rule:
        return {"why": "none of the formulas we tested worked for this kind of company"}
    name, how, k, won, n = rule
    if not eps or eps <= 0:
        return {"why": "no profit over the last 4 quarters"}
    if not bv or bv <= 0:
        return {"why": "no positive book value"}
    paid = min(max(dps or 0.0, 0.0), eps)            # a dividend above profit cannot last: counted up to the profit
    pay = paid / eps
    if how.startswith("div") and pay < LOW_PAYOUT:
        return {"why": f"it paid out only {pay * 100:.0f}% of its profit, too little to value it on dividends, "
                       f"the method that worked for {name}"}
    roe = eps / bv
    q = (min(max(roe, -0.2), 0.6) + min(max(roe if roe5 is None else roe5, -0.2), 0.6)) / 2
    g = min(max(q * (1 - pay), 0.0), G5_CAP)
    r = min(max(_policy(policy) / 100, 0.09), 0.16) + 0.05

    def at(shift: float) -> float:
        if how == "div6":
            return dividends(paid, g, R_LONG + shift, 0.06)
        if how == "div3":
            return dividends(paid, min(g, 0.03), R_LONG + shift, 0.03)
        if how == "fade":
            return fades(bv, eps, pay, r + shift)
        from .valuewatch import value
        return value(bv, eps, paid, roe5, r + shift)
    fair = at(0.0)
    if not fair or fair <= 0:
        return {"why": "the formula gives no positive value"}
    out = {"fair": fair, "buy": fair * k, "low": at(0.01), "high": at(-0.01), "margin": 1 - k, "method": METHOD[how],
           "group": name, "won": won, "cases": n, "dps": paid, "cut": (dps or 0) > eps, "grower": how.startswith("div") and q * (1 - pay) > 0.12}
    if price:
        c = price / fair
        out.update(price=price, gap=c - 1, zone="buy" if price <= out["buy"] else "fair" if c <= 1 else
                   "above" if c <= 1.5 else "far")
    return out


ZONE = {"buy": "at or below the right price to buy", "fair": "below fair value, but without the safety margin",
        "above": "above fair value: buying here means overpaying", "far": "more than 1.5 times fair value: in the test buying there was close to a coin toss"}


GROWER = "It keeps a good part of its profit and earns a high return on it, so this method probably puts the value too low"


def normal_note(v: dict) -> str:
    """Profit of the last year is far above its usual level (5-year return on book, or one unusual quarter): the same price on usual profit."""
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
    s = f"Right price to buy: {rs(v['buy'])} or less. Fair value {rs(v['fair'])} (range {rs(v['low'])} to {rs(v['high'])})"
    return s + (f"; the price of {rs(v['price'])} is {ZONE[v['zone']]}" if v.get("zone") else "")


def record(v: dict) -> str:
    return (f"Worked out from {v['method']}, the method that did best for {v['group']}. At or below the buy price they made money over the "
            f"next year in {v['won']}% of {v['cases']} monthly cases since 2012 (companies still listed today). An estimate: 2018 was a "
            "bad year for cheap shares too")


def lines(v: dict | None) -> list[str]:
    if not v:
        return []
    out = [headline(v)]
    if v.get("fair"):
        out.append(record(v))
        if normal_note(v):
            out.insert(1, normal_note(v))
        if v.get("grower"):
            out.append(GROWER)
        if v.get("cut"):
            out.append("The dividend was larger than the profit, so only the part covered by profit is counted")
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
    return ver["fv"].get("right"), sn.get("name") or sym, [n for n in ver["notes"] if "group" in n]


def message(syms: list[str]) -> str:
    """/fair FFC, MEBL: fair value and the right price to buy."""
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
        elif not v.get("fair"):
            L.append(esc(headline(v)) + ".")
        else:
            tested = True
            L += [f"Right price to buy: <b>{rs(v['buy'])} or less</b>", f"Fair value: {rs(v['fair'])} (range {rs(v['low'])} to {rs(v['high'])})"]
            if v.get("zone"):
                L.append(f"Price now: {rs(v['price'])}, {v['gap'] * 100:+.0f}% from fair value, {ZONE[v['zone']]}")
            L.append(f"Method: {v['method']}. Buying {v['group']} at or below that price made money in a year in {v['won']}% of {v['cases']} "
                     "monthly cases since 2012")
            L += [x for x in (normal_note(v), GROWER if v.get("grower") else "") if x]
        out.append("\n".join(L + [esc(n[:1].upper() + n[1:]) for n in notes]))
    if tested:
        out.append("<i>Our estimate, not a promise: in 2018 almost every cheap share fell further. Check the latest news before buying.</i>")
    return "\n\n".join(out)
