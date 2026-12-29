"""Fair value and balance sheet for one company (all per share). Inputs are cross-checked first (checks.py).

REQUIRED RETURN (cost of equity)
  COE = 10-year PIB yield (the long-term risk-free rate in rupees; SBP policy rate if not known)
        + equity risk premium (config fair_value.erp, default 5 points)            e.g. 12.85% + 5% = 17.85%
  A share is a long-lived asset, so it is discounted at a long-term rate, not the overnight policy rate.

GROWTH (one assumption, used the same way by every method)
  ROE      = trailing 12-month EPS / book value per share
  g        = ROE x share of profit kept (1 - payout), capped at 8% (long-run nominal growth: inflation target
             5-7% plus real growth) and at COE - 4 points. Unknown payout: g = 0. The formula itself makes growth
             add value only when ROE is above COE (below it, growth lowers the value), so there is no jump.
  GROWTH STAGE (fast growers): if the growth the company can fund (ROE x retention) AND the STEADY EPS growth
             it has shown over 5 years (no 3x jump in a year, no unadjusted split, rising in 3+ of 5 years)
             are both 12%+ (1.5x the long run) and ROE is above COE, growth starts at the
             lower of the two (max 25%) and fades in a straight line to g over 5 years (two-stage residual
             income). Both conditions, so neither a promise without a record nor a record without the
             profit to fund it is enough.
  NEXT YEAR: E1 = trailing EPS x (1 + first-year growth). The growth formulas value NEXT year's earnings and dividends
             (Gordon); using last year's figures understates every growing company.

METHODS
  1. Residual income (justified P/B), the main method:  RI = BV x (ROE1 - g) / (COE - g),  ROE1 = E1 / BV
       standard for banks and asset-heavy companies; with g = 0 it equals the no-growth value.
  2. Dividend discount:  DDM = E1 x payout / (COE - g)
       only when the company pays out 40%+ AND its natural growth (ROE x retention) is not capped: if it keeps
       more profit than 8% growth needs, its dividends understate what the extra retained profit is worth.
  3. Normalised earnings (cycles):  NORM = normal EPS / COE (no growth), normal EPS = 5-year average ROE x
       today's book (the 5-year average EPS when book history is missing). Used only when this year is
       abnormal: losses now, or ROE outside 0.5x-1.5x its 5-year average. ROE, not EPS, so a company that has
       simply grown (UBL, MEBL) is not marked down to its old, smaller profits. If the 5-year average ROE is
       a loss while the company earns now (refiners in a boom year), book value joins as the normal anchor.
       If profit jumped 3x+ in a single year (a boom: SAZEW 2023-24), the 5-year average EPS joins too, and the
       card says the fair value is an upper bound.
  NO-GROWTH VALUE (earnings power, EPV = trailing EPS / COE) is shown for reference (and is what the screens
  rank on, as tested). It is not averaged in: that mixed "no growth" with
  "growth" in one number (FFC came out at Rs 444 that way, against Rs 538 consistently valued).
  FAIR VALUE = median of the methods used; RANGE = lowest to highest; "agree" = range within 50% of fair.

TWO VIEWS OF THE FUTURE (shown side by side since 20 Nov 2026, Umer's choice)
  RETURNS STAY (the fair value above): the company earns today's return on equity (next year's, ROE1) for ever.
  RETURNS FADE: competition pulls the return on equity in a straight line from ROE1 to the required return over
  FADE_YEARS (10) years; after that new profit only earns its cost, so it adds nothing to value:
       FADE = BV + sum over t = 1..10 of (ROE_t - COE) x B(t-1) / (1 + COE)^t,  ROE_t = ROE1 + (COE - ROE1)(t-1)/10
  Book grows on the same path as in the first view (g, or the growth stage). In an abnormal year (the normalised
  method is used) the fade starts from the normal ROE. A high-return company is worth less under the fade (FFC),
  a low-return one more (OGDC): the gap between the two is how much rests on today's returns lasting.

  Tested measure (screens, backtest): the EPV gap. 2022-2026: big companies priced well above it lagged similar
  stocks by 4.8% over 60 sessions (every year); small and mid caps 50%+ below it beat them by 4.8% (every year).
  Cheap P/E did not work on PSX before 2023, so this is a current-market result, not a law.

BALANCE SHEET (at the last year end, so every figure is from the same date)
  assets per share       = book value at year end / (equity / assets)
  liabilities per share  = assets per share - book value at year end
  liabilities % assets   = 100 - equity / assets
  plus debt to equity, current ratio, cash per share (latest SCS figures, labelled with their period)
  Banks, insurers, modarabas and leasing companies run on deposits and policy money: no liability flags.
  Liquidation value (current assets minus all liabilities) needs balance-sheet lines that this data does not
  include, so it is deliberately not estimated.
"""
from __future__ import annotations

