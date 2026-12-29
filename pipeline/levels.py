"""Buy and sell levels and the setup check on every Research Lab card (blue chips, daily-scan stocks, on request).

Honest split, from the 2010-2026 tests:
  DIRECTION comes from what was tested to work on PSX: results (good / weak quarter vs a year ago), the daily
  scan section, the fair value gap, plus the AI view (being tested). Price patterns (breakouts, RSI, moving
  averages) had NO edge after costs, so technicals do NOT vote on direction.
  LEVELS come from the price chart: where buying is closest to support (buy zone), where the setup is broken
  (close below the risk line), and the next resistance levels (targets). These are not tested; they make the
  risk of a position visible before it is taken.

Price history from scstrade is not adjusted for dividends and bonus issues; levels use the last 120 sessions only.
"""
from __future__ import annotations

import numpy as np

SECTION = {"breakout": "Results breakout", "breakout_backed": "Results breakout at 1.2x book or less",
           "backed": "Asset-backed and improving", "volume": "Volume with good results",
           "warning": "Warning: volume after weak results"}


def _ema(x: np.ndarray, n: int) -> np.ndarray:
    a, out = 2 / (n + 1), np.empty_like(x)
    out[0] = x[0]
    for i in range(1, len(x)):
        out[i] = a * x[i] + (1 - a) * out[i - 1]
    return out


def _rsi(c: np.ndarray, n: int = 14) -> float | None:
    if len(c) <= n + 1:
        return None
    d = np.diff(c)
    up, dn = np.where(d > 0, d, 0.0), np.where(d < 0, -d, 0.0)
    au, ad = up[:n].mean(), dn[:n].mean()
    for i in range(n, len(d)):  # Wilder smoothing
        au, ad = (au * (n - 1) + up[i]) / n, (ad * (n - 1) + dn[i]) / n
    return 100.0 if ad == 0 else float(100 - 100 / (1 + au / ad))


def _macd(c: np.ndarray) -> str | None:
    if len(c) < 35:
        return None
    m = _ema(c, 12) - _ema(c, 26)
    return "Buy" if m[-1] > _ema(m, 9)[-1] else "Sell"


def weekly_closes(px: list[tuple]) -> list[float]:
    """Last close of each Monday-to-Friday week (ISO weeks; numpy's 'W' unit starts weeks on Thursday)."""
    from datetime import date
    wk = [date.fromisoformat(p[0][:10]).isocalendar()[:2] for p in px]
    return [px[i][2] for i in range(len(px)) if px[i][2] and (i == len(px) - 1 or wk[i + 1] != wk[i])]


def technicals(px: list[tuple]) -> dict:
    """SCS-style technicals computed from closing prices, for stocks SCS does not cover (it covers ~74).
    px rows: (date, open, close, volume[, high, low])."""
    c = np.array([p[2] for p in px if p[2]], dtype=float)
    if len(c) < 60:
        return {}
    weekly = np.array(weekly_closes(px), dtype=float)
    out = {"macddaily": _macd(c), "macdweekly": _macd(weekly), "rsidaily": _rsi(c),
           "sma50": float(c[-50:].mean()), "sma100": float(c[-100:].mean()) if len(c) >= 100 else None,
           "sma200": float(c[-200:].mean()) if len(c) >= 200 else None, "src": "computed from closing prices"}
    lv = swing_levels(px)
    out.update({"support1": lv.get("s1"), "support2": lv.get("s2"), "resistance1": lv.get("r1"),
                "resistance2": lv.get("r2")})
    return out