import re
from statistics import median

FINANCIAL = ("BANK", "INSURANCE", "MODARABA", "INV. BANKS", "LEASING")
G_CAP = 0.08            # long-run growth
G_PRICE = 0.05  # profit growth from prices alone for a full-payout company with pricing power (info line)
G_HIGH_MIN = 0.12       # a growth stage only when growth is clearly above the long run (1.5x)
G_HIGH_CAP = 0.25
STAGE_YEARS = 5
FADE_YEARS = 10         # second view: ROE drifts to the required return over this many years


def _ri_two_stage(bv: float, roe1: float, r: float, g1: float, gt: float, years: int = STAGE_YEARS) -> float:
    """Residual income with growth g1 fading in a straight line to gt over `years`, then gt for ever.
    Book grows with retained profit; ROE stays at roe1. With g1 = gt this equals bv x (roe1 - gt) / (r - gt)."""
    v, b, disc = bv, bv, 1.0
    for t in range(1, years + 1):
        disc *= 1 + r
        v += (roe1 - r) * b / disc
        b *= 1 + g1 - (g1 - gt) * (t - 1) / years
    return v + (roe1 - r) * b / (r - gt) / disc


def _ri_fade(bv: float, roe1: float, r: float, g1: float, gt: float, stage: bool,
             years: int = FADE_YEARS) -> float:
    """Residual income with ROE moving in a straight line from roe1 (year 1) to r (year years + 1, when excess
    returns end); book grows on the first view's path (g1 fading to gt over STAGE_YEARS when stage, else gt)."""
    v, b, disc = bv, bv, 1.0
    for t in range(1, years + 1):
        roe_t = roe1 + (r - roe1) * (t - 1) / years
        disc *= 1 + r
        v += (roe_t - r) * b / disc
        gr = (g1 - (g1 - gt) * (t - 1) / STAGE_YEARS) if stage and t <= STAGE_YEARS else gt
        b *= 1 + gr
    return v


def history(ann: dict, bv_hist: dict | None) -> dict:
    """What the last 5 complete years of EPS say: steady growth (cagr), a boom (profit jumped 3x+ in a year
    while book value did not shrink with it) or a share split (EPS and book value fell together: SCS does not
    always restate, e.g. MARI 2024), which makes the history unusable for growth."""
    ys = sorted(ann)[-6:]
    out = {"cagr": None, "boom": False, "split": False, "rises": 0}
    if len(ys) < 4:
        return out
    bvh = bv_hist or {}
    for a, b in zip(ys, ys[1:]):
        ea, eb = ann[a], ann[b]
        if ea > 0 and eb > 0:
            ratio = eb / ea
            if ratio < 1 / 3 and bvh.get(a) and bvh.get(b) and bvh[b] / bvh[a] < 0.6:
                out["split"] = True
            elif ratio > 3:
                out["boom"] = True
        out["rises"] += eb > ea
    steady = not out["split"] and not out["boom"] and out["rises"] >= 3
    if steady and ann[ys[0]] > 0 and ann[ys[-1]] > 0:
        out["cagr"] = (ann[ys[-1]] / ann[ys[0]]) ** (1 / (len(ys) - 1)) - 1
    return out