def swing_levels(px: list[tuple], price: float | None = None) -> dict:
    """Support = recent swing lows below the price, resistance = recent swing highs above it (5 to 120 sessions)."""
    px = [p for p in px if p[2]][-120:]
    if len(px) < 30:
        return {}
    hi = np.array([(p[4] if len(p) > 4 and p[4] else p[2]) for p in px], dtype=float)
    lo = np.array([(p[5] if len(p) > 5 and p[5] else p[2]) for p in px], dtype=float)
    p = price or px[-1][2]
    lows = sorted({round(float(lo[-n:].min()), 2) for n in (5, 10, 20, 60, 120) if len(lo) >= min(n, 30)}, reverse=True)
    highs = sorted({round(float(hi[-n:].max()), 2) for n in (5, 10, 20, 60, 120) if len(hi) >= min(n, 30)})
    sup = [x for x in lows if x < p * 0.995]
    res = [x for x in highs if x > p * 1.005]
    s1 = sup[0] if sup else None
    s2 = next((x for x in sup[1:] if s1 and x < s1 * 0.98), None)
    r1 = res[0] if res else None
    r2 = next((x for x in res[1:] if r1 and x > r1 * 1.02), None)
    return {"s1": s1, "s2": s2, "r1": r1, "r2": r2}


def atr_pct(px: list[tuple], n: int = 14) -> float | None:
    """Average true range of the last n sessions as % of the last close (px rows: date, open, close, vol, high, low)."""
    px = [p for p in px if p[2]][-(n + 1):]
    if len(px) < n + 1:
        return None
    trs = []
    for prev, p in zip(px, px[1:]):
        h = p[4] if len(p) > 4 and p[4] else p[2]
        lo = p[5] if len(p) > 5 and p[5] else p[2]
        trs.append(max(h - lo, abs(h - prev[2]), abs(lo - prev[2])))
    return float(np.mean(trs)) / px[-1][2] * 100