def risk_free(sbp: dict | None) -> float | None:
    """Long-term rupee risk-free rate in %: the 10-year PIB yield, else the policy rate."""
    sbp = sbp or {}
    y10 = ((sbp.get("pib") or {}).get("yields") or {}).get("10-Y")
    if y10 and 3 < y10 < 40:
        return float(y10)
    pr = sbp.get("policy_rate")
    return float(pr) if pr and 3 < pr < 40 else None


def with_market_rf(sbp: dict | None) -> dict:
    """SBP snapshot with a 10-year rate: when SBP's 10-year PIB yield is missing (SBP page failed, no state), the
    10-year PKRV yield (the market's government yield curve, read from Karachi Stocks) stands in, labelled as such.
    Network only in that case; never overrides SBP's own figure."""
    sbp = dict(sbp or {})
    if ((sbp.get("pib") or {}).get("yields") or {}).get("10-Y"):
        return sbp
    try:
        from .sources import khi
        got = khi.pkrv_10y() if khi.enabled("fair_value") else None
    except Exception:  # noqa: BLE001
        got = None
    if got:
        sbp["pib"] = {"yields": {"10-Y": got[0]}, "as_on": got[1], "src": "PKRV"}
    return sbp


def rf_source(sbp: dict | None, cfg: dict) -> str:
    """Where the required return comes from, in words (shown on the cards)."""
    sbp = sbp or {}
    erp = float((cfg.get("fair_value") or {}).get("erp", 5.0))
    pib = sbp.get("pib") or {}
    y10 = (pib.get("yields") or {}).get("10-Y")
    if y10 and 3 < y10 < 40 and pib.get("src") == "PKRV":
        return (f"required return {y10 + erp:.2f}% = 10-year PKRV government yield {y10:.2f}% ({pib.get('as_on', 'latest')}, "
                f"via Karachi Stocks; SBP's PIB figure not available) + {erp:.0f}% equity risk premium")
    if y10 and 3 < y10 < 40:
        return (f"required return {y10 + erp:.2f}% = 10-year PIB yield {y10:.2f}% (SBP, {pib.get('as_on', 'latest')}) "
                f"+ {erp:.0f}% equity risk premium")
    pr = sbp.get("policy_rate")
    if pr and 3 < pr < 40:
        return f"required return {pr + erp:.2f}% = SBP policy rate {pr:.2f}% (10-year PIB yield not available) + {erp:.0f}%"
    rf = float((cfg.get("fair_value") or {}).get("risk_free", 12.0))
    return f"required return {rf + erp:.2f}% = assumed risk-free {rf:.2f}% (SBP figures not available) + {erp:.0f}%"


def coe(cfg: dict, rf: float | None) -> float:
    fv = cfg.get("fair_value") or {}
    rf = rf if rf else float(fv.get("risk_free", 12.0))
    return (rf + float(fv.get("erp", 5.0))) / 100


def _year_of(period: str | None) -> str | None:
    """'to 2026 4Q' -> '2026'."""
    m = re.search(r"(\d{4})", period or "")
    return m.group(1) if m else None


def _norm_roe(ann: dict, bv_hist: dict | None) -> float | None:
    """Average ROE of the last 5 complete years that have both EPS and year-end book value (3+ needed)."""
    yrs = [y for y in sorted(ann) if (bv_hist or {}).get(y) and bv_hist[y] > 0][-5:]
    return sum(ann[y] / bv_hist[y] for y in yrs) / len(yrs) if len(yrs) >= 3 else None


def compute(snap: dict, cost: float, ttm: float | None = None, bv_hist: dict | None = None) -> dict:
    """ttm = checked trailing EPS (checks.trailing); without it no earnings-based value is given."""
    v, sector = snap["values"], (snap.get("sector") or "").upper()
    p, bv = v.get("price"), v.get("bv")
    out: dict = {"price": p, "coe": cost, "nav": bv, "nav_period": snap.get("period", {}).get("bv"),
                 "financial": any(k in sector for k in FINANCIAL), "eps_used": ttm, "methods": {}}
    if p and bv and bv > 0:
        out["pb"] = p / bv
    ann = snap.get("eps_annual") or {}
    last5 = [ann[k] for k in sorted(ann)[-5:]]
    avg5 = sum(last5) / len(last5) if len(last5) >= 3 else None
    out["avg5"] = avg5
    nroe = _norm_roe(ann, bv_hist)
    norm_eps = nroe * bv if nroe is not None and bv and bv > 0 else avg5
    out["norm_eps"], out["norm_roe"] = norm_eps, nroe
    if ttm is not None and ttm <= 0 and norm_eps and norm_eps > 0:
        out["methods"]["Normalised earnings"] = norm_eps / cost
    if ttm is not None and ttm > 0 and bv and bv > 0:
        roe = ttm / bv
        pr = v.get("pr")
        keep = (1 - pr / 100) if pr is not None and 0 <= pr <= 100 else None
        natural = roe * keep if keep is not None else None
        g = max(0.0, min(natural, G_CAP, cost - 0.04)) if natural is not None else 0.0
        # growth comes only from retained profit in this model: a company paying out everything (or with an
        # unknown payout) gets none, so its value is a no-growth FLOOR. Said on the card (PAKT, 19 Nov 2026: payout
        # over 100%, growth 0, 'fair value' -48% although its profit rises with prices).
        out["g_zero_why"] = (None if g > 0 or roe <= cost else
                             "payout unknown" if pr is None else
                             f"pays out {pr:.0f}% of its profit" if pr >= 99 else None)
        if out["g_zero_why"] and pr is not None and pr >= 99 and roe > 2 * cost:
            # pricing power (PAKT): profit can rise with prices without keeping any of it. Info only, NOT tested and
            # never a vote: all profit paid out, growing at G_PRICE (about half of Pakistan's long-run inflation)
            out["price_linked"] = ttm * (1 + G_PRICE) / (cost - G_PRICE)
            out["g_price"] = G_PRICE
        # growth stage for real growers: the growth the company can fund (ROE x retention) AND has shown (EPS
        # growth over 5 years), if both are clearly above the long-run rate; it fades to g over 5 years
        hst = history(ann, bv_hist)
        hist = hst["cagr"]
        out["boom"] = hst["boom"]
        g1 = min(natural, hist, G_HIGH_CAP) if natural is not None and hist is not None else 0.0
        stage = g1 >= G_HIGH_MIN and roe > cost
        e1 = ttm * (1 + (g1 if stage else g))
        out.update(roe=roe, g=g, e1=e1, roe1=e1 / bv, g_natural=natural, g_hist=hist, g1=g1 if stage else None)
        out["epv"] = ttm / cost
        out["methods"]["Residual income"] = (_ri_two_stage(bv, e1 / bv, cost, g1, g) if stage
                                            else bv * (e1 / bv - g) / (cost - g))  # = no-growth value when g = 0
        out["_fade_in"] = (bv, e1 / bv, cost, g1 if stage else g, g, stage)
        if pr is not None and pr >= 40 and natural is not None and natural <= G_CAP and g > 0:
            out["methods"]["Dividend discount"] = e1 * pr / 100 / (cost - g)
        if hst["boom"] and avg5 and avg5 > 0 and not hst["split"]:
            # profit jumped 3x+ in a year: a boom (autos, refiners); the 5-year average EPS is the normal level
            out["methods"]["Normalised earnings"] = avg5 / cost
        elif nroe is not None and nroe <= 0 and roe > cost:
            # no normal profit over 5 years but earning above its cost now (a cyclical in a boom year):
            # book value is the normal-profit anchor (below its cost, value is under book anyway)
            out["methods"]["Book value (5-year ROE is a loss)"] = bv
        elif norm_eps and norm_eps > 0:
            ratio = (roe / nroe) if nroe and nroe > 0 else (ttm / avg5 if avg5 and avg5 > 0 else None)
            if ratio is not None and not 0.5 <= ratio <= 1.5:
                out["methods"]["Normalised earnings"] = norm_eps / cost
    fin = out.pop("_fade_in", None)
    if fin:
        bv_, roe1_, r_, g1_, gt_, st_ = fin
        if "Normalised earnings" in out["methods"] and out.get("norm_eps") and out["norm_eps"] > 0:
            roe1_ = out["norm_eps"] * (1 + gt_) / bv_  # an abnormal year: fade from the normal return instead
            out["fade_from_normal"] = True
        out["fade"] = _ri_fade(bv_, roe1_, r_, g1_, gt_, st_)
        out["fade_upside"] = (out["fade"] / p - 1) * 100 if p else None
        out["fade_years"] = FADE_YEARS
    vals = list(out["methods"].values())
    if vals:
        out["fair"] = median(vals)
        out["low"], out["high"] = min(vals), max(vals)
        out["agree"] = (out["high"] - out["low"]) <= 0.5 * out["fair"]
        out["upside"] = (out["fair"] / p - 1) * 100 if p else None
    out["epv_gap"] = (out["epv"] / p - 1) * 100 if p and out.get("epv") else None
    # balance sheet at the last year end
    ear = v.get("ear")
    yr = _year_of(snap.get("period", {}).get("ear"))
    bv_y = (bv_hist or {}).get(yr) if yr else None
    if bv_y and bv_y > 0 and ear and 0 < ear <= 100:
        assets = bv_y / (ear / 100)
        out.update(assets=assets, liabilities=assets - bv_y, liab_pct=100 - ear, bs_year=yr, bv_year=bv_y)
    out.update(tde=v.get("tde"), cr=v.get("cr"), qr=v.get("qr"), cash=v.get("cps"))
    flags = []
    if not out["financial"]:
        if out.get("liab_pct") is not None and out["liab_pct"] > 70:
            flags.append(f"liabilities are {out['liab_pct']:.0f}% of assets")
        if v.get("tde") and v["tde"] > 200:
            flags.append(f"debt {v['tde'] / 100:.1f}x equity")
        if v.get("cr") is not None and v["cr"] < 1:
            flags.append(f"current ratio {v['cr']:.2f} (short-term bills exceed short-term assets)")
    if ttm is not None and ttm <= 0:
        flags.append("loss-making over the last 4 quarters" + (
            f"; 5-year average EPS {avg5:.2f} is also a loss: no earnings value at all" if avg5 is not None and avg5 <= 0 else ""))
    elif ttm and avg5 is not None and avg5 <= 0:
        flags.append(f"5-year average EPS is a loss ({avg5:.2f}): today's profit may not last")
        out["agree"] = False
    if out.get("boom") and ttm and ttm > 0:
        flags.append(f"profit jumped 3x or more in a year: a boom; ROE of {out['roe'] * 100:.0f}% is unlikely to last, "
                     "so treat the fair value as an upper bound")
        out["agree"] = False
    out["flags"] = flags
    return out