def setup(d: dict, call: dict | None, scan_item: dict | None, result: dict | None) -> dict:
    """The setup check: which tested signals point which way, plus the price levels."""
    from . import earnings
    v = d["snap"]["values"]
    price = v.get("price") or (d["px"][-1][2] if d.get("px") else None)
    # three independent families, one vote each, so the same evidence is never counted twice:
    # results (the scan section or the latest quarter), value (asset backing or fair value), and the AI view
    votes: list[tuple[int, str]] = []
    good = bool(result and result["cls"] in earnings.GOOD)
    bad = bool(result and result["cls"] in earnings.BAD)
    if scan_item and scan_item["kind"] == "warning":
        votes.append((-2, f"daily scan warning: heavy buying after weak results; {scan_item.get('tested', '')}"))
    elif scan_item:
        votes.append((1, f"daily scan: {SECTION.get(scan_item['kind'], scan_item['kind'])}; {scan_item.get('tested', 'tested')}"))
    elif good:
        votes.append((1, f"results improving: {result['label']}, {result['line']}"))
    elif bad:
        votes.append((-1, f"results weaker: {result['label']}, {result['line']}"))
    if scan_item and result and scan_item["kind"] != "warning":
        votes[-1] = (votes[-1][0], votes[-1][1] + f"; {result['label']}: {result['line']}")
    fv = d.get("fv") or {}
    pb, up, gap = fv.get("pb"), fv.get("upside"), fv.get("epv_gap")
    # VALUE votes only where the test was run (20 Nov 2026 audit: the P/B rule had been applied to large caps, and
    # the model's 30% fair value gap voted although the TESTED measure is the no-growth (EPV) gap):
    #   mid / small caps: P/B <= 1.2 with good results +5.1% vs similar over 3 months (4 of 5 years, 2022-26);
    #                     price 50%+ below the no-growth value +4.8% (every year 2022-26)
    #   large caps: neither was tested; the model fair value is shown, it does not vote
    # size tier from the price database; without it, a market cap of Rs 150bn+ counts as large (top-30 territory)
    large = d.get("tier") == "Large" or (d.get("tier") is None and (v.get("mktcap") or 0) >= 150)
    info = []
    if not large and pb is not None and 0 < pb <= 1.2 and good:
        votes.append((1, f"value: {pb:.2f}x book value with results improving (tested on mid and small caps: "
                         "+5.1% vs similar stocks over 3 months)"))
    elif not large and gap is not None and gap >= 50:
        votes.append((1, f"value: price {gap:.0f}% below its no-growth value Rs {fv['epv']:,.2f} (tested on mid and "
                         "small caps: +4.8% vs similar stocks over 3 months, every year 2022-26)"))
    elif fv.get("fair") and up is not None and (abs(up) >= 30 or abs(fv.get("fade_upside") or 0) >= 30):
        both = (f"Rs {fv['fair']:,.2f} ({up:+.0f}%) if returns stay, Rs {fv['fade']:,.2f} ({fv['fade_upside']:+.0f}%) "
                "if they fade" if fv.get("fade") is not None else f"Rs {fv['fair']:,.2f} ({up:+.0f}% from the price)")
        if (fv.get("right") or {}).get("fair"):
            both = f"Rs {fv['fair']:,.2f} ({up:+.0f}% from the price), right price to buy Rs {fv['right']['buy']:,.2f} or less"
        info.append(f"Model fair value {both}: "
                    + ("estimates, not tested signals, so they do not vote" if fv.get("fade") is not None
                       else "an estimate, not a tested signal, so it does not vote")
                    + (" (value rules were tested on mid and small caps only)" if large else ""))
    # chart: only the tested reads vote (confirms / cancels good results; stage 4 and springs warn)
    from .ta import verdicts
    good_now = good or bool(scan_item and scan_item["kind"] != "warning")
    votes += verdicts(d.get("chart") or {}, good_now)
    from .patterns import verdicts as pat_verdicts
    votes += pat_verdicts(d.get("patterns") or {}, bool((d.get("chart") or {}).get("stage2")))
    if call and call.get("view") in ("Outperform", "Underperform") and call.get("confidence", 0) >= 3:
        if call.get("votes"):   # only once its live record earned it (lab.ai_votes)
            votes.append((1 if call["view"] == "Outperform" else -1, f"AI view {call['view']} {call['confidence']}/5"))
        else:
            info.append(f"AI view {call['view']} {call['confidence']}/5: on trial, so it does not vote")
    score = sum(s for s, _ in votes)
    # BUY SIDE / SELL SIDE: results, value and the AI agree (or a tested warning plus one more against)
    label = ("BUY SIDE" if score >= 3 else "LEANING BUY" if score >= 1 else "SELL SIDE" if score <= -3
             else "LEANING SELL" if score <= -1 else "MIXED, WAIT")
    # one chart or pattern warning on its own (nothing from results, value or the AI) is a caution, not a sell:
    # those warnings are worth about -1% to -1.5% over a month, too little to turn a stock into a sell by themselves
    chart_only = all(t.startswith(("chart ", "stage 4", "recent Wyckoff", "pattern warning")) for s_, t in votes if s_ < 0)
    if score == -1 and chart_only and not any(s_ > 0 for s_, _ in votes):
        label = "MIXED, CAUTION"
        score_side = 0
    else:
        score_side = score
    lv = swing_levels(d.get("px") or [], price)
    out = {"score": score, "label": label, "votes": votes, "price": price, "info": info, **lv}
    # level quality (tested 2012-2026, research/levels/levels_test.py, zone fills held 20 sessions vs the market):
    #   a stock moving 7%+ a day: zone buys median -3.9% (worst group), the levels do not hold -> no zones
    #   target 1 closer than one normal day's move: hit 65% of the time but earned ~0% -> use the next target
    atrp = d["atr_pct"] if d.get("atr_pct") is not None else atr_pct(d.get("px") or [])
    out["atr_pct"] = atrp
    volatile = atrp is not None and atrp >= 7.0
    out["volatile"] = volatile
    cap_r = lv.get("r1")  # the nearest resistance still caps the buy zone, even when it is too close to be a target
    if price and atrp and lv.get("r1") and (lv["r1"] - price) < price * atrp / 100:
        near = lv["r1"]
        out["r1"], out["r2"] = lv.get("r2"), None
        lv = {**lv, "r1": out["r1"], "r2": None}
        out["info"].append(f"Resistance Rs {near:,.2f} is less than one normal day's move away (about {atrp:.1f}%): "
                           "no room, so the next level is the target (tested: targets that close hit often but "
                           "earned nothing)")
    if volatile:
        out["info"].append(f"Moves about {atrp:.1f}% a day: chart levels do not hold in stocks this volatile "
                           "(tested 2012-2026: zone buys median -3.9% vs the market over 20 sessions), so no zones")
    if price and lv.get("s1") and not volatile:
        s1 = lv["s1"]
        # the zone never reaches the first target (FFC 20 Nov 2026: zone to 579.99 with target 1 at 579.80)
        top = min(round(s1 * 1.03, 2), round(cap_r * 0.99, 2)) if cap_r else round(s1 * 1.03, 2)
        out["zone"] = (s1, max(top, s1))
        # the next support if it is close (within 8%); otherwise 5% under the first support, so the risk stays small
        risk = lv["s2"] if lv.get("s2") and lv["s2"] >= s1 * 0.92 else round(s1 * 0.95, 2)
        out["risk"] = risk
        if lv.get("r1") and price > risk:
            out["rr"] = (lv["r1"] - price) / (price - risk)
    # what the levels say right now
    if not price:
        out["now"] = ""
    elif scan_item and scan_item["kind"].startswith("breakout") and score >= 1:
        out["now"] = "Tested entry for a results breakout: the next session's open (that is how the result was measured)."
    elif out.get("zone") and price <= out["zone"][1]:
        out["in_zone_close"] = True
        out["now"] = (f"Price closed inside the buy zone (Rs {out['zone'][0]:,.2f} to {out['zone'][1]:,.2f}): wait for "
                      f"a fresh dip toward Rs {out['zone'][0]:,.2f} (tested: buying where it already closed did worse, "
                      "-0.8% vs -0.1% for a fresh dip, 20 sessions vs the market).")
    elif volatile:
        out["now"] = "Too volatile for chart levels: judge it on results and news, not on zones."
    elif out.get("zone"):
        above = (price / out["zone"][1] - 1) * 100
        out["now"] = ((f"Price is {above:.0f}% above the buy zone" if above >= 1 else "Price is just above the buy zone")
                      + ": closer to support means less to lose if the setup fails.")
    else:
        out["now"] = "No support level below the price in the last 120 sessions (at a new high)."
    if out.get("risk") and price and price < out["risk"]:
        out["now"] = f"Price is below the risk line Rs {out['risk']:,.2f}: the chart setup is broken."
    # sell side: the same levels read the other way round (where holders can lighten, where support breaks)
    out["side"] = "sell" if score_side <= -1 else "buy"
    if out["side"] == "sell" and price:
        if lv.get("r1") and not volatile:
            out["sell_zone"] = (round(lv["r1"] * 0.97, 2), lv["r1"])
        out["exit"] = lv.get("s1")
        out["now"] = ("Weak setup: " + (f"rallies toward Rs {out['sell_zone'][0]:,.2f} to {out['sell_zone'][1]:,.2f} are where "
                                         "holders can lighten" if out.get("sell_zone") else "too volatile for a sell zone" if volatile
                                         else "the price is at a high")
                      + (f"; a close below Rs {lv['s1']:,.2f} breaks support." if lv.get("s1") else "."))
    if fv.get("nav") and fv["nav"] > 0 and not large:  # the asset-zone method is for mid and small caps
        out["asset_zone"] = (round(0.8 * fv["nav"], 2), round(1.2 * fv["nav"], 2))
    if lv.get("s1") and lv.get("r1") and lv["r1"] < lv["s1"] * 1.03:
        out["info"].append(f"Support Rs {lv['s1']:,.2f} and resistance Rs {lv['r1']:,.2f} are less than 3% apart: "
                           "the levels leave little room either way")
    return out


def lines(su: dict) -> list[str]:
    """Plain lines for the card and the text message."""
    L = [su["now"]] if su.get("now") else []
    L += [("For: " if s > 0 else "Against: ") + t for s, t in su["votes"]]
    if not su["votes"]:
        L.append("No tested signal points either way today.")
    return L + list(su.get("info") or [])