def lines(fv: dict) -> list[str]:
    """Plain sentences for cards and the AI dossier."""
    L = []
    if "right" in fv:                                # the tested method of its sector (rightprice.py) replaces this model
        from . import rightprice
        L += rightprice.lines(fv["right"])
        if not fv["right"].get("fair") and fv.get("nav") and (fv.get("eps_used") or 0) <= 0:
            L.append(f"The only anchor is book value Rs {fv['nav']:,.2f} a share; the price is {fv.get('pb', 0):.2f}x that")
    elif fv.get("fair"):
        meth = "; ".join(f"{k} Rs {x:,.2f}" for k, x in fv["methods"].items())
        L.append(f"Fair value Rs {fv['fair']:,.2f} ({fv['upside']:+.0f}% from Rs {fv['price']:,.2f}), "
                 + ("median of " if len(fv["methods"]) > 1 else "from ") + f"{meth}; "
                 + f"required return {fv['coe'] * 100:.2f}%"
                 + (f", growth {fv['g1'] * 100:.0f}% a year fading to {fv['g'] * 100:.0f}% over {STAGE_YEARS} years"
                    if fv.get("g1") else (f", growth used {fv['g'] * 100:.1f}%" if fv.get("g") is not None else ""))
                 + (f"; no-growth value Rs {fv['epv']:,.2f}" if fv.get("epv") and fv["epv"] < fv["fair"] * 0.98 else "")
                 + ("" if fv["agree"] else "; the methods disagree, so treat the range, not the point"))
        if fv.get("fade") is not None:
            L.append((f"Rs {fv['fair']:,.2f} assumes today's return on equity ({fv['roe1'] * 100:.0f}% next year) lasts"
                      if not fv.get("fade_from_normal") else f"Rs {fv['fair']:,.2f} rests on this year's unusual return")
                     + (". If competition pulls it down" if fv["roe1"] >= fv["coe"] else
                        ". If it rises (weak returns rarely last either)")
                     + f" to the {fv['coe'] * 100:.2f}% required return over {fv.get('fade_years', FADE_YEARS)} years, "
                     f"the value is Rs {fv['fade']:,.2f} ({fv['fade_upside']:+.0f}%)")
    elif fv.get("nav"):
        why = ("losses over the last 4 quarters" + (f" and over 5 years on average (EPS {fv['avg5']:.2f})"
                                                    if fv.get("avg5") is not None and fv["avg5"] <= 0 else "")
               if fv.get("eps_used") is not None and fv["eps_used"] <= 0 else "earnings could not be verified")
        L.append(f"No fair value from earnings or dividends ({why}). The only anchor is book value Rs {fv['nav']:,.2f} "
                 f"a share; the price is {fv.get('pb', 0):.2f}x that, and losses keep lowering it")
    if fv.get("fair") and fv.get("g_zero_why") and fv.get("g") == 0:
        L.append(f"Growth is set to zero because the company {fv['g_zero_why']} (this model grows a company only from "
                 "profit it keeps), so both values are no-growth figures, too low if its profit keeps rising with prices "
                 "or volumes"
                 + (f". If all profit is paid out and it rises {fv['g_price'] * 100:.0f}% a year with prices (about half "
                    f"of inflation), the value is Rs {fv['price_linked']:,.2f} (information, not tested)"
                    if fv.get("price_linked") else ""))
    oo = fv.get("oneoff")
    if oo and fv.get("ttm_reported") is not None:
        q = f"FY{oo['key'][2:4]} Q{oo['key'][-1]}"
        if not oo["latest"] and fv.get("eps_used") is not None:
            L.append(f"{q} EPS {oo['eps']:,.2f} was {oo['eps'] / oo['typical']:.1f}x the other recent quarters (possibly a "
                     f"one-off): counted at their typical {oo['typical']:,.2f}, trailing EPS is {fv['eps_used']:,.2f} and the "
                     f"fair value Rs {fv['fair']:,.2f}"
                     + (f"; if that quarter's level repeats (reported trailing EPS {fv['ttm_reported']:,.2f}) it is Rs "
                        f"{fv['fair_reported']:,.2f}" if fv.get("fair_reported") else ""))
        elif oo["latest"]:
            L.append(f"The latest quarter ({q}, EPS {oo['eps']:,.2f}) is {oo['eps'] / oo['typical']:.1f}x the three before "
                     "it: if it does not repeat, the fair value above is too high")
    if fv.get("assets") and not fv["financial"]:
        L.append(f"At the {fv['bs_year']} year end, per share: assets Rs {fv['assets']:,.2f}, liabilities Rs "
                 f"{fv['liabilities']:,.2f} ({fv['liab_pct']:.0f}% of assets), book value Rs {fv['bv_year']:,.2f}")
    return L
