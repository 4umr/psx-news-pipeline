"""Self-test: every Research Lab formula against answers worked out by hand, plus live data checks.
Run before each Lab run (`python -m pipeline selftest`); if anything fails, the Lab sends nothing."""
from __future__ import annotations

import json

import math


def _close(a, b, tol=1e-3) -> bool:
    return a is not None and b is not None and math.isclose(a, b, rel_tol=tol, abs_tol=tol)


def formulas() -> list[str]:
    """Returns the failures (empty = all correct)."""
    from . import checks, fairvalue, underdog
    bad = []

    def ok(name, cond):
        if not cond:
            bad.append(name)

    # fair value: price 100, book 50, trailing EPS 10 -> ROE 20%; payout 50% -> natural growth 10% -> capped at 8%
    # next year's EPS 10.8 -> ROE1 21.6%; RI = 50 x (0.216 - 0.08) / (0.17 - 0.08) = 75.56; no DDM (growth capped)
    snap = {"sector": "CEMENT", "values": {"price": 100.0, "bv": 50.0, "ear": 40.0, "pr": 50.0, "d": 6.0},
            "period": {"ear": "to 2026 4Q", "bv": "to 2027 1Q"}}
    f = fairvalue.compute(snap, 0.17, 10.0, {"2026": 48.0})
    ok("no-growth value = 10 / 0.17 = 58.82 (shown, not averaged)", _close(f["epv"], 58.8235) and "Earnings power" not in f["methods"])
    ok("RI = 50 x (0.216 - 0.08) / 0.09 = 75.56", _close(f["methods"]["Residual income"], 75.5556))
    ok("no DDM when natural growth (10%) is above the cap", "Dividend discount" not in f["methods"])
    ok("fair = 75.56, gap -24.4%", _close(f["fair"], 75.5556) and _close(f["upside"], -24.4444))
    ok("assets = 48 / 0.40 = 120", _close(f["assets"], 120.0))
    ok("liabilities = 120 - 48 = 72", _close(f["liabilities"], 72.0))
    ok("liabilities % = 60", _close(f["liab_pct"], 60.0))
    ok("growth = 8%", _close(f["g"], 0.08))
    # second view, returns fade: book 100, ROE 30% fading to the 20% required return over 2 years, no growth:
    # year 1 (30% - 20%) x 100 / 1.2 = 8.333; year 2 ROE 25%: 5 / 1.44 = 3.472; value 111.81
    ok("fade, 2 years: 111.81", _close(fairvalue._ri_fade(100.0, 0.30, 0.20, 0.0, 0.0, False, 2), 111.8056))
    # with 10% book growth: year 2 excess return is on a book of 110: 5.5 / 1.44 = 3.819 -> 112.15
    ok("fade with growth: 112.15", _close(fairvalue._ri_fade(100.0, 0.30, 0.20, 0.10, 0.10, False, 2), 112.1528))
    ok("ROE equal to the required return: worth its book", _close(fairvalue._ri_fade(100.0, 0.2, 0.2, 0.08, 0.08, False), 100.0))
    ok("high return: the fade view is below the steady view and above book", 50 < f["fade"] < f["fair"])
    lo = fairvalue.compute({**snap, "values": {**snap["values"], "pr": 50.0}}, 0.17, 5.0, {})  # ROE 10% < 17%
    ok("low return: the fade view is above the steady view and below book", lo["fair"] < lo["fade"] < 50)
    # payout 70%: natural growth 6% (not capped) -> E1 10.6, ROE1 21.2%; RI = 50 x 0.152 / 0.11 = 69.09;
    # DDM = 10.6 x 0.7 / 0.11 = 67.45; fair = median = 68.27
    fd = fairvalue.compute({**snap, "values": {**snap["values"], "pr": 70.0}}, 0.17, 10.0, {})
    ok("DDM 67.45 and RI 69.09 -> fair 68.27", _close(fd["methods"].get("Dividend discount"), 67.4545)
       and _close(fd["methods"]["Residual income"], 69.0909) and _close(fd["fair"], 68.2727))
    f2 = fairvalue.compute({**snap, "values": {**snap["values"], "pr": 20.0}}, 0.17, 10.0, {})
    ok("no DDM when payout < 40%", "Dividend discount" not in f2["methods"])
    # ROE 10% below the 17% required: growth 5% LOWERS value: RI = 50 x (0.105 - 0.05) / 0.12 = 22.92,
    # DDM = 5.25 x 0.5 / 0.12 = 21.88, fair 22.40, under the no-growth 29.41
    fl = fairvalue.compute(snap, 0.17, 5.0, {})
    ok("growth below the required return lowers value (22.40 < 29.41)", _close(fl["fair"], 22.3958) and fl["fair"] < fl["epv"])
    f3 = fairvalue.compute(snap, 0.17, -2.0, {})
    ok("loss-maker: no fair value", f3.get("fair") is None)
    ok("cost of equity = 12 + 5 = 17%", _close(fairvalue.coe({}, 12.0), 0.17))
    ok("risk-free = 10-year PIB yield", fairvalue.risk_free({"policy_rate": 12.0, "pib": {"yields": {"10-Y": 12.85}}}) == 12.85)
    ok("risk-free = policy rate without PIB", fairvalue.risk_free({"policy_rate": 11.0}) == 11.0)
    # normalised earnings: a loss now with a 5-year average of 3 -> 3 / 0.17 = 17.65 is the only method
    ann = {"2022": 3.0, "2023": 3.0, "2024": 3.0, "2025": 3.0, "2026": 3.0}
    f4 = fairvalue.compute({**snap, "eps_annual": ann}, 0.17, -2.0, {})
    ok("loss now, 5-year average 3: fair = 17.65", _close(f4.get("fair"), 17.647))
    try:
        fairvalue.lines(f4)
        fairvalue.lines(f)
        ok("the fair value sentences are written", True)
    except Exception as e:  # noqa: BLE001
        ok(f"the fair value sentences are written ({e})", False)
    # a spike: trailing 30 vs average 10 -> normalised 58.82 joins RI 50 x (0.648 - 0.08) / 0.09 = 315.56 -> 187.19
    f5 = fairvalue.compute({**snap, "eps_annual": {k: 10.0 for k in ann}}, 0.17, 30.0, {})
    ok("spike year: median(315.56, 58.82) = 187.19", _close(f5.get("fair"), 187.19))
    f6 = fairvalue.compute({**snap, "eps_annual": {k: 9.0 for k in ann}}, 0.17, 10.0, {"2026": 48.0})
    ok("normal year: normalised not used", "Normalised earnings" not in f6["methods"] and _close(f6["fair"], 75.5556))
    # normalised by ROE: 3 years of EPS 5 on book 50 -> 10% ROE; now 20% (2x) -> normal EPS 0.10 x 50 = 5 -> 29.41
    bvh = {"2022": 50.0, "2023": 50.0, "2024": 50.0}
    f9 = fairvalue.compute({**snap, "eps_annual": {"2022": 5.0, "2023": 5.0, "2024": 5.0}}, 0.17, 10.0, bvh)
    ok("normalised by ROE = 29.41", _close(f9["methods"].get("Normalised earnings"), 29.4118))
    # grown, not abnormal: EPS 4 -> 10 while book grew 20 -> 50 (ROE 20% throughout): no normalisation
    f10 = fairvalue.compute({**snap, "eps_annual": {"2022": 4.0, "2023": 6.0, "2024": 8.0}},
                            0.17, 10.0, {"2022": 20.0, "2023": 30.0, "2024": 40.0})
    ok("a company that grew is not normalised down", "Normalised earnings" not in f10["methods"])
    # 5-year ROE a loss, profit now: book 50 joins RI 75.56 -> 62.78
    f11 = fairvalue.compute({**snap, "eps_annual": {"2022": -1.0, "2023": -1.0, "2024": -1.0}}, 0.17, 10.0, bvh)
    ok("boom year of a loss-maker: book value anchor, fair 62.78", _close(f11["fair"], 62.7778))
    f8 = fairvalue.compute({**snap, "values": {**snap["values"], "pr": None, "d": None}}, 0.17, 10.0, {})
    ok("unknown payout: no growth, RI = no-growth value", list(f8["methods"]) == ["Residual income"]
       and _close(f8["fair"], 58.8235))
    f7 = fairvalue.compute({**snap, "eps_annual": {k: -1.0 for k in ann}}, 0.17, -2.0, {})
    ok("losses now and on average: no fair value", f7.get("fair") is None)
    # growth stage, worked by hand: book 100, ROE 30%, required 17%, growth 20% fading to 8% over 5 years
    # residual income 13.00, 15.60, 18.35, 21.13, 23.84 discounted = 56.11; terminal 292.43 discounted = 133.38
    ok("two-stage residual income = 289.49", _close(fairvalue._ri_two_stage(100, 0.30, 0.17, 0.20, 0.08), 289.4932))
    ok("two-stage with no extra growth = one-stage 75.56", _close(fairvalue._ri_two_stage(50, 0.216, 0.17, 0.08, 0.08), 75.5556))
    h1 = fairvalue.history({"2020": 1, "2021": 1.2, "2022": 1.5, "2023": 1.8, "2024": 2.2, "2025": 2.6}, {})
    ok("steady growth 1 -> 2.6 in 5 years = 21.06% a year", _close(h1["cagr"], 0.21058))
    h2 = fairvalue.history({"2020": 10, "2021": 12, "2022": 14, "2023": 2, "2024": 2.4, "2025": 2.8},
                           {"2022": 100, "2023": 15})
    ok("unadjusted split detected (EPS and book fell together)", h2["split"] and h2["cagr"] is None)
    h3 = fairvalue.history({"2020": 1, "2021": 1.2, "2022": 5, "2023": 6, "2024": 7, "2025": 8}, {})
    ok("boom detected (profit up 4x in a year)", h3["boom"] and h3["cagr"] is None)
    # a steady grower qualifies: book 50, EPS 10 (ROE 20%), payout 20% (fundable growth 16%), shown 21% -> 16%
    fg = fairvalue.compute({**snap, "values": {**snap["values"], "pr": 20.0},
                            "eps_annual": {"2020": 3.8, "2021": 4.6, "2022": 5.6, "2023": 6.8, "2024": 8.2, "2025": 10.0}},
                           0.17, 10.0, {})
    ok("growth stage used: 16% fading to 8%", _close(fg.get("g1"), 0.16) and _close(fg["g"], 0.08)
       and _close(fg["fair"], fairvalue._ri_two_stage(50, 11.6 / 50, 0.17, 0.16, 0.08)))
    # quarters must be consecutive
    ok("consecutive quarters", checks.last4({"2025 Q4": 1, "2026 Q1": 1, "2026 Q2": 1, "2026 Q3": 1})[1])
    ok("gap in quarters detected", not checks.last4({"2025 Q3": 1, "2026 Q1": 1, "2026 Q2": 1, "2026 Q3": 1})[1])
    # underdog levels: closes 1..1000; floor = 10th percentile of closes 250..999 = 250 + 0.1 x 749 = 324.9
    lv = underdog.levels([float(x) for x in range(1, 1001)], 400.0)
    ok("history floor = 324.9", _close(lv["hf"], 324.9))
    ok("zone = 324.9 to 420", _close(lv["zone_low"], 324.9) and _close(lv["zone_high"], 420.0))
    ok("break = 324.9 x 0.9 = 292.41", _close(lv["brk"], 292.41))
    ok("price 1000 is 138.1% above the zone", _close(lv["vs_zone"], 138.095))
    ok("price / book = 2.5", _close(lv["pb"], 2.5))
    # season: Feb returns +10% (2020) and +20% (2021) -> average 15%, up 2 of 2
    ss = underdog.season({"2020-01": 100, "2020-02": 110, "2021-01": 100, "2021-02": 120})
    ok("season Feb average +15%", _close(ss[2]["avg"], 15.0) and ss[2]["up"] == 2 and ss[2]["n"] == 2)
    # ignition: today 40 vs 60-day average 10 -> 4x, up 5% -> on
    ig = underdog.ignition([10.0] * 60 + [40.0], 0.05)
    ok("ignition 4x and on", _close(ig["x"], 4.0) and ig["on"])
    ok("no ignition when price falls", not underdog.ignition([10.0] * 60 + [40.0], -0.01)["on"])
    tr = underdog.trap({"2025": 10.0, "2026": 8.0}, {"2026 Q1": -0.5, "2026 Q2": -0.2, "2026 Q3": 0.1, "2026 Q4": -0.4}, 250.0)
    ok("trap flags: book -20%, losses, debt 2.5x", len(tr) == 3 and "20%" in tr[0])
    return bad


def scoring() -> list[str]:
    """Scoring of a call: entry next session's open, exit close after h sessions, minus the KSE-100."""
    from . import lab
    px = [(f"2026-01-{d:02d}", 100.0 + d, 100.0 + d, 0) for d in range(1, 31)]
    idx = {p[0]: 1000.0 for p in px}
    st = {"calls": [{"id": "x", "sym": "T", "date": "2026-01-01", "view": "Outperform"}]}
    lab.score(st, idx, {"T": px}, {})  # explicit: no real index opens (a run may have loaded them)
    c = st["calls"][0]
    # entry = open of 01-02 = 102; after 5 sessions close of 01-06 = 106 -> +3.92%; index flat
    bad = []
    if not _close(c.get("r5"), round((106 / 102 - 1) * 100, 2), 1e-2):
        bad.append(f"5-session score {c.get('r5')} (expected 3.92)")
    if not _close(c.get("r20"), round((121 / 102 - 1) * 100, 2), 1e-2):
        bad.append(f"20-session score {c.get('r20')} (expected 18.63)")
    # the index leg starts at the index OPEN of the entry day too: it opened at 1010 on 01-02 and closed at 1020 on
    # 01-06 -> market +0.99%; stock +3.92% -> relative +2.93% (the old way, from the 01-01 close of 1000: +1.92%)
    idx2 = {**idx, **{f"2026-01-{d:02d}": 1020.0 for d in range(2, 31)}}
    st2 = {"calls": [{"id": "y", "sym": "T", "date": "2026-01-01", "view": "Outperform"}]}
    lab.score(st2, idx2, {"T": px}, {"2026-01-02": 1010.0})
    if not _close(st2["calls"][0].get("r5"), round((106 / 102 - 1) * 100 - (1020 / 1010 - 1) * 100, 2), 1e-2):
        bad.append(f"5-session score with the index open {st2['calls'][0].get('r5')} (expected 2.93)")
    return bad


def levels_tests() -> list[str]:
    """Technicals, buy / sell levels, the setup vote, the split adjustment and result wording, by hand."""
    from . import earnings, lab, levels
    bad = []

    def ok(name, cond):
        if not cond:
            bad.append(name)

    import numpy as np
    ok("RSI of a rising series = 100", _close(levels._rsi(np.arange(1, 40, dtype=float)), 100.0))
    ok("RSI of a falling series = 0", _close(levels._rsi(np.arange(40, 1, -1, dtype=float)), 0.0))
    # 10 ups and 4 downs of 1, then a flat day: average gain 10/14, loss 4/14 -> RS 2.5 -> RSI 71.43
    c = np.cumsum([100.0] + [1.0] * 10 + [-1.0] * 4 + [0.0])
    ok("RSI 71.43 worked by hand", _close(levels._rsi(c), 71.4286))
    # weeks run Monday to Friday: 2-6 Nov (last close Friday) and 9-11 Nov (last close Wednesday)
    days = ["2026-11-02", "2026-11-03", "2026-11-04", "2026-11-05", "2026-11-06", "2026-11-09", "2026-11-10", "2026-11-11"]
    wc = levels.weekly_closes([(d, 0, float(i + 1), 0) for i, d in enumerate(days)])
    ok("weekly closes = Friday 6 Nov and Wednesday 11 Nov", wc == [5.0, 8.0])
    # 30 sessions with range 90-110, then 10 sessions 98-104, price 100
    px = [(f"2026-01-{i:02d}", 100.0, 100.0, 0, 110.0, 90.0) for i in range(1, 31)] +          [(f"2026-02-{i:02d}", 100.0, 100.0, 0, 104.0, 98.0) for i in range(1, 11)]
    lv = levels.swing_levels(px, 100.0)
    ok("supports 98 / 90, resistances 104 / 110", (lv["s1"], lv["s2"], lv["r1"], lv["r2"]) == (98.0, 90.0, 104.0, 110.0))
    d = {"snap": {"values": {"price": 100.0}}, "px": px, "atr_pct": 2.0,
         "fv": {"pb": 0.8, "fair": 150.0, "upside": 50.0, "nav": 125.0}}
    good = {"cls": "big_up", "label": "1Q27", "line": "x"}
    trial = levels.setup(d, {"view": "Outperform", "confidence": 4}, {"kind": "backed", "tested": "t"}, good)
    ok("an AI view on trial does not vote, it is shown as information", trial["score"] == 2 and any("does not vote" in x for x in trial["info"]))
    su = levels.setup(d, {"view": "Outperform", "confidence": 4, "votes": True}, {"kind": "backed", "tested": "t"}, good)
    ok("setup: results + value + AI = BUY SIDE (+3)", su["score"] == 3 and su["label"] == "BUY SIDE")
    # the next support 90 is more than 8% under 98, so the risk line is 98 x 0.95 = 93.10; reward to risk (104-100)/(100-93.1)
    ok("risk line 93.10, buy zone 98 to 100.94", _close(su["risk"], 93.1) and _close(su["zone"][1], 100.94))
    ok("reward to risk 0.58", _close(su["rr"], 4 / 6.9))
    d2 = {"snap": {"values": {"price": 100.0}}, "px": px, "atr_pct": 2.0, "fv": {"fair": 60.0, "upside": -40.0}}
    su2 = levels.setup(d2, None, {"kind": "warning", "tested": "t"}, {"cls": "big_down", "label": "1Q27", "line": "x"})
    ok("setup: warning -2; the model fair value (40% above) does not vote = LEANING SELL",
       su2["score"] == -2 and su2["side"] == "sell" and any("does not vote" in x for x in su2["info"]))
    # value votes only where tested: a large cap at 0.8x book with good results gets no value vote
    d3 = {"snap": {"values": {"price": 100.0}}, "px": px, "atr_pct": 2.0, "tier": "Large",
          "fv": {"pb": 0.8, "fair": 150.0, "upside": 50.0}}
    su3 = levels.setup(d3, None, None, good)
    ok("large cap: results vote only (value rules were tested on mid and small caps)", su3["score"] == 1)
    d4 = {"snap": {"values": {"price": 100.0}}, "px": px, "tier": "Small", "fv": {"pb": 2.0, "epv": 160.0, "epv_gap": 60.0}}
    ok("small cap 60% below its no-growth value: tested value vote", levels.setup(d4, None, None, None)["score"] == 1)
    # the buy zone stops below the first target (support 98, resistance 99.5 -> zone top 98.5, not 100.94)
    px5 = px[:-1] + [("2026-02-11", 98.6, 98.6, 0, 99.5, 98.0)]
    su5 = levels.setup({"snap": {"values": {"price": 98.6}}, "px": px5, "atr_pct": 0.5, "fv": {}}, None, None, None)
    ok("buy zone below target 1", su5.get("r1") is None or su5["zone"][1] < su5["r1"])
    # level quality rules (research/levels, 11 Dec 2026)
    ok("ATR of the fixture: last 14 sessions = 10 calm (6) and 4 wide (20) -> 10%", _close(levels.atr_pct(px), 10.0))
    suv = levels.setup({**d, "atr_pct": 8.0}, None, None, None)
    ok("moves 8% a day: too volatile, no buy zone", suv.get("volatile") and not suv.get("zone")
       and "Too volatile" in suv["now"])
    sun = levels.setup({**d, "atr_pct": 5.0}, None, None, None)
    ok("target 104 is 4% away with 5% daily moves: no room, target becomes 110",
       sun.get("r1") == 110.0 and any("no room" in x for x in sun["info"]))
    ok("the skipped resistance 104 still caps the buy zone (top 102.96 = 104 x 0.99, not 98 x 1.03 = 100.94 -> 100.94)",
       _close(sun["zone"][1], min(98 * 1.03, 104 * 0.99)))
    sui = levels.setup({**d, "atr_pct": 2.0, "snap": {"values": {"price": 99.0}}}, None, None, None)
    ok("closed inside the zone: wait for a fresh dip", sui.get("in_zone_close") and "fresh dip" in sui["now"])
    from . import checks as _ck, earnings as _ea
    ok("EPS with notes: '12.23 Restated' 12.23, '(0.45)' -0.45, 'B-53.87 D- 31.07' -53.87, '-0..11' -0.11",
       _ea._num("12.23 Restated") == 12.23 and _ea._num("(0.45)") == -0.45 and _ea._num("B-53.87 D- 31.07") == -53.87
       and _ea._num("-0..11") == -0.11)
    ok("sign changes are words, not percentages", _ea.change_word(-0.24, 0.02) == " (turned to a loss)"
       and _ea.change_word(0.44, -0.24) == " (back to profit)" and _ea.change_word(19.72, 17.24) == " (+14%)")
    ok("pre-split EPS is not used next to post-split EPS", _ck.pick_quarter(14.63, 73.17) == 14.63
       and _ck.pick_quarter(16.63, 17.24) == 17.24)
    oo = _ck.oneoff([("2026 Q2", 8.07), ("2026 Q3", 9.82), ("2026 Q4", 29.55), ("2027 Q1", 13.6)])
    ok("one-off quarter: OGDC FY26 Q4", oo and oo["key"] == "2026 Q4" and not oo["latest"] and _close(oo["typical"], 9.82))
    ok("no one-off in a steady year", _ck.oneoff([("a", 15.14), ("b", 13.62), ("c", 15.43), ("d", 19.72)]) is None)
    seas = {"2025 Q1": 1.0, "2025 Q2": 6.0, "2025 Q3": 1.2, "2025 Q4": 0.9}
    ok("a quarter that is big every year is seasonal, not a one-off",
       _ck.oneoff([("2026 Q1", 1.1), ("2026 Q2", 6.5), ("2026 Q3", 1.3), ("2026 Q4", 1.0)], seas) is None)
    # a 10-for-1 split: 100 -> opens at 10; earlier prices become 10, volume x10
    adj = lab.adjust_jumps([("2026-01-01", 100.0, 100.0, 1000, 101.0, 99.0), ("2026-01-02", 100.0, 100.0, 1000, 101.0, 99.0),
                            ("2026-01-05", 10.0, 10.2, 10000, 10.5, 9.9)])
    ok("split adjustment", _close(adj[0][2], 10.0) and _close(adj[1][4], 10.1) and _close(adj[0][3], 10000))
    ok("a normal 10% day is not adjusted", lab.adjust_jumps([("a", 100.0, 100.0, 1, 0, 0), ("b", 100.0, 110.0, 1, 0, 0)])[0][2] == 100.0)
    ok("an ex-dividend limit-down day is not adjusted (reference price)",
       lab.adjust_jumps([("a", 607.1, 607.1, 1, 0, 0), ("b", 551.0, 530.72, 1, 0, 0)], {"b": 587.1})[0][2] == 607.1)
    long_text = "\n\n".join(f"<b>Stock {i}</b>\n" + "line " * 300 for i in range(12))
    parts = lab.chunks(long_text)
    ok("long Lab message split under Telegram's 4096 limit, nothing lost",
       all(len(x) <= 4096 for x in parts) and len(parts) > 1 and sum(x.count("<b>Stock") for x in parts) == 12)
    rec = lab.scan_record({"calls_scan": [{"date": "2026-11-12", "kind": "backed", "r5": 2.0},
                                          {"date": "2026-11-12", "kind": "backed", "r5": -1.0},
                                          {"date": "2026-11-12", "kind": "warning", "r5": -3.0}]})
    ok("scan record: asset-backed 2, average +0.5%, 50% right; warnings 1, 100% right",
       "asset-backed 2, average +0.5% vs KSE-100, 50% right" in rec and "warnings 1, average -3.0% vs KSE-100, 100% right" in rec)
    from datetime import datetime as _dt
    from datetime import timedelta as _td
    from datetime import timezone as _tz
    from unittest import mock as _mock

    from .sources import scs as _scs
    v20 = [{"company_code": f"S{i}", "CurrentPrice": 101.0, "LDCP": 100.0} for i in range(20)]
    # the check depends on the clock (before 16:00 on a weekday it is never today's): pin the time, so the test
    # gives the same answer whenever it runs (23 Nov 2026: it failed during market hours and would have stopped
    # every on-request Lab run before 16:00)
    _pkt = _tz(_td(hours=5))
    with _mock.patch("pipeline.common.now_pkt", return_value=_dt(2026, 11, 20, 18, 0, tzinfo=_pkt)):
        ok("all-stock table still yesterday's (shows the previous close) -> not today",
           _scs.activity_is_today([{"company_code": f"S{i}", "trading_close": 100.0} for i in range(20)], v20) is False)
        ok("all-stock table updated after the close -> today",
           _scs.activity_is_today([{"company_code": f"S{i}", "trading_close": 101.0} for i in range(20)], v20) is True)
        ok("too few moving stocks to tell -> unknown", _scs.activity_is_today([], v20[:5]) is None)
    with _mock.patch("pipeline.common.now_pkt", return_value=_dt(2026, 11, 20, 9, 17, tzinfo=_pkt)):
        ok("before 16:00 on a weekday the end-of-day table is never today's (20 Nov 09:17 case)",
           _scs.activity_is_today([{"company_code": f"S{i}", "trading_close": 101.0} for i in range(20)], v20) is False)
    from . import levelwatch as lw
    buy = {"side": "buy", "zone": (98.0, 100.94), "risk": 93.1, "r1": 104.0, "r2": 110.0}
    ok("level alert: inside the buy zone at 100", [e for e, _ in lw.events(buy, 100.0)] == ["in_zone"])
    ok("level alert: above the zone, below target: nothing at 102", lw.events(buy, 102.0) == [])
    ok("level alert: target 1 at 104.5", [e for e, _ in lw.events(buy, 104.5)] == ["target1"])
    ok("level alert: target 2 at 111", [e for e, _ in lw.events(buy, 111.0)] == ["target2"])
    ok("level alert: setup failed at 93", [e for e, _ in lw.events(buy, 93.0)] == ["failed"])
    sell = {"side": "sell", "sell_zone": (5.63, 5.80), "exit": 4.86}
    ok("level alert: sell zone at 5.70", [e for e, _ in lw.events(sell, 5.70)] == ["sell_zone"])
    ok("level alert: support broke at 4.80", [e for e, _ in lw.events(sell, 4.80)] == ["broke"])
    ok("level alert: closed inside the zone -> no repeat next morning",
       lw.fresh_events({**buy, "close": 99.5}, 100.0) == [])
    ok("level alert: closed above the zone, falls into it -> in_zone",
       [e for e, _ in lw.fresh_events({**buy, "close": 102.0}, 100.0)] == ["in_zone"])
    ok("level alert: closed inside the zone, reaches target 1 -> target1 only",
       [e for e, _ in lw.fresh_events({**buy, "close": 99.5}, 104.5)] == ["target1"])
    v = [{"company_code": f"S{i}", "CurrentPrice": 101.0, "LDCP": 100.0} for i in range(20)]
    ok("PSX screener live when it shows the live index prices",
       lw.screener_live(v, {f"S{i}": (101.0, 1.0) for i in range(20)}) is True
       and lw.screener_live(v, {f"S{i}": (100.0, 0.0) for i in range(20)}) is False)
    from . import ta
    strong = {"stage2": True, "rs_rank": 0.9, "sma200": 90.0, "price": 100.0, "events": []}
    weak = {"stage2": False, "rs_rank": 0.3, "sma200": 110.0, "price": 100.0, "events": []}
    ok("chart confirms good results (stage 2 / strong RS): +1", [v for v, _ in ta.verdicts(strong, True)] == [1])
    ok("chart cancels good results (weak RS, below 200-day): -1", [v for v, _ in ta.verdicts(weak, True)] == [-1])
    ok("chart alone does not vote without good results", ta.verdicts(strong, False) == [])
    ok("stage 4 and a spring are warnings", [v for v, _ in ta.verdicts({**weak, "stage4": True,
                                              "events": ["Wyckoff spring (x) on 01 Jan"]}, False)] == [-1, -1])
    # a clean uptrend read from prices: 300 sessions rising 0.3% a day -> stage 2 needs RS; with rank 0.9 it is stage 2
    import datetime as _dt
    days = [(_dt.date(2025, 1, 1) + _dt.timedelta(days=i)).isoformat() for i in range(300)]
    pxs = [(d, 100 * 1.003 ** i, 100 * 1.003 ** i, 100000, 100 * 1.003 ** i * 1.01, 100 * 1.003 ** i * 0.99) for i, d in enumerate(days)]
    rd = ta.read(pxs, {d: 1000.0 for d in days}, 0.9)
    ok("steady uptrend with strong RS reads as stage 2", rd.get("stage2") is True and rd.get("stage4") is False)
    from . import patterns as pt
    import numpy as _np
    base_ = [100 * (1 + 0.002 * ((-1) ** i)) for i in range(150)]
    leg = (list(_np.linspace(100, 80, 20)) + list(_np.linspace(80, 90, 10)) + list(_np.linspace(90, 80.5, 10))
           + list(_np.linspace(80.5, 95, 15)))
    cc = _np.array(base_ + leg)
    evs = pt.events(cc, cc * 1.003, cc * 0.997, _np.full(len(cc), 1e5))
    ok("double bottom 80 / 80.5 with a peak at 90 completes on the close above 90",
       any(n == "pt_double_bottom" and cc[i] > 90 >= cc[i - 1] for i, n in evs))
    ok("pattern warnings vote once: head and shoulders top",
       [v for v, _ in pt.verdicts({"recent": [("2026-11-10", "pt_hs_top"), ("2026-11-11", "pt_bull_div")]}, True)] == [-1])
    ok("bull flag inside stage 2 is not a warning", pt.verdicts({"recent": [("d", "pt_bull_flag")]}, True) == [])
    ok("bull flag outside stage 2 is a warning", [v for v, _ in pt.verdicts({"recent": [("d", "pt_bull_flag")]}, False)] == [-1])
    hh = pt.hurst(_np.cumprod(1 + _np.random.default_rng(1).normal(0, 0.01, 400)) * 100)
    ok("Hurst of a random walk is near 0.5", hh is not None and 0.35 < hh < 0.65)
    vp = pt.volume_profile(_np.array([10.0] * 60 + [12.0] * 60), _np.array([1e6] * 60 + [1e5] * 60))
    ok("volume profile: most value traded at 10", abs(vp["poc"] - 10.0) < 0.1)
    from . import levels as _lv
    dz = {"snap": {"values": {"price": 100.0}}, "px": [(f"2026-01-{i:02d}", 100.0, 100.0, 0, 104.0, 98.0) for i in range(1, 31)] * 2,
          "fv": {}, "patterns": {"recent": [("2026-01-30", "pt_hs_top")]}, "chart": {}}
    sz = _lv.setup(dz, None, None, None)
    ok("one chart-only warning reads as MIXED, CAUTION with buy-side levels", sz["label"] == "MIXED, CAUTION" and sz["side"] == "buy")
    from . import watchers as _w
    ok("results filing sent at once", bool(_w.RESULTS_FILING.search("Financial Results for the Quarter Ended 30 Sep 2026")))
    ok("report transmission waits for the batch", not _w.RESULTS_FILING.search("Transmission of Quarterly Report for the Period"))
    from . import analysis as _an
    _keep, _keep_av = _an._model, _an._AVAILABLE
    _an._model, _an._AVAILABLE = "main-model", []          # no live model list: the configured backup is used
    _cf = {"ai": {"fallback_model": "lite"}}
    ok("news tries the main model first, research the other one",
       _an.models_for(_cf) == ["main-model", "lite"] and _an.models_for(_cf, True) == ["lite", "main-model"])
    _an._AVAILABLE = ["gemini-3-flash", "gemini-flash-lite-latest", "gemini-2.0-flash-lite", "gemini-2.0-flash", "main-model",
                      "text-embedding"]
    ok("backup the key cannot use is replaced by available models (stable alias first)",
       _an._backups({"ai": {"fallback_model": "gemini-2.5-flash-lite"}}, "main-model")[:2]
       == ["gemini-flash-lite-latest", "gemini-2.0-flash-lite"])
    _keep_dead = set(_an._DEAD)
    _an._DEAD.add("gemini-flash-lite-latest")
    ok("a model that answered 404 is skipped", "gemini-flash-lite-latest" not in _an.models_for({"ai": {}}, True))
    _an._DEAD.clear()
    _an._DEAD.update(_keep_dead)
    _an._model, _an._AVAILABLE = _keep, _keep_av
    from . import analogs as _ag
    sz = _ag.size(100.0, 95.0, "up")
    ok("position size: 5% to the fails-below line -> 1% risk = 20% capped at 10%, risking 0.5%",
       abs(sz["pct"] - 10.0) < 1e-6 and abs(sz["risk_pct"] - 0.5) < 1e-6)
    sz2 = _ag.size(100.0, 80.0, "up")
    ok("position size: 20% to the line -> 5% of the portfolio, risking 1%", abs(sz2["pct"] - 5.0) < 1e-6 and abs(sz2["risk_pct"] - 1.0) < 1e-6)
    ok("no size on the sell side", _ag.size(100.0, 95.0, "up", "sell") == {})
    pf = _ag.profile("big_up", {"stage2": True, "rs_rank": 0.9}, 0.9, "Mid", "up")
    ok("profile buckets", pf == {"res": "G", "chart": "S2", "rs": "H", "pb": "V", "tier": "M", "regime": "up"})
    lk = _ag.lookup(pf)
    ok("similar past cases found with at least 40 cases", lk is not None and lk["n"] >= 40 and lk["matched"])
    ok("regime from index history", _ag.regime({f"d{i:04d}": 100 + i * 0.1 for i in range(300)})["name"] == "up")
    ln = earnings.eps_line({"annual": True, "eps": 10.0, "eps_ly": 8.0, "eps_q": 3.0, "eps_q_ly": 1.0, "yoy_q": 2.0, "yoy": 0.25})
    ok("annual result line shows the fourth quarter first", ln == "fourth-quarter EPS 3.00 vs 1.00 a year ago (+200%); full year 10.00 vs 8.00")
    return bad


def portfolio_tests() -> list[str]:
    """Portfolio review formulas against hand-worked numbers (pipeline/pf)."""
    import numpy as np
    import pandas as pd

    from .pf import data, holdings, metrics as mt, optimize, stress
    bad = []

    def ok(name, cond):
        if not cond:
            bad.append(name)

    ok("CAGR: +10% then -5% over 2 sessions, 2 a year = 4.5%", _close(mt.cagr([0.10, -0.05], 2), 0.045))
    r = pd.Series([0.10, -0.20, 0.05, 0.20], index=pd.date_range("2026-01-01", periods=4))
    dd = mt.max_drawdown(r)
    ok("max drawdown 1.10 -> 0.88 = -20%, regained on day 4", _close(dd["depth"], -0.2) and dd["recovered"] == r.index[3])
    ok("Ulcer index = sqrt(mean([0, .2, .16, 0]^2)) = 0.1281", _close(mt.ulcer(r), math.sqrt((0.04 + 0.0256) / 4)))
    ok("Sharpe: mean 2%, sd 1% -> 2.0", _close(mt.sharpe([0.01, 0.03, 0.02], [0, 0, 0], 1), 2.0))
    ok("Sortino: mean 0.5%, downside dev sqrt(0.0005/4) -> 0.4472",
       _close(mt.sortino([0.02, -0.01, 0.03, -0.02], [0] * 4, 1), 0.44721))
    ok("Omega: gains 5% / losses 3% = 1.667", _close(mt.omega([0.02, -0.01, 0.03, -0.02], [0] * 4), 0.05 / 0.03))
    ok("normal VaR 95% of sd 1% = 1.645%", _close(mt.var_normal(0.01, 0.95), 0.0164485))
    ok("normal ES 95% of sd 1% = 2.063%", _close(mt.es_normal(0.01, 0.95), 0.0206271))
    ok("Cornish-Fisher = normal when skew 0 and kurtosis 0", _close(mt.var_cf(0.01, 0, 0, 0.99), mt.var_normal(0.01, 0.99)))
    ok("Cornish-Fisher larger with fat tails", mt.var_cf(0.01, 0, 6, 0.99) > mt.var_normal(0.01, 0.99))
    ok("historical VaR 95% of -0.1%..-10% = 9.505%", _close(mt.var_hist(-np.arange(1, 101) / 1000, 0.95), 0.09505))
    cov = np.array([[0.04, 0.0], [0.0, 0.01]])
    rc = mt.risk_contrib(np.array([0.5, 0.5]), cov)
    ok("risk contributions 80% / 20%, add up to volatility 11.18%",
       _close(rc["sigma"], 0.111803) and _close(rc["pct"][0], 0.8) and _close(rc["cr"].sum(), rc["sigma"]))
    ok("diversification ratio 0.15 / 0.1118 = 1.342", _close(mt.div_ratio(np.array([0.5, 0.5]), cov), 1.341641))
    ok("effective bets: two equal uncorrelated = 2", _close(mt.enb(np.array([0.5, 0.5]), np.eye(2) * 0.04), 2.0))
    ok("HHI of 50/30/20 = 0.38", _close(mt.hhi([0.5, 0.3, 0.2]), 0.38))
    ok("active share 0.5", _close(mt.active_share({"A": 0.6, "B": 0.4}, {"A": 0.5, "C": 0.5}), 0.5))
    ok("Blume beta 1.5 -> 1.335", _close(mt.blume(1.5), 1.335))
    ok("days to sell Rs 1m at 20% of Rs 2m a day = 2.5", _close(mt.liquidity_days(1e6, 2e6), 2.5))
    rng = np.random.default_rng(3)
    X = rng.normal(0, 0.01, (300, 4))
    S, delta = mt.shrink_cov(X)
    ok("Ledoit-Wolf keeps the variances and shrinks 0-1",
       0 <= delta <= 1 and np.allclose(np.diag(S), X.var(axis=0)) and np.all(np.linalg.eigvalsh(S) > 0))
    w = optimize.erc(cov)
    ok("equal risk contribution on 20% / 10% vols = 1/3, 2/3", _close(w[0], 1 / 3) and _close(w[1], 2 / 3))
    mv = optimize.min_variance(cov, 1.0)
    ok("minimum variance 20% / 80% (inverse variance)", _close(mv[0], 0.2, 1e-2) and _close(mv[1], 0.8, 1e-2))
    idx = pd.Series([100, 120, 90, 95, 125, 100, 130], index=pd.date_range("2026-01-05", periods=7, freq="B"), dtype=float)
    ep = stress.episodes(idx, 0.15)
    ok("two falls found: -25% and -20%", len(ep) == 2 and _close(ep[0]["depth"], -0.25) and _close(ep[1]["depth"], -0.2))
    fm = {"keys": ["mkt", "usd"], "cov": np.array([[1.0, 0.5], [0.5, 1.0]]),
          "B": {"X": {"mkt": 1.0, "usd": 0.2, "resid": 0.0}}}
    sc = stress.scenario(fm, {"X": 1.0}, {"mkt": -0.30}, {})
    ok("correlated shock: market -30% -> rupee factor -15% -> stock -33%",
       _close(sc["factors"]["usd"], -0.15) and _close(sc["ret"], -0.33))
    paths = stress.bootstrap(np.full(50, 0.001), 20, paths=10)
    ok("bootstrap of a constant return = 1.001^20", _close(paths[0, -1], 1.001 ** 20, 1e-9))
    d = pd.to_datetime(["2026-01-05", "2026-01-06", "2026-01-07"])
    adj = pd.DataFrame({"date": d, "c": [100.0, 95.0, 96.0], "exf": [1.0, 0.95, 1.0]})
    tr, px, ev = data.split_series(adj, [{"ex": d[1], "div": 50.0, "bonus": 0.0, "right": 0.0}], 10.0)
    ok("Rs 5 dividend: total return adjusts (95), price return does not (100)",
       _close(tr.iloc[0], 95.0) and _close(px.iloc[0], 100.0) and ev[0]["kind"] == "dividend")
    adj2 = pd.DataFrame({"date": d, "c": [100.0, 50.0, 51.0], "exf": [1.0, 0.5, 1.0]})
    tr2, px2, _ = data.split_series(adj2, [], 10.0)
    ok("2-for-1 split adjusts both series", _close(tr2.iloc[0], 50.0) and _close(px2.iloc[0], 50.0))
    rfd = data.rf_daily(pd.DatetimeIndex(["2026-05-04", "2026-10-27"]), 250, data.POLICY)
    ok("risk-free in force: 11.5% in May 2026, 12% after 26 Oct 2026",
       _close(rfd.iloc[0], 1.115 ** (1 / 250) - 1, 1e-6) and _close(rfd.iloc[1], 1.12 ** (1 / 250) - 1, 1e-6))
    cyc = data.policy_cycles([("a", 10.0), ("b", 12.0), ("c", 14.0), ("d", 13.0), ("e", 9.0)])
    ok("rate cycles: hikes 10->14, cuts 14->9", [(c["kind"], c["from"], c["to"]) for c in cyc] ==
       [("hikes", 10.0, 14.0), ("cuts", 14.0, 9.0)])
    ci = data.clean_index(pd.Series([64515.0, 78824.0, 64237.0], index=pd.to_datetime(["2024-01-05", "2024-01-08", "2024-01-09"])))
    ok("one-day spike removed from the index", len(ci) == 2)
    h, cash, mode, probs = holdings.parse("/portfolio\nFFC 500 @ 450\nmebl 800\nFFC 500 @ 550\ncash 100,000")
    ok("holdings parsed: 2 stocks, FFC 1000 at average 500, cash 100,000",
       len(h) == 2 and mode == "shares" and _close(h[0]["qty"], 1000) and _close(h[0]["cost"], 500) and _close(cash, 1e5))
    h, cash, mode, probs = holdings.parse("FFC 20%, OGDC 30%, cash 50%")
    ok("weights parsed", mode == "weights" and len(h) == 2 and _close(cash, 0.5))
    ok("CSV export read", holdings.from_table([["Symbol", "Quantity", "Avg Cost"], ["FFC", "1,000", "450.5"],
                                               ["TOTAL", "", ""]]) == "FFC 1000 @ 450.5")
    # young holdings: sessions before listing follow beta x KSE-100 (Blume beta 0.67 x 2 + 0.33 = 1.67)
    from .pf.engine import young_proxy
    dts = pd.bdate_range("2020-01-01", periods=1000)
    rmk = pd.Series(np.tile([0.01, -0.01], 500), index=dts)
    old = rmk.copy()
    new = (2 * rmk).where(dts > dts[900])
    Rt = pd.DataFrame({"OLD": old, "NEW": new})
    first = pd.Series({"OLD": dts[0], "NEW": dts[900]})
    Pt, Pp, pq = young_proxy(Rt, Rt, rmk, first, {"OLD": 0.9, "NEW": 0.1}, dts)
    ok("young holding proxied with Blume beta 1.67, real prices kept after listing",
       len(pq) == 1 and _close(pq[0]["beta"], 1.67) and _close(Pt["NEW"].iloc[10], 0.0167) and Pt["NEW"].iloc[950] == new.iloc[950]
       and Rt["NEW"].isna().iloc[10])
    ok("young holdings above 25% of the stocks are not proxied",
       young_proxy(Rt, Rt, rmk, first, {"OLD": 0.7, "NEW": 0.3}, dts)[2] == [])
    return bad


def plan_tests() -> list[str]:
    """Investment plan rules against hand-worked numbers (pipeline/pf/profile, cma, select, advice)."""
    import numpy as np
    import pandas as pd

    from .pf import advice, cma, profile, select
    bad = []

    def ok(name, cond):
        if not cond:
            bad.append(name)

    a, _, _ = profile.parse("/plan\namount: 10 lakh\nyears: 8\nmax loss: 25\nif market falls 20%: buy more\n"
                            "experience: experienced\nincome: stable\nage: 30\ngoal: growth")
    pr = profile.score(a)
    ok("profile: ability 4.25, willingness 4.25 -> Growth", _close(a["amount"], 1e6) and _close(pr["capacity"], 4.25)
       and _close(pr["tolerance"], 4.25) and pr["name"] == "Growth")
    a2, _, _ = profile.parse("amount: 500000\nyears: 0.5\nmax loss: 40\ngoal: aggressive")
    ok("money needed within a year -> Conservative", profile.score(a2)["level"] == 1)
    a3, _, _ = profile.parse("amount: 1m\nyears: 20\nmax loss: 5\nif market falls: sell all\ngoal: growth\nincome: stable")
    ok("bold ability, cautious willingness -> the cautious one wins", profile.score(a3)["level"] <= 2)
    ok("horizon caps 4 years -> 50%, 6 months -> 0%", cma.horizon_cap(4) == 0.5 and cma.horizon_cap(0.5) == 0.0)
    sims = np.zeros((10, 24, 3))
    sims[:, :, 0], sims[:, :, 2] = -0.02, 0.01
    al = cma.allocate({"level": 4, "years": 10, "max_loss": 0.05}, False, sims)
    ok("loss check: equity cut from 70% to 45% (12 months -4.1% vs limit -5%)", _close(al["w"]["equity"], 0.45)
       and al["cut_for_loss"])
    sims2 = np.zeros((10, 12, 3))
    sims2[:, :, 0] = 0.01
    pj = cma.project({"equity": 1.0, "gold": 0.0, "tbill": 0.0}, sims2, 1000, 100, 1, 0.0)
    ok("projection: 1,000 + 100 a month at 1% a month = 2,395.08", _close(pj["pct"][50], 2395.075, 1e-6))
    u = pd.DataFrame({"sym": list("ABCDEFGH"), "price": [100.0] * 8, "adv": [1e9] * 8,
                      "sector": ["X", "X", "X", "X", "Y", "Y", "Z", "Z"], "name": list("ABCDEFGH"),
                      "ttm": [1.0] * 7 + [-1.0], "gro": [0.5] * 8, "mom": [0.1] * 8, "vol": [0.2] * 8, "dy": [0.03] * 8,
                      "Core growth": [8, 7, 6, 5, 4, 3, 2, 9], "Core growth rank": [i / 8 for i in (8, 7, 6, 5, 4, 3, 2, 9)]
                      }).set_index("sym")
    u.attrs["date"] = pd.Timestamp("2026-11-20")
    saved = dict(select._U)
    select._U.clear()
    select._U["u"] = u
    try:
        b = select.build(30_000, "Core growth", False, set(), n=4)
        ok("model: loss-maker H dropped, max 1 of 4 per sector, Rs 30,000 / 3 = 100 shares each",
           [r["sym"] for r in b["rows"]] == ["A", "E", "G"] and all(r["qty"] == 100 for r in b["rows"]))
        b2 = select.build(40_000, "Core growth", False, set(), n=4, keep=["D"])
        ok("a holding in the better half is kept first", b2["rows"][0]["sym"] == "D")
        R = {"pos": {"rows": [{"sym": "A", "w": 0.30, "weq": 0.30, "price": 100.0},
                              {"sym": "G", "w": 0.70, "weq": 0.70, "price": 100.0}]},
             "total": 1_000_000, "kse_w": {}, "weights": {"A": 0.3, "G": 0.7}, "risk": {}, "fund": [], "liq": {}}
        sg = advice.suggestions(R)
        trim = [x for x in sg if x["action"] == "Trim" and x["sym"] == "A"]
        ok("trim 30% -> 10%: sell 2,000 shares", trim and "2,000 shares" in trim[0]["detail"])
        ok("bottom-30% holding G replaced by the best of its sector? none in the top 30% -> review",
           any(x["sym"] == "G" and x["action"] in ("Replace", "Review", "Trim") for x in sg))
    finally:
        select._U.clear()
        select._U.update(saved)
    return bad


def edge_tests() -> list[str]:
    """23 Nov 2026 fixes: trusted news not blocked by a weak site's earlier copy, corroboration retries, one global
    alert per move, private state sealed, model portfolio arithmetic."""
    import os
    import tempfile
    import time as _t
    from datetime import datetime, timezone
    from pathlib import Path
    from unittest import mock

    from . import editor, modelpf, runner, watchers
    from .common import NewsItem
    from .scoring import is_duplicate, title_tokens
    from .state import State
    bad = []

    def ok(name, cond):
        if not cond:
            bad.append(name)

    st = State(Path(tempfile.mkdtemp()) / "s.json")
    st.add_title(title_tokens("IMF approves $497 mln loan for Pakistan after bailout review"), "imf", weak=True)
    t2 = title_tokens("IMF approves $497 million loan tranche for Pakistan after review")
    ok("a trusted report is not a duplicate of a weak site's copy", not is_duplicate(t2, st.strong_titles(), "imf"))
    ok("a weak site's second copy still is", is_duplicate(t2, st.titles, "imf"))
    now = datetime.now(timezone.utc)
    st.data["corro_queue"] = [
        {"t": "IMF approves $497 mln loan for Pakistan", "u": "u1", "s": "Yeni Safak", "sc": 9, "topic": "imf",
         "l": "IMF", "n": 1, "pub": None, "first": int(_t.time()) - 25 * 60},
        {"t": "Old story", "u": "u2", "s": "X", "sc": 9, "topic": "imf", "l": "IMF", "n": 3, "pub": None,
         "first": int(_t.time()) - 7 * 3600}]
    alt = NewsItem(title="IMF board approves $497m for Pakistan", url="u3", source="Reuters", published=None,
                   summary="", pk=True)
    with mock.patch.object(editor, "corroborate", return_value=alt):
        out = runner._corroboration_retries(st, {}, now)
    ok("retry at 20+ minutes finds the trusted report and feeds it to the editor",
       len(out) == 1 and out[0].source == "Reuters" and out[0].topic == "imf")
    ok("a story with no trusted report after 6 hours is listed as missed, not kept forever",
       st.data["corro_queue"] == [] and st.data.get("corro_missed", [{}])[-1].get("t") == "Old story")
    cfg = {"global_markets": {"BZ=F": ("Brent oil", "$", 2.5)}}
    n1 = len(watchers.global_moves({"BZ=F": {"pct": -3.3, "date": "2026-11-20", "last": 88.99}}, st, cfg))
    n2 = len(watchers.global_moves({"BZ=F": {"pct": -3.7, "date": "2026-11-23", "last": 89.18}}, st, cfg))
    n3 = len(watchers.global_moves({"BZ=F": {"pct": -6.0, "date": "2026-11-24", "last": 85.00}}, st, cfg))
    ok("one alert per oil move; again only when the fall grows by another threshold", (n1, n2, n3) == (1, 0, 1))
    # Pipeline 2.0: 30 Nov - 1 Dec Brent went out three times for one fall ($90.84, $88.93, $89.21) because each
    # new 18-hour window measured from an old close; now the price must move another threshold since the last alert
    st.data["g_last"] = {"BZ=F": {"ts": int(_t.time()) - 19 * 3600, "pct": -4.8, "px": 90.84}}
    cfg = {"global_markets": {"BZ=F": ("Brent oil", "$", 3.0), "^VIX": ("VIX", "", 20.0)}}
    r1 = watchers.global_moves({"BZ=F": {"pct": -6.8, "date": "2026-12-01", "last": 88.93}}, st, cfg)
    st.data["g_last"]["BZ=F"]["ts"] = int(_t.time()) - 19 * 3600
    r2 = watchers.global_moves({"BZ=F": {"pct": -6.7, "date": "2026-12-02", "last": 85.00}}, st, cfg)
    r3 = watchers.global_moves({"^VIX": {"pct": 25.0, "date": "2026-12-02", "last": 30.0}}, st, cfg)
    ok("same oil fall not re-alerted from a rolled daily bar; a further 4.4% fall is",
       len(r1) == 0 and len(r2) == 1 and not r2[0].admin)
    ok("markets other than oil, gold and the dollar index go to the owner only", len(r3) == 1 and r3[0].admin)
    from . import official
    fst = {"data": {"effective": "2026-12-01", "prices": {"petrol": 310.0, "diesel": 341.0}}}
    with mock.patch.object(official.src, "fuel_prices",
                           return_value={"effective": "2026-12-02", "prices": {"petrol": 310.0, "diesel": 340.0}}):
        small = official._fuel(now, fst)
    with mock.patch.object(official.src, "fuel_prices",
                           return_value={"effective": "2026-12-16", "prices": {"petrol": 318.5, "diesel": 340.0}}):
        large = official._fuel(now, fst)
    ok("fuel: a Rs 1 change goes to the owner, a Rs 8.50 change to the channel",
       small and small[0].admin and large and not large[0].admin and fst["chg"]["petrol"] == 8.5)
    from . import learn
    lst = State.__new__(State)
    lst.data = {"learn_i": len(learn.LESSONS) - 1}
    with mock.patch("pipeline.cards.alert_card", return_value=b"png"):
        txt, cards_, cap = learn.build({"brand": {"name": "PAKISTAN INVESTORS"}}, lst, {})
    from . import reader, sotd
    ok("report amounts: thousand / million read, a bare number refused",
       reader.rupees("Rs 90,000,000 thousand") == 9e10 and reader.rupees("Rs 1,234 million") == 1.234e9
       and reader.rupees("1,234") is None)
    import pandas as _pd
    sv = sotd.stake_values({"holdings": [{"name": "Askari Bank Limited", "stake": "43.15%"},
                                         {"name": "Fauji Fresh n Freeze Limited", "stake": "100%"},
                                         {"name": "Bank", "stake": "10%"}]},
                           _pd.DataFrame([{"sym": "AKBL", "mcap": 120e9}]),
                           {"AKBL": "Askari Bank Ltd.", "FFC": "Fauji Fertilizer Company Ltd. Consolidated"}, "FFC", 800e9)
    ok("listed stake valued at today's price; unlisted and one-word names never guessed",
       sv and len(sv["rows"]) == 1 and abs(sv["total"] - 51.78e9) < 1 and abs(sv["share_of_mcap"] - 0.0647) < 0.001)
    from . import deepdive as dd
    ok("deep research: units and figures read ('(1,234)' negative, Rs '000 = thousand)",
       dd.unit_mult("Rupees in million") == 1e6 and dd.unit_mult("(Rupees '000)") == 1e3 and dd.unit_mult("x") is None
       and dd.num("(1,234.5)") == -1234.5 and dd.num("-") is None and dd.canon("Profit after taxation") == "Profit after tax")
    prof_ = {"annual": {"2024": {"Sales": 100_000_000.0, "Profit after Taxation": 10_000_000.0},
                        "2025": {"Sales": 120_000_000.0, "Profit after Taxation": 13_000_000.0}}}
    fin_rp = {"financials": {"unit": "Rs in million", "basis": "standalone", "years": ["2025", "2024"], "rows": [
        {"item": "Revenue", "values": ["120,000", "100,000"]}, {"item": "Profit after tax", "values": ["13,000", "10,000"]},
        {"item": "Total equity", "values": ["52,000", "48,000"]}, {"item": "Total assets", "values": ["90,000", "80,000"]},
        {"item": "Operating profit", "values": ["20,000", "16,000"]}, {"item": "Finance cost", "values": ["(2,000)", "(2,000)"]},
        {"item": "Cash from operations", "values": ["11,700", "9,000"]}]}}
    ft = dd.fin_table(fin_rp, prof_)
    rt = dd.ratios(ft) if ft else {}
    ok("multi-year statements: years put in order, profit checked against PSX (4 figures), ratios by hand "
       "(ROE 25%, interest cover 10x, cash cover 90%)",
       ft and ft["years"] == ["2024", "2025"] and ft["checked"] == 4 and _close(rt["Return on equity"][-1], 0.25)
       and _close(rt["Interest cover"][-1], 10.0) and _close(rt["Cash from operations / profit"][-1], 0.9))
    import copy
    bad_rp = copy.deepcopy(fin_rp)
    bad_rp["financials"]["rows"][1]["values"][0] = "15,500"
    ok("a statement table that disagrees with PSX is not shown", dd.fin_table(bad_rp, prof_) is None)
    ok("growth per year: 100 -> 121 over 2 years = 10%", _close(dd.cagr([100, 110, 121], ["2023", "2024", "2025"]), 0.10))
    ck = dict((t, m) for t, f, m in dd.checklist({"profile": {"annual": {"2024": {"Profit after Taxation": -5.0},
                                                                         "2025": {"Profit after Taxation": -2.0}},
                                                              "free_float_pct": 8.0},
                                                  "adtv": 5e6, "defaulter": True, "sector": "CEMENT"}))
    ok("checklist: two loss years, 8% free float, Rs 5m a day, defaulter -> Flag / Flag / Watch / Flag",
       ck.get("Profit record") == "Flag" and ck.get("Free float") == "Flag" and ck.get("Trading liquidity") == "Watch"
       and ck.get("PSX defaulter list") == "Flag")
    ok("shareholding: sponsor categories summed", _close(dd.sponsor_share({"rows": [
        {"category": "Associated companies, undertakings and related parties", "percent": "50.5"},
        {"category": "General public", "percent": "30"}, {"category": "Parent company", "percent": "10"}]}), 60.5))
    ok("shareholding: the parent named in the report counts (Fauji Foundation 43.70%)",
       _close(dd.sponsor_share({"rows": [{"category": "Fauji Foundation", "percent": "43.70%"},
                                         {"category": "General Public (Local)", "percent": "25.70%"}]},
                               ["Fauji Foundation"]), 43.7))
    jf = {"years": ["2022", "2023", "2024"], "rows": {"Total equity": [50e9, 62e9, 132e9],
                                                      "Revenue": [109e9, 160e9, 374e9]}}
    jj = dd.jumps(jf)
    ok("merger jump: equity +113% in 2024 found, 2023 (+24%) not", len(jj) == 1 and jj[0][0] == "2024"
       and _close(jj[0][1], 1.129, 0.01) and "merger" in dd.jump_note(jf))
    from . import scorecard as sc_
    labx = {"calls": [{"date": "2026-11-12", "view": "Outperform", "r5": 2.0, "r20": -1.0},
                      {"date": "2026-11-13", "view": "Underperform", "r5": -3.0},
                      {"date": "2026-11-16", "view": "Neutral", "r5": 1.0},
                      {"date": "2026-10-30", "view": "Outperform", "r5": -1.0}],
            "calls_scan": [{"date": "2026-11-17", "kind": "warning", "view": "Underperform", "r5": 4.0}]}
    cx = sc_.collect("2026-11", labx, {}, {}, (0, {}))
    mt_, at_ = sc_._totals(cx)
    ok("scorecard: 4 of 5 calls in November, 3 of 4 right; per call +2.5% in the call's direction (since start)",
       mt_["n"] == 4 and _close(mt_["right"], 75.0) and at_["n"] == 5 and _close(at_["avg"], (2 + 3 - 1 - 4) / 4)
       and cx["fam"]["calls"]["all20"]["n"] == 1 and sc_.prev_month("2026-12-03") == "2026-11")
    stx = {"calls": [{"date": "2026-12-01"}]}
    sc_.monthly({}, stx, None, "2026-12-03")
    ok("scorecard: nothing made last month -> no post, month marked done", stx.get("scorecard") == "2026-12")
    from . import reader as rd
    ok("governance: titles and pointers dropped, names kept",
       rd.is_filler("Director / CFO") and rd.is_filler("Board composition details provided in report governance section")
       and not rd.is_filler("Jahangir Piracha, Managing Director & Chief Executive Officer")
       and not rd.is_filler("9 directors: 3 independent"))
    ok("learn card: rotates and wraps around", lst.data["learn_i"] == len(learn.LESSONS) and cards_ == [b"png"]
       and "Learn:" in txt)
    units, nav, turn = modelpf.rebalance(1.0, ["A", "B"], {"A": 10.0, "B": 20.0}, None)
    ok("model portfolio: first purchase costs 0.4%", _close(nav, 0.996) and _close(units["A"], 0.0498))
    v = modelpf.value(units, {"A": 20.0, "B": 20.0})
    ok("A doubles -> value 1.494", _close(v, 1.494))
    u2, nav2, turn2 = modelpf.rebalance(v, ["A", "C"], {"A": 20.0, "B": 20.0, "C": 5.0}, units)
    ok("switch B -> C: traded 100% of value, cost 0.4%, turnover 50%", _close(nav2, 1.494 * 0.996) and _close(turn2, 0.5))
    key = os.environ.get("TELEGRAM_BOT_TOKEN")
    try:
        os.environ["TELEGRAM_BOT_TOKEN"] = "selftest-key"
        p = Path(tempfile.mkdtemp()) / "state.json"
        s1 = State(p)
        s1.data["level_log"] = [{"sym": "FFC"}]
        s1.save()
        raw = p.read_text(encoding="utf-8")
        ok("private research alerts are encrypted in the public state file", "level_log" not in raw and "_private" in raw)
        ok("and read back with the key", State(p).data.get("level_log") == [{"sym": "FFC"}])
    except Exception as e:  # noqa: BLE001  (openssl missing locally)
        bad.append(f"state sealing could not run ({type(e).__name__})")
    finally:
        if key is None:
            os.environ.pop("TELEGRAM_BOT_TOKEN", None)
        else:
            os.environ["TELEGRAM_BOT_TOKEN"] = key
    return bad


def session_tests() -> list[str]:
    """Which session the live data is about (the 13 / 19 Nov 2026 'PSX closed today' mistake, the 09:15
    pre-open 'stocks moving sharply' card), replayed with the real numbers of 18-20 Nov 2026."""
    import tempfile
    import time as _t
    from datetime import datetime, timedelta, timezone
    from pathlib import Path
    from unittest import mock

    from . import watchers as w
    from .state import State
    bad = []

    def ok(name, cond):
        if not cond:
            bad.append(name)

    pkt = timezone(timedelta(hours=5))
    hist = [("2026-11-17", 177517.73), ("2026-11-18", 176294.33), ("2026-11-19", 176772.18)]
    st = State(Path(tempfile.gettempdir()) / "selftest-none.json")
    # our own record was a day behind (the 16:50 table read was stale), the official history is right
    st.data["kse_closes"] = {"2026-11-17": 177517.73, "2026-11-18": 176294.33}
    st.set_snap("kse_last_close", 176294.33)
    keep = dict(w._HIST)
    w._HIST.update(at=_t.time(), rows=hist)
    try:
        fri_0915 = datetime(2026, 11, 20, 9, 15, tzinfo=pkt)
        rolled = [{"CurrentIndex": 176772.18, "PreIndex": 176772.18}]       # rolled over, nothing traded yet
        old = [{"CurrentIndex": 176772.18, "PreIndex": 176294.33}]          # still Thursday's session
        trading = [{"CurrentIndex": 177100.0, "PreIndex": 176772.18}]
        ok("rolled-over view = today, despite a stale own record", w.view_session(rolled, st, fri_0915) == "today")
        ok("Thursday's view on Friday morning = previous session", w.view_session(old, st, fri_0915) == "previous")
        ok("no trading before the index moves", not w.trading_started(fri_0915, rolled))
        ok("Friday trading from 09:15 once the index moves", w.trading_started(fri_0915, trading))
        thu_0915 = datetime(2026, 11, 19, 9, 20, tzinfo=pkt)
        ok("Mon-Thu pre-open (before 09:30) is not trading",
           not w.trading_started(thu_0915, [{"CurrentIndex": 176300.0, "PreIndex": 176294.33}]))
        thu_close = datetime(2026, 11, 19, 16, 55, tzinfo=pkt)
        ok("Thursday evening: the view shows today's session", w.view_session(old, st, thu_close) == "today")
        w.sync_closes(st, thu_close)
        ok("missing close filled from the official history", st.data["kse_closes"].get("2026-11-19") == 176772.18
           and st.snap("kse_last_close") == 176772.18 and st.snap("kse_session_date") == "2026-11-19")
        # the 16:50 recording takes the close from the live view, not from the late table
        st2 = State(Path(tempfile.gettempdir()) / "selftest-none.json")
        st2.data["kse_closes"] = {"2026-11-18": 176294.33}
        w._HIST.update(at=_t.time(), rows=hist[:2])
        with mock.patch.object(w.scs, "kse100_view", return_value=[{"CurrentIndex": 176772.18, "PreIndex": 176294.33,
                                                                      "company_code": "UBL", "CurrentPrice": 427.66}]), \
                mock.patch.object(w.scs, "daily_activity", return_value=[]):
            w.record_close(thu_close, st2)
        ok("close recorded from the live view", st2.data["kse_closes"].get("2026-11-19") == 176772.18
           and st2.snap("kse_session_date") == "2026-11-19" and st2.data["daily"]["2026-11-19"]["px"]["UBL"] == 427.66)
        ok("volumes wait for today's all-stock table", not st2.flag("volrec:2026-11-19"))
        # a holiday: the view never rolls over -> no close, flag set, no session today
        st3 = State(Path(tempfile.gettempdir()) / "selftest-none.json")
        hol = datetime(2026, 11, 20, 17, 0, tzinfo=pkt)
        w._HIST.update(at=_t.time(), rows=hist)
        with mock.patch.object(w.scs, "kse100_view", return_value=old):
            w.record_close(hol, st3)
        ok("holiday: nothing recorded for today", "2026-11-20" not in st3.data["kse_closes"]
           and st3.flag("closerec:2026-11-20") and st3.snap("kse_session_date") != "2026-11-20")
    finally:
        w._HIST.clear()
        w._HIST.update(keep)
    # 20 Nov 2026 09:17: the view's rows still showed Thursday (PGLC +10% then) while a real move happened today
    act = [{"company_code": "PGLC", "trading_close": 22.43, "trading_change": 2.04, "company_name": "x"},
           {"company_code": "ABC", "trading_close": 50.0, "trading_change": 0.1, "company_name": "y"}]
    view5 = [{"company_code": "PGLC", "CurrentPrice": 22.43, "LDCP": 20.39, "CurrentIndex": 176600.0, "PreIndex": 176772.0},
             {"company_code": "ABC", "CurrentPrice": 55.0, "LDCP": 50.0, "CurrentIndex": 176600.0, "PreIndex": 176772.0}]
    st5 = State(Path(tempfile.gettempdir()) / "selftest-none.json")
    with mock.patch.object(w.scs, "daily_activity", return_value=act), \
            mock.patch.object(w, "avg_values", return_value={"PGLC": 2e7, "ABC": 2e7}), \
            mock.patch.object(w.scs, "activity_is_today", return_value=False), \
            mock.patch.object(w.scs, "live_activity", return_value=([], False)), \
            mock.patch.object(w, "move_reasons", return_value={}):
        w.stock_moves(datetime(2026, 11, 20, 9, 17, tzinfo=pkt), st5, {"big_stock_move_pct": 7.5}, view5)
    moved = [k for k in st5.data["flags"] if k.startswith("stk:")]
    ok("yesterday's move still on screen is not posted again; today's real move is", moved == ["stk:2026-11-20:ABC:up"])
    # owner commands (offline: symbol list and workflow start are replaced)
    from . import commands as cm
    with mock.patch.object(cm, "_known", return_value={"STCL", "LUCK", "FFC"}), \
            mock.patch.object(cm, "dispatch", return_value=(True, "204")) as disp:
        st4 = State(Path(tempfile.gettempdir()) / "selftest-none.json")
        now = datetime(2026, 11, 20, 11, 0, tzinfo=pkt)
        ok("bare ticker starts the Lab", "Analysing <b>STCL</b>" in cm.respond("stcl", st4, {}, now)
           and disp.call_args[0] == ("lab.yml", {"command": "lab", "symbol": "STCL"}))
        ok("two tickers", "STCL, LUCK" in cm.respond("/analyse STCL, luck", st4, {}, now))
        ok("unknown ticker is refused", "not a PSX symbol" in cm.respond("/analyse XYZQ", st4, {}, now))
        ok("ordinary words get the help", "did not understand" in cm.respond("hi there", st4, {}, now))
        ok("note preview goes to stock.yml", "Stock of the Day note on <b>FFC</b>" in cm.respond("/note ffc", st4, {}, now)
           and disp.call_args[0] == ("stock.yml", {"command": "sotd --preview", "symbol": "FFC"}))
        st4.data["tg_dispatch"] = {"d": "2026-11-20", "n": 12}
        ok("daily limit", "limit" in cm.respond("STCL", st4, {}, now))
    return bad


def backup_tests() -> list[str]:
    """The backup-server status line from the standby's check-in (no network: standby_seen mocked)."""
    from unittest import mock
    from . import lease
    bad = []
    with mock.patch.object(lease, "standby_seen", return_value={"host": "oracle", "t": 1000}):
        if "alive" not in (lease.backup_line(now_ts=1000 + 600) or ""):
            bad.append("check-in 10 min ago reads alive")
        if "SILENT for 4.0" not in (lease.backup_line(now_ts=1000 + 4 * 3600) or ""):
            bad.append("check-in 4 h ago reads silent")
    with mock.patch.object(lease, "standby_seen", return_value={"missing": True}):
        if "never checked in" not in (lease.backup_line() or ""):
            bad.append("no check-in file says never")
    with mock.patch.object(lease, "standby_seen", return_value=None):
        if lease.backup_line() is not None:
            bad.append("unreadable says nothing")
    with mock.patch.object(lease, "is_primary", return_value=True):
        if lease.standby_ping(force=True):
            bad.append("the primary never writes a standby check-in")
    return bad


def night_tests() -> list[str]:
    """The 22:00 levels go out only on the evening right before a session (Sunday for Monday, never Friday)."""
    from datetime import datetime
    from . import lab
    bad: list[str] = []
    cases = {datetime(2026, 12, 13, 22): (True, "2026-12-14"),    # Sunday -> Monday
             datetime(2026, 12, 11, 22): (False, "2026-12-14"),   # Friday: Monday is not tomorrow
             datetime(2026, 12, 14, 22): (True, "2026-12-15"),    # Monday -> Tuesday
             datetime(2026, 12, 24, 22): (False, "2026-12-28"),   # Thursday: Friday 25 Dec is a PSX holiday
             datetime(2026, 12, 27, 22): (True, "2026-12-28")}    # Sunday before that Monday
    for now, (due, nxt) in cases.items():
        got = (lab.night_due(now), f"{lab._next_session(now):%Y-%m-%d}")
        if got != (due, nxt):
            bad.append(f"{now:%a %d %b}: night due / next session {got}, expected {(due, nxt)}")
    import yaml
    from .common import ROOT
    cfg = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
    days = [d.get("days") for d in cfg.get("start_workflows") or [] if d.get("command") == "lab --night"]
    if days != [[0, 1, 2, 3, 6]]:
        bad.append(f"lab --night dispatch days {days}, expected Sunday to Thursday")
    return bad


def longterm_tests() -> list[str]:
    """Plan of 14 Dec 2026: Buffett rules by hand, the yearly list, holdings flags, the night message, the trend card,
    a sign-flip quarter, the full-payout value line and the trade-log buttons (no network)."""
    import json as _json
    import tempfile
    from datetime import datetime
    from pathlib import Path
    from unittest import mock

    import pandas as pd

    from . import checks, commands, core20, fairvalue, lab, longterm
    bad = []

    def ok(name, cond):
        if not cond:
            bad.append(name)
    f = {"years": ["2025", "2024", "2023", "2022", "2021", "2020"], "PAT": [120, 110, 100, 90, 80, 70],
         "Shareholder Equity": [600, 550, 500, 450, 400, 360], "Number of Shares": [100] * 6,
         "Operating Cash Flow": [150] * 6, "Captial Expenditure": [-30] * 6, "EBIT": [200] * 6,
         "Financial Charges": [20] * 6, "Interest Bearing Long Term Liability": [100] * 6,
         "Interest Bearing Short Term Liability": [50] * 6, "Annual Dividend per Share": [0.6] * 6}
    x = longterm.features(f, 10.0)
    ok("rules: ROE 20% every year, worst 20%", x and abs(x["roe5"] - 0.2) < 1e-9 and abs(x["roe5min"] - 0.2) < 1e-9)
    ok("rules: debt 150 / 600 = 0.25x, cover 200 / 20 = 10x, cash 150 / 120 = 1.25x",
       x and abs(x["de"] - 0.25) < 1e-9 and abs(x["cover"] - 10) < 1e-9 and abs(x["ocf_pat"] - 1.25) < 1e-9)
    ok("rules: owner-earnings yield (150 - 30) / 1,000 = 12%, dividend 6%, all 5 rules",
       x and abs(x["oey"] - 0.12) < 1e-9 and abs(x["dy"] - 0.06) < 1e-9 and x["checks"] == 5)
    f2 = dict(f, PAT=[120, -10, 100, 90, 80, 70])
    ok("rules: a loss year fails 'steady profits'", not longterm.features(f2, 10.0)["rules"]["steady"])
    ok("rules: a bank skips the debt / cash / cover rules",
       longterm.features(dict(f, **{"Interest Bearing Long Term Liability": [9000] * 6}), 10.0, fin=True)["checks"] == 5)
    rows = [{"sym": f"S{i}", "checks": 5 if i < 8 else 3, "val": 0.02 * i, "dy": 0.05, "roe5min": 0.2, "fin": False,
             "sector": "CEMENT" if i in (5, 6, 7) else f"X{i}"} for i in range(12)]
    pk = [r_["sym"] for r_ in longterm.pick(rows, n=10)]
    ok("list: only the cheaper half with 4-5 rules", set(pk) <= {"S5", "S6", "S7"} and "S4" not in pk)
    ok("list: at most 2 per sector", len(pk) == 2)
    ok("holdings: 2 tested signs counted",
       len(longterm.holdings_flags("X", {"checks": 2}, {"decile": 1}, None, None)) == 2)
    ok("holdings: one sign alone", len(longterm.holdings_flags("X", {"checks": 5}, {"decile": 5}, "to_loss", None)) == 1)
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "state").mkdir()
        (root / "state" / "swing.json").write_text(_json.dumps({
            "conviction": [{"sym": "GHNI", "date": "2026-12-01", "grade": "A", "status": "open"}],
            "log": [{"sig": "lower_lock", "sym": "LEUL", "date": "2026-12-10", "status": "open"}]}))
        (root / "state" / "predict.json").write_text(_json.dumps({"lists": [{"date": "2026-12-01", "avoid": ["AGL"]}]}))
        with mock.patch.object(lab, "ROOT", root):
            tm = lab._timing(datetime(2026, 12, 14))
    ok("night: Monday timing note, mid-month", tm == [lab.TIMING_MONDAY])
    idx = pd.date_range("2026-01-30", periods=12, freq="ME")
    made = core20.trend_spec(pd.Series(range(100, 112), index=idx, dtype=float), idx[-1])
    ok("trend card: 111 vs 10-month average 106.5 = +4.2%, up",
       made and made[0]["stats"][2][1] == "+4.2%" and "trend is up" in made[1])
    ok("quarter: a sign flip uses the announced figure", checks.pick_quarter(-5.97, 7.61) == 7.61)
    ok("quarter: a split gap keeps the snapshot", checks.pick_quarter(14.63, 73.17) == 14.63)
    fv = fairvalue.compute({"values": {"price": 1500.0, "bv": 200.0, "pr": 128.0}, "eps_annual": {}}, 0.1785, ttm=139.0)
    ok("full payout + ROE 70%: price-linked value 139 x 1.05 / 12.85% = 1,135.80",
       abs((fv.get("price_linked") or 0) - 139 * 1.05 / 0.1285) < 0.01)

    class _St:
        data: dict = {}
    st_ = _St()
    st_.data = {}
    b = commands.log_buttons("tc", "FFC", datetime(2026, 12, 14))
    with mock.patch.object(commands, "_api", return_value=True):
        n = commands._button({"id": "1", "data": b[0][1], "message": {"chat": {"id": 42}}}, st_, "42", datetime.now())
        n2 = commands._button({"id": "2", "data": b[1][1], "message": {"chat": {"id": 42}}}, st_, "42", datetime.now())
        n3 = commands._button({"id": "3", "data": b[0][1], "message": {"chat": {"id": 7}}}, st_, "42", datetime.now())
    ok("buttons: a tap is logged, the second replaces the first, others ignored",
       n == 1 and n2 == 1 and n3 == 0 and len(st_.data["trade_log"]) == 1 and st_.data["trade_log"][0]["took"] is False)
    return bad


def guard_tests() -> list[str]:
    """Phase 1 reliability guards: a failing source is paused, a slow one never holds up a pass."""
    import time
    from concurrent.futures import ThreadPoolExecutor

    from . import common
    from .sources import news
    bad = []

    def ok(name, cond):
        if not cond:
            bad.append(name)
    b = common.Breaker()
    b.bad("x"), b.bad("x")
    ok("breaker: two failures do not pause", not b.paused("x"))
    b.bad("x")
    ok("breaker: three failures in a row pause the source", b.paused("x") and "x" in b.status())
    b.ok("x")
    ok("breaker: one success resumes it", not b.paused("x"))
    ex = ThreadPoolExecutor(1)
    t = time.time()
    errs: list = []
    got = common.result_within(ex.submit(time.sleep, 3), 1, "selftest slow source", "fallback", errs)
    ok("time limit: a slow source returns the fallback after about 1 s",
       got == "fallback" and time.time() - t < 2.5 and errs)
    ex.shutdown(wait=False)
    common.BREAKER.ok("selftest slow source")
    # news: a feed that hangs is skipped at the time limit; the others still arrive
    real = news._fetch_feed

    def fake(name, url, pk, official, google=False):
        if name == "slow":
            time.sleep(4)
        return [common.NewsItem(title=name, url=url, source=name, published=None, summary="", pk=pk)]
    news._fetch_feed = fake
    try:
        t = time.time()
        items = news.collect({"feeds": [{"name": "fast", "url": "u1"}, {"name": "slow", "url": "u2"}]}, False, limit=1)
        ok("news: a hanging feed is skipped and the rest arrive in time",
           [i.title for i in items] == ["fast"] and time.time() - t < 2.5)
    finally:
        news._fetch_feed = real
        common.BREAKER.ok("u2")
    from . import lease
    ok("lease: a server lease renewed 1 minute ago means the server runs the loop",
       lease.server_alive({"host": "oracle", "t": time.time() - 60}))
    ok("lease: a lease 15 minutes old means GitHub takes over", not lease.server_alive({"host": "oracle", "t": time.time() - 900}))
    ok("lease: no lease (no server set up) means GitHub runs as before", not lease.server_alive({}))
    import os as _os
    old_host, old_primary = _os.environ.get("PIPELINE_HOST"), lease.primary()
    try:
        ok("lease: GitHub is the primary unless the config says otherwise", lease.set_primary({}) == "github")
        ok("lease: an unknown primary falls back to GitHub", lease.set_primary({"server": {"primary": "x"}}) == "github")
        _os.environ["PIPELINE_HOST"] = "oracle"
        ok("lease: with GitHub primary the server is the standby", not lease.is_primary())
        ok("lease: the server stands by while GitHub renewed 3 minutes ago",
           lease.primary_alive({"host": "github", "t": time.time() - 180}))
        ok("lease: the server takes over when GitHub's lease is 11 minutes old",
           not lease.primary_alive({"host": "github", "t": time.time() - 660}))
        ok("lease: an old server lease does not count as GitHub alive",
           not lease.primary_alive({"host": "oracle", "t": time.time() - 30}))
        ok("lease: the standby never renews the lease", lease.renew(force=True) is False)
        lease.set_primary({"server": {"primary": "oracle"}})
        ok("lease: with oracle primary the server is the primary", lease.is_primary())
    finally:
        if old_host is None:
            _os.environ.pop("PIPELINE_HOST", None)
        else:
            _os.environ["PIPELINE_HOST"] = old_host
        lease.set_primary({"server": {"primary": old_primary}})
    import tempfile
    from datetime import datetime as _dt
    from pathlib import Path as _P

    from . import intraday
    old_dir = intraday.DIR
    with tempfile.TemporaryDirectory() as td:
        intraday.DIR = _P(td)
        intraday._khi_day = ""
        try:
            t1, t2 = _dt(2026, 12, 9, 10, 0), _dt(2026, 12, 9, 10, 1)
            q = [{"sym": "FFC", "price": 570.5, "vol": 1000, "trades": 12, "high": 571, "low": 566},
                 {"sym": "UBL", "price": 430, "vol": None}]
            n1 = intraday.record_khi(t1, q)
            n2 = intraday.record_khi(t2, q)
            q[0]["vol"] = 1500
            n3 = intraday.record_khi(t2, q)
            body = (intraday.DIR / "khi-2026-12-09.csv").read_text(encoding="utf-8").splitlines()
            ok("intraday volume: changed rows only, quotes without volume skipped",
               (n1, n2, n3) == (1, 0, 1) and body[0] == intraday.KHI_HEADER.strip()
               and body[1] == "10:00:00,FFC,570.5,1000,12,571,566" and body[2].startswith("10:01:00,FFC,570.5,1500"))
            intraday.housekeeping(_dt(2026, 12, 10, 9, 0))
            ok("intraday volume: a finished day is gzipped", (intraday.DIR / "khi-2026-12-09.csv.gz").exists()
               and not (intraday.DIR / "khi-2026-12-09.csv").exists())
            intraday.housekeeping(_dt(2026, 12, 25, 9, 0))
            ok("intraday volume: files older than 10 days are removed", not (intraday.DIR / "khi-2026-12-09.csv.gz").exists())
        finally:
            intraday.DIR = old_dir
            intraday._khi_day = ""
    return bad


def trade_tests() -> list[str]:
    """Trade cards (tradecard.py): level order on a synthetic chart, the follow-up worked by hand."""
    import math

    import pandas as pd

    from . import tradecard
    bad = []

    def ok(name, cond):
        if not cond:
            bad.append(name)
    days = pd.bdate_range("2025-01-01", periods=260)
    px = []
    for i, d in enumerate(days):  # uptrend 50 -> 100 with a 20-session wave of +-4%
        c = (50 + 50 * i / 259) * (1 + 0.04 * math.sin(i * 2 * math.pi / 20))
        px.append((f"{d:%Y-%m-%d}", c, c, 1e6, c * 1.01, c * 0.99))
    p = tradecard.plan(px)
    ok("plan: levels in order (stop < range < target 1 < target 2)",
       p and "lo" in p and p["stop"] < p["lo"] < p["hi"] and (p["t1"] is None or p["t1"] * 0.99 > p["hi"])
       and (p["t2"] is None or p["t2"] > p["t1"]))
    ok("plan: risk measured from the middle of the range to the stop",
       p and abs(p["risk"] - (p["mid"] / p["stop"] - 1)) < 1e-9 and abs(p["mid"] - (p["lo"] + p["hi"]) / 2) < 0.01)
    ok("plan: READY needs Target 1 >= 1.5x the risk", p and (p["status"] != "READY" or p["rew1"] >= 1.5 * p["risk"]))
    ok("plan: too little history gives no plan", tradecard.plan(px[:100]) is None)
    bars = lambda rows: pd.DataFrame([{"sym": "X", "date": pd.Timestamp("2026-01-02") + pd.Timedelta(days=i), "o": o, "h": h, "l": l,  # noqa: E731
                                       "c": c} for i, (o, h, l, c) in enumerate(rows)])
    card = lambda: {"sym": "X", "date": "2026-01-01", "status": "waiting", "lo": 98.0, "hi": 100.0, "stop": 95.0,  # noqa: E731
                    "t1": 110.0, "t2": None}
    a = card()
    tradecard.follow([a], bars([(102, 103, 101, 102), (101, 101, 99, 100), (100, 109.5, 99, 105)]))
    ok("follow: target 1 reached is noted, the card stays open (hold to 60 sessions)",
       a["status"] == "open" and a["entry"] == 100.0 and a.get("t1_hit") == "2026-01-04")
    tradecard.follow([a], bars([(102, 103, 101, 102), (101, 101, 99, 100), (100, 109.5, 99, 105)]
                               + [(105, 106, 104, 105)] * 56 + [(107, 108, 106, 108)] * 2))
    ok("follow: closed at the 60th session's close: 108 / 100 - 0.6% costs = +7.40%",
       a["status"] == "closed" and a["how"] == "time limit" and abs(a["result"] - 0.074) < 1e-9
       and a["end"] == f"{pd.Timestamp('2026-01-02') + pd.Timedelta(days=60):%Y-%m-%d}")
    b = card()
    tradecard.follow([b], bars([(99.5, 100, 99, 99.5), (97, 97, 93.5, 94)]))
    ok("follow: close under the stop = stopped at that close (-6.13% after costs)",
       b["how"] == "stopped" and b["entry"] == 99.5 and abs(b["result"] - (94 / 99.5 - 1 - 0.006)) < 1e-4)
    m = card()
    tradecard.follow([m], bars([(103, 104, 101, 103)] * 6))
    ok("follow: never in the range for 5 sessions = missed", m["status"] == "missed")
    w = card()
    tradecard.follow([w], bars([(103, 104, 101, 103)] * 2))
    tradecard.follow([w], bars([(103, 104, 101, 103)] * 2 + [(100, 101, 99.8, 100.5)]))
    ok("follow: a second run continues where the first stopped (seen sessions skipped)",
       w["status"] == "open" and w["entry"] == 100.0 and w["seen"] == 3)
    return bad


def pkprices_tests() -> list[str]:
    """Pakistan prices: unit words, names, change cells, SPI grouping, daily checks, text has no made-up figures."""
    from . import pkprices as pk
    bad = []
    if pk._unit("20 Kg") != "per 20 kg" or pk._unit("1 Kg") != "per kg" or pk._unit("Each") != "each":
        bad.append(f"units {pk._unit('20 Kg')} / {pk._unit('1 Kg')}")
    if pk._short("Toilet Soap LIFEBUOY 115 gm") != "Toilet soap, 115 g" or pk._short("Mutton (Average Quality)") != "Mutton":
        bad.append("short names")
    if pk._chg_cell(0.02)[0] != "0.0%" or pk._chg_cell(None)[0] != "n/a" or not pk._chg_cell(-2.34)[0].endswith("2.3%"):
        bad.append(f"change cells {pk._chg_cell(0.02)} {pk._chg_cell(-2.34)}")
    grp = lambda n: next(g for g, rx in pk.GROUPS if pk.re.search(rx, n, pk.re.I))  # noqa: E731
    if grp("Toilet Soap LIFEBUOY 115 gm") == "Food" or grp("Eggs Hen (Farm)") != "Food" or grp("LPG 11.67 kg Cylinder") != "Energy and fuel":
        bad.append("SPI groups")
    if pk._pct(110, 100) != pk._pct(110.0, 100.0) or round(pk._pct(110, 100), 6) != 10.0 or pk._pct(5, 0) is not None:
        bad.append("pct")
    if pk.daily_ok(None) == "" or pk.daily_ok({"mandi": [1] * 8, "global": [1] * 10, "gold_tola": {"price": 1}}) != "":
        bad.append("daily checks")
    items = [{"short": "Potatoes", "price": 63.25, "wow": 8.73, "yoy": -10.1}, {"short": "Onions", "price": 119.6, "wow": -9.58, "yoy": 12.1},
             {"short": "Sugar", "price": 138.85, "wow": -0.48, "yoy": -24.4}]
    txt = pk.weekly_text({"items": items}, "03 Dec 2026", {"wow": -0.26})
    if "Potatoes +8.7%" not in txt or "Onions -9.6%" not in txt or "Sugar Rs 139" not in txt or "-0.26%" not in txt:
        bad.append("weekly text: " + txt.replace("\n", " | "))
    return bad


def report_tests() -> list[str]:
    """/report front page: call from the setup label, news hold, results bar, scenarios, plain text."""
    from datetime import datetime
    from . import deepreport as dr
    bad = []
    ser = [["2026-01-%02d" % (i % 28 + 1), 100 + (i % 20)] for i in range(200)]
    d = {"sym": "TST", "name": "Test Ltd", "price": 110.0, "hi": 125, "lo": 95, "adtv": 5e7, "series": ser,
         "profile": {"annual": {"2024": {"Profit after Taxation": 1.0e6, "Sales": 9.0e6},
                                "2025": {"Profit after Taxation": 1.3e6, "Sales": 1.0e7}},
                     "quarterly": {"Q2 2026": {"Profit after Taxation": 3.0e5}, "Q2 2025": {"Profit after Taxation": 4.0e5},
                                   "Q3 2025": {"Profit after Taxation": 3.5e5}}},
         "events": ["Board meeting on Tue 15 Dec 2026"],
         "divrec": {"status": "raised", "face": 10, "cur": {"cash": 50, "label": "FY25"}, "prev": {"cash": 30}},
         "ta": {"setup": {"label": "LEANING BUY", "side": "buy", "zone": [100.0, 103.0], "risk": 96.0, "s1": 100.0},
                "fv": {"eps_used": 10.0, "g": 0.05, "g_hist": 0.10, "coe": 0.1785, "liab_pct": 30.0, "fair": 120.0,
                       "fade": 100.0, "upside": 9, "fade_upside": -9},
                "chart": {"sma200": 115.0}},
         "news": {"items": []}}
    a = dr.assess(d, [], datetime(2026, 12, 9))
    if a["call"] != "Leaning buy":
        bad.append(f"call {a['call']}")
    if not any("down 25%" in x for x in a["watch"]):
        bad.append(f"quarter fall not flagged: {a['watch']}")
    if not any("Q3 2026 profit needs to beat Rs 350 m" in x and "15 Dec" in x for x in a["change"]):
        bad.append(f"results bar: {a['change']}")
    if not any("Rs 5.00 a share" in x for x in a["good"]):
        bad.append(f"dividend line: {a['good']}")
    sc = a["scen"]
    if not sc or abs(sc["rows"][1]["eps"] - 10.5) > 1e-9 or abs(sc["rows"][0]["eps"] - 9.0) > 1e-9:
        bad.append(f"scenario eps {sc and [r['eps'] for r in sc['rows']]}")
    d["news"]["items"] = [{"date": "2026-12-08", "title": "Regulator fines Test Ltd Rs 5bn", "source": "Dawn",
                           "scope": "company", "effect": "negative", "size": "high", "trusted": True}]
    a2 = dr.assess(d, [], datetime(2026, 12, 9))
    if a2["call"] != "Wait" or not a2["held"]:
        bad.append("serious news did not hold the call at Wait")
    t = dr.summary_text(d, a2, html=False)
    if "Test Ltd (TST) at Rs 110.00: wait" not in t or "not investment advice" not in t:
        bad.append("summary text")
    for w in ("delve", "robust", "notably", "landscape", "In summary", "Overall,"):
        if w.lower() in t.lower():
            bad.append(f"AI-sounding word '{w}' in the summary")
    d["profile"]["annual"]["2025"]["Profit after Taxation"] = -5.0e4
    if dr.assess(d, [], datetime(2026, 12, 9))["short"].split(".")[0] != "Profits have been patchy":
        bad.append("loss year not described as patchy")
    return bad


def stocknews_tests() -> list[str]:
    """Research news (stocknews.py): legal-name match, peers kept, 30-day window, AI reading checked, rules fallback."""
    from . import newsrisk, stocknews
    bad = []

    def ok(name, cond):
        if not cond:
            bad.append(name)

    def row(t, d="2026-12-08", s="Business Recorder"):
        return {"title": t, "date": d, "source": s}
    company = [row("Systems Limited approves up to 49% investment in US spin-off"),
               row("Elbit Systems Ltd. wins $150M in contracts"),
               row("Pakistan's Systems Ltd to buy 49% in Visionet spin-off", "2026-11-20"),
               row("SYS Technical Analysis - Systems Ltd", s="Investify"),
               row("Systems Limited old news", "2026-10-01")]
    sector = [row("Pakistan's IT exports to UAE rise 41% to $536 million", "2026-12-09", "UrduPoint"),
              row("NetSol Technologies posts record IT exports revenue in Pakistan"),
              row("PTA calls for lower telecom taxes in Pakistan", "2026-12-08")]
    fake = lambda q: company if ("Limited" in q or "Systems" in q) else sector  # noqa: E731
    items = stocknews.gather("SYS", "Systems Limited", "TECHNOLOGY & COMMUNICATION", ["NetSol Technologies"],
                             today="2026-12-09", search=fake)
    t = [i["title"] for i in items]
    ok("legal name found, lookalike and data pages dropped",
       "Systems Limited approves up to 49% investment in US spin-off" in t and not any("Elbit" in x or "Technical" in x for x in t))
    ok("30-day window", "Pakistan's Systems Ltd to buy 49% in Visionet spin-off" in t and "Systems Limited old news" not in t)
    ok("peer item kept as peer", any(i["scope"] == "peer" and "NetSol" in i["title"] for i in items))
    ok("a call for lower taxes is no risk", not newsrisk.check("SYS", "Systems Limited", "TECHNOLOGY & COMMUNICATION", [],
                                                                search=lambda q: sector[2:], today="2026-12-09")["risk"])
    ans = {"items": [{"i": 1, "relevant": True, "effect": "mixed", "size": "high",
                      "why": "Adds revenue but SYS keeps only 25.3% of the profit."},
                     {"i": 2, "relevant": True, "effect": "positive", "size": "medium",
                      "why": "Exports to the UAE rose 99% this year."},
                     {"i": 3, "relevant": False, "effect": "neutral", "size": "low", "why": "x"}],
           "balance": "Deal news dominates."}
    facts = "SYS would own 25.3% of Systems West."
    out = stocknews.read("SYS", "Systems Limited", "TECH", facts, items, {}, call=lambda p: ans)
    ok("AI reading kept, sorted high first", out["by"] == "ai" and out["items"][0]["size"] == "high")
    ok("number not in the sources -> sentence dropped", any(x["why"] == "" and x["effect"] == "positive" for x in out["items"]))
    ok("not relevant dropped", len(out["items"]) == 2)
    rules = stocknews.read("SYS", "Systems Limited", "TECH", facts, items, {}, call=lambda p: None)
    ok("no AI -> headline tone", rules["by"] == "rules" and rules["items"] and all(x["why"] == "" for x in rules["items"]))
    ok("lines and summary", stocknews.lines(out, 2) and "relevant items" in stocknews.summary_line(out))
    return bad


def news_risk_tests() -> list[str]:
    """Trade-card news check (newsrisk.py) on the real 3-4 Dec 2026 headlines, offline (search replaced)."""
    from . import newsrisk
    bad = []

    def ok(name, cond):
        if not cond:
            bad.append(name)

    def row(t, d="2026-12-04", s="news"):
        return {"title": t, "date": d, "source": s}
    sector = [row("FCC upholds Punjab's 6% cement royalty", s="Mettis Global"),
              row("Pioneer Cement seeks policy intervention over Pakistan solar storage duty dispute"),
              row("Pakistan's cement sales hit five-year November high of 4.3 million tonnes"),
              row("FCC to announce verdict in Punjab cement royalty case tomorrow", "2026-12-03"),
              row("India raises cement duty"),
              row("Super tax on cement makers upheld", "2026-10-01")]
    company = [row("Maple Leaf Foods names COO"), row("Maple Leaf Cement profit rises 36%")]
    fake = lambda q: sector if "royalty OR" in q else company  # noqa: E731
    r = newsrisk.check("MLCF", "Maple Leaf Cement Factory", "CEMENT", ["Pioneer Cement", "Lucky Cement"],
                       search=fake, today="2026-12-04")
    titles = [i["title"] for i in r["items"]]
    ok("royalty ruling is a sector risk", r["risk"] and r["negative"][0]["title"].startswith("FCC upholds"))
    ok("peer's own news dropped", not any("Pioneer" in t for t in titles))
    ok("Maple Leaf Foods dropped, Maple Leaf Cement kept",
       "Maple Leaf Foods names COO" not in titles and "Maple Leaf Cement profit rises 36%" in titles)
    ok("foreign and old items dropped", not any("India" in t or "Super tax" in t for t in titles))
    ok("announcement of a hearing is not a risk", all("tomorrow" not in i["title"] for i in r["negative"]))
    calm = newsrisk.check("MLCF", "Maple Leaf Cement Factory", "CEMENT", [], search=lambda q: sector[2:3],
                          today="2026-12-04")
    ok("good sector news is no risk", not calm["risk"] and calm["items"])
    p = {"status": "READY", "why": "", "level": "Low", "alloc": (4, 5)}
    newsrisk.apply(p, r)
    ok("risk turns the card to WAIT, High, 2-3%", p["status"] == "WAIT" and p["level"] == "High" and p["alloc"] == (2, 3))
    banks = [row("US targets Pakistani bank's dollar operations over sanctions evasion"),
             row("Govt imposes 10% extra tax on banks")]
    rb = newsrisk.check("MEBL", "Meezan Bank", "COMMERCIAL BANKS", [], search=lambda q: banks if "OR" in q and "banks" in q
                        else [row("IHC dismisses Meezan Bank petition against super tax")], today="2026-12-04")
    ok("one bank's story is not the sector's", all("Pakistani bank's" not in i["title"] for i in rb["negative"]))
    ok("bank tax and company court loss flagged", len(rb["negative"]) == 2)
    ok("tone rules", newsrisk.tone("Govt cuts cement duty") == "positive" and newsrisk.tone("Govt imposes levy") == "negative")
    rf = newsrisk.check("ATRL", "Attock Refinery", "REFINERY", [], today="2026-12-04", search=lambda q: [] if "OR" not in q
                        or "refiner" not in q else [row("Czech-Polish Dispute Over Refinery Tax Reaches EU")])
    ok("a foreign sector story without Pakistan words is not a risk", not rf["risk"])
    return bad


def holdwatch_tests() -> list[str]:
    """Holdings news watch (holdwatch.py): morning summary, new-only alerts, 30-minute spacing, no portfolio."""
    from datetime import datetime as _dt

    from . import holdwatch
    from .common import PKT
    bad = []

    def ok(name, cond):
        if not cond:
            bad.append(name)

    class St:
        data: dict = {}
    neg = {"title": "FCC upholds Punjab's 6% cement royalty", "date": "2026-12-04", "source": "Mettis Global",
           "scope": "sector", "tone": "negative"}
    fake = {"LUCK": {"items": [neg], "negative": [neg], "risk": True}, "FFC": {"items": [], "negative": [], "risk": False}}
    old_h, old_s, old_e = holdwatch.holdings, holdwatch.scan, holdwatch._events
    holdwatch.holdings = lambda: ["FFC", "LUCK"]
    holdwatch.scan = lambda syms, now, check=None: {s: fake[s] for s in syms}
    holdwatch._events = lambda syms, now: {"FFC": ["board meeting Tue 08 Dec"]}
    cfg = {"hold_watch": {"enabled": True, "morning": "08:15", "every_minutes": 30}}
    try:
        st = St()
        st.data = {}
        early = holdwatch.check(_dt(2026, 12, 7, 8, 0, tzinfo=PKT), st, cfg)
        ok("nothing before the morning time", early is None)
        m = holdwatch.check(_dt(2026, 12, 7, 8, 16, tzinfo=PKT), st, cfg)
        ok("morning summary names the news and the event",
           m and "LUCK" in m and "royalty" in m and "board meeting" in m and "(new)" in m)
        ok("no repeat within 30 minutes", holdwatch.check(_dt(2026, 12, 7, 8, 30, tzinfo=PKT), st, cfg) is None)
        ok("seen news is not alerted again", holdwatch.check(_dt(2026, 12, 7, 9, 0, tzinfo=PKT), st, cfg) is None)
        neg2 = dict(neg, title="Govt imposes extra levy on cement", scope="sector")
        fake["LUCK"] = {"items": [neg, neg2], "negative": [neg, neg2], "risk": True}
        a = holdwatch.check(_dt(2026, 12, 7, 9, 31, tzinfo=PKT), st, cfg)
        ok("new negative item alerted once", a and "extra levy" in a and "royalty" not in a)
        ok("after the session nothing", holdwatch.check(_dt(2026, 12, 7, 18, 0, tzinfo=PKT), st, cfg) is None)
        holdwatch.holdings = lambda: []
        ok("no portfolio: quiet, or a hint on request",
           holdwatch.check(_dt(2026, 12, 8, 8, 20, tzinfo=PKT), St(), cfg) is None
           and "no saved portfolio" in holdwatch.check(_dt(2026, 12, 8, 8, 20, tzinfo=PKT), St(), cfg, force=True))
    finally:
        holdwatch.holdings, holdwatch.scan, holdwatch._events = old_h, old_s, old_e
    return bad


def ai_guard_tests() -> list[str]:
    """Lab AI guard (lab.ai_guard): pauses only with enough scored calls, a non-positive spread and no edge over
    momentum; notes on change."""
    from . import lab
    bad = []

    def ok(name, cond):
        if not cond:
            bad.append(name)

    def rows(n_ow, ow_r, n_uw, uw_r, n_ne=30, mom="Outperform"):
        out = []
        for view, n, r in (("Outperform", n_ow, ow_r), ("Underperform", n_uw, uw_r), ("Neutral", n_ne, 5.0)):
            out += [{"view": view, "r20": r, "date": "2026-12-01", "base": {"momentum": mom}} for _ in range(n)]
        return out
    ok("too few calls: keep", lab.ai_guard(rows(5, -3.0, 5, 4.0, 10)) == "")
    ok("too few Underperform calls: keep", lab.ai_guard(rows(30, -3.0, 4, 4.0)) == "")
    bad_rows = rows(10, -3.0, 10, 4.0)
    ok("wrong way round and no better than momentum: pause", "Outperform calls did -7.0%" in lab.ai_guard(bad_rows))
    ok("positive spread: keep", lab.ai_guard(rows(10, 4.0, 10, -3.0)) == "")
    # the real case of 28 Dec 2026: 60 calls, 2 Underperform, right 27%, both free yardsticks far ahead
    real = [{"view": "Neutral", "r20": -6.0, "sym": f"S{i % 5}", "date": "2026-12-01", "base": {"momentum": "Underperform", "scs": "Underperform"}} for i in range(45)] + \
        [{"view": "Outperform", "r20": 4.0, "sym": "S1", "date": "2026-12-01", "base": {"momentum": "Outperform", "scs": "Outperform"}} for _ in range(15)]
    ok("right 25% against 100% of the free yardsticks: pause", "it was right 25%" in lab.ai_guard(real))
    wide = [{"view": v, "r20": r, "sym": f"S{i}", "date": "2026-12-01", "base": {"momentum": "Underperform" if v == "Outperform" else "Outperform"}}
            for i in range(30) for v, r in (("Outperform", 5.0), ("Outperform", 4.0), ("Underperform", -5.0), ("Underperform", -4.0))]
    ok("an AI vote needs 100 scored calls on 15 stocks that beat the yardsticks", lab.ai_votes(wide) and not lab.ai_votes(wide[:80])
       and not lab.ai_votes(real * 3))
    st = {"calls": [], "calls_scan_ai": bad_rows}
    _, sc, notes = lab._guard_notes(st)
    ok("note when a family is paused", sc and notes and "paused" in notes[0])
    _, sc, notes = lab._guard_notes(st)
    ok("no repeat note", notes == [])
    st["calls_scan_ai"] = rows(10, 4.0, 10, -3.0)
    _, sc, notes = lab._guard_notes(st)
    ok("note when back on", sc == "" and notes and "back on" in notes[0])
    return bad


def nowcast_tests() -> list[str]:
    """Results odds (nowcast.py): next label, features from the record before the result, the fitted model's
    probability and bands, logging, scoring and the live record line."""
    import pandas as pd

    from . import nowcast as nc
    bad = []

    def ok(name, cond):
        if not cond:
            bad.append(name)
    rows = []
    eps = {"1Q25": (1.0, 0.5, "big_up"), "HY25": (1.0, 0.9, "flat"), "3Q25": (-0.5, 0.8, "to_loss"),
           "FY25": (2.0, 1.0, "big_up"), "1Q26": (1.6, 1.0, "big_up"), "HY26": (0.4, 1.0, "big_down"),
           "3Q26": (0.9, -0.5, "turnaround"), "FY26": (2.1, 2.0, "flat")}
    for i, (lab, (q, ly, cls)) in enumerate(eps.items()):
        rows.append({"label": lab, "kind": lab[:2], "date": pd.Timestamp("2025-01-01") + pd.Timedelta(days=90 * i),
                     "eps_q": q, "eps_q_ly": ly, "cls": cls, "yoy_q": (q / ly - 1) if ly > 0 else None})
    h = pd.DataFrame(rows)
    ok("next after FY is 1Q of the next year", nc.next_label(h, "FY26") == "1Q27")
    ok("next after 3Q is the company's annual kind", nc.next_label(h, "3Q26") == "FY26")
    f = nc.features(h, "1Q27")
    ok("previous result", f["prev_good"] == 0.0 and f["prev2_good"] == 1.0 and abs(f["prev_yoy"] - 0.05) < 1e-9)
    ok("good rate of the last 8", abs(f["good_rate8"] - 4 / 8) < 1e-9)
    ok("same quarter a year earlier", f["ly_loss"] == 0.0 and abs(f["ly_yoy"] - 0.6) < 1e-9 and f["annual"] == 0.0)
    f2 = nc.features(h, "FY26")       # the result itself is never used
    ok("result itself excluded", f2["prev_good"] == 1.0)
    ok("median case about 20%", 0.15 < nc.prob({}) < 0.25)
    strong = nc.prob({"prev_good": 1, "prev2_good": 1, "good_rate8": 0.8, "ly_loss": 1, "ly_yoy": -0.9, "prev_yoy": 1.5})
    ok("strong record -> high odds", strong > 0.7 and nc.band(strong) == 69)
    ok("bands", nc.band(0.1) == 14 and nc.band(0.6) == 57)

    class St:
        def __init__(self):
            self.data = {}
    st = St()
    nc.log_pred(st, "ABC", "1Q27", 0.62, "2026-12-07")
    nc.log_pred(st, "ABC", "1Q27", 0.10, "2026-12-08")
    ok("logged once", st.data["nowcast_log"]["ABC:1Q27"]["p"] == 0.62)
    st.data["nowcast_log"]["ABC:1Q27"]["ts"] -= 2 * 86400
    h2 = pd.concat([h, pd.DataFrame([{"label": "1Q27", "kind": "1Q", "date": pd.Timestamp("2027-01-01"),
                                      "eps_q": 3.0, "eps_q_ly": 1.6, "cls": "big_up", "yoy_q": 0.875}])])
    nc.score(st, company=lambda s: h2)
    ok("scored when the result is out", st.data["nowcast_log"]["ABC:1Q27"].get("good") == 1.0)
    for i in range(12):
        st.data["nowcast_log"][f"X{i}:1Q27"] = {"p": 0.6 if i < 6 else 0.1, "good": 1.0 if i < 4 else 0.0, "ts": 1}
    ok("record line", "13 scored" in nc.record(st) and "67% strong (7)" not in nc.record(st))
    return bad


def moneysys_tests() -> list[str]:
    """Money System (moneysys.py): month-end detection, 10-month filter, slot accounting by hand, switch to
    T-bills, the list rule, and a full run (start + month-end message)."""
    from datetime import date as _d

    import pandas as pd

    from . import moneysys as m
    bad = []

    def ok(name, cond):
        if not cond:
            bad.append(name)
    hol = lambda d: "x" if (d.month, d.day) in ((12, 25), (5, 1)) else None  # noqa: E731
    ok("31 Dec is a month end", m.month_end_session(_d(2026, 12, 31), hol))
    ok("30 Dec is not", not m.month_end_session(_d(2026, 12, 30), hol))
    ok("Fri 27 Nov 2026 with Mon 30 Nov ahead is not", not m.month_end_session(_d(2026, 11, 27), hol))
    ok("Thu 30 Apr 2026 (1 May holiday) is", m.month_end_session(_d(2026, 4, 30), hol))
    t = m.trend(pd.Series([float(x) for x in range(1, 11)]))
    ok("filter in above the 10-month average", t["in"] and t["avg"] == 5.5)
    ok("filter out below", not m.trend(pd.Series([10.0] * 9 + [9.0]))["in"])
    ok("too short = no decision", m.trend(pd.Series([1.0] * 9)) is None)
    st = {"in": True, "units": {"A": 0.005, "B": 0.005}, "cash": 0.0, "slots": [], "last_px": {}, "list": ["A", "B"]}
    px = {"A": 100.0, "B": 100.0, "S": 100.0}
    d0 = pd.Timestamp("2027-01-04")
    ev = m.step(st, d0, px, px, 0.0, [{"sym": "S", "tier": "Mid", "why": "x", "prio": 1}])
    ok("slot opened with 10% of the portfolio", ev and "slot opened: S" in ev[0] and abs(st["units"]["A"] - 0.0045) < 1e-12)
    for k in range(1, m.H):
        ev = m.step(st, d0 + pd.Timedelta(days=k), px, px, 0.0, [])
    ok("slot closed after 60 sessions, money back to the base, costs by hand",
       ev and "slot closed: S" in ev[0] and not st["slots"] and abs(st["nav"] - 0.998604) < 1e-9)
    m.step(st, d0 + pd.Timedelta(days=70), px, px, 0.0, [], decide=lambda d: {"in": False, "close": 1, "avg": 2, "gap": -0.5})
    ok("month-end below the line -> switch pending", st.get("pending") == "out")
    m.step(st, d0 + pd.Timedelta(days=71), px, px, 0.001, [])
    ok("base sold at the open (0.4%), cash earns T-bill interest",
       not st["in"] and not st["units"] and abs(st["cash"] - 0.998604 * 0.996 * 1.001) < 1e-9)
    m.step(st, d0 + pd.Timedelta(days=72), px, px, 0.0, [], decide=lambda d: {"in": True, "close": 3, "avg": 2, "gap": 0.5})
    m.step(st, d0 + pd.Timedelta(days=73), px, px, 0.0, [], new_list=lambda: ["A", "B"])
    ok("bought back the list", st["in"] and set(st["units"]) == {"A", "B"})
    uni = pd.DataFrame({"gro": [1, .9, .8, .7, .6, -1], "mom": [1, .9, .8, .7, .6, 1], "vol": [.1, .2, .3, .4, .5, .1],
                        "ttm": [1, 1, 1, 1, 1, -1], "sector": ["X", "X", "X", "Y", "Z", "Z"], "name": ["a"] * 6},
                       index=["P1", "P2", "P3", "P4", "P5", "LOSS"])
    lst = m.picks(uni)
    ok("list: max 2 a sector, no loss-makers", lst[:2] == ["P1", "P2"] and "P3" not in lst and "LOSS" not in lst)
    days = pd.bdate_range("2026-11-23", "2026-12-04")
    rows = [{"date": d, "sym": s, "ac": 100.0, "ao": 100.0} for d in days for s in ("A", "B", "C")]
    df = pd.DataFrame(rows)
    kse = pd.Series([100.0 + i for i in range(12)], index=pd.date_range("2026-01-31", periods=12, freq="ME"))
    kse = pd.concat([kse, pd.Series(120.0, index=days)]).sort_index()
    kse = kse[~kse.index.duplicated(keep="last")]

    class S:
        out = []

        def send_admin(self, t):
            self.out.append(t)
        send = send_admin
    old = m.PATH
    import tempfile
    from pathlib import Path
    m.PATH = Path(tempfile.mkdtemp()) / "ms.json"
    try:
        snd = S()
        m.run(df[df.date <= days[-6]], days[-6], snd, {}, {}, kse=kse, rf_annual=0.12, list_fn=lambda: ["A", "B", "C"] * 4, holiday=hol)
        ok("start message", snd.out and "Money System started" in snd.out[0])
        st2 = m.run(df, days[-1], snd, {"log": [{"date": f"{days[-3]:%Y-%m-%d}", "sig": "results_momentum", "chart": "confirm",
                                                 "sym": "C", "tier": "Mid"}]}, {}, kse=kse, rf_annual=0.12,
                    list_fn=lambda: ["A", "B", "C"] * 4, holiday=hol)
        ok("catches up and opens the slot from a logged signal", st2 and any(p["sym"] == "C" for p in st2["slots"]))
        st3 = m.run(pd.concat([df, pd.DataFrame([{"date": pd.Timestamp("2026-12-31"), "sym": s, "ac": 100.0, "ao": 100.0}
                                                 for s in ("A", "B", "C")])]), pd.Timestamp("2026-12-31"), snd, {}, {},
                    kse=pd.concat([kse, pd.Series([130.0], index=[pd.Timestamp("2026-12-31")])]), rf_annual=0.12,
                    list_fn=lambda: ["A", "B", "C"] * 4, holiday=hol)
        ok("month-end message with the quarterly rebuild", st3 and any("month-end check" in x and "Quarterly rebuild" in x for x in snd.out))
    finally:
        m.PATH = old
    return bad


def core20_tests() -> list[str]:
    """Core 20 (core20.py): sector cap, trade costs by hand, month-end switch to T-bills and back, a full run;
    Conviction market gate / market-trend exit (conviction.market, market_exit)."""
    import tempfile
    from datetime import date as _d
    from pathlib import Path

    import pandas as pd

    from . import conviction as cv
    from . import core20 as c
    bad = []

    def ok(name, cond):
        if not cond:
            bad.append(name)
    sc = pd.Series([9, 8, 7, 6, 5, 4.0], index=["A", "B", "C", "D", "E", "F"])
    ok("max 3 a sector, highest first", c.choose(sc, {"A": "X", "B": "X", "C": "X", "D": "X", "E": "Y", "F": "Y"}, n=5)
       == ["A", "B", "C", "E", "F"])
    st = {"units": {}, "cash": 1.0, "last_px": {}, "entry": {}}
    px = {"A": 10.0, "B": 20.0}
    t = c.trade(st, px, True, ["A", "B"])
    ok("first buy: 0.4% cost on everything", abs(c.nav_at(st, px) - 0.996) < 1e-12 and abs(st["units"]["A"] - 0.0498) < 1e-12
       and abs(t - 0.5) < 1e-12)
    c.trade(st, px, False, [])
    ok("sell all to cash: another 0.4%", abs(st["cash"] - 0.996 * 0.996) < 1e-12 and not st["units"])
    st = {"units": {}, "cash": 1.0, "last_px": {}, "entry": {}}
    d0 = pd.Timestamp("2027-01-29")
    c.step(st, d0, px, px, 0.0, lambda d: {"in": True, "list": ["A", "B"], "close": 2, "avg": 1, "gap": 1.0})
    ok("decision pending after the close", st.get("pending", {}).get("in") is True)
    c.step(st, d0 + pd.Timedelta(days=1), px, {"A": 11.0, "B": 20.0}, 0.0, lambda d: None)
    ok("traded at the next open, valued at the close", st["in"] and abs(st["nav"] - (0.0498 * 11 + 0.0249 * 20)) < 1e-9)
    c.step(st, d0 + pd.Timedelta(days=2), px, px, 0.001, lambda d: {"in": False, "list": [], "close": 1, "avg": 2, "gap": -.5})
    c.step(st, d0 + pd.Timedelta(days=3), px, px, 0.001, lambda d: None)
    ok("trend down -> T-bills, cash earns the rate", not st["in"] and not st["units"]
       and abs(st["cash"] - 0.996 * 0.996 * 1.001) < 1e-9)
    hol = lambda d: None  # noqa: E731
    days = pd.bdate_range("2026-12-21", "2027-01-08")
    df = pd.DataFrame([{"date": d, "sym": s, "ac": 100.0, "ao": 100.0} for d in days for s in "ABCDEFGHIJKL"])
    kse = pd.Series([100.0 + i for i in range(14)], index=pd.date_range("2025-11-30", periods=14, freq="ME"))
    kse = pd.concat([kse, pd.Series(130.0, index=days)]).sort_index()
    kse = kse[~kse.index.duplicated(keep="last")]

    class S:
        out = []

        def send_admin(self, t):
            self.out.append(t)
        send = send_admin
    old = c.PATH
    c.PATH = Path(tempfile.mkdtemp()) / "c20.json"
    try:
        snd = S()
        c.run({}, df[df.date <= days[2]], days[2], snd, kse=kse, rf_annual=0.12, list_fn=lambda d: list("ABCDEFGHIJKL"), holiday=hol)
        ok("start message with the list", snd.out and "Core 20 portfolio" in snd.out[0] and "trend UP" in snd.out[0])
        st2 = c.run({}, df, days[-1], snd, kse=kse, rf_annual=0.12, list_fn=lambda d: list("ABCDEFGHIJKL"), holiday=hol)
        ok("invested after the next open", st2["in"] and len(st2["units"]) == 12)
        ok("missed 31 Dec month end decided at the next run", any("month end" in x for x in snd.out[1:]))
    finally:
        c.PATH = old
    k = pd.Series([100.0] * 200 + [110.0, 90.0], index=pd.bdate_range("2026-01-01", periods=202))
    mk = cv.market(k, k.index[-1])
    ok("market: under the 200-day today, above yesterday", mk and not mk["up"] and mk["was_up"])
    book = [{"sym": "X", "date": "2026-12-01", "close": 50.0, "status": "open", "grade": "A"},
            {"sym": "Y", "date": "2026-12-01", "close": 50.0, "status": "open", "grade": "B"}]
    pdf = pd.DataFrame([{"date": k.index[-1], "sym": "X", "c": 55.0}])
    ex = cv.market_exit(book, mk, pdf, k.index[-1])
    ok("market-trend exit for open A calls only", len(ex) == 2 and "X" in ex[1] and "+10.0%" in ex[1] and book[0].get("mx")
       and not book[1].get("mx"))
    ok("exit only once", cv.market_exit(book, mk, pdf, k.index[-1]) == [])
    ok("no exit while the market is up", cv.market_exit(book, cv.market(k[:-1], k.index[-2]), pdf, k.index[-2]) == [])
    _ = _d
    return bad


def conviction_tests() -> list[str]:
    """Conviction Stack: grades from the four tested checks, reaction session, results lookup, the evening scan
    with stand-ins (card sent for A, news risk holds it back, B listed), follow-up and the guard."""
    import pandas as pd

    from . import conviction as cv
    bad = []

    def ok(name, cond):
        if not cond:
            bad.append(name)
    g = cv.grade
    ok("all four -> A", g("big_up", 0.07, False, 0.85, 0.05, False, "Mid", True)[0] == "A")
    ok("stage 2 counts as chart", g("turnaround", 0.06, True, 0.40, 0.05, False, "Small", True)[0] == "A")
    ok("reaction 4% -> B", g("big_up", 0.04, True, 0.9, 0.05, False, "Mid", True)[0] == "B")
    ok("run-up 20% -> B", g("big_up", 0.08, True, 0.9, 0.20, False, "Mid", True)[0] == "B")
    ok("one extra check -> C", g("big_up", 0.04, False, 0.5, 0.05, False, "Mid", True)[0] == "C")
    ok("stage 4 -> C", g("big_up", 0.08, False, 0.9, 0.05, True, "Mid", True)[0] == "C")
    ok("weak result -> none", g("up", 0.08, True, 0.9, 0.05, False, "Mid", True)[0] == "")
    ok("large cap -> none", g("big_up", 0.08, True, 0.9, 0.05, False, "Large", True)[0] == "")
    ok("up 2% -> none", g("big_up", 0.02, True, 0.9, 0.05, False, "Mid", True)[0] == "")
    ses = [pd.Timestamp(d) for d in ("2026-12-03", "2026-12-04", "2026-12-07")]
    ok("in-session result reacts the same day", cv._reaction_day(pd.Timestamp("2026-12-04"), False, ses) == ses[1])
    ok("after-hours Friday reacts Monday", cv._reaction_day(pd.Timestamp("2026-12-04"), True, ses) == ses[2])
    comp = lambda sym: pd.DataFrame([{"date": pd.Timestamp("2026-12-04"), "after_hours": True, "label": "1Q27",  # noqa: E731
                                      "kind": "1Q", "cls": "big_up", "eps_q": 3.0, "eps_q_ly": 1.5}])
    r = cv.result_on("XYZ", ses[2], ses, comp)
    ok("result found for its reaction session", r and r["label"] == "1Q27")
    ok("not for another session", cv.result_on("XYZ", ses[1], ses, comp) is None)
    # synthetic market: 60 liquid mid caps over 300 sessions; XYZ strong, ABC weak chart; XYZ and ABC report
    days = pd.bdate_range("2025-10-01", periods=300)
    rows = []
    for k in range(60):
        sym = "XYZ" if k == 0 else "ABC" if k == 1 else f"S{k:02d}"
        for i, d in enumerate(days):
            px = 100 * (1 + (0.002 if k == 0 else -0.001 if k == 1 else 0.0003 * (k % 7)) * i)
            chg = 0.0
            if i == len(days) - 1 and k in (0, 1):
                px, chg = px * 1.08, 0.08
            rows.append({"date": d, "sym": sym, "o": px, "h": px, "l": px, "c": px, "ac": px, "ao": px, "ah": px,
                         "al": px, "chg": chg, "val": 5e6, "adtv20": 5e6, "tier": "Mid", "limit": 0.10,
                         "lock_up": False, "vx": 1.0})
    f = pd.DataFrame(rows)
    from . import ta
    f = ta.features(f)
    sess = days[-1]
    comp2 = lambda sym: pd.DataFrame([{"date": sess, "after_hours": False, "label": "2Q27", "kind": "HY",  # noqa: E731
                                       "cls": "big_up", "eps_q": 2.0, "eps_q_ly": 1.0}]) if sym in ("XYZ", "ABC") else None
    cands = cv.candidates(f, sess, comp2)
    grades = {c["sym"]: c["grade"] for c in cands}
    ok("strong chart -> A, weak chart -> not A", grades.get("XYZ") == "A" and grades.get("ABC") in ("B", "C"))

    class S:
        def __init__(self):
            self.photos, self.admin = [], []

        def send_admin_photo(self, png, cap, name="", buttons=None):
            self.photos.append(cap)

        def send_photo(self, png, cap, name=""):
            self.photos.append(cap)

        def send_admin(self, t):
            self.admin.append(t)
    s, st = S(), {}
    import pipeline.cards as cards_mod
    real = cards_mod.alert_card
    cards_mod.alert_card = lambda *a, **k: b"png"
    try:
        cv.scan({}, f, sess, s, st, company=comp2, news_fn=lambda *a: {"items": [], "negative": [], "risk": False},
                name_fn=lambda sym: sym)
        ok("A call sent as a card", len(s.photos) == 1 and "Conviction call: XYZ" in s.photos[0])
        ok("A logged, open", any(e["sym"] == "XYZ" and e["grade"] == "A" and e["status"] == "open" for e in st["conviction"]))
        ok("summary to the owner", s.admin and "XYZ" in s.admin[0])
        s2, st2 = S(), {}
        neg = {"items": [], "negative": [{"date": "2026-12-01", "title": "Court upholds royalty", "source": "Dawn",
                                          "scope": "company", "tone": -1}], "risk": True}
        cv.scan({}, f, sess, s2, st2, company=comp2, news_fn=lambda *a: neg, name_fn=lambda sym: sym)
        ok("news risk holds the card back", not s2.photos and any(e["grade"] == "A-held" for e in st2["conviction"]))
        ok("held-back reason told", s2.admin and "HELD BACK" in s2.admin[0])
        s3 = S()
        cv.scan({}, f, sess, s3, st, company=comp2, news_fn=lambda *a: None, name_fn=lambda sym: sym)
        ok("once a day", not s3.photos)
    finally:
        cards_mod.alert_card = real
    book = [{"grade": "A", "status": "closed", "edge": -0.02} for _ in range(40)]
    ok("guard pauses after 40 poor calls", cv.guard(book).startswith("paused"))
    ok("guard keeps going on a good record", cv.guard([{"grade": "A", "status": "closed", "edge": 0.05}] * 40) == "")
    ok("record line", "A calls: 40" in cv.record(book))
    return bad


def eventstats_tests() -> list[str]:
    """'What history says' (eventstats.py): first move of a run, the card from the committed stats file."""
    from datetime import datetime as _dt

    from . import eventstats
    from .common import PKT
    from .pf import data as pfd
    bad = []

    def ok(name, cond):
        if not cond:
            bad.append(name)
    old = pfd.POLICY
    try:
        pfd.POLICY = [("2025-01-01", 12.0), ("2025-03-01", 11.0), ("2025-06-01", 12.0)]
        ok("cut after a hike = first of a run", eventstats.first_of_run("cut", 12.0, {"policy_rate": 12.0}))
        ok("hike after a hike = later", not eventstats.first_of_run("hike", 12.0, {"policy_rate": 12.0}))
        pfd.POLICY = [("2025-01-01", 12.0), ("2025-03-01", 11.0)]
        ok("cut after a cut = later", not eventstats.first_of_run("cut", 11.0, {"policy_rate": 11.0}))
        ok("decision missing from the table: state rate joins the schedule (cut to 10, then a hike = first)",
           eventstats.first_of_run("hike", 10.0, {"policy_rate": 10.0}) is True)
    finally:
        pfd.POLICY = old
    S = eventstats.stats()
    ok("stats file present", bool(S.get("cut")) and bool(S.get("hike")) and bool(S.get("base")))
    if S.get("cut"):
        ok("cuts: first + later = all", S["cut"]["first"]["n"] + S["cut"]["later"]["n"] == S["cut"]["n"])
        ok("base 60-session rise share sane", 0.4 < S["base"]["60"]["up"] < 0.9)
        spec, text = eventstats.rate_card({}, "cut", False, _dt(2026, 12, 15, tzinfo=PKT))
        ok("cut card: KSE-100 tiles + note", len(spec["stats"]) == 3 and "not independent" in spec["why"])
        held = {eventstats._name(k) for k, v in S["cut"]["sectors"].items() if v.get("60", {}).get("held")}
        ok("only sectors that held both halves (plus banks)", all(r[0] in held | {"Banks"} for r in spec["rows"]))
        spec, _ = eventstats.rate_card({}, "cut", True, _dt(2026, 12, 15, tzinfo=PKT))
        ok("first cut card says small sample", "small sample" in spec["why"])
    return bad


def season_tests() -> list[str]:
    """Results season mode (season.py): reaction day, the 3% trigger (once, large caps skipped, limit warning),
    results due list, sector scoreboard, broker expectation labels."""
    from datetime import date as _d
    from datetime import datetime as _dt

    from . import expectations, season
    from .common import PKT
    bad = []

    def ok(name, cond):
        if not cond:
            bad.append(name)

    class St:
        def __init__(self):
            self.data = {}

        def flag(self, k):
            return k in self.data.setdefault("flags", {})

        def set_flag(self, k):
            self.data.setdefault("flags", {})[k] = 1
    ok("result in the session reacts the same day", season.reaction_day(_d(2026, 12, 7), "11:00 A.M") == _d(2026, 12, 7))
    ok("result after the close reacts the next session", season.reaction_day(_d(2026, 12, 7), "04:30 P.M") == _d(2026, 12, 8))
    ok("Friday evening result reacts on Monday", season.reaction_day(_d(2026, 12, 4), "05:00 P.M") == _d(2026, 12, 7))
    st = St()
    a = {"label": "1Q27", "eps": 2.0, "eps_ly": 1.0, "eps_q": 2.0, "eps_q_ly": 1.0, "yoy": 1.0, "yoy_q": 1.0,
         "cls": "big_up", "turnaround": False, "to_loss": False, "annual": False}
    for s in ("ABC", "BIG", "LOCK", "SLOW"):
        season.add(st, s, a, _d(2026, 12, 7), "11:00 A.M", today=_d(2026, 12, 7))  # fixed date (13 Dec: pruned by the real clock)
    live = {"ABC": {"trading_close": 104.0, "trading_change": 4.0}, "BIG": {"trading_close": 105.0, "trading_change": 5.0},
            "LOCK": {"trading_close": 110.0, "trading_change": 10.0}, "SLOW": {"trading_close": 101.0, "trading_change": 1.0}}
    cfg = {"results_season": {"enabled": True, "due_at": "08:25", "trigger_pct": 3.0}}
    now = _dt(2026, 12, 7, 11, 0, tzinfo=PKT)
    m = season.trigger(now, st, cfg, live=live, chart=lambda s: "Chart: stage 2 uptrend", news=lambda s, t: "",
                       large=lambda s: s == "BIG")
    ok("3% rise on a strong result alerts", m and "ABC" in m and "+4.0%" in m and "stage 2" in m)
    ok("large cap skipped", m and "BIG" not in m)
    ok("upper limit warned", m and "LOCK" in m and "locked" in m)
    ok("below 3% not yet", m and "SLOW" not in m)
    ok("once per stock", season.trigger(now, st, cfg, live=live, chart=lambda s: "", news=lambda s, t: "",
                                        large=lambda s: False) is None)
    live["SLOW"] = {"trading_close": 103.5, "trading_change": 3.5}
    m2 = season.trigger(now, st, cfg, live=live, chart=lambda s: "", news=lambda s, t: "News risk: x", large=lambda s: False)
    ok("later rise alerts then, with news risk", m2 and "SLOW" in m2 and "ABC" not in m2 and "News risk" in m2)
    ok("not on another day", season.trigger(_dt(2026, 12, 8, 11, 0, tzinfo=PKT), St(), cfg, live=live) is None)
    meet = [{"company_code": "ABC", "date": _dt(2026, 12, 7, tzinfo=PKT), "bm_time": "11:00 A.M"},
            {"company_code": "XYZ", "date": _dt(2026, 12, 8, tzinfo=PKT), "bm_time": ""},
            {"company_code": "TINY", "date": _dt(2026, 12, 7, tzinfo=PKT), "bm_time": ""},
            {"company_code": "LATE", "date": _dt(2026, 12, 10, tzinfo=PKT), "bm_time": ""}]
    st2 = St()
    st2.data["expect"] = {"XYZ:HY27": {"eps": 3.1, "label": "HY27", "src": "Topline", "ts": 1}}
    kw = dict(meetings=meet, assess=lambda s: dict(a, cls="big_up" if s == "ABC" else "flat"),
              values={"ABC": 50e6, "XYZ": 20e6, "TINY": 1e6, "LATE": 90e6}, to_beat=lambda s, x: "next: HY27",
              odds_fn=lambda s, lab: ("HY27", 0.6))
    ok("nothing before 08:25", season.due(_dt(2026, 12, 7, 8, 0, tzinfo=PKT), st2, cfg, **kw) is None)
    d = season.due(_dt(2026, 12, 7, 8, 26, tzinfo=PKT), st2, cfg, **kw)
    ok("due list: today and tomorrow, liquid only", d and "ABC" in d and "XYZ" in d and "TINY" not in d and "LATE" not in d)
    ok("due list: strong last time + repeat odds + expectation",
       d and "strong last time" in d and "41%" in d and "expected EPS 3.10" in d)
    ok("due list: results odds shown and logged", d and "odds of a strong result 57%" in d
       and "ABC:HY27" in (st2.data.get("nowcast_log") or {}))
    ok("due list once a day", season.due(_dt(2026, 12, 7, 9, 0, tzinfo=PKT), st2, cfg, **kw) is None)
    st3 = St()
    st3.data["season"] = {"A": {"yoy": 50}, "B": {"yoy": 20}, "C": {"yoy": -10}, "D": {"yoy": 5}, "E": {"yoy": 1}}
    sl = season.sector_lines(st3, {"A": "CEMENT", "B": "CEMENT", "C": "CEMENT", "D": "COMMERCIAL BANKS", "E": "X"})
    ok("sector scoreboard", sl == ["Cement: 3 reported, 2 grew EPS, median +20%"])
    p = expectations.parse("LUCK likely to clock in EPS of Rs 25.3 in 2QFY27")
    ok("broker 2Q = half-year label", p and p["label"] == "HY27" and p["eps"] == 25.3)
    p = expectations.parse("MCB expected to post an EPS of around PKR12.40 for 4QCY26")
    ok("broker 4QCY = CY label", p and p["label"] == "CY26" and p["q4"])
    return bad


def auto_units_tests() -> list[str]:
    """Autos pilot (official.auto_quarters etc.): PAMA rows one cell short, quarter units, '-' months, the
    results-due line."""
    from datetime import date as _d
    from datetime import datetime as _dt

    from . import official, season
    from .common import PKT
    from .sources import official as src
    bad = []

    def ok(name, cond):
        if not cond:
            bad.append(name)
    f = src._fill_cumulative
    ok("blank latest month (Awaited on the Prod row only) = unknown",
       f([1079, 1045, 1426, 1379, 4929, 663, 0, 2474, 3137], 5) == [1079, 1045, 1426, 1379, 4929, 663, 0, 2474, None, 3137])
    ok("this year's cumulative on its own line is rebuilt",
       f([10, 10, 10, 10, 40, 5, 5, 5, 5], 5) == [10, 10, 10, 10, 40, 5, 5, 5, 5, 20])
    ok("last year's cumulative on its own line is rebuilt",
       f([10, 10, 10, 10, 5, 5, 5, 5, 20], 5) == [10, 10, 10, 10, 40, 5, 5, 5, 5, 20])
    g = [{"sym": "INDU", "m_now": [1, 2, 3, 40], "m_ly": [1, 1, 1, 50]},
         {"sym": "SAZEW", "m_now": [663, 0, 2474, None], "m_ly": [1079, 1045, 1426, 1379]},
         {"sym": "", "m_now": [1, 1, 1, 1], "m_ly": [1, 1, 1, 1]}]
    u = official.auto_quarters({"months": 4, "year": 2026, "month": 10, "label": "October 2026", "groups": g})
    ok("quarter so far: Oct-Dec, one month", list(u) == ["INDU"] and u["INDU"]["q"] == "Oct-Dec 2026"
       and u["INDU"]["months"] == 1 and u["INDU"]["now"] == 40 and round(u["INDU"]["yoy"]) == -20
       and u["INDU"]["end"] == "2026-12-31")
    g2 = [{"sym": "HCAR", "m_now": [100, 200, 300], "m_ly": [100, 100, 100]},
          {"sym": "SAZEW", "m_now": [663, 0, 2474], "m_ly": [1079, 1049, 1429]}]
    u2 = official.auto_quarters({"months": 3, "year": 2026, "month": 9, "label": "September 2026", "groups": g2})
    ok("complete quarter, '-' month of a big seller left out", list(u2) == ["HCAR"] and u2["HCAR"]["months"] == 3
       and u2["HCAR"]["now"] == 600 and round(u2["HCAR"]["yoy"]) == 100 and u2["HCAR"]["end"] == "2026-09-30")
    u3 = official.auto_quarters({"months": 9, "year": 2027, "month": 3, "groups": [
        {"sym": "MTL", "m_now": [1] * 9, "m_ly": [2] * 9}]})
    ok("March file = Jan-Mar of the next calendar year", u3["MTL"]["q"] == "Jan-Mar 2027" and u3["MTL"]["end"] == "2027-03-31")
    ok("units line", official.units_line(u2["HCAR"]) == "PAMA units Jul-Sep 2026: 600 vs 300 a year earlier (+100%)"
       and "so far (1 of 3 months)" in official.units_line(u["INDU"]))
    n = official._units_note(u2, "September 2026")
    ok("owner note: private, tested record", n and n.admin and "(up)" in n.text and "84%" in n.text)

    class St:
        def __init__(self):
            self.data = {}

        def flag(self, k):
            return k in self.data.setdefault("flags", {})

        def set_flag(self, k):
            self.data.setdefault("flags", {})[k] = 1
    st = St()
    st.data["official"] = {"autos": {"units": {"HCAR": u2["HCAR"], "INDU": u["INDU"]}}}
    ok("units for a results meeting 3 weeks after the quarter", official.units_for(st, "HCAR", _d(2026, 10, 21)))
    ok("not 3 months later", official.units_for(st, "HCAR", _d(2027, 1, 5)) is None)
    ok("not a quarter still running", official.units_for(st, "INDU", _d(2026, 10, 21)) is None)
    meet = [{"company_code": "HCAR", "date": _dt(2026, 10, 21, tzinfo=PKT), "bm_time": ""}]
    a = {"label": "4Q26", "eps": 2.0, "eps_ly": 1.0, "eps_q": 2.0, "eps_q_ly": 1.0, "yoy": 1.0, "yoy_q": 1.0, "cls": "flat",
         "turnaround": False, "to_loss": False, "annual": False}
    d = season.due(_dt(2026, 10, 21, 8, 30, tzinfo=PKT), st, {"results_season": {"due_at": "08:25"}}, meetings=meet,
                   assess=lambda s: a, values={"HCAR": 50e6}, to_beat=lambda s, x: "", odds_fn=False)
    ok("results-due list shows the units line + tested record", d and "PAMA units Jul-Sep 2026" in d and "84%" in d)
    return bad


def archive_tests() -> list[str]:
    """Daily archive (archive.py): headlines joined with the editor's decision; decisions whose headline left the
    36-hour list are kept; other days left out."""
    from . import archive
    bad = []

    class St:
        data = {"headlines": [{"t": "A", "ts": 1000, "s": "Dawn", "u": "x", "topic": "imf", "sc": 9},
                              {"t": "B", "ts": 5000, "s": "Dawn"}],
                "news_log": [{"t": "A", "ts": 1001, "d": "posted", "why": "", "mat": 4},
                             {"t": "C", "ts": 1200, "d": "admin", "why": "untrusted", "s": "X"}]}
    rows = archive.news_rows(St, 0, 2000)
    if [r["title"] for r in rows] != ["A", "C"] or rows[0]["decision"] != "posted" or rows[1]["reason"] != "untrusted":
        bad.append("news rows: headline + decision joined, gone headline kept, other day dropped")
    return bad


def khi_tests() -> list[str]:
    """Karachi Stocks reader (sources/khi.py), offline: number and date parsing, leverage page, quarters from
    cumulative EPS, dividend line, P/E history, order flow, EPS cross-check, borrowings, the statements table and
    the 10-year rate fallback. No network: the fallback test sees an SBP figure and must not call the site."""
    from datetime import date

    from . import deepdive, fairvalue
    from .sources import khi
    bad = []
    if (khi.num("1,234.50"), khi.num("(12.3)"), khi.num("-"), khi.num("5%")) != (1234.5, -12.3, None, 5.0):
        bad.append("num: commas, brackets = negative, dash = missing, percent")
    if (khi.day("Tue, Nov 17th, 2026"), khi.day("Dec 04, 2026"), khi.day("2026-12-07")) != \
            (date(2026, 11, 17), date(2026, 12, 4), date(2026, 12, 7)):
        bad.append("day: weekday + ordinal, short month, ISO")
    html = ("<div>Updated on: Dec 04, 2026</div><td>MTS</td><td>48.20 </td><td>MFS</td><td>3.10 </td>"
            "<td>Futures Open interest</td><td>14.10 </td><td>Total</td><td>65.40 </td>"
            "<h4>Top 5 MTS Companies</h4><td>FFC</td><td>5,120.50</td><td>MLCF</td><td>2,010.25</td> Detailed View")
    lv = khi.parse_leverage(html)
    if (lv.get("as_of"), lv.get("mts_bn"), lv.get("mfs_bn"), lv.get("foi_bn"), lv.get("total_bn")) != \
            ("2026-12-04", 48.2, 3.1, 14.1, 65.4) or lv.get("top_mts", [])[:2] != [("FFC", 5120.5), ("MLCF", 2010.25)]:
        bad.append(f"leverage page parse {lv}")
    q = khi.single_quarters([{"year": 2026, "term": "3m", "eps": 10.0}, {"year": 2026, "term": "6m", "eps": 22.5},
                             {"year": 2026, "term": "9m", "eps": 30.0}, {"year": 2026, "term": "Yr", "eps": 41.0},
                             {"year": 2025, "term": "9m", "eps": 20.0}])
    if q != {"2026 Q1": 10.0, "2026 Q2": 12.5, "2026 Q3": 7.5, "2026 Q4": 11.0}:
        bad.append(f"single quarters from cumulative EPS {q} (2025 Q3 without 6m must be left out)")
    dl = khi.dividend_line([{"year": 2020 + i, "cash_pct": c, "bonus_pct": b, "rights_pct": 0}
                            for i, (c, b) in enumerate([(100, 0), (0, 10), (150, 0), (200, 0), (250, 0), (300, 0)])], 10)
    if not dl.startswith("Cash dividend in 5 of 6 years since 2020") or "Rs 0, 15, 20, 25, 30" not in dl or "bonus shares in 2021" not in dl:
        bad.append(f"dividend line: {dl}")
    if "Rs " in khi.dividend_line([{"year": 2020, "cash_pct": 0, "bonus_pct": 10, "rights_pct": 0}], 10):
        bad.append("dividend line: no rupee values when no cash dividend was paid")
    rows = [(f"d{i:03d}", 1000.0, float(5 + i % 5)) for i in range(199)] + [("d199", 1000.0, 8.0)]
    ps = khi.pe_summary(rows)
    if (ps.get("pe"), ps.get("median"), ps.get("min"), ps.get("max"), round(ps.get("pct", 0))) != (8.0, 7.0, 5.0, 9.0, 60):
        bad.append(f"P/E summary {ps}")
    if khi.pe_summary(rows[:50]):
        bad.append("P/E summary needs 120+ days")
    ticks = [{"t": f"{10 + i // 30:02d}:{i % 30 * 2:02d}", "p": 100 + (0.5 if i % 2 else 0), "cum": 1000 * i, "n": i,
              "bid": 99.9, "ask": 100.5, "bq": 500, "aq": 700, "prev": 99.0} for i in range(30)]
    of = khi.orderflow(ticks)
    # ticks 1-29 (the first only sets the start): 15 odd at 100.5 = the ask (buyer), 14 even at 100.0 = between
    # bid and ask and lower than the last trade (seller); 1,000 shares each -> buy 15/29, VWAP (15 x 100.5 + 14 x 100) / 29
    if not of or abs(of["buy_pct"] - 1500 / 29) > 0.01 or abs(of["vwap"] - 2907.5 / 29) > 0.001 or of["volume"] != 29000:
        bad.append(f"order flow quote rule / VWAP {of}")
    if khi.orderflow(ticks[:10]):
        bad.append("order flow needs 20+ snapshots")
    f = {"years": ["2025", "2024", "2023"], "EPS": [51.69, 40.0, 30.0], "PAT": [7e10, 5e10, 4e10]}
    ec = khi.eps_check({"2025": 51.70, "2024": 44.0}, f)
    if ec["matched"] != ["2025"] or [d[0] for d in ec["differ"]] != ["2024"]:
        bad.append(f"EPS cross-check {ec}")
    if khi.eps_check({"2025": 1.0}, f, consolidated=True)["matched"]:
        bad.append("EPS cross-check must skip group (consolidated) figures")
    f2 = {"years": ["2025", "2024"], "Shareholder Equity": [100e9, 90e9], "Interest Bearing Long Term Liability": [40e9, 0],
          "Interest Bearing Short Term Liability": [19e9, 0]}
    if not any("Borrowings Rs 59.0 bn = 59% of equity (2025 year end)" in x for x in khi.fin_lines(f2)):
        bad.append(f"borrowings over equity {khi.fin_lines(f2)}")
    kf = {"years": ["2025", "2024", "2023"], "bad_years": [], "Sales": [200e9, 180e9, 150e9], "PAT": [20e9, 18e9, 15e9],
          "Gross Profit": [60e9, 50e9, 40e9], "Total Assets": [300e9, 280e9, 260e9], "Shareholder Equity": [120e9, 110e9, 100e9]}
    prof = {"annual": {"2025": {"Profit after Taxation": 20e6, "Sales": 200.5e6}, "2024": {"Profit after Taxation": 18e6}}}
    t = deepdive.fin_from_khi(kf, prof)
    if not t or t["years"] != ["2023", "2024", "2025"] or t["rows"]["Profit after tax"] != [15e9, 18e9, 20e9] or t["checked"] != 3:
        bad.append(f"statements table from the site: order, rows, PSX check {t and (t['years'], t['checked'])}")
    if deepdive.fin_from_khi(kf, {"annual": {"2025": {"Profit after Taxation": 25e6}}}) is not None:
        bad.append("statements table must be refused when profit disagrees with PSX")
    if deepdive.fin_from_khi(dict(kf, **{"Shareholder Equity": [400e9, 110e9, 100e9]}), prof) is not None:
        bad.append("statements table must be refused when equity is above total assets")
    sbp = {"pib": {"yields": {"10-Y": 12.85}, "as_on": "2026-11-04"}}
    if fairvalue.with_market_rf(sbp) != sbp:
        bad.append("10-year rate: SBP's own figure must be kept (the site is only a fallback)")
    return bad


def data_tests() -> list[str]:
    """Phase 3 (Dec 2026): market calendar, PSX's closing file, PBS trade workbook, sector figures in news."""
    import io
    import zipfile
    from datetime import date, datetime

    import openpyxl

    from . import editor, marketcal
    from .common import NewsItem
    from .sources import official, psxfile
    bad = []
    # Fed calendar: second meeting day, cross-month meetings ('Apr/May 30-1') and notation votes skipped
    html = ('<div class="panel"><div class="panel-heading"><h4>2027 FOMC Meetings</h4></div>'
            '<div class="fomc-meeting"><div class="fomc-meeting__month">January</div><div class="fomc-meeting__date">26-27</div></div>'
            '<div class="fomc-meeting"><div class="fomc-meeting__month">Apr/May</div><div class="fomc-meeting__date">30-1*</div></div>'
            '<div class="fomc-meeting"><div class="fomc-meeting__month">August</div><div class="fomc-meeting__date">5 (notation vote)</div></div></div>')
    if marketcal.parse_fed(html) != ["2027-01-27", "2027-05-01"]:
        bad.append(f"Fed calendar parse {marketcal.parse_fed(html)}")
    if marketcal.holiday(date(2026, 12, 25)) != "Quaid-e-Azam Day" or marketcal.holiday(date(2027, 12, 25)):
        bad.append("holiday: 25 Dec 2026 (Friday) closed, 25 Dec 2027 (Saturday) not listed")
    may = {e["what"].split(" (")[0] for e in marketcal.regular(date(2026, 5, 4))}  # 1 May (Friday) is a holiday
    if "CPI inflation for last month" not in may:
        bad.append(f"CPI on the first WORKING day: {may}")
    thu = [e["what"] for e in marketcal.regular(date(2026, 12, 17))]
    if not any("reserves" in x for x in thu) or not any("Current account" in x for x in thu):
        bad.append(f"Thursday 17 Dec: reserves + current account, got {thu}")
    if not any(e["kind"] == "fuel" for e in marketcal.regular(date(2026, 12, 31))):
        bad.append("petrol revision on the last day of the month")
    au = marketcal.auctions({"upcoming_auctions": "MTB 09-Dec-26 PIB Auction (Fixed Rate) 16-Dec-26"})
    if au != [(date(2026, 12, 9), "T-bill auction"), (date(2026, 12, 16), "Fixed-rate PIB auction")]:
        bad.append(f"auction panel parse {au}")
    evs = marketcal.events(date(2026, 12, 7), 7, sbp_snap={"upcoming_auctions": "MTB 09-Dec-26"}, mpc=["2026-12-14"],
                           boards=[{"date": datetime(2026, 12, 8), "company_code": "FFC"}],
                           payouts=[{"date": datetime(2026, 12, 9), "company_code": "UBL", "bm_dividend": "110%"}])
    kinds = [(e["d"].day, e["kind"]) for e in evs]
    for want in ((8, "results"), (9, "auction"), (9, "payout"), (10, "data"), (11, "data")):
        if want not in kinds:
            bad.append(f"calendar week of 7 Dec misses {want}: {kinds}")
    if any(k == "policy" for _, k in kinds):
        bad.append("MPC of 14 Dec inside the week of 7-13 Dec")
    if marketcal.line(next(e for e in evs if e["kind"] == "payout"), with_day=False) != "Payout ex-dates: UBL (div 110%)":
        bad.append(f"payout line {marketcal.line(next(e for e in evs if e['kind'] == 'payout'), with_day=False)}")
    # PSX closing file: futures and other days left out, LDCP kept as the reference price
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("closing11.lis", "03DEC2026|FFC|0807|Fauji Fert|560|566|558|563.5|1200000|561.2|||\n"
                                    "03DEC2026|AGP-DEC|40|AGP Limited|0.0|0|0|153.64|0|154.4|||\n"
                                    "02DEC2026|UBL|0807|UBL|400|401|399|400.5|100|399|||\n")
    rows = psxfile.parse(buf.getvalue(), date(2026, 12, 3))
    if [(r["sym"], r["c"], r["ref"], r["v"]) for r in rows] != [("FFC", 563.5, 561.2, 1200000)]:
        bad.append(f"PSX closing file parse {rows}")
    # PBS trade workbook: tables read, exports - imports must equal the balance
    def wb(balance_now: float) -> bytes:
        w = openpyxl.Workbook()
        ws = w.active
        ws.append(["  November, 2026"])
        for t in ("Table-1: Monthly Trend (MoM)", "Table-2: Yearly Trend (YoY)", "Table-3: Cumulative Trend "):
            ws.append([t])
            ws.append(["Exports", 781345, 2825, 679556, 2420, 14.98, 16.74])
            ws.append(["Imports", 1938143, 6997, 1491677, 5306, 29.93, 31.87])
            ws.append(["Balance of Trade (Trade Deficit)", -1156798, balance_now, -812121, -2886, 42.44, 44.56])
        b = io.BytesIO()
        w.save(b)
        return b.getvalue()
    d = official.parse_trade(wb(-4172))
    if not d or d["label"] != "November 2026" or d["fy"] != "FY27" or d["n_months"] != 5 or \
            d["yoy"]["exports"]["pct"] != 16.74 or d["yoy"]["balance"]["now"] != -4172:
        bad.append(f"PBS trade parse {d}")
    if official.parse_trade(wb(-4000)) is not None:
        bad.append("PBS trade: a balance that does not add up must be refused")
    # monthly sector figures: recognised, car sales left to the PAMA card, forecasts / prices not
    cases = {"OMC sales dip 1pc in November as diesel demand remains under pressure: AHL": "oil",
             "Cement despatches rise 12% YoY in November 2026": "cement", "Urea offtake falls 20pc in October": "fertilizer",
             "Car sales jump 40% in November": "", "Cement makers may raise prices": "", "Petrol price cut by Rs 5 from December 1": ""}
    for t, want in cases.items():
        if editor.sector_figure(t) != want:
            bad.append(f"sector figure {t!r}: {editor.sector_figure(t)!r}")

    class _St:
        data = {"official": {}, "flags": {}}

        def flag(self, k):
            return k in self.data["flags"]

        def set_flag(self, k):
            self.data["flags"][k] = 1
    st = _St()
    it = NewsItem(title="OMC sales dip 1pc in November as diesel demand remains under pressure: AHL", url="u", source="Business Recorder")
    ai = {"relevant": True, "stale": False, "kind": "analysis", "same_event": "", "materiality": 3, "confirmed": True}
    first, second = editor.after_ai(it, ai, "ok", st, {}), editor.after_ai(it, ai, "ok", st, {})
    if first != "" or "already posted" not in second:
        bad.append(f"sector figures: first {first!r}, second {second!r}")
    tr = NewsItem(title="Trade deficit widens 45% to $4.17bn in November", url="u", source="Dawn")
    tx = NewsItem(title="Textile exports and imports: textile exports up 8% in November", url="u", source="Dawn")
    if not editor.official_covered(tr, st, {}) or editor.official_covered(tx, st, {}):
        bad.append("trade news covered by the PBS card (textile exports stay news)")
    # 29 Dec 2026: an inflation story that mentions fuel is not a fuel price story; the fuel rule itself still holds
    for t, held in (("Pakistan's inflation projected at 9.75-10.25% in December despite falling fuel prices", False),
                    ("Govt keeps petrol, diesel rates unchanged", True), ("Petrol price cut by Rs5 per litre", True)):
        if bool(editor.official_covered(NewsItem(title=t, url="u", source="Dawn"), st, {})) != held:
            bad.append(f"fuel card rule: {t}")
    # plants that stop, restart or close leave at once; routine notices do not
    from . import watchers
    for t, now_ in (("Suspension of RLNG Supply to Urea Plant", True), ("Temporary Shutdown of Plant", True),
                    ("Resumption of Production", True), ("Closure of Textile Division", True), ("Material Information", True),
                    ("Unusual Movement in Volume of the Shares of Agritech Limited", False),
                    ("Closure of Share Transfer Books", False), ("Suspension of Trading in Shares of the Company's Units", False),
                    ("Rescheduling of the Redemption Date of the Term Finance Certificates", False), ("Closing of Annual Accounts", False)):
        if watchers._urgent_filing(t) != now_:
            bad.append(f"urgent filing: {t}")
    return bad


def live() -> list[str]:
    """The sources still look the way the code expects (a changed website is caught here)."""
    from . import checks
    from .sources import scs, scs_deep
    bad = []
    act = {r["company_code"].strip(): r for r in scs.daily_activity() if r.get("company_code")}
    for sym in ("FFC", "OGDC"):
        sn = scs_deep.snapshot(sym)
        if not sn:
            bad.append(f"{sym}: snapshot could not be read")
            continue
        for k in ("price", "bv", "pe", "roe"):
            if sn["values"].get(k) is None:
                bad.append(f"{sym}: snapshot field '{k}' missing (page layout changed?)")
        probs = checks.basic(sn, (act.get(sym) or {}).get("trading_close"))
        bad += [f"{sym}: {p}" for p in probs]
        t = checks.trailing(sym, sn)
        if t["ttm"] is None:
            bad.append(f"{sym}: trailing EPS could not be built ({'; '.join(t['problems'])})")
        if not scs_deep.book_values(sym):
            bad.append(f"{sym}: book value history missing")
    return bad


def research_tests() -> list[str]:
    """Dividend record (skip / cut / raise / growth with a bonus issue), deal-filing filter, earnings mix shares,
    unfilled price gaps, and the distressed-asset maths and checks (hand-worked figures, offline)."""
    from datetime import date

    import pandas as pd

    from . import deals, distress, divrecord, ta
    bad = []

    def res(rows):
        return pd.DataFrame([{"kind": k, "yy": y, "label": f"{k}{y}", "date": pd.Timestamp(d), "div": dv, "bonus": b,
                              "eps_cum": e} for k, y, d, dv, b, e in rows])
    # FY21 100 + FY22 (50 interim + 70 final) = 120, FY23 150 with a 20% bonus, FY24 165, FY25 0 (profit)
    r = res([("FY", 21, "2021-09-20", 100, 0, 5), ("HY", 22, "2022-02-20", 50, 0, 3), ("FY", 22, "2022-09-20", 70, 0, 6),
             ("FY", 23, "2023-09-20", 150, 20, 7), ("FY", 24, "2024-09-20", 165, 0, 8), ("FY", 25, "2025-09-20", 0, 0, 2)])
    rec = divrecord.record(r, 10.0)
    if rec.get("status") != "skipped" or rec["cur"]["yy"] != 2025 or rec["paid"] != 4 or rec["years"] != 5:
        bad.append(f"dividend skip: {rec.get('status')} paid {rec.get('paid')}/{rec.get('years')}")
    r2 = r[r["yy"] < 25]
    rec2 = divrecord.record(r2, 10.0)
    # growth FY21 100 -> FY24 165 per original share x 1.2 (bonus) = 198: (1.98)^(1/3) - 1 = 25.6%
    g = (rec2.get("growth") or {}).get("cagr")
    if rec2.get("status") != "held" or rec2.get("streak") != 3 or g is None or abs(g - 25.6) > 0.1:
        bad.append(f"dividend growth with bonus: {rec2.get('status')} streak {rec2.get('streak')} cagr {g}")
    if divrecord.record(res([("FY", 24, "2024-09-20", 100, 0, 5), ("FY", 25, "2025-09-20", 60, 0, 5)]))["status"] != "cut" or \
            divrecord.record(res([("FY", 24, "2024-09-20", 100, 0, 5), ("FY", 25, "2025-09-20", 120, 0, 5)]))["status"] != "raised":
        bad.append("dividend cut (< 2/3) / raised (> 1.1x)")
    if not any("Rs 16.50" in x for x in divrecord.lines(rec2)):
        bad.append("dividend line in rupees (165% of Rs 10 = Rs 16.50)")
    # deal filings: acquisitions / schemes in, buybacks / dividends / director dealings out
    keep = ["Acquisition of 51% shares of ABC Limited", "Scheme of Arrangement for merger of XYZ", "Public Announcement of Intention"]
    drop = ["Buy-back of shares", "Board meeting - financial results and dividend", "Director bought 10,000 shares"]
    if not all(deals.DEAL.search(t) and not deals.SKIP.search(t) for t in keep) or \
            any(deals.DEAL.search(t) and not deals.SKIP.search(t) for t in drop):
        bad.append("deal filing filter")
    mx = deals.mix({"segment_results": [{"segment": "Fertilizer", "revenue": "Rs 300 million", "profit": "Rs 90 million"},
                                        {"segment": "Power", "revenue": "Rs 100 million", "profit": "Rs 10 million"},
                                        {"segment": "Total", "revenue": "Rs 400 million", "profit": "Rs 100 million"}]})
    seg = {x["name"]: x for x in mx.get("segments") or []}
    if set(seg) != {"Fertilizer", "Power"} or abs(seg["Fertilizer"]["rev_pct"] - 75) > 0.01 or abs(seg["Power"]["prof_pct"] - 10) > 0.01:
        bad.append(f"earnings mix shares (total row dropped, 75% / 10%) {mx}")
    # gaps: up-gap at session 2 (fill 10.5), traded through at session 4; down-gap at session 5 stays open (fill 10.0)
    hi = [10.0, 10.5, 11.5, 11.8, 11.0, 9.8]
    lo = [9.6, 10.0, 11.0, 10.4, 10.8, 9.4]
    gp = ta.open_gaps(hi, lo)
    if gp != [10.8]:
        bad.append(f"open gaps {gp} (expected the down-gap fill level 10.8 only)")
    # distressed maths: assets 100 (fixed 60), liabilities 70, equity 30 incl. revaluation 20, 10 shares, price 2
    x = {"fa": 60.0, "ta": 100.0, "tl": 70.0, "eq": 30.0, "reval": 20.0, "pat": -5.0, "eps": -0.5, "ebit": 2.0, "fc": 4.0,
         "ca": 20.0, "cl": 40.0, "ibd_lt": 20.0, "ibd_st": 15.0, "cash": 1.0, "sh": 10.0, "ocf": 0.0, "sales": 50.0,
         "debtors": 5.0, "stock": 8.0, "stores": 1.0}
    m = distress.measure(x, 2.0)
    if (round(m["bvps"], 2), round(m["bvx"], 2), round(m["pb"], 3), round(m["pbx"], 2), round(m["de"], 3),
            round(m["cover"], 2), round(m["cr"], 2), m["score"], m["distressed"]) != (3.0, 1.0, 0.667, 2.0, 1.167, 0.5, 0.5, 4, True):
        bad.append(f"distress measure {m}")
    f = {"years": ["2026"], "Fixed Assets": [60.0], "Total Assets": [100.0], "Total Liabilities": [70.0],
         "Shareholder Equity": [30.0], "PAT": [-5.0], "EPS": [-0.5], "Number of Shares": [10.0], "Current Assets": [20.0],
         "Total Current Liabilities": [40.0], "Cash in Hand and Bank": [1.0], "Trade Debts": [25.0]}
    ck = distress.check(f, None, 2.0, date(2026, 12, 8))
    if ck["ok"] or "own parts" not in " ".join(ck["problems"]):
        bad.append(f"distress check: trade debts above current assets must be refused {ck}")
    f["Trade Debts"] = [5.0]
    f["Total Liabilities"] = [60.0]
    ck = distress.check(f, None, 2.0, date(2026, 12, 8))
    if ck["ok"] or "liabilities + equity" not in " ".join(ck["problems"]):
        bad.append(f"distress check: assets != liabilities + equity must be refused {ck}")
    f["Total Liabilities"] = [70.0]
    ck = distress.check(f, {"eps_annual": {"2026": -0.5}, "values": {"nos": 12.0e-6}}, 2.0, date(2026, 12, 8))
    if not ck["ok"] or ck["shares_now"] != 12.0 or "bonus or rights" not in " ".join(ck["notes"]):
        bad.append(f"distress check: EPS match + today's share count {ck}")
    ck = distress.check(f, {"eps_annual": {"2026": -0.9}}, 2.0, date(2026, 12, 8))
    if ck["ok"]:
        bad.append("distress check: EPS 3%+ apart from scstrade must be refused")
    # trap watch: a 15%+ rally is flagged only when futures OI rose 0.5+ days of value traded (MTS = context)
    from unittest import mock

    import pandas as pd

    from . import smartmoney
    row = {"d0": "2026-11-06", "vol20": 1e6, "val20": 100e6, "ret20": 0.2, "c": 50.0}
    ss = [pd.Timestamp("2026-11-06"), pd.Timestamp("2026-12-07")]
    with mock.patch.object(smartmoney, "footprints", return_value={"fut": (100e6, 160e6, "2026-12-07"),
                                                                    "mts": (1e6, 2e6, "2026-12-07")}):
        w = smartmoney.check("X", row, ss)
    if not w or w["fut"]["days"] != 0.6 or w["mts"]["days"] != 1.0:
        bad.append(f"trap watch: futures +0.6 days must flag (MTS as context) {w}")
    with mock.patch.object(smartmoney, "footprints", return_value={"fut": (100e6, 140e6, "2026-12-07"),
                                                                    "mts": (1e6, 5e6, "2026-12-07")}):
        if smartmoney.check("X", row, ss):
            bad.append("trap watch: futures +0.4 days with a big MTS rise must NOT flag (MTS alone was not a warning)")
    # share events read from PSX's reference price: an ex-dividend + limit-down day is not a bonus (APL Mar 2026)
    from unittest import mock as _m
    from datetime import datetime as _dt2

    from . import earnings as _e

    def _px(rows):
        return [{"date": _dt2(2026, 3, 1 + i), "trading_open": o, "trading_close": c, "trading_change": ch}
                for i, (o, c, ch) in enumerate(rows)]
    with _m.patch("pipeline.sources.scs.price_history",
                  return_value=_px([(600, 607.1, 0), (551, 530.72, -56.38), (536, 530.88, 0.16)])):
        if _e.share_events("X"):
            bad.append("an ex-dividend limit-down day was read as a bonus issue")
    with _m.patch("pipeline.sources.scs.price_history",
                  return_value=_px([(600, 600, 0), (490, 470, -10), (470, 472, 2)])):
        ev = _e.share_events("X")
        if len(ev) != 1 or abs(ev[0][1] - 0.8) > 0.001:
            bad.append(f"a 25% bonus (reference 480 after 600) not found: {ev}")
    return bad


def rebalance_tests() -> list[str]:
    """KSE-100 rule reading (rebalance.py, off by default) and the PSX index table parser."""
    from . import rebalance as rb
    from .sources import psx
    bad = []
    old = rb.SIZE
    rb.SIZE = 4
    try:
        code = {"A": "0801", "B": "0801", "C": "0802", "D": "0802", "E": "0803", "F": "0803", "G": "0837"}
        members = [{"sym": "A", "price": 10, "ff_m": 100}, {"sym": "C", "price": 10, "ff_m": 5},
                   {"sym": "E", "price": 10, "ff_m": 4}, {"sym": "B", "price": 10, "ff_m": 50}]
        allshr = [{"sym": s, "price": 10, "shares_m": 200, "cap_m": 0} for s in "ABCDEFG"]
        ff = {"D": 20e6, "F": 90e6, "G": 900e6}  # D beats C by 4x (value rule), F beats E, G is an ETF (never eligible)
        r = rb.rank(members, allshr, code, ff)
        if set(r["order"]) != {"A", "D", "F", "B"}:
            bad.append(f"rules gave {sorted(r['order'])}, expected A, B, D, F")
        if set(r["enter"]) != {"D", "F"} or set(r["leave"]) != {"C", "E"}:
            bad.append(f"changes {r['enter']} / {r['leave']}")
        if "G" in r["cap"]:
            bad.append("ETF counted")
        if not any(m[0] == "0802" and m[2] == "D" and m[3] > 2.9 for m in r["sector_moves"]):
            bad.append("sector lead change not found")
    finally:
        rb.SIZE = old
    from datetime import date
    if rb.next_review(date(2026, 12, 9))[2] != "1 April 2027" or rb.next_review(date(2026, 4, 2))[2] != "1 October 2026":
        bad.append("review calendar wrong")
    html = ("<table><thead><tr><th>SYMBOL</th><th>NAME</th><th>LDCP</th><th>CURRENT</th><th>CHANGE (%)</th><th>FREEFLOAT (M)</th>"
            "<th>MARKET CAP (M)</th></tr></thead><tbody><tr><td>ABLXD</td><td>Allied</td><td>170.45</td><td>170.40</td>"
            "<td>-0.03%</td><td>115</td><td>19,512</td></tr></tbody></table>")
    import types
    old_http = psx.http
    psx.http = lambda: types.SimpleNamespace(get=lambda *a, **k: types.SimpleNamespace(
        content=html.encode(), raise_for_status=lambda: None))
    try:
        t = psx.index_table("KSE100")
        if not t or t[0]["sym"] != "ABL" or t[0]["ff_m"] != 115 or t[0]["cap_m"] != 19512 or t[0]["chg_pct"] != -0.03:
            bad.append(f"index table parsed as {t}")
    finally:
        psx.http = old_http
    return bad


def smartflow_tests() -> list[str]:
    """Daily smart-money note (smartflow.py): streaks, entry / exit / turn rules, bond trades left out."""
    from . import smartflow as sf
    bad = []
    if sf.streak([3, 3, 2]) != 3 or sf.streak([3, -3, -2]) != -2 or sf.streak([3, 0.5]) != 0:
        bad.append("streak counts wrong")
    for name, series, want in (("Mutual Funds", [-3, -3, -3, -4], "EXIT"), ("Banks / Dfi", [0.1, 0.2, 8.0], "ENTRY"),
                               ("Foreign", [3, 3, 3, -2.5], "TURN"), ("Foreign", [3, -3], None),
                               ("Foreign", [-3, -3, 2.5, 2.5], None)):
        got = sf.classify(name, series)
        if (got[0] if got else None) != want:
            bad.append(f"classify {name} {series}: wanted {want}, got {got}")
    rows = [{"FLTypeNew": "MUTUAL FUNDS", "FLSectorName": "Debt Market (mn$)", "FLNetValueUSD": -19.86},
            {"FLTypeNew": "MUTUAL FUNDS", "FLSectorName": "Cement (mn$)", "FLNetValueUSD": 1.5},
            {"FLTypeNew": "FIPI", "FLSectorName": "Banks (mn$)", "FLNetValueUSD": -0.5},
            {"FLTypeNew": "FIPI", "FLSectorName": "Fertilizer (mn$)", "FLNetValueUSD": -0.4}]
    t = sf.types_of(rows)
    if abs(t.get("Mutual Funds", 0) - 1.5) > 1e-9 or abs(t.get("Foreign", 0) + 0.9) > 1e-9:
        bad.append(f"types_of should leave the debt market out: {t}")
    msg = sf.build("2026-12-08", {f"2026-12-0{i}": {"Mutual Funds": -3.0, "Individuals": 1.0} for i in (3, 4, 5)} |
                   {"2026-12-08": {"Mutual Funds": -9.0, "Individuals": 2.5}}, sf.sector_rows(rows))
    if "EXIT" not in msg or "Mutual Funds sold" not in msg or "Retail-in" not in msg:
        bad.append("message missing the exit or the retail-in line")
    from . import record, trials
    if abs(trials.threshold(100) - 3.47) > 0.01 or abs(trials.threshold(200) - 3.66) > 0.01:
        bad.append(f"trial bar wrong: {trials.threshold(100):.3f} / {trials.threshold(200):.3f}")
    if "no proof yet" not in record.verdict([0.5, -1, 2, 0.1, -0.4, 1.2, 0.3, -0.9, 0.7, 0.2]) or \
            "works so far" not in record.verdict([-5, -6, -4, -7, -5.5, -4.8, -6.2], None, True):
        bad.append("record verdict wording wrong")
    rows = [{"sym": "A", "date": f"2026-11-{d:02d}"} for d in range(2, 30)]
    if record.independent(rows, 5) >= len(rows) or record.independent(rows, 20) > 3:
        bad.append("independent-call count did not collapse overlapping daily calls")
    return bad


def predict_tests() -> list[str]:
    """Prediction model (predict.py) and sector lens (sectorview.py) on made-up data with known answers."""
    import numpy as np
    import pandas as pd
    from datetime import datetime
    from . import predict, sectorview
    bad: list[str] = []
    rng = np.random.default_rng(7)
    dates = pd.bdate_range("2025-01-01", periods=300)
    rows = []
    for k in range(170):
        sym = f"S{k:03d}"
        drift = 0.0
        vol = 0.015
        if sym == "S000":
            drift, vol = 0.004, 0.008      # steady riser, calm, at its high
        if sym == "S001":
            drift, vol = -0.004, 0.04      # steady faller, jumpy
        r = rng.normal(drift, vol, len(dates))
        ac = 100 * np.exp(np.cumsum(r))
        val = 1e7 if k < 160 else 1e5      # the last 10 are illiquid (outside the universe)
        for d, a in zip(dates, ac):
            rows.append((d, sym, a, a, val))
    df = pd.DataFrame(rows, columns=["date", "sym", "ac", "c", "val"]).sort_values(["sym", "date"])
    df["chg"] = df.groupby("sym")["ac"].pct_change().fillna(0)
    rd = dates[-30]
    res = pd.DataFrame([{"sym": "S000", "date": rd, "after_hours": False, "eps_q": 5.0, "eps_q_ly": 2.0, "cls": "big_up", "label": "1Q27"},
                        {"sym": "S001", "date": rd, "after_hours": False, "eps_q": -1.0, "eps_q_ly": 2.0, "cls": "to_loss", "label": "1Q27"}])
    df.loc[(df.sym == "S000") & (df.date == rd), "chg"] = 0.09
    df.loc[(df.sym == "S001") & (df.date == rd), "chg"] = -0.08
    uni, raw = predict.table(df, res)
    if len(uni) != 150 or sorted(uni["decile"].value_counts().tolist()) != [15] * 10:
        bad.append(f"universe {len(uni)} / deciles {sorted(uni['decile'].value_counts().tolist())}")
    a, b = predict.score_one("S000", uni, raw), predict.score_one("S001", uni, raw)
    if not a or a["decile"] < 9:
        bad.append(f"strong made-up stock decile {a and a['decile']} (want 9-10)")
    if not b or b["decile"] > 2:
        bad.append(f"weak made-up stock decile {b and b['decile']} (want 1-2)")
    c = predict.score_one("S165", uni, raw)
    if not c or c["inside"] or not 1 <= c["decile"] <= 10:
        bad.append("illiquid stock not scored against the universe")
    rs = predict.reasons(a)
    if not rs[0] or not any("EPS 5.00 vs 2.00" in x for x in rs[0]):
        bad.append(f"reasons for the strong stock: {rs[0][:2]}")
    w, cap = predict.warnings(a, -0.05, {"negative": [{"scope": "company", "title": "Plant shut", "date": "2026-12-10",
                                                       "source": "Dawn", "tone": "negative"}]})
    if cap != "Neutral" or predict.apply_cap("Strong", cap) != "Neutral" or predict.apply_cap("Weak", "Neutral") != "Weak":
        bad.append("news warning does not cap the outlook at Neutral")
    fake = {**a, "raw": {**a["raw"], "hi": 0.7}}
    if not any("7.1%" in x for x in predict.warnings(fake, -0.05)[0]):
        bad.append("falling-alone warning missing")
    if any("7.1%" in x for x in predict.warnings(fake, -0.20)[0]):
        bad.append("falling-alone warning shown in a market sell-off")
    t0 = f"{dates[-11]:%Y-%m-%d}"
    df2 = df.copy()
    df2.loc[(df2.sym == "S000") & (df2.date > dates[-11]), "ac"] *= 2
    x = predict.excess(df2, "S000", t0, 5)
    if x is None or not 0.9 < x < 1.1:
        bad.append(f"excess return {x} (want about +1.0)")
    cal = predict.model()["calibration"]
    if set(cal) != {str(i) for i in range(1, 11)} or cal["10"]["beat3"] <= cal["1"]["beat3"]:
        bad.append("calibration table broken")
    st = {"snap": {"sbp": {"policy_rate": 12.0, "usdpkr": {"m2m": 280.0}, "kibor": {"6M": [12.3, 12.6]},
                           "mtb": {"yields": {"12-M": 12.6}}},
                   "mpc": {"dates": ["2026-12-14", "2027-01-25"]}, "cpi": {"general": {"yoy": 9.7, "month": "November 2026", "prev_yoy": 9.6}},
                   "mk_last": {"BZ=F": {"last": 86.9, "hist": [95.0] + [90.0] * 20 + [86.9]}}},
          "hist": {"usdpkr": {"2026-11-01": 277.0}}}
    m = sectorview.macro(st, datetime(2026, 12, 11))
    rl = sectorview._rate_line(m)
    if "raised by 50 basis points" not in rl or "second rise in a row" not in rl or "14 Dec" not in rl or "+2.3 points" not in rl:
        bad.append(f"rate line: {rl}")
    if m.get("pkr_1m") is None or not 1.0 < m["pkr_1m"] < 1.2 or m.get("brent_1m") is None or m["brent_1m"] > -8:
        bad.append(f"rupee / oil month change {m.get('pkr_1m')} {m.get('brent_1m')}")
    if sectorview.lens_of("COMMERCIAL BANKS") != "banks" or sectorview.lens_of("CEMENT") != "cement" or sectorview.lens_of("X") != "general":
        bad.append("sector lens mapping")
    if not any("11.4%" in x for x in sectorview.tested("autos", "AUTOMOBILE ASSEMBLER", m)):
        bad.append("autos tested fact missing")
    if not any("KIBOR" in x for x in sectorview.now_lines("banks", m)):
        bad.append("bank lens has no KIBOR reading")
    facts = "Outlook Strong; beat the market over 3 months 54.7%"
    e1 = predict.explain({}, "S000", "Test", "CEMENT", "Strong", facts,
                         call=lambda q: {"meaning": "Profit could rise 99.9% next year.", "blind_spot": "", "watch": ""})
    e2 = predict.explain({}, "S000", "Test", "CEMENT", "Strong", facts,
                         call=lambda q: {"meaning": "It beat the market 54.7% of the time in tests like this.", "watch": ""})
    if e1.get("meaning") or not e2.get("meaning"):
        bad.append("AI explanation number check")
    e3 = predict.explain({}, "S000", "Test", "CEMENT", "Strong", facts,
                         call=lambda q: {"meaning": "", "own_view": "Outperform", "own_conf": 4, "own_why": "Results are strong."})
    e4 = predict.explain({}, "S000", "Test", "CEMENT", "Strong", facts,
                         call=lambda q: {"own_view": "moon", "own_conf": 9, "own_why": "Results are strong."})
    if e3.get("own_view") != "outperform" or e3.get("own_conf") != 4 or e4.get("own_view") or e4.get("own_why"):
        bad.append(f"AI own view validation {e3} {e4}")
    rows = [{"outlook": "Strong", "x21": 0.02, "ai_view": "outperform"} for _ in range(6)] + \
           [{"outlook": "Avoid", "x21": -0.03, "ai_view": "underperform"} for _ in range(6)]
    rl = predict.record_line(rows)
    if "Strong/Positive +2.0%" not in rl or "AI's own read: Outperform +2.0% vs Underperform -3.0%" not in rl:
        bad.append(f"record line: {rl}")
    return bad


def callwatch_tests() -> list[str]:
    """Live alerts for open trade cards and Conviction calls (callwatch.py)."""
    import json
    import os
    from datetime import datetime
    from . import callwatch, pf
    bad: list[str] = []
    t = {"kind": "trade", "sym": "ABC", "date": "2026-12-08", "status": "waiting", "lo": 100.0, "hi": 104.0, "stop": 96.0,
         "t1": 112.0, "t2": 120.0, "close": 106.0}
    ev = lambda c, p: [k for k, _ in callwatch.events(c, p, None, "2026-12-11")]  # noqa: E731
    if ev(t, 102) != ["in_range"] or ev(t, 106) != [] or ev(t, 95) != ["void"]:
        bad.append(f"waiting card events {ev(t, 102)} {ev(t, 106)} {ev(t, 95)}")
    o = {**t, "status": "open", "entry": 103.0}
    if ev(o, 111) != ["target1"] or ev(o, 119) != ["target1", "target2"] or ev(o, 95) != ["stop"] or ev(o, 105) != []:
        bad.append(f"open card events {ev(o, 111)} {ev(o, 119)} {ev(o, 95)}")
    if ev({**t, "date": "2026-12-11"}, 102):
        bad.append("a card made today raised an alert")
    cv = {"kind": "conviction", "sym": "XYZ", "date": "2026-12-10", "close": 50.0}
    e = callwatch.events(cv, 54.6, 50.0, "2026-12-11")
    if [k for k, _ in e] != ["buy_day"] or "upper limit" not in e[0][1]:
        bad.append(f"conviction buy day {e}")
    if callwatch._sessions_since("2026-12-11", datetime(2026, 12, 14)) != 1 or callwatch._sessions_since("2026-12-10", datetime(2026, 12, 11)) != 1:
        bad.append("sessions since (Friday call -> Monday buy day)")
    st = {"trade_cards": [t, {**t, "sym": "OLD", "status": "closed"}],
          "conviction": [{**cv, "status": "open", "grade": "A"}, {**cv, "sym": "BBB", "status": "open", "grade": "B"}]}
    from unittest import mock as _mock
    from . import engines as _eng
    with _mock.patch.object(_eng, "load", lambda: {}):   # the runner's own two-engine state must not leak in
        d = callwatch.build(st, "2026-12-10")
    if sorted(c["sym"] for c in d["calls"]) != ["ABC", "XYZ"]:
        bad.append(f"export picks {[c['sym'] for c in d['calls']]}")
    old = os.environ.get("TELEGRAM_BOT_TOKEN")
    os.environ["TELEGRAM_BOT_TOKEN"] = "selftest-token"
    try:
        if json.loads(pf.decrypt(pf.encrypt(json.dumps(d)))) != d:
            bad.append("encryption round trip")
        # 14 Dec 2026: the 09:05 plan wrote '09:05' into flags and every State.save after it crashed (the loop restarted
        # and re-sent the plan). The real State, the real plan, then a save: the plan once, the save works.
        import tempfile
        from pathlib import Path
        from unittest import mock
        from .state import State
        with tempfile.TemporaryDirectory() as tmp:
            S = State(Path(tmp) / "state.json")
            cfg = {"call_alerts": {"enabled": True, "plan_at": "09:05"}}
            mon = datetime(2026, 12, 14, 9, 6)
            with mock.patch.object(callwatch, "load", lambda force=False: d):
                first = callwatch.plan(mon, S, cfg)
                S.save()
                again = callwatch.plan(datetime(2026, 12, 14, 9, 7), State(Path(tmp) / "state.json"), cfg)
            if not first or "Today's plan" not in first:
                bad.append(f"plan not made: {first!r}")
            if again:
                bad.append("plan made twice after a save")
            if not all(isinstance(v, int) for v in S.data["flags"].values()):
                bad.append(f"non-number flag {S.data['flags']}")
            S.data["flags"]["bad"] = "09:05"        # a wrong value from any writer must not stop the save
            S.data["seen"]["bad"] = None
            try:
                S.save()
            except Exception as e:  # noqa: BLE001
                bad.append(f"save crashed on a wrong flag value: {e}")
    finally:
        if old is None:
            os.environ.pop("TELEGRAM_BOT_TOKEN", None)
        else:
            os.environ["TELEGRAM_BOT_TOKEN"] = old
    return bad


def cycle_tests() -> list[str]:
    """Teacher's dividend cycle (cycle.py): candidate rule, entry at the next open, target hit, stuck, missed."""
    import pandas as pd
    from . import cycle
    bad = []
    cy = lambda since, back=0.95, n=10: {"n": n, "back": back, "med": 8.0, "gap": 60.0, "since": since,  # noqa: E731
                                         "last": {"d": "2026-11-02", "dps": 9.0, "pre": 100.0, "days": None}}
    inc = pd.DataFrame({"close": [97.0, 97.0, 99.5, 97.0, 97.0], "cons": [True, True, True, True, False], "y": [0.1] * 5,
                        "cyc": [cy(1), cy(9), cy(1), cy(1, 0.5), cy(1)]}, index=["OK", "OLD", "SMALL", "WEAK", "NODIV"])
    cs = {c["sym"]: c for c in cycle.candidates(inc, list(inc.index))}
    if set(cs) != {"OK", "SMALL", "WEAK"} and set(cs) != {"OK", "WEAK"}:
        bad.append(f"candidates {sorted(cs)}")
    if not cs.get("OK", {}).get("ok") or cs.get("WEAK", {}).get("ok") or "SMALL" in cs and cs["SMALL"]["gap"] >= 0.01:
        bad.append(f"candidate flags {cs}")
    d = pd.to_datetime(["2026-11-02", "2026-11-03", "2026-11-04", "2026-11-05"])
    df = pd.DataFrame({"sym": "OK", "date": d, "o": [97.0, 97.5, 98.0, 99.0], "h": [98.0, 98.5, 99.0, 100.5],
                       "c": [97.0, 98.0, 98.5, 100.2]})
    st = {"cycle": [{"sym": "OK", "ex": "2026-11-02", "date": "2026-11-02", "target": 100.0, "status": "waiting"}]}
    cycle.follow(st, df, pd.Timestamp("2026-11-05"))
    c = st["cycle"][0]
    if c["status"] != "closed" or abs(c["entry"] - 97.5) > 1e-9 or abs(c["ret"] - (100 * 0.9975 / (97.5 * 1.0025) - 1)) > 1e-9:
        bad.append(f"follow {c}")
    st = {"cycle": [{"sym": "OK", "ex": "2026-11-02", "date": "2026-11-02", "target": 97.2, "status": "waiting"}]}
    cycle.follow(st, df, pd.Timestamp("2026-11-05"))
    if st["cycle"][0]["status"] != "missed":
        bad.append(f"missed {st['cycle'][0]}")
    old, cycle.STUCK = cycle.STUCK, 2
    st = {"cycle": [{"sym": "OK", "ex": "2026-11-02", "date": "2026-11-02", "target": 120.0, "status": "waiting"}]}
    notes = cycle.follow(st, df, pd.Timestamp("2026-11-05"))
    cycle.STUCK = old
    if not st["cycle"][0].get("stuck") or not notes or "next dividend" not in notes[0]:
        bad.append(f"stuck {st['cycle'][0]} {notes}")
    return bad


def swingcall_tests() -> list[str]:
    """Value swing calls (swingcall.py): the three rules, entry, +15% / -15% / time exits by hand, split, alerts, card."""
    import pandas as pd
    from . import callwatch, swingcall as W
    bad = []
    inc = pd.DataFrame({"close": 100.0, "y": [.12, .11, .15, .13, .14], "v2": [True, True, True, False, True], "above200": [True, True, False, True, True],
                        "m200": 90.0, "raised": True, "sector": "X", "shares": [[]] * 5}, index=["OK", "FALL", "BELOW", "RICH", "OUT"])
    res = pd.DataFrame({"sym": ["OK", "FALL", "BELOW", "RICH", "OUT", "OK"], "date": ["2026-10-20"] * 5 + ["2025-10-20"], "label": "3Q26",
                        "eps_q": 1.0, "yoy_q": [.2, -.1, .2, .2, .2, -.5]})
    prof = W.profit(res, "2026-12-24")
    got = [c["sym"] for c in W.candidates(inc, ["OK", "FALL", "BELOW", "RICH"], prof, None)]
    if got != ["OK"]:
        bad.append(f"rules {got}")
    if W.profit(res, "2027-06-24"):
        bad.append("an 8 month old result still counts")
    d = pd.bdate_range("2026-12-28", periods=5)
    mk = lambda c, o=None, ao=None: pd.DataFrame({"sym": "OK", "date": d[:len(c)], "o": o or c, "h": [x + 1 for x in c], "l": [x - 1 for x in c], "c": c, "ao": ao or o or c})  # noqa: E731
    call = lambda: {"swing_calls": [{"sym": "OK", "date": "2026-12-24", "close": 100.0, "status": "waiting"}]}  # noqa: E731
    st = call()
    W.follow(st, mk([101.0, 110.0]), inc, d[1])
    c = st["swing_calls"][0]
    if (c["status"], c["entry"], c["target"], c["stop"]) != ("open", 101.0, 115.0, 85.0) or c["limit"] != 102.0:
        bad.append(f"open {c}")
    n = W.follow(st, mk([101.0, 110.0, 117.0]), inc, d[2])
    if c["status"] != "selling" or not n or "SELL OK" not in n[0]:
        bad.append(f"target {c} {n}")
    ex = W.export_calls(st)
    late = call()
    W.follow(late, mk([103.0]), inc, d[0])
    if late["swing_calls"][0].get("why") != "opened above the buying limit":
        bad.append(f"limit {late}")
    from . import callcards as K
    sk = {"sym": "OK", "date": "2026-12-24", "close": 100.0, "limit": 102.0, "target": 115.0, "stop": 85.0, "y": .12, "dps": 12.0, "yoy": 5.0,
          "label": "3Q26", "m200": 90.0, "name": "A Very Long Company Name of Pakistan Limited", "news": "A long headline " * 8, "status": "waiting"}
    done = {**sk, "status": "closed", "entry": 101.0, "entry_d": "2026-12-28", "exit_d": "2027-02-01", "ret": -.12, "why": "15% stop", "last": 85.0, "now": -.158, "days": 24}
    hist = pd.DataFrame({"date": pd.bdate_range("2026-06-01", periods=140), "c": [90 + i * .07 for i in range(140)]})
    try:
        for png in (K.buy_card({}, sk, hist, d[0]), K.sell_card({}, done, d[0]), K.board_card({}, [sk], [done], d[0]), K.board_card({}, [], [], d[0]),
                    K.avoid_card({}, [{"sym": "BAD", "close": 5.0, "label": "1Q27", "yoy": -2.0, "gap": -.2}] * 3, d[0])):
            if png[:4] != b"\x89PNG":
                bad.append("card is not a PNG")
    except Exception as e:  # noqa: BLE001
        bad.append(f"call cards: {type(e).__name__} {e}")
    tr = {"swing_calls": [{**done, "sym": "WON", "ret": .16, "exit": 118.0}, {**done, "exit": 85.0}, {**sk, "sym": "NEW"},
                          {**sk, "sym": "RUN", "status": "open", "entry": 100.0, "entry_d": "2026-12-28", "last": 104.0, "now": .04, "days": 3}, {**sk, "sym": "OUT", "status": "missed", "why": "x"}]}
    W.mark_index(tr, {"2026-12-28": 100.0, "2027-02-01": 104.0, "2027-02-02": 105.0})
    tx = W.book_text(W.book(tr), {"RUN": 110.0})
    for want in ("5 made, 2 running, 2 closed", "1 of 2 made money (50%", "average +2.0%", "same days: +4.0%", "better in 1 of 2", "now Rs 110.00 (<b>+10.0%</b>)", "OUT"):
        if want not in tx:
            bad.append(f"/calls lacks '{want}'")
    if len(K.buy_text(sk, d[0])) > 1000 or "Rs 102.00" not in K.buy_text(sk, d[0]):
        bad.append("buy text")
    av = K.avoid(inc.assign(above200=[True, False, False, True, False]), ["OK", "FALL", "BELOW"], {s: {"yoy": -.5, "label": "x"} for s in inc.index}, None)
    if [a["sym"] for a in av] != ["FALL", "BELOW"]:
        bad.append(f"stay-away {av}")
    W.follow(st, mk([101.0, 110.0, 117.0, 119.0], [101.0, 110.0, 116.0, 118.0]), inc, d[3])
    if c["status"] != "closed" or abs(c["ret"] - (118 / 101 * .995 / 1.005 - 1)) > 1e-9:
        bad.append(f"closed {c}")
    st = call()
    W.follow(st, mk([100.0, 86.0, 85.0]), inc, d[2])
    if st["swing_calls"][0].get("why") != "15% stop":
        bad.append(f"stop {st}")
    sp = inc.copy()
    sp.at["OK", "shares"] = [(f"{d[1]:%Y-%m-%d}", 0.5)]
    st = call()
    W.follow(st, mk([100.0, 51.0]), sp, d[1])
    if st["swing_calls"][0]["status"] != "open" or abs(st["swing_calls"][0]["now"] - .02) > 1e-9:
        bad.append(f"split {st}")
    old, W.HOLD = W.HOLD, 3
    st = call()
    W.follow(st, mk([100.0, 101.0, 102.0]), inc, d[2])
    W.HOLD = old
    if st["swing_calls"][0].get("why") != "120 sessions are over":
        bad.append(f"time {st}")
    e = {"kind": "swing", "sym": "OK", "date": "2026-12-24", "status": "open", "target": 116.15, "stop": 85.85}
    if [k for k, _ in callwatch.events(e, 117, 110, "2026-12-30")] != ["target1"] or [k for k, _ in callwatch.events(e, 85, 90, "2026-12-30")] != ["stop"] or callwatch.events(e, 100, 100, "2026-12-30"):
        bad.append("live alerts")
    if ex[0]["status"] != "selling":
        bad.append(f"export {ex}")
    # targets by hand: 60-session high 10% away -> 9.5%; one-year high 40% away -> capped 14.5%; at the high -> 9.5%; high 6.5% away -> 6%
    P_ = lambda hi, at, n=260: pd.Series([90.0] * at + [hi] + [100.0] * (n - at - 1))  # noqa: E731
    got = [round(W.near_target(q), 4) for q in (P_(110.0, 240), P_(140.0, 100), P_(100.0, 100), P_(106.5, 240), P_(103.0, 240))]
    if got != [.095, .145, .095, .06, .095]:
        bad.append(f"near target {got}")
    lv = W.levels({"close": 200.0, "tg": .095, "st": .2})
    if (lv["limit"], lv["target"], lv["stop"]) != (204.0, 219.0, 160.0):
        bad.append(f"new levels {lv}")
    st = {"swing_calls": [{"sym": "OK", "date": "2026-12-24", "close": 100.0, "status": "waiting", "tg": .095, "st": .2}]}
    W.follow(st, mk([100.0, 82.0, 110.0]), inc, d[2])
    if st["swing_calls"][0].get("why") != "target reached" or st["swing_calls"][0]["target"] != 109.5 or st["swing_calls"][0]["stop"] != 80.0:
        bad.append(f"new exits {st}")
    q4 = pd.DataFrame({"sym": "OK", "date": ["2026-02-01", "2026-04-20", "2026-08-01", "2026-10-20"], "eps_q": [4.0, 4.0, 4.0, 4.0]})
    up = pd.Series([80 + i * .1 + (i % 7) * .3 for i in range(260)])
    ck = W.checklist({"sym": "OK", "close": 100.0, "yoy": .2}, up, {"cons": True, "raised": True, "sector": "X", "last_div": ("2026-12-10", 2.0)}, q4,
                     {"sector": {"X": .9}, "vol": {"OK": .01}, "mid": .02}, {"roe5": .2, "loss_yrs5": 0}, "2026-12-24")
    if (ck["company"], ck["dividend"], ck["pe"]) != (4, 4, 6.25) or ck["chart"] < 5 or ck["grade"] != "A":
        bad.append(f"checklist {ck}")
    half = inc.copy()
    half.at["OK", "shares"] = [("2026-05-01", 0.5)]     # 2-for-1 split: 4 + 4 before it count as 2 + 2 -> EPS 12
    pe = W.checklist({"sym": "OK", "close": 120.0, "yoy": .2}, up, {}, q4, {"sector": {}, "vol": {}, "mid": .02}, None, "2026-12-24", half)["pe"]
    if abs(pe - 10.0) > 1e-9:
        bad.append(f"P/E after a split {pe}")
    if W.checklist({"sym": "OK", "close": 100.0, "yoy": .2}, up, {}, q4, {"sector": {}, "vol": {}, "mid": .02}, None, "2026-12-24")["grade"] != "B":
        bad.append("grade A without yearly accounts")
    try:
        g_ = {**sk, "check": ck, "revised": True}
        if K.buy_card({}, g_, hist, d[0])[:4] != b"\x89PNG" or "88%" not in K.buy_text(g_, d[0]) or "New levels" not in K.buy_text(g_, d[0]) or len(K.buy_text({**g_, "news": "x" * 110}, d[0])) > 1000:
            bad.append("grade A card or text")
    except Exception as e2:  # noqa: BLE001
        bad.append(f"grade A card: {type(e2).__name__} {e2}")
    return bad


def engines_tests() -> list[str]:
    """Two-engine portfolio (engines.py) and positions / sell reminders (positions.py)."""
    import numpy as np
    import pandas as pd
    from datetime import datetime
    from unittest import mock
    from . import engines, positions
    bad: list[str] = []
    # --- dividends from the reference price, a 25% bonus in between scales the older dividend
    days = pd.bdate_range("2024-09-02", "2026-12-11")
    n = len(days)
    end = days[-1]

    def stock(sym, d_new, d_old):
        c = np.linspace(80, 100, n)
        exf = np.ones(n)
        i_new = days.searchsorted(end - pd.Timedelta(days=200))
        i_bon = days.searchsorted(end - pd.Timedelta(days=300))
        i_old = days.searchsorted(end - pd.Timedelta(days=500))
        exf[i_new] = 1 - d_new / c[i_new - 1]
        exf[i_bon] = 0.8
        exf[i_old] = 1 - d_old / c[i_old - 1]
        res = [{"sym": sym, "date": days[i_new - 30], "div": d_new * 10, "bonus": np.nan},
               {"sym": sym, "date": days[i_bon - 40], "div": np.nan, "bonus": 25.0},
               {"sym": sym, "date": days[i_old - 30], "div": d_old * 10, "bonus": np.nan}]
        return pd.DataFrame({"date": days, "sym": sym, "c": c, "exf": exf}), res
    a, ra = stock("AAA", 12.0, 10.0)
    b, rb = stock("BBB", 12.0, 15.0)      # chemical, dividend not raised (15 x 0.8 = 12)
    df = pd.concat([a, b], ignore_index=True)
    res = pd.DataFrame(ra + rb)
    t = engines.div_table(df, res, end, {"AAA": "CEMENT", "BBB": "CHEMICAL"})
    x = t.loc["AAA"]
    if abs(x["dps12"] - 12) > 1e-6 or abs(x["prev"] - 8) > 1e-6:
        bad.append(f"dividends 12 / 8 (older one x 0.8 for the bonus): got {x['dps12']} / {x['prev']}")
    if not (x["cons"] and x["raised"] and x["v2"] and x["above200"]) or abs(x["y"] - 0.12) > 1e-6 or abs(x["anchor"] - 150) > 1e-6:
        bad.append(f"AAA flags {dict(x)}")
    if t.loc["BBB", "v2"] or t.loc["BBB", "raised"]:
        bad.append("a chemical company without a raise passed the income buy rule")
    # --- first dividend after a 2-for-1 split: the source took off the old amount (3.00), 1.50 was paid
    def split_case(first, bonus):
        c, exf = np.full(n, 120.0), np.ones(n)
        iv = [days.searchsorted(end - pd.Timedelta(days=q)) for q in (300, 200, 180, 60)]
        c[iv[1]:] = 60.0
        for q, dps in ((iv[0], 3.0), (iv[2], first), (iv[3], 3.0 if bonus else 1.5)):
            exf[q] = 1 - dps / c[q - 1]
        exf[iv[1]] = 0.5
        r_ = [{"sym": "SPL", "date": days[q - 8], "div": 30.0, "bonus": np.nan} for q in (iv[0], iv[2], iv[3])]
        if bonus:
            r_.append({"sym": "SPL", "date": days[iv[1] - 20], "div": np.nan, "bonus": 100.0})
        return engines.div_table(pd.DataFrame({"date": days, "sym": "SPL", "c": c, "exf": exf}), pd.DataFrame(r_), end, {}).loc["SPL", "dps12"]
    for first, bonus, want in ((3.0, False, 4.5), (1.5, False, 4.5), (3.0, True, 7.5)):
        got = split_case(first, bonus)
        if abs(got - want) > 1e-6:
            bad.append(f"dividends around a {'100% bonus' if bonus else '2-for-1 split'} (first {first}): got {got}, want {want}")
    # --- income rules
    inc = pd.DataFrame({"y": [0.12, 0.13, 0.075, 0.12, 0.09], "cons": [True, True, True, False, True],
                        "v2": [True, True, False, False, False], "above200": [True, False, True, True, True],
                        "anchor": [150, 150, 90, 0, 120], "dps12": [12, 13, 7.5, 12, 9], "m200": [90] * 5,
                        "raised": [True] * 5, "at_peak": [False] * 5}, index=["NEW", "BELOW", "H1", "H2", "H3"])
    mem = ["NEW", "BELOW", "H1", "H2", "H3"]
    lst, sells, buys = engines.decide_income(inc, mem, ["H1", "H2", "H3", "GONE"])
    if lst != ["BELOW", "H3", "NEW"] or set(sells) != {"H1", "H2", "GONE"} or sorted(buys) != ["BELOW", "NEW"]:
        bad.append(f"income decision {lst} {sells} {buys}")
    # teacher's peak rule: at last year's peak without a raise = sold; with a raise = kept; still 10x = kept
    pk = inc.copy()
    pk.loc["H3", ["at_peak", "raised"]] = [True, False]
    _, s2, _ = engines.decide_income(pk, mem, ["H3"])
    pk.loc["H3", "raised"] = True
    _, s3, _ = engines.decide_income(pk, mem, ["H3"])
    pk.loc["NEW", ["at_peak", "raised"]] = [True, False]
    _, s4, _ = engines.decide_income(pk, mem, ["NEW"])
    if "peak" not in s2.get("H3", "") or s3 or s4:
        bad.append(f"income peak rule {s2} {s3} {s4}")
    if "12.5x" not in sells["H1"] or "dividend stopped" not in sells["H2"] or "left" not in sells["GONE"]:
        bad.append(f"income sell reasons {sells}")
    # --- growth rules: top 10 bought, kept while in the top 20
    g = pd.DataFrame({"rank": range(1, 31), "score": np.linspace(1, 0, 30), "decile": [10] * 30},
                     index=[f"S{i}" for i in range(1, 31)])
    g.attrs["n"] = 30
    lst, sells, buys = engines.decide_growth(g, ["S5", "S15", "S25"])
    if "S15" not in lst or "S25" in lst or set(sells) != {"S25"} or len(buys) != 9 or len(lst) != 11:
        bad.append(f"growth decision {lst} {sells} {sorted(buys)}")
    if engines.weights(["a", "b", "c"]) != {"a": 0.2, "b": 0.2, "c": 0.2} or abs(engines.weights(list("abcdefghij"))["a"] - 0.1) > 1e-9:
        bad.append("weights (max 20% a stock)")
    yw = engines.weights(["a", "b"], {"a": 0.15, "b": 0.10})          # 2 names: 40% invested, split 60 / 40 by yield
    yw6 = engines.weights(list("abcdef"), {"a": 0.30, "b": 0.10, "c": 0.10, "d": 0.10, "e": 0.10, "f": None})
    if abs(yw["a"] - 0.2) > 1e-9 or abs(yw["b"] - 0.16) > 1e-9 or abs(yw6["a"] - 0.2) > 1e-9 or abs(yw6["f"] - 0.08 / 0.78) > 1e-9:
        bad.append(f"yield weights {yw} {yw6}")
    # --- safety rules of 26 Dec 2026: 10% cap over both halves, Rs 5m a day, profit not below a year ago (buys only)
    tg = engines.targets({"inc": ["X", "Y"], "inc_y": {"X": 0.1, "Y": 0.1}, "gro": ["X"] + [f"G{i}" for i in range(9)]}, 0.10)
    if abs(tg["inc"]["X"] / 2 + tg["gro"]["X"] / 2 - 0.10) > 1e-9 or abs(tg["inc"]["X"] - 0.4 / 3) > 1e-9 or abs(tg["inc"]["Y"] - 0.2) > 1e-9:
        bad.append(f"10% cap over both halves (20% + 10% of a half = 15% -> 10%): {tg}")
    pf = {"NEW": {"yoy": 0.1, "label": "1Q27"}, "BELOW": {"yoy": -0.2, "label": "1Q27"}, "H3": {"yoy": -0.5, "label": "1Q27"}}
    lst, sells, buys = engines.decide_income(inc, mem, ["H3"], pf, {"NEW": 9e6, "BELOW": 9e6, "H3": 1e6})
    if lst != ["H3", "NEW"] or sells or list(buys) != ["NEW"]:
        bad.append(f"profit check: falling profit not bought, held stock kept: {lst} {sells} {buys}")
    if engines.decide_income(inc, mem, [], pf, {"NEW": 4e6})[0] or engines.decide_income(inc, mem, [], {}, None)[0]:
        bad.append("a thinly traded stock, or one without a recent result, was bought")
    lst, _, buys = engines.decide_growth(g, ["S15"], {f"S{i}": 9e6 for i in range(1, 31) if i not in (3, 15)})
    if "S3" in buys or "S11" not in buys or "S15" not in lst or len(buys) != 10:
        bad.append(f"growth: thin S3 replaced by S11, held thin S15 kept: {lst}")
    two = {"books": {k: {"units": {"X": u, k: 0.5 - u}, "cash": 0.0, "last_px": {"X": 1.0, k: 1.0}} for k, u in (("inc", 0.10), ("gro", 0.05))},
           "calls": [], "pending": {"date": "2026-12-31", "inc": ["X", "inc"], "gro": ["X", "gro"], "inc_y": {}}}
    if list(engines.over_cap(two["books"], {}, 0.10)) != ["X", "inc", "gro"]:
        bad.append(f"stocks above the cap: {engines.over_cap(two['books'], {}, 0.10)}")
    engines._execute(two, pd.Timestamp("2027-01-01"), {"X": 1.0, "inc": 1.0, "gro": 1.0}, {}, None)
    if engines.over_cap(two["books"], {}, 0.10):
        bad.append(f"after the open a stock is still above 10%: {engines.over_cap(two['books'], {}, 0.10)}")
    few = pd.DataFrame({"sym": ["A"], "date": [end], "c": [1.0], "v": [1.0]})
    if engines.safety(few, pd.DataFrame({"yoy_q": [0.1], "date": [end], "sym": ["A"], "label": ["1Q27"], "eps_q": [1.0]}), end, [f"M{i}" for i in range(100)]) != (None, None):
        bad.append("missing data must skip a safety check, not stop all buying")
    # --- trim band: a held stock 2% of the whole portfolio off its target is left alone, 6% off is traded
    bk = {"units": {"A": 0.5, "B": 0.5}, "cash": 0.0, "last_px": {}}
    engines._trade(bk, {"A": 1.0, "B": 1.0}, {"A": 0.54, "B": 0.46}, band=0.05)
    left = abs(bk["units"].get("A", 0) - 0.5) < 1e-9
    bk2 = {"units": {"A": 0.5, "B": 0.5}, "cash": 0.0, "last_px": {}}
    engines._trade(bk2, {"A": 1.0, "B": 1.0}, {"A": 0.62, "B": 0.38}, band=0.05)
    if not left or abs(bk2["units"].get("A", 0) - 0.62 * (1 - engines.COST * 0.24)) > 1e-9:
        bad.append(f"trim band {bk} {bk2}")
    # --- paper book: cost 0.25% a side on what is traded
    book = {"units": {}, "cash": 1.0, "last_px": {}}
    turn = engines._trade(book, {"A": 10.0, "B": 20.0}, {"A": 0.5, "B": 0.5})
    if abs(turn - 1.0) > 1e-9 or abs(engines._nav(book, {"A": 10.0, "B": 20.0}) - 0.9975) > 1e-9:
        bad.append(f"paper trade turnover {turn} nav {engines._nav(book, {'A': 10.0, 'B': 20.0})}")
    # --- call life cycle: decided -> bought at the next open -> sell call -> closed at the open after
    st = {"books": {"inc": {"units": {}, "cash": 0.5, "last_px": {}}, "gro": {"units": {}, "cash": 0.5, "last_px": {}}},
          "calls": []}
    engines._apply_decision(st, pd.Timestamp("2026-11-30"), {"AAA": 100.0}, ["AAA"], {}, {"AAA": "yield 12%"}, [], {}, {}, {})
    engines._execute(st, pd.Timestamp("2026-12-01"), {"AAA": 101.0}, {"AAA": 101.0}, 170000.0)
    c = st["calls"][0]
    if c["status"] != "open" or c["entry_o"] != 101.0 or c["entry_d"] != "2026-12-01" or st.get("pending"):
        bad.append(f"entry at the next open {c}")
    engines._apply_decision(st, pd.Timestamp("2026-12-31"), {"AAA": 152.0}, [], {"AAA": "yield 7.9%"}, {}, [], {}, {}, {})
    if c["status"] != "sell" or engines.held(st, "inc") != ["AAA"]:
        bad.append(f"sell call {c['status']} held {engines.held(st, 'inc')}")
    engines._execute(st, pd.Timestamp("2027-01-01"), {"AAA": 150.0}, {"AAA": 150.0}, 175100.0)
    px = {"ac": {"AAA": pd.Series({pd.Timestamp("2027-01-01"): 150.0})},
          "ao": {"AAA": pd.Series({pd.Timestamp("2026-12-01"): 100.0, pd.Timestamp("2027-01-01"): 150.0})}}
    r, k = engines.call_return(c, px, pd.Series(dtype=float), pd.Series(dtype=float), pd.Timestamp("2027-01-01"))
    if c["status"] != "closed" or abs(r - 0.5) > 1e-9 or abs(k - 0.03) > 1e-9:
        bad.append(f"closed call return {r} vs KSE-100 {k} (+50% / +3%)")
    c["ret"], c["kret"] = r, k
    engines._apply_decision(st, pd.Timestamp("2027-01-29"), {"AAA": 120.0}, ["AAA"], {}, {"AAA": "yield 11%"}, [], {}, {}, {})
    v = engines.view(st, pd.Timestamp("2027-01-29"), pd.DataFrame(), g, mem, holiday=lambda d: False)
    lines = [engines._act_line(a) for a in v["acts"]]
    if not lines or "Called before" not in lines[0] or "+50.0%" not in lines[0]:
        bad.append(f"a repeated call does not say how the last one went: {lines}")
    # --- month ends (no holidays): 14 Dec -> 31 Dec; 30 Nov is one itself
    if engines.next_month_end(pd.Timestamp("2026-12-14"), lambda d: False) != pd.Timestamp("2026-12-31") or \
            engines.next_month_end(pd.Timestamp("2026-11-30"), lambda d: False) != pd.Timestamp("2026-11-30"):
        bad.append("next month-end session")
    # --- positions and sell reminders
    for txt, want in (("FFC 100 @ 560", ("FFC", 100.0, 560.0)), ("ffc @560", ("FFC", None, 560.0)), ("FFC", ("FFC", None, None)),
                      ("FFC 1,000 @ Rs 560.5", ("FFC", 1000.0, 560.5)), ("100 FFC", (None, None, None))):
        if positions.parse(txt) != want:
            bad.append(f"parse {txt!r} -> {positions.parse(txt)}")

    class S:
        data: dict = {}
    S.data = {}
    sell = {"kind": "engine", "eng": "inc", "sym": "AAA", "status": "sell", "call_d": "2026-11-30", "entry_d": "2026-12-01",
            "exit_call_d": "2026-12-31", "why_out": "yield 7.9%"}
    data = {"calls": [sell]}
    cfg = {"two_engine": {"reminders": True}}
    with mock.patch("pipeline.callwatch.load", lambda force=False: data):
        positions.bought(S, "AAA", 100, 101.0, datetime(2026, 12, 2, 10, 0))
        m1 = positions.reminders(datetime(2026, 12, 31, 17, 50), S, cfg)
        m2 = positions.reminders(datetime(2026, 12, 31, 18, 0), S, cfg)
        pl = positions.plan_lines(S, data, datetime(2027, 1, 1, 9, 5))
        data["calls"] = [{**sell, "status": "closed", "exit_d": "2027-01-01", "exit_o": 150.0}]
        m3 = positions.reminders(datetime(2027, 1, 1, 10, 0), S, cfg)
        m4 = positions.reminders(datetime(2027, 1, 1, 11, 5), S, cfg)
        m5 = positions.reminders(datetime(2027, 1, 1, 12, 0), S, cfg)
        out = positions.sold(S, "AAA", 151.5, datetime(2027, 1, 1, 12, 30))
        m6 = positions.reminders(datetime(2027, 1, 4, 9, 0), S, cfg)
    if not m1 or "SELL at the next open" not in m1 or m2:
        bad.append(f"sell reminder once: {m1!r} / {m2!r}")
    if not any("SELL AAA" in x and "you hold it" in x for x in pl):
        bad.append(f"09:05 plan misses the sell of a held stock: {pl}")
    if m3 or not m4 or "still hold" not in m4 or m5:
        bad.append(f"'still hold' after the model sold: {m3!r} / {m4!r} / {m5!r}")
    if "+50.0%" not in out or m6 or S.data["my_pos"]:
        bad.append(f"sold: {out!r} / reminder after selling {m6!r}")
    # --- price levels for held stocks (positions.levels_check), FFC-like numbers of 15 Dec 2026
    lv = {"c": 578.0, "d12": 50.0, "prev": 49.5, "raised": False, "anchor": 625.0, "hi": 673.16, "m200": 543.46,
          "pre": 584.24, "ex": "2026-11-06", "me": False, "sess": "2026-12-15"}
    P = {"qty": 30, "px": 538.0}
    keys = lambda price, l=lv: [k.split(":")[0] for k, _ in positions.events("FFC", P, l, price, "2026-12")]
    for price, want in ((580, []), (585, ["pre"]), (620, ["pre", "anchor"]), (660, ["pre", "anchor", "peak"]),
                        (680, ["pre", "anchor", "peak", "high"])):
        if keys(price) != want:
            bad.append(f"levels at {price}: {keys(price)} want {want}")
    if keys(660, {**lv, "raised": True, "anchor": 700.0}) != ["pre", "peakr"]:
        bad.append(f"levels with a dividend raise: {keys(660, {**lv, 'raised': True, 'anchor': 700.0})}")
    if "about 10 shares" not in positions.events("FFC", P, lv, 621, "2026-12")[1][1]:
        bad.append("levels: third of the shares not named")
    pt = positions.plan_text(lv, 30)
    if not (pt.index("625.00") < pt.index("659.70") and "543.46" in pt):
        bad.append(f"plan text order: {pt}")
    S.data = {"my_pos": {"FFC": {"d": "2026-12-10", "qty": 30, "px": 538.0}}}
    data2 = {"calls": [], "levels": {"FFC": lv}}
    t = datetime(2026, 12, 16, 10, 0)
    with mock.patch("pipeline.callwatch.load", lambda force=False: data2), \
         mock.patch("pipeline.levelwatch.live_prices", lambda view, syms: ({"FFC": 621.0}, "test")), \
         mock.patch("pipeline.watchers.trading_started", lambda now, view: True), \
         mock.patch("pipeline.watchers.view_session", lambda view, state, now: "today"):
        l1 = positions.levels_check(t, S, {}, [{"x": 1}])
        l2 = positions.levels_check(t, S, {}, [{"x": 1}])
        data2["levels"]["FFC"] = {**lv, "d12": 56.0, "raised": True, "anchor": 700.0, "me": True}
        l3 = positions.levels_check(datetime(2026, 12, 31, 18, 0), S, {}, None)
        l4 = positions.levels_check(datetime(2026, 12, 31, 18, 30), S, {}, None)
        o = positions.sold(S, "FFC", 620.0, t, qty=10)
    if not l1 or "SELL 1/3" not in l1 or "about 10 shares" not in l1 or l2:
        bad.append(f"level alert once: {l1!r} / {l2!r}")
    if not l3 or "dividend raised" not in l3 or "SELL the rest" not in l3 or l4:
        bad.append(f"raise + month-end trend exit: {l3!r} / {l4!r}")
    if S.data["my_pos"].get("FFC", {}).get("qty") != 20 or "20 shares still tracked" not in o:
        bad.append(f"part sale: {o!r} {S.data['my_pos']}")
    # --- the card draws
    try:
        st2 = {"start": "2026-12-14", "hist": [["2026-12-14", 1, 170000, 1, .5, .5], ["2026-12-15", 1.01, 171000, 1.0005, .5, .51]],
               "calls": [{**c, "status": "open", "ret_now": 0.05, "kret_now": 0.01, "now": 105.0, "eng": "gro", "sym": "S1"}]}
        v2 = {"next": pd.Timestamp("2026-12-16"), "me": pd.Timestamp("2026-12-31"), "acts": [], "inc": [],
              "gro": [{"c": st2["calls"][0], "rank": 1}], "cand_inc": ["X"], "v2_below": [], "cand_gro": [], "avoid": ["Y"],
              "n": 95, "decision_today": False}
        png = engines.card({"brand": {"style": "v2"}}, st2, v2, pd.Timestamp("2026-12-15"))
        if len(png) < 20000:
            bad.append("card too small")
    except Exception as e:  # noqa: BLE001
        bad.append(f"card failed: {type(e).__name__}: {e}")
    return bad



def ipowatch_tests() -> list[str]:
    """IPO watch: stage sorting and each stage sent once."""
    import time as _t
    from datetime import datetime as _dt
    from types import SimpleNamespace as NS
    from . import ipowatch
    bad = []
    cases = {"PSX approves LSE SPAC III's listing application, draft prospectus ahead of planned IPO": "approval",
             "LSE SPAC-III IPO opens for subscription on Jan 6": "subscription",
             "LSE SPAC-III IPO oversubscribed 5 times": "ballot", "LSE SPAC-III lists on PSX": "listing"}
    for t, want in cases.items():
        got = (ipowatch.stage_of(t) or ("none",))[0]
        if got != want:
            bad.append(f"stage {got} != {want}: {t[:40]}")
    cfg = {"ipo_watch": {"enabled": True, "every_minutes": 60, "names": [
        {"name": "LSE SPAC-III", "match": r"spac[- ]?(iii|3)\b", "query": "x", "note": "apply"}]}}
    items = [NS(title="LSE SPAC-III IPO opens for subscription on Jan 6", source="BR", url="u", published=_dt(2026, 12, 21)),
             NS(title="LSE SPAC-II shares rise", source="BR", url="u", published=None)]
    st = NS(data={})
    m1 = ipowatch.check(None, st, cfg, search=lambda q: items)
    if not m1 or "Subscription opens" not in m1 or "SPAC-II shares" in m1 or "Our read: apply" not in m1:
        bad.append(f"first alert {m1!r}")
    if ipowatch.check(None, st, cfg, search=lambda q: items) is not None:
        bad.append("ran again inside the hour")
    st.data["ipo_watch"]["_t"] = _t.time() - 7200
    if ipowatch.check(None, st, cfg, search=lambda q: items) is not None:
        bad.append("same stage sent twice")
    return bad

def mywatch_tests() -> list[str]:
    """What happens at the companies you own (mywatch.py): announcements, results, moves, week against the index."""
    from datetime import datetime
    from unittest import mock

    from . import mywatch as W
    bad: list[str] = []

    class S:
        data: dict = {"my_pos": {"AAAA": {"qty": 100, "px": 90.0}, "BBBB": {"qty": 10, "px": 50.0}}}

    def ok(what, cond):
        if not cond:
            bad.append(what)
    t = lambda h, m, d=29: datetime(2026, 12, d, h, m)
    page = {"AAAA": [{"kind": "other", "date": "2026-12-28", "title": "Old notice", "url": "u0"}], "BBBB": []}
    fetch = lambda s: {"symbol": s, "filings": page[s]}
    ok("first look must be silent", W.filings(t(10, 0), S, {}, fetch) is None)
    page["AAAA"] += [{"kind": "other", "date": "2026-12-29", "title": "Material Information", "url": "https://x/1"},
                     {"kind": "other", "date": "2026-12-29", "title": "Credit of Final Cash Dividend", "url": "u2"},
                     {"kind": "results", "date": "2026-11-01", "title": "Financial Results for the Quarter", "url": "u3"}]
    ok("asked again too soon", W.filings(t(10, 2), S, {}, fetch) is None)
    m = W.filings(t(10, 6), S, {}, fetch) or ""
    ok(f"new notice: {m!r}", "Material Information" in m and "https://x/1" in m and "Credit of" not in m and "Quarter" not in m)
    ok("same notice twice", W.filings(t(10, 12), S, {}, fetch) is None)
    row = {"company_code": "AAAA", "bm_year": 2026, "bm_quarter_number": "2Q27", "date": t(9, 0), "bm_dividend": "25%"}
    up = {"label": "HY27", "annual": False, "eps": 5.0, "eps_ly": 4.0, "eps_q": 5.0, "eps_q_ly": 4.0, "yoy_q": .25, "yoy": .25, "div": 25}
    ok("result without figures must wait", W.results(t(11, 0), S, {}, [row], lambda s, q: None) is None)
    m = W.results(t(11, 5), S, {}, [row, dict(row, company_code="ZZZZ")], lambda s, q: up) or ""
    ok(f"result: {m!r}", "5.00 vs 4.00" in m and "25%" in m and "reason to hold stands" in m and "ZZZZ" not in m)
    ok("same result twice", W.results(t(11, 9), S, {}, [row], lambda s, q: up) is None)
    for g, w in ((.05, "Nothing to change"), (-.1, "do not add until"), (-.4, "fell sharply")):
        ok(f"verdict {g}", w in W.verdict({"yoy_q": g}))
    ok("verdict still losing", "more than a year ago" in W.verdict({"eps": -10.1, "eps_ly": -9.3}) and "less than" in W.verdict({"eps": -1, "eps_ly": -9.3}))
    import io
    import logging
    buf = io.StringIO()
    hd = logging.StreamHandler(buf)
    root = logging.getLogger()
    keep, dis = root.level, logging.root.manager.disable
    logging.disable(logging.NOTSET)
    root.addHandler(hd)
    try:
        with W.masked({"AAAA": 1}):
            logging.getLogger("psx").error("PSX page AAAA failed: /company/AAAA (retry)")
    finally:
        root.removeHandler(hd)
        root.setLevel(keep)
        logging.disable(dis)
    ok(f"holding named in the log: {buf.getvalue()!r}", "AAAA" not in buf.getvalue() and "***" in buf.getvalue())
    ok("verdict loss", "turned to a loss" in W.verdict({"yoy_q": -2, "to_loss": True}))
    px = {"AAAA": 96.0, "BBBB": 50.5}
    view = [{"company_code": "AAAA", "LDCP": 100.0, "CurrentIndex": 99.0, "PreIndex": 100.0}, {"company_code": "BBBB", "LDCP": 50.0}]
    with mock.patch("pipeline.levelwatch.live_prices", lambda v, syms: (dict(px), "t")), mock.patch("pipeline.watchers.trading_started", lambda n, v: True), \
         mock.patch("pipeline.watchers.view_session", lambda v, st, n: "today"):
        go = lambda h, mi: W.moves(t(h, mi), S, {}, view, lambda c, n, st, now: {})
        a, b = go(11, 0) or "", go(11, 1)
        px["AAAA"] = 91.5
        c = go(12, 0) or ""
    ok(f"move: {a!r}", "-4.0%" in a and "Rs -400 for you" in a and "KSE-100 -1.0%" in a and "BBBB" not in a)
    ok("move repeated", b is None)
    ok(f"next step: {c!r}", "-8.5%" in c)
    # lock in the gain on half: falling profit + bounce under the 200-day only; then the buy-back, both ways
    weak = {"in": True, "c": 100.0, "m200": 120.0, "r20": .12, "yq": -.3, "sess": "2026-12-29", "v2": False}
    for nm, ch, want in (("weak bounce", {}, "bounce"), ("profit up", {"yq": .1}, None), ("small bounce", {"r20": .05}, None), ("over 200-day", {"m200": 90.0}, None),
                         ("outside KSE-100", {"in": False}, None), ("no result", {"yq": None}, None)):
        ok(f"lock kind {nm}", W.lock_kind({**weak, **ch}) == want)
    lv = {"AAAA": weak, "BBBB": {**weak, "yq": .2, "m200": 80.0, "v2": True}}
    ok("lock at midday", W.lock_new(t(13, 0), S, {}, lv) is None)
    m = W.lock_new(t(18, 0), S, {}, lv) or ""
    ok(f"lock text {m!r}", "about 50 of your 100 shares" in m and "Wed 30 Dec" in m and "92.00" in m and "BBBB" not in m)
    ok("lock repeated", W.lock_new(t(18, 10), S, {}, lv) is None and W.lock_new(t(8, 30, 30), S, {}, lv) is None)
    px["AAAA"] = 102.0
    with mock.patch("pipeline.levelwatch.live_prices", lambda v, syms: (dict(px), "t")), mock.patch("pipeline.watchers.trading_started", lambda n, v: True), \
         mock.patch("pipeline.watchers.view_session", lambda v, st, n: "today"):
        a = W.lock_watch(t(9, 35, 30), S, {}, view)
        ref = S.data["my_watch"]["lock"]["AAAA"]["ref"]
        px["AAAA"] = 110.5
        b = W.lock_watch(t(11, 0, 31), S, {}, view)       # 8% higher counts on the close only
        c = W.lock_watch(t(15, 45, 31), S, {}, view) or ""
        S.data["my_watch"]["lock"]["AAAA"] = {"day": "2026-12-30", "c": 100.0, "ref": 102.0}
        px["AAAA"] = 93.5
        d = W.lock_watch(t(11, 0, 31), S, {}, view) or ""
        e = W.lock_watch(t(11, 5, 31), S, {}, view)
    ok(f"buy-back {a!r} {ref} {b!r} {c!r} {d!r}", a is None and ref == 102.0 and b is None and "wrong way" in c and "buy the shares back now" in d and e is None)
    o = W.order_lines({**S.data["my_pos"], "CCCC": {"qty": 1, "px": 1.0}}, lv)
    ok(f"order {o}", o[0].startswith("1. AAAA") and "42%" in o[0] and o[1].startswith("2. BBBB") and "70%" in o[1] and "CCCC" in o[2])
    for d, x, y in ((21, .10, .05), (28, .01, .02), (29, -.02, .01)):
        W.record_day(S, f"2026-12-{d}", x, y)
    w = W.score(S, "2026-12-28")
    ok(f"week score {w}", w is not None and abs(w[0] + .0102) < 1e-9 and abs(w[1] - .0302) < 1e-9 and w[2] == 2)
    ok("score lines", len(W.score_lines(S, t(17, 0))) == 2 and "behind by 4.0 points" in W.score_lines(S, t(17, 0))[0])
    return bad


def valuewatch_tests() -> list[str]:
    """Value Watch (valuewatch.py): the formula by hand, every check, the list between posts, wording and post days."""
    from . import valuewatch as V
    bad: list[str] = []

    def ok(name, cond):
        if not cond:
            bad.append(name)
    PW = "POWER GENERATION & DISTRIBUTION"
    good = V.assess(50, 100, 20, 8, 0.2, 6, 5, 45, PW)
    ok("a cheap healthy share passes", good["passed"] and not good["why"])
    ok("profit down fails", not V.assess(50, 100, 20, 8, 0.2, 4, 5, 45, PW)["passed"])
    ok("trend down fails", V.assess(50, 100, 20, 8, 0.2, 6, 5, 55, PW)["why"] == ["price trend is down"])
    ok("unknown inputs fail", not V.assess(50, 100, 20, 8, 0.2, None, 5, 45, PW)["passed"] and not V.assess(50, 100, 20, 8, 0.2, 6, 5, None, PW)["passed"])
    ok("a boom year is named", V.assess(50, 100, 40, 0, 0.01, 6, 5, 45, PW)["why"][0] == "not cheap in a normal year")
    ok("dividend above profit fails", "paid out more than it earned" in V.assess(50, 100, 20, 25, 0.2, 6, 5, 45, PW)["why"])
    mk = lambda s, p, f, ps=False, why=(): {"sym": s, "price": p, "fair": f, "ratio": f / p, "below": 1 - p / f, "passed": ps, "why": list(why), "checks": {}}
    st: dict = {}
    c1 = V.update(st, [mk("AAA", 100, 150, why=["price trend is down"]), mk("BBB", 90, 110), mk("CCC", 80, 90)], "2027-01-01", 1000.0)
    ok("listed only at 25% below", list(st["listed"]) == ["AAA"] and c1["new"] == ["AAA"])
    spec, text = V.build([mk("AAA", 100, 150, why=["price trend is down"]), mk("BBB", 90, 110)], st, c1, "2027-01-01", 12.0, 1000.0)
    ok("row and near list", spec["rows"][0][2] == "33% below" and "Price trend is down" in text and "BBB 18%" in text and "New on the list" not in text)
    ok("a listed share stays at 20% below", V.update(st, [mk("AAA", 100, 125)], "2027-01-04", 1010.0)["left"] == [] and "AAA" in st["listed"])
    ok("not checked today: stays", V.update(st, [mk("BBB", 90, 110)], "2027-01-05", 1010.0)["left"] == [] and "AAA" in st["listed"])
    ok("newly passes once", V.update(st, [mk("AAA", 105, 150, True)], "2027-01-06", 1010.0)["passed"] == ["AAA"]
       and V.update(st, [mk("AAA", 106, 150, True)], "2027-01-07", 1010.0)["passed"] == [])
    c2 = V.update(st, [mk("AAA", 140, 150)], "2027-01-08", 1050.0)
    ok("leaves with its result", c2["left"][0]["px1"] == 140 and V._left_line(c2["left"][0]) ==
       "AAA left the list: the gap to fair value has narrowed. Price +40% since 1 Jan, KSE-100 +5%")
    spec, text = V.build([], st, c2, "2027-01-08", 12.0, 1050.0)
    ok("empty week still says so", spec["title"] == "No large share is 25% below fair value today" and "holding" not in text and V.NOTE in text)
    ok("names and the refinery note", V.short_name("Nishat Mills Ltd. Consolidated") == "Nishat Mills" and V.short_name("The Bank Of Punjab") == "Bank of Punjab"
       and V._why({"why": ["price trend is down", "x"], "sector": "REFINERY", "passed": False}) == "Price trend is down; refinery profits swing a lot")
    nb = V.build([{**mk("NBX", 90, 110), "checks": {"normal": True, "cover": False}}], {}, {"new": [], "left": [], "passed": []}, "2027-01-08", 12.0, None)[1]
    ok("a dividend above profit is not next in line", "NBX" not in nb)
    lg = V.build([{**mk("LONGX", 1160, 1950, why=["not cheap in a normal year", "latest profit is below a year ago"]), "name": "Very Long Company Name Of Pakistan Industries Ltd."}],
                 {"listed": {"LONGX": {"d": "2027-01-01", "px": 1, "k": None}}}, {"new": [], "left": [], "passed": []}, "2027-01-08", 12.0, None)[0]["rows"][0][1]
    ok("a long row drops the second reason whole", len(lg) <= V.ROW and lg.endswith("normal year"))
    ok("no advice words", not any(w in (text + spec["why"]).lower() for w in (" buy ", " sell ", "guarantee")))
    ok("post days", V.due({}, "2026-12-28") and V.due({"weekly": "2026-12-28"}, "2027-01-01") and not V.due({"weekly": "2026-12-28"}, "2026-12-30")
       and V.due({"weekly": "2027-01-01"}, "2027-01-08") and not V.due({"weekly": "2027-01-01"}, "2027-01-07"))
    ok("source differences", V._tolerable(["2026 Q4 EPS 25.95 on the snapshot vs 22.61 announced (15% apart)"]) and not V._tolerable(["bonus issue in 12 months"])
       and not V._tolerable(["x (35% apart)"]))
    return bad


def zonewatch_tests() -> list[str]:
    """Accumulation zone alerts (zonewatch.py): every event by hand, and every case that must stay silent."""
    import types
    from datetime import datetime as _dt
    from unittest import mock

    from . import commands, watchers, zonewatch as Z
    from .sources import psx
    bad: list[str] = []

    def ok(name, cond):
        if not cond:
            bad.append(name)
    x = {"name": "Alpha Bank", "sector": "COMMERCIAL BANKS", "grade": "A", "fair": 100.0, "low": 93.0, "high": 108.0, "q": "2026 Q3", "eps": 15.0,
         "dps": 6.0, "cut": False, "yoy": [4.0, 3.0], "usual": None, "close": 90.0, "ma200": 95.0}
    z = {"open": {}, "rest": {}, "past": []}
    mv = lambda p, day, y=x, k=1000.0: Z.move(z, "AAA", y, p, day, k)  # noqa: E731
    ok("steps at 85, 77.5 and 70", [Z.step_of(r) for r in (0.86, 0.85, 0.78, 0.775, 0.70, 0.5)] == [0, 1, 1, 2, 3, 3])
    ok("above the zone: nothing", mv(85.5, "2027-01-04") is None and not z["open"])
    ok("enters once", mv(85.0, "2027-01-05")[0] == "enter" and mv(84.0, "2027-01-05") is None and z["open"]["AAA"]["step"] == 1)
    ok("second step once", mv(77.0, "2027-01-20")[0] == "step" and mv(76.5, "2027-01-21") is None)
    ok("a small change of value is not news", mv(80.0, "2027-01-25", {**x, "fair": 102.0}) is None)
    v = mv(80.0, "2027-02-20", {**x, "fair": 90.0})
    ok("a lower value stops the buying", v[0] == "value" and "stop adding" in v[1] and "Rs 76.50 or less" in v[1])
    t = mv(101.0, "2027-06-01", x, 1100.0)
    ok("reached value, with its result", t[0] == "target" and "+19% since the alert at Rs 85.00 on 5 Jan 2027, KSE-100 +10%" in t[1] and not z["open"] and z["past"][0]["px1"] == 101.0)
    ok("rests before a new alert", mv(84.0, "2027-06-20") is None and mv(88.0, "2027-06-21") is None and "AAA" in z["rest"])
    ok("free again 5% above the line", mv(90.0, "2027-06-25") is None and "AAA" not in z["rest"] and mv(84.0, "2027-07-01")[0] == "enter")
    ok("closed after a year", mv(80.0, "2028-07-05")[1].startswith("one year"))
    ok("bonus or split does not fit", not Z.fits(81.8, -0.2, x, True) and Z.fits(84.6, -6.0, x, True) and not Z.fits(45.0, None, x, False) and Z.fits(84.6, None, x, False))
    ok("fingerprint ignores the price", Z.fingerprint({"values": {"bv": 5, "price": 1}, "eps_quarters": {"a": 1}}) == Z.fingerprint({"values": {"bv": 5, "price": 9}, "eps_quarters": {"a": 1}})
       != Z.fingerprint({"values": {"bv": 5, "price": 9}, "eps_quarters": {"a": 1, "b": 2}}))
    # one session of the news loop on a stored table
    st = types.SimpleNamespace(data={"snap": {"kse_session_date": "2027-01-04"}})
    d = {"session": "2027-01-04", "made": "2027-01-04 19:00", "shares": {"AAA": {**x, "close": 90.0}, "BBB": {**x, "close": 80.0}, "CCC": {"why": "no profit"}}}
    view = lambda p: [{"company_code": "AAA", "CurrentPrice": p, "LDCP": 90.0, "CurrentIndex": 990.0, "PreIndex": 1000.0}]  # noqa: E731
    run = lambda when, p, res=None: Z.check(when, st, {}, view(p), res, d)  # noqa: E731
    with mock.patch.object(watchers, "view_session", lambda *a: "today"), mock.patch.object(psx, "live_screener", lambda *a: {}):
        a = run(_dt(2027, 1, 4, 20, 0), 90.0)
        ok("the first evening starts the list in one card", [k for k, _ in a] == ["list"] and a[0][1]["first"] and a[0][1]["rows"][0][0] == "BBB")
        ok("the same table is read once", run(_dt(2027, 1, 4, 20, 10), 90.0) == [])
        Z._PEND.clear()
        ok("one low print is not an alert", run(_dt(2027, 1, 5, 11, 0), 84.0) == [])
        Z._PEND["AAA"] = Z._PEND.get("AAA", 0) - 300
        new = [{"company_code": "AAA", "date": _dt(2027, 1, 5, 10, 0)}]
        ok("a result of today: wait for the new value", run(_dt(2027, 1, 5, 11, 5), 84.0, new) == [])
        ok("after 4 minutes: one card", [k for k, _ in run(_dt(2027, 1, 5, 11, 5), 84.0)] == ["card"] and run(_dt(2027, 1, 5, 11, 6), 84.0) == [])
        old = run(_dt(2027, 1, 14, 11, 0), 84.0)
        st.data["snap"]["kse_session_date"] = "2027-01-13"
        old = run(_dt(2027, 1, 14, 11, 0), 84.0)
        ok("old values: paused, said once", [k for k, _ in old] == ["warn"] and run(_dt(2027, 1, 14, 11, 1), 84.0) == [])
        st.data["snap"]["kse_session_date"] = "2027-01-04"
        ok("a long holiday is not an old table", all(k != "warn" for k, _ in run(_dt(2027, 1, 12, 11, 0), 84.0)))
        ok("quiet at night and switched off", run(_dt(2027, 1, 5, 23, 0), 84.0) == [] and Z.check(_dt(2027, 1, 5, 12, 0), st, {"zone_watch": {"enabled": False}}, view(70.0), None, d) == [])
        d1, d2 = ({**d, "made": f"2027-01-1{i} 19:00", "session": f"2027-01-1{i}", "shares": {**d["shares"], "AAA": {"why": "no profit over the last 4 quarters"}}} for i in (2, 3))
        g = [Z.check(_dt(2027, 1, 12 + i, 20, 0), st, {}, view(84.0), None, q) for i, q in enumerate((d1, d2))]
        ok("a value that is gone is said after two evenings", g[0] == [] and "no fair value now" in g[1][0][1]["lines"][0])
    sp = Z.spec("AAA", x, 80.0)
    # one quiet day: the radar has no page for a KSE-100 member and for a share we follow
    import tempfile
    from pathlib import Path as _P

    from .sources import scs, scs_deep
    page = {"sector": "COMMERCIAL BANKS", "values": {"nos": 1e9, "price": 80.0, "avgvol": 1e6, "bv": 50.0}, "eps_quarters": {"2026 Q3": 4.0}}
    wk = f"{_dt(2027, 1, 5):%G-%V}"
    with tempfile.TemporaryDirectory() as td, mock.patch.object(Z, "PATH", _P(td) / "z.json"), mock.patch.object(scs, "results", lambda *a: []), \
            mock.patch.object(scs, "kse100_view_cached", lambda *a: [{"company_code": "IDX"}]), mock.patch.object(Z, "one", lambda *a: {k: v for k, v in x.items() if k != "close"}), \
            mock.patch.object(scs_deep, "snapshot", lambda s: page if s == "IDX" else None):
        Z.PATH.write_text(__import__("json").dumps({"session": "2027-01-04", "made": "a", "shares": {"OLD": {**x, "fp": "f", "week": wk}, "GONE": {**x, "fp": "f", "week": "2026-40"}}}))
        q = Z.table({}, {"snaps": {}, "act": {"IDX": {"trading_close": 95.0}, "OLD": {"trading_close": 94.0}}, "coe": 0.16}, "2027-01-05", now=_dt(2027, 1, 5, 19, 0))["shares"]
    ok("a quiet day drops no share, an unread page keeps its value for a week at most", set(q) == {"IDX", "OLD"} and q["OLD"]["close"] == 94.0 and q["IDX"]["fair"] == 100.0)
    ok("card: steps, limit, record", sp["rows"][0][1] == "One third at Rs 85.00 or less (now)" and sp["rows"][1][1] == "One third at Rs 77.50 or less" and "5% of your portfolio" in sp["rows"][3][1]
       and "had made money" in sp["why"] and sp["stats"][1][1] == "Rs 70.00 - 85.00")
    ok("no long dashes, no promise", not any(w in str(sp) + Z.caption("AAA", x, 80.0) for w in ("\u2014", "\u2013", "guarantee")))
    y10, y9 = {**x, "dps": 8.0}, {**x, "dps": 7.9}
    ok("yield mark from 10% of the price, on the card, the caption and the list", Z.high(y10, 80.0) and not Z.high(y9, 80.0) and not Z.high({**x, "dps": None}, 80.0)
       and [r[2] for r in Z.spec("AAA", y10, 80.0)["rows"] if r[0] == "Dividend"] == ["Yield 10%+"] and "Yield 10%+" not in str(Z.spec("AAA", y9, 80.0)) + Z.caption("AAA", y9, 80.0)
       and "Yield 10%+: it also paid 10.0%" in Z.caption("AAA", y10, 80.0) and len(Z.caption("AAA", y10, 80.0)) < 1000
       and "value 100. Yield 10%+" in Z.list_spec([("AAA", y10, 80.0)], True, "2027-01-04")["rows"][0][1] and "Yield" not in str(Z.list_spec([("AAA", y9, 80.0)], True, "2027-01-04")))
    ok("a dividend above the profit is not shown as paid", "expect less" in Z.caption("AAA", {**y10, "cut": True}, 80.0) and "expect less next year" in str(Z.spec("AAA", {**y10, "cut": True}, 80.0)["rows"]))
    ok("before the open the list carries the last session's date", Z.price_day(st, _dt(2027, 1, 5, 8, 35)) == "2027-01-04" and Z.price_day(st, _dt(2027, 1, 5, 11, 0)) == "2027-01-05")
    ok("below the zone is not called in the zone", "is below its" in Z.spec("AAA", x, 69.0)["title"] and "is below its" in Z.caption("AAA", x, 69.0) and "is in its" in Z.spec("AAA", x, 70.0)["title"])
    ok("list card names the caution", "Careful: profit is above" in Z.list_spec([("AAA", {**x, "usual": 60.0}, 80.0)], True, "2027-01-04")["rows"][0][1] and Z.care(x, 80.0) == "")
    ok("caption fits a photo", len(Z.caption("AAA", x, 80.0)) < 1000)
    ok("/zones is in the help and menu, state is sealed", "/zones" in commands.HELP and any(m[0] == "zones" for m in commands.MENU) and "zone_watch" in __import__("pipeline.state", fromlist=["PRIVATE"]).PRIVATE)
    return bad


def groupfix_tests() -> list[str]:
    """Profit growth on one basis (groupfix.py), hand-worked. Made-up companies."""
    import pandas as pd

    from . import earnings as E, groupfix as X, predict as P, swingcall as W
    bad: list[str] = []

    def ok(name, cond):
        if not cond:
            bad.append("group growth: " + name)
    ok("switched from parent to group: last year's group figure", X.judge(1.98, 1.36, 1.96, 1.88) == ("group", 1.88))
    ok("both group: nothing changes", X.judge(13.6, 8.91, 13.6, 8.91) == ("", 8.91))
    ok("parent only, same story (+8% and +7%)", X.judge(12.61, 11.64, 13.65, 12.75) == ("", 11.64))
    ok("parent only, other direction: no figure", X.judge(5.03, 1.54, 2.58, 4.01) == ("unclear", None))
    ok("profit against loss: no figure", X.judge(-0.13, 0.40, 0.01, -0.25) == ("unclear", None))
    ok("no second figure for last year: nothing changes", X.judge(2.0, 1.0, 2.0, None) == ("", 1.0))
    ok("new quarter not in the second source yet", X.judge(2.0, 1.4, None, 1.88, True) == ("group", 1.88)
       and X.judge(2.0, 1.4, None, 1.88, False) == ("unclear", None) and X.judge(2.0, 1.9, None, 1.88) == ("", 1.9))
    rows = []
    for s, now, ly in (("AAA", 1.98, 1.36), ("BBB", 5.0, 1.5), ("CCC", 3.0, 2.0)):
        for d, lab, e, c in (("2025-07-25", "HY25", 1.0, 2.0), ("2025-10-27", "3Q25", ly, 2 + ly), ("2026-07-25", "HY26", 1.5, 3.0), ("2026-10-26", "3Q26", now, 3 + now)):
            rows.append({"sym": s, "date": d, "time": "", "label": lab, "eps_q": e, "eps_cum": c, "div": None, "bonus": None, "restated": False})
    h = E.classify(pd.DataFrame(rows))
    f = X.apply(h, {"AAA": {"2026 Q3": 1.96, "2025 Q3": 1.88}, "BBB": {"2026 Q3": 2.58, "2025 Q3": 4.01}}, "2026-12-24")
    last = f[f["label"] == "3Q26"].set_index("sym")
    ok("AAA 1.98 against 1.88 = +5.3%, not a big rise", abs(last.at["AAA", "yoy_q"] - (1.98 / 1.88 - 1)) < 1e-9 and last.at["AAA", "cls"] == "flat"
       and h.set_index(["sym", "label"]).at[("AAA", "3Q26"), "cls"] == "up")
    ok("BBB: no growth, no class", pd.isna(last.at["BBB", "yoy_q"]) and pd.isna(last.at["BBB", "eps_q_ly"]) and last.at["BBB", "cls"] == "n/a")
    ok("CCC without a second source is untouched", abs(last.at["CCC", "yoy_q"] - 0.5) < 1e-9 and last.at["CCC", "basis"] == "")
    ok("announced EPS and 12-month profit never change", f["eps_q"].equals(h["eps_q"]) and f["ttm"].equals(h["ttm"]))
    p = W.profit(f, "2026-12-24")
    ok("calls: BBB has no figure, not the quarter before it", "BBB" not in p and abs(p["AAA"]["yoy"] - (1.98 / 1.88 - 1)) < 1e-9 and "CCC" in p)
    px = pd.DataFrame([{"sym": s, "date": d, "c": 10.0, "chg": 0.01} for s in ("AAA", "BBB", "CCC") for d in pd.bdate_range("2026-07-01", "2026-12-24")])
    ok("prediction inputs leave BBB out too", set(P._results_now(f, px, pd.Timestamp("2026-10-30")).index) == {"AAA", "CCC"})
    ln = E.eps_line({"annual": False, "eps": 5.0, "eps_ly": float("nan"), "basis": "unclear"})
    ok("wording", ln == "quarterly EPS 5.00 (growth not shown: our two sources disagree on it)")
    return bad


def rightprice_tests() -> list[str]:
    """Fair value by sector and the right price to buy (rightprice.py), and the group profit check. Worked by hand."""
    from . import commands, rightprice as R, valuewatch as V
    from .sources import groupeps as G
    bad: list[str] = []

    def ok(name, cond):
        if not cond:
            bad.append(name)
    F, P, C = "FERTILIZER", "POWER GENERATION & DISTRIBUTION", "CEMENT"
    # everything paid out, no growth for 5 years, 16% required, then 6%: 10 x 3.274294 + 10 x 1.06 / 0.10 x 0.476113 = 83.2109
    a = R.of(F, 60.0, 50.0, 10.0, 10.0, 0.2)
    ok("fertilizer: dividends by hand", abs(a["fair"] - 83.2109) < 1e-3 and abs(a["buy"] - 0.85 * a["fair"]) < 1e-9 and abs(a["deep"] - 0.70 * a["fair"]) < 1e-9)
    ok("range around the value", a["low"] < a["fair"] < a["high"])
    # earns exactly the required 16% and pays it all out: worth its book on profit (100), 16 x 8.32109 = 133.137 on dividends, middle 116.569
    b = R.of(P, 90.0, 100.0, 16.0, 16.0, None)
    ok("half profit, half dividends by hand", abs(b["fair"] - 116.5687) < 1e-3)
    ok("zones", [R.of(F, x, 50, 10, 10, 0.2)["zone"] for x in (58, 60, 75, 100, 130)] == ["deep", "buy", "fair", "above", "far"])
    ok("the price never moves the value", len({R.of(P, x, 100.0, 20.0, 8.0, 0.2)["fair"] for x in (10.0, 90.0, 900.0, None)}) == 1)
    ok("growth is capped at 8%", R.of(F, 60, 50, 20, 10, 0.4)["fair"] == R.of(F, 60, 50, 25, 10, 0.5)["fair"])
    c = R.of(C, 170.0, 100.0, 16.0, 16.0, None)
    ok("failed sector: a guide, never a buy price", not c.get("fair") and "buy" not in c and abs(c["guide"] - b["fair"]) < 1e-9 and "did not work" in c["why"])
    ok("no value: loss, no book", all("why" in x and not x.get("fair") and not x.get("guide") for x in (R.of(F, 60, 50, -1, 5, 0.2), R.of(F, 60, -5, 10, 5, 0.2))))
    ok("a dividend above profit counts up to the profit", R.of(F, 60, 50, 10, 14, 0.2)["fair"] == R.of(F, 60, 50, 10, 10, 0.2)["fair"] and R.of(F, 60, 50, 10, 14, 0.2)["cut"])
    ok("a grower is flagged", R.of(F, 500, 60, 25, 12, 0.4)["grower"] and not a["grower"])
    ok("wording", R.headline(a).startswith("Right price to buy: Rs 70.73 or less. Fair value Rs 83.21, accumulation zone Rs 58.25 to Rs 70.73")
       and R.headline(c).startswith("No fair value shown") and "in the accumulation zone" in R.headline(a))
    ok("the model file is whole", all(v["grade"] in "ABC" and v["name"] for v in R.MODEL["sectors"].values()) and R.MODEL["record"]["buy"]["all"]["cases"] > 1000
       and R.rule("FERTILIZER")["method"] == "dividends" and R.rule("no such sector")["name"] == "companies in smaller sectors")
    from datetime import date as _d
    ok("an old result gives no value", R.too_old({"2025 Q3": 1}, _d(2026, 12, 29)) and not R.too_old({"2026 Q3": 1}, _d(2027, 4, 20)) and not R.too_old({"2027 Q1": 1}, _d(2026, 12, 29)))
    log_: dict = {}
    m1 = {**a, "inputs": {"q": "2026 Q3", "eps": 10.0, "bv": 50.0, "dps": 10.0}}
    ok("first answer is stored", R.remember(log_, "AAA", m1, "1 Jan 2027") == "" and len(log_["AAA"]) == 1)
    m2 = {**a, "fair": 83.4, "inputs": {"q": "2026 Q3", "eps": 10.02, "bv": 50.0, "dps": 10.0}}
    ok("same company figures, same value", R.remember(log_, "AAA", m2, "9 Jan 2027") == "" and m2["fair"] == 83.21 and len(log_["AAA"]) == 1)
    m3 = {**a, "fair": 95.0, "inputs": {"q": "2026 Q4", "eps": 12.0, "bv": 50.0, "dps": 11.0}}
    why = R.remember(log_, "AAA", m3, "20 Feb 2027")
    ok("a new result changes it and says why", why.startswith("It was Rs 83.21 on 1 Jan 2027") and "profit a share Rs 10.00 to Rs 12.00" in why and "dividend" in why and "book" not in why)
    old = {"fair": 1.0, "fade": 2.0, "fade_upside": 3.0, "upside": 9.0, "price": 60.0}
    ok("the old model leaves the record", "fade" not in R.attach(old, a) and old["fair"] == a["fair"] and abs(old["upside"] - (a["fair"] / 60 - 1) * 100) < 1e-9)
    page = ("<table><tr><th>Fiscal Quarter</th><th>Q3 2026</th><th>Q2 2026</th><th>Q1 2026</th><th>Q4 2025</th></tr>"
            "<tr><td>Earnings Per Share <i>EPS Growth</i></td><td>1.96</td><td>1.95</td><td>1.96</td><td>2.08</td></tr></table>")
    g = G.parse(page)
    ok("group page read", g == {"2026 Q3": 1.96, "2026 Q2": 1.95, "2026 Q1": 1.96, "2025 Q4": 2.08} and G.parse("<p>x</p>") == {})
    q = [("2025 Q4", 1.37), ("2026 Q1", 2.05), ("2026 Q2", 1.98), ("2026 Q3", 1.98)]
    ok("a parent quarter inside a group row is replaced", G.compare(q, g, True)["state"] == "replace" and abs(G.compare(q, g, True)["ttm"] - 7.95) < 1e-9)
    ok("parent-only row close to the group: same", G.compare(q, g, False)["state"] == "same")
    ok("sources far apart: nothing replaced", G.compare([(k, v / 2) for k, v in q], g, True)["state"] == "differs" and G.compare([(k, v / 2) for k, v in q], g, False)["state"] == "differs")
    ok("missing quarter: not compared", G.compare([("2024 Q4", 1.0)] + q[1:], g, True)["state"] == "none")
    st = {"listed": {"AAA": {"d": "2027-01-01", "px": 1, "k": None}}, "dropped": ["TEX"]}
    ok("method change is said once", "TEX no longer listed" in V.build([], st, {"new": [], "left": [], "passed": []}, "2027-01-08", 12.0, None)[1])
    ok("only sectors with a working rule are valued", V.valued({"sector": "Refinery"}) and not V.valued({"sector": "CEMENT"}))
    x = V.assess(50, 100, 20, 8, 0.2, 6, 5, 45, P)
    ok("Value Watch gives the value /fair gives", x["fair"] == R.of(P, 50, 100, 20, 8, 0.2)["fair"] and x["passed"] and V.assess(50, 100, 20, 8, 0.2, 6, 5, 45, P, None, 60.0)["fair"] == 60.0
       and V.assess(50, 100, 20, 8, 0.2, 6, 5, 45, C) is None)
    ok("unusual profit is said", "right price would be Rs 70.73" in R.normal_note({"fair": 120.0, "normal": a}) and R.normal_note({"fair": 84.0, "normal": a}) == "" and R.normal_note(a) == "")
    ok("/fair is in the help and menu", "/fair" in commands.HELP and commands.MENU[0][0] == "fair")
    return bad


def longplan_tests() -> list[str]:
    """The long dividend plan (longplan.py). Made-up companies and amounts, worked by hand."""
    from datetime import date, datetime, timedelta

    from . import longplan as lp
    bad: list[str] = []
    eq = lambda n, a, b, tol=0.01: bad.append(f"{n}: {a} != {b}") if a is None or abs(a - b) > tol else None
    t = datetime(2027, 1, 11, 11, 0)
    p, prob = lp.parse("filer yes\nstart 11 Jan 2027\nAAA 2 lakh parts 3\nBBB 300,000\nTBILL 6M 100000\nGOLD 90000 parts 3\n???", t.date())
    if p["items"] != {"AAA": {"tgt": 200000.0, "parts": 3}, "BBB": {"tgt": 300000.0, "parts": 1}} or p["tb"] != {"6M": 100000.0} \
            or p["gold"] != {"tgt": 90000.0, "parts": 3} or p["start"] != "2027-01-11" or not p["filer"] or prob != ["???"]:
        bad.append(f"parse: {p} {prob}")

    class S:
        data: dict = {}
    S.data = {}
    lp.set_plan(S, "filer yes\nstart 11 Jan 2027\ntotal 20 lakh\nAAA 2 lakh parts 2\nBBB 300000\nTBILL 6M 100000\nGOLD 90000 parts 3", t)
    st = S.data["long_plan"]
    f = {"dps": 9.0, "dps_prev": 8.0, "ttm": 15.0, "eps": 15.0, "q0": 4.0, "q1": 3.0, "nq1": 3.0, "lab": "2027 Q1", "down2": False, "no_div": False, "power": False,
         "bv": 60.0, "stay": 100.0, "fade": 90.0, "vol": 5000.0, "face": 10.0, "c": 80.0, "probs": [], "d": "2027-01-10"}
    eq("buying price, filer", lp.limit(f, True), 85.0)                       # 9 x 0.85 / 0.09
    eq("buying price, not a filer", lp.limit(f, False), 70.0)                # 9 x 0.70 / 0.09
    eq("buying price, power producer", lp.limit({**f, "power": True}, True), 92.5)
    if not lp.passes(f) or lp.passes({**f, "eps": 11.0}) or lp.passes({**f, "q0": 2.9}) or lp.passes({**f, "dps_prev": 0}) or lp.passes({**f, "probs": ["x"]}):
        bad.append("the three checks")
    eq("profit needed next quarter", lp.needed({**f, "eps": 11.0}), 3.25)    # 9 / 0.8 = 11.25 less the other three quarters 8
    if lp.sell_flags(f) or [len(lp.sell_flags({**f, k: v})) for k, v in (("ttm", -1.0), ("down2", True), ("no_div", True))] != [1, 1, 1]:
        bad.append("sell rules")
    a, b = lp.fair(100.0, 20.0, 0.5, 0.18)                                   # ROE 20%, g 8% cap, next year's 21.6%
    eq("returns stay", a, 136.0)
    if not 100 < b < a:
        bad.append(f"returns fade: {b}")
    rows = [{"date": datetime(2027, 1, 5) - timedelta(days=91 * i), "bm_quarter_number": f"q{i}", "bm_year": "x", "bm_dividend": "30%" if i % 2 == 0 else "",
             "bm_bonus": "100%" if i == 2 else ""} for i in range(8)]
    q = {f"{y} Q{n}": v for (y, n), v in {(2025, 4): 5, (2026, 1): 4, (2026, 2): 4, (2026, 3): 4, (2026, 4): 4, (2027, 1): 3}.items()}
    g = lp.derive(rows, q, 15.0, None, {"facevalue": 10.0, "bv": 60.0, "pr": 60.0, "price": 80.0}, "POWER GENERATION & DISTRIBUTION", 0.18, t.date(), [])
    if (g["dps"], g["dps_prev"], g["down2"], g["no_div"], g["power"], g["q0"], g["q1"], g["nq1"]) != (6.0, 3.0, True, False, True, 3, 4, 4):
        bad.append(f"derive: {g}")                                           # 3 + 3; before the 1-for-1 bonus 1.5 + 1.5
    if lp.derive(rows, q, 15.0, {"eps": 6.0, "typical": 3.0, "latest": False}, {"bv": 60.0}, "", 0.18, t.date(), [])["eps"] != 12.0:
        bad.append("one-off quarter")
    d0 = date(2027, 1, 11)
    if [lp.due_amount(300, 3, d0, x) for x in (date(2027, 1, 10), d0, date(2027, 2, 10), date(2027, 2, 11), date(2027, 9, 1))] != [0.0, 100.0, 100.0, 200.0, 300.0]:
        bad.append("monthly parts")
    st["facts"] = {"AAA": f, "BBB": {**f}}
    ev = {k: x for k, _, x in lp.buy_events(st, {"AAA": 80.0, "BBB": 86.0}, t)}
    if set(ev) != {"buy:AAA", "near:BBB"} or "about 1,250 shares" not in ev["buy:AAA"] or "at most about 500 a day" not in ev["buy:AAA"]:
        bad.append(f"buy events: {ev}")
    if [k for k, _, _ in lp.buy_events(st, {"AAA": 80.0, "BBB": 95.0}, datetime(2027, 1, 8, 11, 0))]:
        bad.append("a buy before the start day")
    if [k for k, _, _ in lp.buy_events({**st, "facts": {"AAA": {**f, "eps": 10.0}}}, {"AAA": 80.0}, t)] != ["hold:AAA"]:
        bad.append("a failing share must be held back")
    lp.record(S, "lpbuy", "AAA 1,250 @ 80", t)
    lp.record(S, "lpbuy", "TBILL 6M 100000 on 7 Jan 2027", t)
    lp.record(S, "lpbuy", "GOLD 30000", t)
    if st["items"]["AAA"]["qty"] != 1250 or st["bills"][0]["due"] != "2027-06-24" or st["gold"]["spent"] != 30000:
        bad.append(f"records: {st['items']['AAA']} {st['bills']}")
    if [k for k, _, _ in lp.buy_events(st, {"AAA": 80.0}, t)]:
        bad.append("asked to buy again after the part was bought")
    if "Nothing was changed" not in lp.record(S, "lpsell", "AAA 5000 @ 90", t):
        bad.append("sold more than held")
    kw = {"auctions": [(date(2027, 1, 20), "T-bill auction")], "meetings": [{"company_code": "BBB", "date": datetime(2027, 1, 20)}], "mpc": ["2027-01-20"],
          "closures": [{"company_code": "AAA", "date": datetime(2027, 1, 22), "bm_dividend": "30%"}], "month_end": False}
    st["tb"]["3M"] = 50000
    de = dict(lp.date_events(st, datetime(2027, 1, 19, 9, 0), **kw))
    if set(de) != {"tb:2027-01-20:False", "ex:AAA:2027-01-22", "bm:BBB:2027-01-20", "mpc:2027-01-20"} or "Rs 3,188" not in de["ex:AAA:2027-01-22"] \
            or "Thu 21 Jan" not in de["ex:AAA:2027-01-22"]:
        bad.append(f"dates: {de}")                                           # 1,250 x Rs 3 x 0.85
    kw = {"auctions": [], "meetings": [], "mpc": [], "closures": [], "month_end": True}
    if [k.split(":")[0] for k, _ in lp.date_events(st, datetime(2027, 2, 18, 9, 0), **kw)] != ["paid"]:
        bad.append("dividend that should have arrived")
    if [k for k, _ in lp.date_events(st, datetime(2027, 6, 24, 9, 0), **{**kw, "month_end": False})] != ["mat:6M:2027-06-24:100000:0"]:
        bad.append("T-bill maturity")
    if "review:2027-06" not in [k for k, _ in lp.date_events(st, datetime(2027, 6, 30, 9, 0), **kw)]:
        bad.append("quarterly review")
    st["px"] = {"AAA": 480.0}                                                # 600,000 of 2,500,000 = 24%
    w = lp.warnings(st, {"reserves": {i: v for i, v in enumerate((20000, 20000, 20000, 17000))}, "usdpkr": {}}, {"policy_rate": 12}, t)
    if [k for k, _, _ in w] != ["trim:AAA", "reserves"]:
        bad.append(f"warnings: {[k for k, _, _ in w]}")
    st["read"], st["px"] = "", {"AAA": 80.0}
    st.pop("refresh", None)
    eve = datetime(2027, 1, 12, 18, 30)
    new = {"AAA": {**f, "down2": True, "q0": 2.0, "d": "2027-01-12"}, "BBB": {**f, "d": "2027-01-12"}}
    m = lp.evening(eve, S, {}, get=lambda *a: new) or ""
    if "SELL AAA: all 1,250 shares" not in m or "now FAILS" not in m or "BBB" in m:
        bad.append(f"evening: {m}")
    if lp.evening(eve + timedelta(days=1), S, {}, get=lambda *a: new):
        bad.append("the sell warning must wait 3 days")
    if "SELL AAA" not in (lp.report(eve, S, {}, force=True) or ""):
        bad.append("report without the sell line")
    from .state import PRIVATE
    if "long_plan" not in PRIVATE:
        bad.append("the plan is not sealed")
    return bad


def myportfolio_tests() -> list[str]:
    """Your portfolio with your own plan (myportfolio.py): parsing, alerts once, exit on the close, report."""
    from datetime import datetime
    from unittest import mock

    from . import myportfolio as mp
    bad: list[str] = []
    body = ("FFC 100 @ 500 sell 600 650 stop 470 monthly\nBOP 1,800 @ 30 sell 33 36 40 add 28 26 stop 25\n"
            "MEBL 20 @ 450\nnonsense line")
    rows, prob = mp.parse_book(body)
    r = {x["sym"]: x for x in rows}
    if set(r) != {"FFC", "BOP", "MEBL"} or prob != ["nonsense line"]:
        bad.append(f"parse: {list(r)} / {prob}")
    elif (r["BOP"]["qty"] != 1800 or r["BOP"]["sells"] != [33.0, 36.0, 40.0] or r["BOP"]["adds"] != [28.0, 26.0]
          or r["BOP"]["stop"] != 25.0 or r["BOP"]["monthly"] or not r["FFC"]["monthly"] or r["MEBL"]["sells"]):
        bad.append(f"parse fields: {r}")

    class S:
        data: dict = {}
    S.data = {"my_pos": {"OLD": {"d": "2026-12-01", "qty": 5, "px": 10}}}
    t = datetime(2026, 12, 18, 11, 0)
    out = mp.set_book(S, body, t)
    if "OLD" in S.data["my_pos"] or "3 stocks" not in out or "600 sh" not in out:
        bad.append(f"set_book: {out!r}")
    bop = S.data["my_pos"]["BOP"]
    k = lambda price, after=False, me=False, p=bop: [x[0].split(":")[0] for x in mp.events("BOP", p, price, after, me)]
    for price, after, want in ((30.0, False, []), (33.1, False, ["sell0"]), (27.9, False, ["add0"]),
                               (24.5, False, ["add0", "add1", "under"]), (24.5, True, ["add0", "add1", "exit"])):
        if k(price, after) != want:
            bad.append(f"events BOP {price} after={after}: {k(price, after)} want {want}")
    ffc = S.data["my_pos"]["FFC"]
    if [x[0].split(":")[0] for x in mp.events("FFC", ffc, 465, True, False)] != []:
        bad.append("monthly exit fired on an ordinary close")
    if [x[0].split(":")[0] for x in mp.events("FFC", ffc, 465, True, True)] != ["exit"]:
        bad.append("monthly exit missing on the month-end close")
    view = [{"company_code": "BOP", "CurrentPrice": 33.2, "LDCP": 31.5, "CurrentIndex": 170000, "PreIndex": 169000}]
    with mock.patch("pipeline.levelwatch.live_prices", lambda v, syms: ({"BOP": 33.2, "FFC": 560.0, "MEBL": 480.0}, "t")), \
         mock.patch("pipeline.watchers.trading_started", lambda now, v: True), \
         mock.patch("pipeline.watchers.view_session", lambda v, st, now: "today"), \
         mock.patch("pipeline.myportfolio._sectors", lambda: {"BOP": "Banks", "FFC": "Fertilizer", "MEBL": "Banks"}), \
         mock.patch("pipeline.myportfolio._events_soon", lambda syms, now: {"BOP": ["ex-date Mon 21 Dec"]}):
        a1 = mp.check(t, S, {}, view)
        a2 = mp.check(t, S, {}, view)
        rep = mp.report(datetime(2026, 12, 18, 16, 50), S, {}, view)
        rep2 = mp.report(datetime(2026, 12, 18, 17, 30), S, {}, view)
    if not a1 or "SELL about 600 shares" not in a1 or a2:
        bad.append(f"alert once: {a1!r} / {a2!r}")
    if bop.get("done") != [0]:
        bad.append(f"sell level not marked done: {bop.get('done')}")
    if not rep or "Your portfolio" not in rep or "ex-date" not in rep or "next sell 36.00" not in rep or rep2:
        bad.append(f"report: {rep!r} / second {rep2!r}")
    if rep and "Too much in one sector" not in rep:
        bad.append("Friday mix: bank warning missing")
    # --- ex-date check: sell first when the price is at a sell level, else hold and take the dividend
    ex = datetime(2026, 12, 23)
    p1 = {"qty": 300, "px": 30.0, "sells": [33.0, 36.0], "done": []}
    a, t1 = mp.ex_advice("BOP", p1, None, 33.05, 1.5, ex)
    b, t2 = mp.ex_advice("BOP", p1, None, 30.0, 1.5, ex)
    c, _ = mp.ex_advice("FFC", {"qty": 90, "px": 500}, {"anchor": 625, "hi": 673, "raised": True}, 600, 12.5, ex)
    d, t4 = mp.ex_advice("FFC", {"qty": 90, "px": 500}, {"anchor": 625, "hi": 673, "raised": False}, 662, 12.5, ex)
    if a != "sell" or "150 shares" not in t1 or "Rs 1.33" not in t1:
        bad.append(f"ex advice at level: {a} {t1!r}")
    if b != "hold" or "10.0% below" not in t2:
        bad.append(f"ex advice below level: {b} {t2!r}")
    if c != "hold" or d != "sell" or "30 shares" not in t4:
        bad.append(f"ex advice system levels: {c} / {d} {t4!r}")

    class S2:
        data: dict = {}
    S2.data = {"my_pos": {"BOP": dict(p1), "MEBL": {"qty": 20, "px": 450.0}}}
    rows = [{"company_code": "BOP", "bm_dividend": "15%(F)", "date": ex},
            {"company_code": "MEBL", "bm_bonus": "10%", "bm_dividend": "", "date": ex},
            {"company_code": "HUBC", "bm_dividend": "40%", "date": ex}]
    lp = lambda v, syms: ({"BOP": 33.05}, "t")
    with mock.patch("pipeline.levelwatch.live_prices", lp), mock.patch("pipeline.callwatch.load", lambda: {}):
        e1 = mp.ex_check(datetime(2026, 12, 17, 10, 0), S2, {}, view, rows, {"BOP": 10.0})
        e2 = mp.ex_check(datetime(2026, 12, 17, 12, 0), S2, {}, view, rows, {"BOP": 10.0})
        e3 = mp.ex_check(datetime(2026, 12, 22, 10, 0), S2, {}, view, rows, {"BOP": 10.0})
        e4 = mp.ex_check(datetime(2026, 12, 22, 12, 0), S2, {}, view, rows, {"BOP": 10.0})
    if not e1 or "SELL before the ex-date" not in e1 or "Rs 1.50" not in e1 or "MEBL" in e1 or "HUBC" in e1 or e2:
        bad.append(f"ex check once: {e1!r} / {e2!r}")
    if not e3 or "LAST DAY" not in e3 or e4:
        bad.append(f"ex check last day: {e3!r} / {e4!r}")
    # --- one dividend of 10%+: sell the session before the ex-date (Friday for a Monday), buy back 5 sessions after it
    class S3:
        data: dict = {}
    S3.data = {"my_pos": {"BIGD": {"qty": 100, "px": 80.0}, "SMALL": {"qty": 100, "px": 80.0}}}
    mon = datetime(2027, 1, 11)
    r3 = [{"company_code": "BIGD", "bm_dividend": "120%", "date": mon}, {"company_code": "SMALL", "bm_dividend": "90%", "date": mon}]
    px3 = {"BIGD": 100.0, "SMALL": 100.0}
    fc = {"BIGD": 10.0, "SMALL": 10.0}
    with mock.patch("pipeline.levelwatch.live_prices", lambda v, syms: (dict(px3), "t")), mock.patch("pipeline.callwatch.load", lambda: {}):
        run = lambda *a: mp.ex_check(datetime(2027, 1, *a), S3, {}, view, r3, fc)
        g1, g2, g3 = run(6, 10, 0), run(7, 10, 0), run(8, 10, 0)
        px3["BIGD"] = 102.0
        g4 = run(8, 15, 0)
        S3.data["my_pos"].pop("BIGD")           # sold
        px3["BIGD"] = 88.0
        g5, g6, g7, g8 = run(15, 15, 0), run(18, 10, 0), run(18, 14, 5), run(19, 14, 5)
    if not g1 or g1.count("BIG DIVIDEND") != 1 or "HOLD and take the dividend" not in g1 or "LAST DAY" in g1 or g2:
        bad.append(f"big dividend first note: {g1!r} / {g2!r}")
    if not g3 or "LAST DAY" not in g3 or "SMALL" in g3 or g4:
        bad.append(f"big dividend last day: {g3!r} / {g4!r}")
    if g5 or g6 or not g7 or "Rs 89.52" not in g7 or "it worked" not in g7 or g8:   # 102 - 12 - 102 x 0.004 / 0.85
        bad.append(f"buy back: {g5!r} / {g6!r} / {g7!r} / {g8!r}")
    return bad

def brokercalls_tests() -> list[str]:
    """Broker track record: reading the notes and scoring calls, worked out by hand."""
    import json as _json
    from datetime import datetime as _dt
    from unittest import mock

    import pandas as pd

    from . import brokercalls as B
    from . import commands
    bad: list[str] = []

    def ok(what: str, cond: bool) -> None:
        if not cond:
            bad.append(what)

    js = B.clean("OGDC: Recovery trend intact \nStrategy: \u2018Buy on dips\u2019 - targeting Rs280.00 & Rs286.87; stoploss at Rs271.95. \n"
                 "OGDC  Buy on dips; stoploss 271.95 277.09 280.00 276.99 275.02 276.05 278.03 279.06 281.04 22.60 300.03 302.02 310.71 \n"
                 "DGKC Buy above 200-DMA 191.87 193.22 190.35 188.94 190.41 191.81 193.28 194.68 39.63 200.28 194.97 194.86 \n"
                 "MLCF Sell on Strength; stoploss 30 -DMA 97.99 98.90 97.61 96.88 97.43 98.17 98.72 99.46 38.88 103.67 99.45 93.65 \n")
    c = {(x["s"], x["kind"]): x for x in B.parse_js(js)}
    p = c.get(("OGDC", "pick")) or {}
    ok("JS pick: close 277.09, targets 280 / 286.87, stop 271.95",
       (p.get("ref"), p.get("t1"), p.get("t2"), p.get("stop"), p.get("call")) == (277.09, 280.0, 286.87, 271.95, "buy"))
    ok("JS table: a stop at the 30-day average is its value, conditional rows are left out",
       (c.get(("MLCF", "view")) or {}).get("stop") == 103.67 and ("DGKC", "view") not in c)
    ok("PDF font codes are read", B.clean("/uni004B/uni0053/uni0045 -/uni0031") == "KSE -1")
    ahl = ("Recommendation Summary\nFFBL Fauji Fert. Bin Qasim 64.0 18.5 KSE100, KSE30 & KMI\nFFC Fauji Fertilizer Co. 278.2 361.5 36.2 Buy 44.9 59.3\n"
           "SAZEW Sazgar Engineering Works \nLtd. 2,189.9 2,581.0 20.6 Buy 270.3\nMTL Millat Tractors Ltd. 530.3 407.2 -17.6 Sell 31.9\n")
    a = {x["s"]: x for x in B.parse_table(ahl)}
    ok("AHL table: a row without a target does not take the next row's numbers", "FFBL" not in a and a["FFC"]["t1"] == 361.5)
    ok("AHL table: wrapped names and Sell calls", a["SAZEW"]["ref"] == 2189.9 and a["MTL"]["call"] == "sell")
    i = B.parse_table("Recommendation Summary\nINDU 2,750 1,984 39% Buy 292.7\nHCAR 312 284 10% Neutral 19.0\nXYZ 500 100 39% Buy 1\n")
    ok("IGI table: target first, a row whose percentage does not fit is refused",
       {x["s"]: (x["ref"], x["t1"], x["call"]) for x in i} == {"INDU": (1984.0, 2750.0, "buy"), "HCAR": (284.0, 312.0, "hold")})
    n = B.parse_note("We reiterate our Buy on Askari Bank Limited (AKBL) with a TP of Rs140 (~30%", "JS-AKBL: Structural shift; Reiterate Buy",
                     "2026-06-30", {"AKBL"})
    ok("a company note: AKBL Buy, target 140, one year", len(n) == 1 and n[0]["t1"] == 140 and n[0]["due"] == "2027-06-30")
    ok("broker and date of a report", B.broker_of("AKD Research ... akdsl.com") == "AKD" and B.date_of("REP-300 Feb 27, 2026") == "2026-02-27"
       and B.date_of("Karachi, 5th December 2026") == "2026-12-05")
    # made-up prices: AAA rises 1 a day from 100; BBB splits 2-for-1 on day 6
    days = pd.bdate_range("2026-01-05", periods=30)
    rows = [{"date": d, "sym": "AAA", "o": 100 + k, "h": 100.5 + k, "l": 99.5 + k, "c": 100 + k, "v": 1, "ref": 99 + k} for k, d in enumerate(days)]
    for k, d in enumerate(days):
        q = 200.0 if k < 6 else 100.0
        rows.append({"date": d, "sym": "BBB", "o": q, "h": q + 1, "l": q - 1, "c": q, "v": 1, "ref": 100.0 if k == 6 else q})
    raw, flat = pd.DataFrame(rows), pd.Series(1000.0, index=days)
    base = {"b": "JS", "call": "buy", "kind": "pick", "src": "t", "t2": None, "due": None, "ref": None}
    calls = pd.DataFrame([{**base, "d": "2026-01-05", "s": "AAA", "t1": 103.0, "stop": 95.0}, {**base, "d": "2026-01-06", "s": "AAA", "t1": 100.9, "stop": 95.0},
                          {**base, "d": "2026-01-05", "s": "BBB", "t1": 200.5, "stop": 199.5}, {**base, "d": "2026-01-07", "s": "BBB", "t1": 220.0, "stop": 150.0},
                          {**base, "b": "AHL", "kind": "target", "d": "2026-01-05", "s": "BBB", "ref": 200.0, "t1": 240.0, "stop": None, "due": "2026-12-31"},
                          {**base, "b": "AHL", "kind": "target", "d": "2026-01-05", "s": "AAA", "ref": 100.0, "t1": 110.0, "stop": None, "due": "2026-01-20"},
                          {**base, "b": "AHL", "kind": "target", "d": "2026-01-06", "s": "AAA", "ref": 55.0, "t1": 110.0, "stop": None, "due": "2026-12-31"},
                          {**base, "d": "2026-01-05", "s": "ZZZ", "t1": 1.0, "stop": 1.0}])
    sc = B.score(calls, raw, flat, flat)
    g = {(r.b, r.d, r.s, r.kind): r for r in sc.itertuples()}
    r = g[("JS", "2026-01-05", "AAA", "pick")]
    ok("target first: high reaches 103 on day 4, +3.0%", r.state == "target" and r.days == 4 and _close(r.trade, 0.03))
    ok("after 5 sessions +4% against a flat index", _close(r.x5, 0.04))
    ok("opened above its target: nobody could take it", g[("JS", "2026-01-06", "AAA", "pick")].state == "void")
    r = g[("JS", "2026-01-05", "BBB", "pick")]
    ok("target and stop on one day counts as the stop", r.state == "stop" and bool(r.both))
    r = g[("JS", "2026-01-07", "BBB", "pick")]
    ok("a split is not a stop: 200 -> 100 is flat", r.state == "neither" and _close(r.trade + 1, 1.0))
    r = g[("AHL", "2026-01-05", "BBB", "target")]
    ok("target after a split: 240 -> 120, promised +20%, delivered 0%", _close(r.tnow, 120.0) and _close(r.need, 0.2) and abs(r.ret) < 1e-9 and not r.hit)
    r = g[("AHL", "2026-01-05", "AAA", "target")]
    ok("a finished target is scored on its own date: +11%, touched", r.state == "done" and _close(r.ret, 0.11) and bool(r.hit))
    ok("a printed price that is not the stock's price is not scored", g[("AHL", "2026-01-06", "AAA", "target")].state == "price mismatch")
    ok("unknown stock left out", g[("JS", "2026-01-05", "ZZZ", "pick")].state == "no price")
    # the compiled list of live targets, and what is still active
    td = "<tr><td>{}</td><td>{}</td><td>{}</td><td>{}</td></tr>"
    post = {"slug": "aaa-target-price", "title": {"rendered": "AAA Target Price 2027: What Brokers Expect"}, "content": {"rendered": "<table>" + "".join([
        td.format("AKD", "1,303", "24 Dec 2026", "Dec 2027"), td.format("Growth Sec", "120.5", "03 Dec 2026", "Jun 2027"),
        td.format("Old", "99", "01/01/2025", ""), td.format("Late", "99", "01 Jan 2024", "Dec 2024"), td.format("<strong>Average</strong>", "700", "", "")]) + "</table>"}}
    pt = B.parse_targets([post, {**post, "title": {"rendered": "ZZZ Target"}}], {"AAA"}, _dt(2026, 12, 30).date())
    ok("target table: two dated rows read, old, finished, average rows and unknown shares refused",
       [(x["b"], x["s"], x["t1"], x["d"], x["due"], x["call"]) for x in pt] ==
       [("AKD", "AAA", 1303.0, "2026-12-24", "2027-12-31", "target"), ("GROWTH", "AAA", 120.5, "2026-12-03", "2027-06-30", "target")])
    tb = {**base, "kind": "target", "call": "target", "stop": None, "due": "2026-12-31"}
    ac = pd.DataFrame([{**tb, "b": "AKD", "d": "2026-01-05", "s": "AAA", "t1": 500.0},      # replaced by the newer one
                       {**tb, "b": "AKD", "d": "2026-01-20", "s": "AAA", "t1": 193.5},      # last close 129: +50%
                       {**tb, "b": "AHL", "d": "2026-01-05", "s": "AAA", "t1": 110.0},      # touched on the way up: not active
                       {**tb, "b": "IGI", "d": "2026-01-05", "s": "BBB", "t1": 300.0},      # 2-for-1 split: 150 against 100
                       {**tb, "b": "MMK", "d": "2026-01-05", "s": "BBB", "t1": 9000.0},     # misprint
                       {**tb, "b": "BMA", "d": "2026-01-05", "s": "BBB", "t1": 240.0, "due": "2026-03-01"},      # ends within 30 days
                       {**base, "d": "2026-02-12", "s": "AAA", "t1": 135.0, "t2": None, "stop": 120.0},           # open: 129 now
                       {**base, "b": "SCS", "d": "2026-02-13", "s": "AAA", "t1": 131.0, "t2": None, "stop": 120.0}])
    t0 = pd.Timestamp("2026-02-16")
    T, pk = B.active(ac, B.score(ac, raw, flat, flat), raw, None, t0)
    ok("active targets: newest per broker, untouched, split-adjusted, no misprint, not nearly over",
       {(r.b, r.s): (round(r.t, 2), round(r.up, 3)) for r in T.itertuples()} == {("AKD", "AAA"): (193.5, 0.5), ("IGI", "BBB"): (150.0, 0.5)})
    ok("open picks: both notes, room to the target from the price now", {r.b: round(r.up, 4) for r in pk.itertuples()} == {"JS": 0.0465, "SCS": 0.0155})
    T2, pk2 = B.active(ac, B.score(ac, raw, flat, flat), raw, {"AAA": (132.0, 1.0), "BBB": (500.0, 1.0)}, t0)
    ok("a live price ends a pick at its target; an impossible live price is ignored",
       list(pk2["b"]) == ["JS"] and float(T2[T2["s"] == "BBB"]["now"].iloc[0]) == 100.0)
    cs = B.consensus(pd.DataFrame({"b": list("abcde"), "s": "AAA", "t": [90.0, 110, 120, 130, 200], "now": 100.0}))
    ok("five brokers: lowest 90, middle 120, highest 200, gap +20%", len(cs) == 1 and (cs.lo[0], cs.mid[0], cs.hi[0]) == (90, 120, 200) and _close(cs.up[0], 0.2))
    ok("a share with four brokers is not listed", not len(B.consensus(pd.DataFrame({"b": list("abcd"), "s": "AAA", "t": 120.0, "now": 100.0}))))
    ok("record card: the finished year until the end of March, then the running one",
       [B.record_year(pd.Timestamp(x)) for x in ("2026-12-30", "2027-01-15", "2027-04-02")] == ["2026-12-31", "2026-12-31", "2027-12-31"])
    ok("a target without a rating counts as a Buy only from +10%",
       list(B._buyish(pd.DataFrame({"kind": "target", "call": ["target", "target", "buy", "hold"], "need": [0.12, 0.05, 0.02, 0.3]}))) == [True, False, True, False])
    from . import levelwatch as LW
    noon = _dt(2026, 12, 30, 12, 0)
    with mock.patch.object(LW, "price_now", return_value={"AAA": 103.0}):
        ok("a card worked out on the last close also gives the price now",
           LW.now_line("AAA", 100.0, "2026-12-29", noon).startswith("Price now Rs 103.00 at 12:00 (+3.0% today)"))
        ok("no second price once today's close is used, nor when the live price cannot be right",
           LW.now_line("AAA", 100.0, "2026-12-30", noon) == "" and LW.now_line("AAA", 500.0, "2026-12-29", noon) == "")
    ok("no live price at the weekend or before the open", LW.price_now({"AAA"}, _dt(2027, 1, 2, 12, 0)) == {} and LW.price_now({"AAA"}, _dt(2026, 12, 30, 8, 0)) == {})
    big = pd.DataFrame({"b": "NBP", "sym": "NBP", "date": days[:3], "o": [200, 170, 170], "h": [200, 170, 170], "l": [200, 170, 170], "c": [200.0, 170.0, 170.0],
                        "v": 1, "ref": [200.0, 170.0, 170.0]})
    ok("a 15% cash dividend is not a split", float(B.splits(big).min()) == 1.0)
    ok("no verdict on 8 picks", "Too few" in B.verdict({"n": 8, "avg": 0.05, "t": 3}))
    ok("a coin flip is called one", "No proven edge" in B.verdict({"n": 900, "avg": -0.003, "t": -1.5}))
    ok("zero is written without a sign", B._p(-0.001) == "0%" and B._p(0.123) == "+12%")
    # any other broker: a number that is not printed in the report is refused
    from . import analysis
    ans = {"calls": [{"symbol": "FFC", "call": "Buy", "price": 575, "target": 700, "target_date": "2027-06"},
                     {"symbol": "OGDC", "call": "buy", "target": 999}, {"symbol": "NOPE", "call": "buy", "target": 700}]}
    with mock.patch.object(analysis, "available", return_value=True), mock.patch.object(analysis, "call_parts", return_value=ans):
        x = B.read_any("Topline: we have a BUY on FFC at 575 with a target price of 700. OGDC and NOPE too.", {}, {"FFC", "OGDC"})
    ok("forwarded report: only the call whose numbers are printed", [(y["s"], y["t1"], y["kind"]) for y in x] == [("FFC", 700.0, "target")])
    # two PDFs sent together start one run, travel encrypted and are not started again as holdings
    class _S:
        data: dict = {}
    sent, st = [], _S()
    st.data = {}
    docs = [{"file_id": "A" * 40, "file_unique_id": "u1", "file_name": "akd.pdf"}, {"file_id": "B" * 40, "file_unique_id": "u2", "file_name": "x.pdf"}]
    with mock.patch.object(commands, "dispatch", side_effect=lambda w, i: (sent.append((w, i)) or (True, ""))), \
            mock.patch("pipeline.pf.encrypt", side_effect=lambda s: "X" + s[::-1]):
        msg = commands._broker_pdfs(docs, st, {}, _dt(2026, 12, 24, 12, 0))
    body = sent[0][1]["portfolio"][5:][::-1] if sent else ""
    ok("two reports, one encrypted run", len(sent) == 1 and sent[0][1]["portfolio"].startswith("enc:") and body.startswith("/brokerpdf\n")
       and len(_json.loads(body.split("\n", 1)[1])) == 2 and "2 broker reports" in msg)
    from .state import PRIVATE
    ok("the report inbox is private", "broker_inbox" in PRIVATE)
    return bad


def agree_tests() -> list[str]:
    """Agreement score (agree.py, factors.py), quiet cards, PSX health line, report clean-up (24 Dec 2026)."""
    import tempfile
    from datetime import datetime
    from pathlib import Path
    from unittest import mock

    import numpy as np
    import pandas as pd

    from . import agree, audit, callwatch, engines, factors, sotd, tradecard
    bad: list[str] = []
    # --- the six checks by hand: ten stocks, S9 passes all, S0 none
    n = [f"S{i}" for i in range(10)]
    raw = pd.DataFrame({"good": [0.0] * 8 + [1.0, 1.0], "ear": [-1.0] * 8 + [-2.0, 3.0]}, index=n)
    sc = pd.Series(range(10), index=n, dtype=float)
    div = pd.DataFrame({"v2": [False] * 9 + [True], "above200": [False] * 5 + [True] * 5}, index=n)
    fac = pd.DataFrame({"sec3": np.arange(10) / 10, "ivol": np.arange(10, 0, -1) / 100}, index=n)
    t = agree.score(raw, sc, div, fac)
    if t.loc["S9", "k"] != 6 or t.loc["S0", "k"] != 0:
        bad.append(f"all / none: {t['k'].to_dict()}")
    if t.loc["S8", "results"] or not t.loc["S8", "model"] or t.loc["S7", "model"]:
        bad.append("strong result with a falling price must not count; model = top fifth (2 of 10)")
    # --- growth order: checks first, then the model score
    g = pd.DataFrame({"score": [0.9, 0.5, 0.7, 0.1], "rank": [1, 3, 2, 4]}, index=list("ABCD"))
    g.attrs["n"] = 4
    o = agree.rerank(g, {"A": {"k": 1}, "B": {"k": 4}, "C": {"k": 4}, "D": {"k": 0}})
    if list(o.index) != ["C", "B", "A", "D"] or list(o["rank"]) != [1, 2, 3, 4] or o.loc["A", "mrank"] != 1 or o.attrs.get("n") != 4:
        bad.append(f"growth order: {list(o.index)}")
    if list(agree.rerank(g, {"A": {"k": 1}}).index) != list("ABCD"):
        bad.append("with too few scores the model's own order must stay")
    if "61%" not in agree.words({"k": 4, "c": ["trend"], "in": True}) or agree.words(None) or agree.sign(0) != -1 or agree.sign(5) != 1:
        bad.append("wording / sign")
    # --- factors: a calm steady stock vs a jumpy one, sector momentum, yields
    d = pd.bdate_range("2025-11-03", periods=280)
    rng = np.random.default_rng(3)
    mk = rng.normal(0.0005, 0.01, 280)
    R = {f"X{i}": mk + rng.normal(0, 0.005, 280) for i in range(30)}
    R["CALM"], R["JUMP"] = mk + 0.001 + rng.normal(0, 0.001, 280), mk + rng.normal(0, 0.04, 280)
    AC = pd.DataFrame({k: 100 * np.cumprod(1 + v) for k, v in R.items()}, index=d)
    f = factors.extra(AC, d[-1], list(AC.columns), {k: ("A" if k == "CALM" else "B") for k in AC}, pd.Series({"CALM": 0.12}))
    if not (f.loc["CALM", "ivol"] < f["ivol"].median() < f.loc["JUMP", "ivol"] and f.loc["CALM", "resmom"] == f["resmom"].max()):
        bad.append("own volatility / steady trend")
    if not f.loc["CALM", "sec3"] > 0 or abs(f.loc["CALM", "y"] - 0.12) > 1e-9 or f.loc["X1", "y"] != 0:
        bad.append("sector momentum / yield")
    if not factors.extra(pd.concat([AC, AC.tail(1) * 5]).set_axis(list(d) + [d[-1] + pd.Timedelta(days=1)]), d[-1], list(AC.columns), {}, None)["ivol"].equals(f["ivol"]):
        bad.append("factors look past the decision day")
    # --- live scoring of a logged month end: S0..S39 with a 1% to 40% gain, the top ones flagged 4+
    dd = pd.bdate_range("2026-01-01", periods=30)
    df = pd.DataFrame([{"date": x, "sym": f"S{i}", "ao": 100.0, "ac": 100.0 + i} for x in dd for i in range(40)])
    lg = [{"d": f"{dd[2]:%Y-%m-%d}", "k": {f"S{i}": (4 if i >= 35 else 0 if i < 5 else 2) for i in range(40)}}]
    agree._score(lg, df)
    x = lg[0].get("x21") or {}
    if (x.get("hi") or {}).get("beat") != 5 or (x.get("lo") or {}).get("beat") != 0 or abs(x["hi"]["ex"] - 17.5) > 0.01 or "x63" in lg[0]:
        bad.append(f"live scoring: {x}")
    # --- quiet trade cards leave the live alerts, earlier cards stay
    with mock.patch.object(engines, "load", lambda: {}), mock.patch.dict(engines.LAST, {}, clear=True):
        b = callwatch.build({"trade_cards": [{"sym": "A", "date": "2026-12-24", "status": "waiting", "quiet": True},
                                             {"sym": "B", "date": "2026-12-10", "status": "open"}]}, "2026-12-24")
    if [c["sym"] for c in b["calls"] if c["kind"] == "trade"] != ["B"]:
        bad.append(f"quiet trade cards: {b['calls']}")
    if "Trade cards" not in tradecard.record([{"status": "open"}]):
        bad.append("trade card record")

    # --- the income half is brought in line once when its rules changed, growth and the month end untouched
    # (engines.run itself is checked on real prices by hand; here the decision helper's bookkeeping)
    st = {"calls": [{"eng": "gro", "sym": "G", "status": "open", "id": "g"}], "last_dec": "2026-12-14"}
    engines._apply_decision(st, pd.Timestamp("2026-12-24"), {}, ["A"], {}, {"A": "y"}, engines.held(st, "gro"), {}, {}, {}, {"A": 0.12})
    if st["pending"]["gro"] != ["G"] or st["pending"]["inc"] != ["A"] or [c["status"] for c in st["calls"]] != ["open", "buy"]:
        bad.append(f"income-only decision: {st}")

    # --- PSX health in the nightly audit
    class S:
        data = {"stats": {"2026-12-24": {"runs": 690}}, "psx_health": {"2026-12-24": [1000, 300]}, "kse_closes": {}, "briefs": {}}
        def snap(self, k): return [{"time": "2026-12-24 11:00", "stocks": 0}] if k == "screener_probe" else None  # noqa: E301,E704
        def flag(self, k): return None  # noqa: E301,E704
    with mock.patch("pipeline.watchers.official_closes", lambda: {}):
        p = " ".join(audit.problems(S(), {}, datetime(2026, 12, 24, 23, 45)))
    if "only 30%" not in p or "no live prices" not in p:
        bad.append(f"PSX health line: {p[:200]}")
    # --- report clean-up: old notes keep cover + PDF, new ones all pages
    with tempfile.TemporaryDirectory() as tmp:
        pub = Path(tmp) / "published"
        pub.mkdir()
        for sym, day in (("OLD", "2020-01-01"), ("NEW", "2999-01-01")):
            (pub / f"{sym}.json").write_text('{"published": "%s"}' % day)
            (pub / f"{sym}.pdf").write_bytes(b"x")
            for i in (1, 2, 11):
                (pub / f"{sym}-{i}.png").write_bytes(b"x")
        with mock.patch.object(sotd, "DIR", Path(tmp)), mock.patch.object(sotd, "PUBLISHED", pub), mock.patch.object(sotd, "_shrink", lambda f: None):
            sotd._prune()
        left = sorted(f.name for f in pub.glob("*.p*"))
    if left != ["NEW-1.png", "NEW-11.png", "NEW-2.png", "NEW.pdf", "OLD-1.png", "OLD.pdf"]:
        bad.append(f"report clean-up: {left}")
    return bad


def notecard_tests() -> list[str]:
    """Research-note cards: the headline rules, and that long or missing data still gives a clean page."""
    import io as _io
    from datetime import datetime as D
    from PIL import Image
    from . import notecard as nc
    bad = []

    def ck(name, got, want):
        if got != want:
            bad.append(f"notecard: {name}: {got!r} (expected {want!r})")
    ck("streak down 2", nc.streak([100, 105, 103, 101]), 2)
    ck("streak up 1", nc.streak([100, 99, 101]), 1)
    ck("streak flat", nc.streak([100, 100]), 0)
    sec = [("E&P", 82.0), ("Commercial Banks", -204.0), ("Cement", -76.0)]
    ck("sector named", nc.market_headline(-245, 167471, sec, 2), "Banks pulled the KSE-100 down for a second day")
    ck("no repeat", nc.market_headline(-245, 167471, sec, 1), "Banks pulled the KSE-100 down by 245 points")
    ck("small sector not named", nc.market_headline(-900, 167471, sec, 1), "KSE-100 fell 900 points")
    ck("flat", nc.market_headline(-50, 167471, sec, 3), "KSE-100 ended the day flat")
    ck("up", nc.market_headline(300, 167471, [("Commercial Banks", 250.0), ("Cement", -20.0)], 1), "Banks lifted the KSE-100 higher by 300 points")
    ck("no sectors", nc.market_headline(300, 167471, [], 3), "KSE-100 rose 300 points for a third day")
    ck("in session", nc.market_headline(-245, 167471, sec, 5, False), "KSE-100 down 245 points, banks the main drag")
    long = "Supercalifragilistic" * 12
    if any(nc.width(x, 26) > 500 for x in nc.wrap(long + " and a normal sentence after it", 500, 26)):
        bad.append("notecard: a long word runs out of the line")
    cfg = {"brand": {"name": "PAKISTAN INVESTORS", "style": "v3"}}
    when = D(2026, 12, 24, 17, 0)
    specs = {"empty": {"title": "Only a title"},
             "long": {"kicker": "Important · Economy", "title": "A very long headline that keeps going " * 6, "why": "Reason. " * 60,
                      "stats": [("A long label for a tile", "Rs 1,234,567.89 to 2,345,678.90", 1, "a long note under it, really")] * 4,
                      "rows": [("Left", "middle text " * 12, "right", 1), ("", long, "", None)] * 6, "extra": ["More. " * 50] * 4,
                      "sectors": ["Banks"] * 9, "source": "Source " * 30},
             "facts": {"title": "Facts", "rows": [("", "One fact in a sentence.", "", None)] * 5},
             "auction": {"title": "x", "auction": {"kind": "mtb", "date": "Dec 23, 2026", "yields": {"1-M": None, "3-M": 12.47},
                                                   "old": {}, "policy": 12.0, "cpi": None}},
             "big": {"title": "x", "big": {"value": "161,540", "tag": "Down 5,687 points", "side": "3.40% lower", "bars": [("A", -5.0), ("B", 2.0)]}}}
    for n, sp_ in specs.items():
        try:
            w, h = Image.open(_io.BytesIO(nc.alert_card(cfg, sp_, when, [("KSE-100", "167,227", -0.15)]))).size
            if w != 1080 or not 1080 <= h <= 4200:
                bad.append(f"notecard: {n} card is {w}x{h}")
        except Exception as e:  # noqa: BLE001
            bad.append(f"notecard: {n} card failed: {type(e).__name__}: {e}")
    return bad


def botfix_tests() -> list[str]:
    """26 Dec 2026: the real failures of 23-25 December, replayed."""
    from datetime import datetime
    from unittest import mock

    from . import editor, official, runner, telegram, watchers
    bad = []
    # --- captions: never cut inside a tag, within Telegram's visible limit
    long = "<b>Morning</b>\n" + "\n".join(f"line {i} " + "x" * 60 for i in range(15)) + "\n<i>" + "y" * 200 + "</i>"
    c = telegram.clip(long)
    if telegram._vis(c) > 1000 or c.count("<i>") != c.count("</i>") or "line 0" not in c:
        bad.append(f"long caption: {telegram._vis(c)} {c[-40:]}")
    links = "<b>T</b> " + " ".join(f'<a href="https://example.com/{"z" * 90}">a{i}</a>' for i in range(20)) + " <i>end</i>"
    if telegram.clip(links) != links:  # over 1,000 raw characters, short on screen: sent whole
        bad.append("a caption with long links was cut")
    if telegram.clip("<i>a\nb" + "c" * 1200 + "</i>") != "<i>a</i>" or len(telegram.clip("<b>" + "word " * 400 + "</b>")) > 1000:
        bad.append("open tag / single long line")
    # --- fuel: a new price under yesterday's date on PSO's page; then only the date moves on
    pr = lambda x: {"petrol": x, "diesel": 314.0}  # noqa: E731
    st = {"data": {"effective": "2026-12-24", "prices": pr(303.0)}}
    with mock.patch.object(official.src, "fuel_prices", lambda: {"effective": "2026-12-24", "prices": pr(305.0)}):
        a = official._fuel(datetime(2026, 12, 25, 0, 4), st)
    if not a or "from 25 Dec" not in a[0].text or "up Rs 2.00" not in a[0].text:
        bad.append(f"fuel date: {a and a[0].text[:120]}")
    with mock.patch.object(official.src, "fuel_prices", lambda: {"effective": "2026-12-25", "prices": pr(305.0)}):
        if official._fuel(datetime(2026, 12, 25, 15, 57), st) or st["data"]["effective"] != "2026-12-25":
            bad.append("fuel: unchanged prices were sent again")
    # --- PSX holiday: calm rhythm, and no 'unusual volume today' from the last session
    cfg = {"fast_loop": {"enabled": True}}
    if runner.fast_window(cfg, datetime(2026, 12, 25, 11, 0)) or not runner.fast_window(cfg, datetime(2026, 12, 24, 11, 0)):
        bad.append("fast rhythm on a holiday")

    class S:
        data = {"daily": {f"2026-12-{d}": {"vol": {"SSGC": 1_000_000 + d}} for d in (16, 17, 18, 21, 22, 23)}}
        def flag(self, k): return None  # noqa: E301,E704
        def set_flag(self, k): pass  # noqa: E301,E704
    row = [{"company_code": "SSGC", "trading_vol": 9e6, "trading_close": 30.0, "trading_change": 1.0}]
    for sess, want in (("previous", 0), ("today", 1)):
        with mock.patch.object(watchers.scs, "live_activity", lambda *a, **k: (row, True)), \
                mock.patch.object(watchers.scs, "kse100_view_cached", lambda: []), \
                mock.patch.object(watchers, "view_session", lambda *a, s=sess: s):
            n = len(watchers.unusual_volume(datetime(2026, 12, 25, 16, 0), S(), {}, {"SSGC"}))
        if n != want:
            bad.append(f"unusual volume, view shows {sess}: {n}")
    # --- /myreport on a weekend: a small cap gets its last close, and nothing is called 'today'
    from . import commands, myportfolio
    from .levelwatch import live_prices  # noqa: F401
    ps = mock.Mock(data={"my_pos": {"SMAL": {"qty": 100, "px": 9.0}}})
    with mock.patch("pipeline.levelwatch.live_prices", lambda *a, **k: ({}, "")), \
            mock.patch.object(watchers.scs, "daily_activity",
                              lambda: [{"company_code": "SMAL", "trading_close": 10.0, "trading_change": 0.5}]), \
            mock.patch.object(watchers, "view_session", lambda *a: "previous"), \
            mock.patch.object(myportfolio, "_events_soon", lambda *a: {}), mock.patch.object(myportfolio, "_sectors", lambda: {}), \
            mock.patch("pipeline.callwatch.load", lambda: {}):
        t = myportfolio.report(datetime(2026, 12, 26, 11, 0), ps, {}, [{"company_code": "X"}], force=True)
    if "Value Rs 1,000, cost Rs 900" not in t or "last session +5.3%" not in t or "today" in t.split("What to do")[0]:
        bad.append(f"weekend portfolio report: {t[:200]}")
    # --- the stock on the next line; the command menu fits Telegram's rules
    with mock.patch.object(commands, "_known", lambda: {"SYS"}), mock.patch.object(commands, "dispatch", lambda w, i: (True, "")):
        if "SYS" not in commands.respond("/predict\nSYS", mock.Mock(data={}), {}, datetime(2026, 12, 26)):
            bad.append("command with the stock on the next line")
    import re
    if any(not re.fullmatch(r"[a-z0-9_]{1,32}", c) or not 1 <= len(d) <= 256 for c, d in commands.MENU):
        bad.append("command menu")
    # --- the same top story twice in ten minutes
    now = 1_798_086_753

    class E:
        data = {"posted": [{"ts": now, "t": "Targeted strikes kill 19", "topic": "geo_escalation", "kind": "news"}]}
        def flag(self, k): return None  # noqa: E301,E704
    ai = {"relevant": True, "stale": False, "kind": "news", "same_event": "", "materiality": 5, "confirmed": True}
    it = mock.Mock(title="Pakistan launches air raids", topic="geo_escalation", official=False, score=9)
    for mins, blocked in ((10, True), (100, False)):
        with mock.patch.object(editor, "_clock", lambda m=mins: now + m * 60):
            r = editor.after_ai(it, ai, "ok", E(), {})
        if bool(r) != blocked:
            bad.append(f"top story again after {mins} min: {r!r}")
    # --- a threat and the attack itself are two events (2 Jan 2027: the US and Israeli strikes on Iran were held as a repeat)
    threat, hit = "Iran ready for war as Trump weighs fresh strikes", "US, Israel launch fresh strikes on Iran as explosions rock Tehran and Mashhad"
    sc = {"editor": {"story_topics": ["geo_escalation"], "trusted_sources": "geo", "max_per_topic_day": 3, "max_per_story_day": 2}}
    for title, old, held in ((hit, threat, False), (hit, "US and Israel launch strikes on Iran", True), ("Iran vows response to fresh strikes", threat, True),
                             ("Trump considers new strikes on Iran", threat, True)):
        st_ = mock.Mock(data={"posted": [{"ts": now, "t": old, "topic": "geo_escalation", "kind": "news"}]}, flag=lambda k: None)
        with mock.patch.object(editor, "_clock", lambda: now + 4 * 3600):
            r = editor.after_ai(mock.Mock(title=title, topic="geo_escalation", official=False, score=9), {**ai, "same_event": old}, "ok", st_, sc)
        if bool(r) != held:
            bad.append(f"threat or attack: {title[:40]!r} after {old[:40]!r}: {r!r}")
    thr = mock.Mock(data={"posted": [{"ts": now, "t": threat, "topic": "geo_escalation", "kind": "news"}] * 3})
    with mock.patch.object(editor, "_clock", lambda: now + 3600), mock.patch.object(editor, "official_covered", lambda *a: ""), \
            mock.patch.object(editor, "index_levels", lambda *a: []):
        if editor.before_ai(mock.Mock(title=hit, topic="geo_escalation", official=False, score=9, source="Geo", url=""), thr, sc, []):
            bad.append("first attack blocked by the day's threat posts")
    # --- two posts a day on one story; a different story on the same topic still posts; score 10 is exempt
    ec = {"editor": {"trusted_sources": "dawn", "max_per_topic_day": 3, "max_per_story_day": 2, "story_topics": ["geo_escalation"]}}
    mk = lambda t, topic, sc=9: mock.Mock(title=t, topic=topic, official=False, score=sc, source="Dawn", url="")  # noqa: E731
    geo = [{"ts": now, "t": x, "topic": "geo_escalation", "kind": "news"} for x in ("Strikes kill 19", "Air raids launched")]
    imf = [{"ts": now, "t": x, "topic": "imf", "kind": "news"} for x in ("State Bank eyes $1.2bn from IMF", "Pakistan expects $1.2 billion IMF money")]
    with mock.patch.object(editor, "_clock", lambda: now + 9000), mock.patch.object(editor, "official_covered", lambda *a: ""), \
            mock.patch.object(editor, "index_levels", lambda *a: []):
        for posts, item, held in ((geo, mk("Afghanistan claims overnight retaliation", "geo_escalation"), True),
                                  (geo, mk("Pakistan and Afghanistan agree ceasefire", "geo_escalation"), False),
                                  ([{**p, "t": "Afghan " + p["t"]} for p in geo], mk("India launches missile strikes on Pakistan", "geo_escalation"), False),
                                  ([{**p, "t": "Afghan " + p["t"]} for p in geo], mk("Taliban attack on Pakistan border post", "geo_escalation"), True), (geo[:1], mk("Raids", "geo_escalation"), False),
                                  (imf, mk("IMF to send US$1.2 billion on Friday", "imf"), True),
                                  (imf, mk("Five new IMF benchmarks agreed", "imf"), False)):
            r = editor.before_ai(item, mock.Mock(data={"posted": posts}), ec, [])
            if ("this story" in r) != held:
                bad.append(f"story cap: {item.title} -> {r!r}")
    # --- notices of rarely traded companies: evening list; KSE-100 names and missing data: as before
    vals = {f"V{i}": 5e7 for i in range(200)} | {"TINY": 2e6, "BIG": 5e7, "IDX": 1e6}
    got = [watchers._rarely_traded(x, v, 10e6, {"IDX"}) for x, v in (("TINY", vals), ("BIG", vals), ("IDX", vals), ("TINY", {}))]
    if got != [True, False, False, False]:
        bad.append(f"rarely traded companies: {got}")
    # --- the bot chat: kept-back stories come in one message, important first, nothing at night
    sent = []
    fs = mock.Mock(data={"admin_feed": ["plain one", editor.admin_note("weak source") + "big one"], "admin_feed_at": 0})
    snd = mock.Mock(send_admin=sent.append)
    runner._flush_admin_feed({}, fs, snd, datetime(2026, 12, 26, 3, 0))
    quiet = not sent
    runner._flush_admin_feed({}, fs, snd, datetime(2026, 12, 26, 7, 1))
    if not quiet or len(sent) != 1 or sent[0].index("big one") > sent[0].index("plain one") or fs.data["admin_feed"]:
        bad.append(f"headlines message: quiet {quiet}, {sent}")
    return bad


def marketcompass_tests() -> list[str]:
    """Market Compass (marketcompass.py): the four phases, levels, a wrong day, missing data and wording, worked by hand."""
    import copy
    from unittest import mock

    import pandas as pd

    from . import marketcompass as C
    bad: list[str] = []

    def ok(name, cond):
        if not cond:
            bad.append(name)
    up, dn = pd.Series([100.0] * 199 + [110.0]), pd.Series([100.0] * 199 + [90.0])
    ok("yields half a point lower = falling, whatever the trend", C.phase(up, 10.0, 10.5) == C.phase(dn, 10.0, 10.5) == "falling")
    ok("yields half a point higher under the average = hard, above it = mixed", (C.phase(dn, 10.5, 10.0), C.phase(up, 10.5, 10.0)) == ("hard", "mixed"))
    ok("yields up 0.49 is no move", (C.phase(up, 10.49, 10.0), C.phase(dn, 10.49, 10.0)) == ("steady", "mixed"))
    # up to 120, down to 90, now 100: one old high above, one old low below, today itself is never a level
    v = [100 + i * 0.5 for i in range(41)] + [120 - i * 0.75 for i in range(1, 41)] + [90 + i * 0.4 for i in range(1, 26)]
    ok("old turning points, below and above", C.levels(pd.Series(v)) == ([90.0], [120]))
    ok("levels within 1.5% of each other are one", len(C.levels(pd.Series(v + [120 if i == 25 else 100.0 for i in range(1)]))[1]) == 1)
    d = pd.date_range("2024-01-01", periods=5)
    ok("a jump that comes straight back is dropped, a real rise stays", len(C.clean(pd.Series([100, 100, 122, 100, 101.0], d))) == 4 and len(C.clean(pd.Series([100, 100, 110, 112, 113.0], d))) == 5)
    rows = [{"date": "2026-12-01", "3m": 11.0}, {"date": "2026-12-24", "3m": 12.0}, {"date": "2026-12-30", "3m": 13.0}]
    from datetime import date
    ok("never a later value, never an old one", C._near(rows, date(2026, 12, 28), lambda r: r.get("3m")) == 12.0 and C._near(rows[:1], date(2026, 12, 28), lambda r: r.get("3m")) is None)
    idx = pd.bdate_range(end="2026-12-28", periods=420)
    s = pd.Series([100.0 + i % 7 for i in range(419)] + [95.0], idx)
    with mock.patch.object(C, "_yield", lambda day, t: None):
        ok("no yields: no post", C.gather(s) is None)
    ok("a short index history: no post", C.gather(s.tail(300)) is None)
    pe = {"date": "2026-12-28", "pe": 8.0, "median": 7.0, "since": "2020-08-24"}
    from .sources import khi
    with mock.patch.object(C, "_yield", lambda day, t: 12.0 if day.year == 2026 and day.month > 10 else 11.0), mock.patch.object(C, "_gold", lambda day: 3000.0 if day.year == 2026 else 2000.0), \
            mock.patch.object(C, "_dollar", lambda day: 280.0 if day.year == 2026 else 350.0), mock.patch.object(khi, "economics", lambda f: {"Inflation Rate": [("2026-11-30", 9.7)]}), \
            mock.patch.object(khi, "index_pe", lambda: []), mock.patch.object(khi, "pe_summary", lambda x: pe):
        b = C.gather(s)
        with mock.patch.object(C, "_gold", side_effect=OSError("x")):
            ok("gold not readable: the row is left out", "Gold in rupees" not in dict(C.gather(s)["last12"]))
    ok("gold in rupees: 3000 x 280 / (2000 x 350) = +20%, dollar -20%", b and abs(dict(b["last12"])["Gold in rupees"] - 20) < 1e-9 and abs(dict(b["last12"])["US dollar"] + 20) < 1e-9)
    ok("phase and earnings yield 1 / 8 = 12.5%", b["phase"] == "hard" and any("12.5%, 12-month T-bill 12.0%" in x for _, x in C.stand(b)))
    for p in C.T:
        z = copy.deepcopy(b)
        z["phase"] = p
        t = C.text(z)
        ok(f"{p}: says the phase, the odds and what changes it", C.TITLES[p] in t and f"{C.T[p][1]}% of days" in t and C.change(z) in t.replace("&#x27;", "'") and "not a forecast" in t)
        ok(f"{p}: no advice words, dashes or emojis", not any(w in t.lower() for w in (" buy ", "sell", "should", "guarantee", "\u2014", "\u2013")) and t.isascii())
    ok("odds line only for a known phase", C.odds_line(None) == "" and "69%" in C.odds_line("hard") and "89%" in C.odds_line("falling"))

    class S:
        admin = "x"
        dry = True

        def __init__(self):
            self.pub, self.adm = 0, 0

        def send_photo(self, *a, **k):
            self.pub += 1
            return True

        def send_admin_photo(self, *a, **k):
            self.adm += 1
            return True

        def send(self, *a, **k):
            self.pub += 1

        def send_admin(self, *a, **k):
            self.adm += 1

        send_admin_plain = send_admin
    b["day"] = f"{C.now_pkt():%Y-%m-%d}"
    with mock.patch.object(C, "gather", lambda: b), mock.patch.object(C, "card", lambda c, x: b"png"), mock.patch.object(C, "load", lambda: {}):
        s1, s2, s3 = S(), S(), S()
        C.run({"market_compass": {"public": False}}, s1)
        C.run({"market_compass": {"public": True}}, s2)
        C.run({"market_compass": {"public": True}}, s3, preview=True)
        ok("not public or a preview: nothing reaches the channel", s1.pub == 0 and s1.adm == 2 and s3.pub == 0 and s2.pub == 2)
        with mock.patch.object(C, "load", lambda: {"week": f"{C.now_pkt():%G-W%V}"}):
            ok("once a week", C.run({"market_compass": {"public": True}}, s2) is False)
    return bad


def dividendwatch_tests() -> list[str]:
    """Dividend Watch (dividendwatch.py): the four checks by hand, a skipped year needs two sources, wording, dates."""
    from datetime import date, datetime
    from unittest import mock

    import pandas as pd

    from . import dividendwatch as W, divrecord
    from .sources import khi
    bad: list[str] = []

    def ok(name, cond):
        if not cond:
            bad.append(name)

    def rows(sym, cash, q=(2.0, 2.0, 2.0, 2.0), yoy=0.1):
        r = [{"sym": sym, "date": f"20{y}-08-20", "label": f"FY{y}", "kind": "FY", "yy": y, "eps_q": None, "eps_cum": 8.0, "div": c, "bonus": 0.0, "yoy_q": None} for y, c in cash]
        ds = ("2026-02-10", "2026-04-20", "2026-08-21", "2026-10-25")
        ks = (("HY", 26), ("3Q", 26), ("CY", 26), ("1Q", 27))
        return r + [{"sym": sym, "date": d, "label": f"{k}{y}", "kind": k, "yy": y, "eps_q": e, "eps_cum": e, "div": 0.0, "bonus": 0.0, "yoy_q": yoy if k == "1Q" else None}
                    for d, (k, y), e in zip(ds, ks, q)]
    five = [(22, 40), (23, 40), (24, 40), (25, 40), (26, 40)]
    sess = pd.Timestamp("2026-12-16")
    res = pd.DataFrame(rows("AAA", five) + rows("BBB", [(22, 0), (23, 40), (24, 40), (25, 40), (26, 40)], yoy=-0.3) + rows("CCC", five, q=(1.0, 1.0, 1.0, 1.0)))
    inc = pd.DataFrame({"dps12": [4.0, 4.0, 6.0], "prev": [4.0, 4.0, 8.0], "y": [0.10, 0.08, 0.20], "cons": True, "close": [40.0, 50.0, 30.0], "shares": [[], [], []],
                        "sector": ["CEMENT", "POWER GENERATION & DISTRIBUTION", "BANKS"]}, index=["AAA", "BBB", "CCC"])
    liq = {"AAA": 9e6, "BBB": 9e6, "CCC": 9e6}
    with mock.patch.object(khi, "dividends", lambda s: [{"year": 2022, "cash_pct": 65.0}, {"year": 2023, "cash_pct": 40.0}]):
        got = {x["sym"]: x for x in W.scan(inc, res, liq, sess)}
    ok("all four pass, payout 4 / 8, tax 15%", got["AAA"]["score"] == 4 and abs(got["AAA"]["c"]["_pay"] - 0.5) < 1e-9 and abs(got["AAA"]["net"] - 0.085) < 1e-9)
    ok("a year the second source shows as paid is not a skip", got["BBB"]["c"]["every"] is True and got["BBB"]["why"] == ["last quarter's profit down 30%"])
    ok("power producer taxed at 7.5%", abs(got["BBB"]["net"] - 0.074) < 1e-9)
    ok("payout above profit and a cut are named", got["CCC"]["score"] == 2 and got["CCC"]["why"] == ["pays out 150% of its profit", "dividend down 25% in a year"])
    with mock.patch.object(khi, "dividends", lambda s: [{"year": 2022, "cash_pct": 0.0}, {"year": 2023, "cash_pct": 40.0}]):
        ok("a skip both sources show", "skipped a dividend in the last 5 years" in {x["sym"]: x for x in W.scan(inc, res, liq, sess)}["BBB"]["why"])
        ok("the dividend record says it too", divrecord.record(res[res["sym"] == "BBB"].to_dict("records")[:2], sym="BBB")["status"] == "resumed")
    with mock.patch.object(khi, "dividends", side_effect=OSError("x")):
        z = {x["sym"]: x for x in W.scan(inc, res, liq, sess)}["BBB"]
        ok("second source down: said as not checked, never as skipped", z["c"]["every"] is None and z["why"][-1] == "5-year record could not be checked")
    ok("thinly traded or under 7% is left out", not W.scan(inc.assign(y=0.05), res, liq, sess) and not W.scan(inc, res, {}, sess))
    ok("a 2-for-1 split halves older profits", abs(W.payout("AAA", 4.0, res, [("2026-09-01", 0.5)], sess) - 4 / 5) < 1e-9)
    ok("a loss over four quarters", W.payout("AAA", 4.0, res.assign(eps_q=-1.0), [], sess) == 9.0)
    ann = pd.DataFrame([{"sym": s, "date": d, "label": f"1Q{y}", "kind": "1Q", "yy": y, "div": v} for s, y, d, v in
                        (("AAA", 26, "2025-10-20", 25), ("AAA", 27, "2026-12-14", 30), ("BBB", 26, "2025-10-20", 20), ("BBB", 27, "2026-12-15", 0), ("CCC", 26, "2025-10-20", 0), ("CCC", 27, "2026-12-15", 0))])
    n = W.announced(ann, "2026-12-09", sess, {"AAA": 5, "BBB": 10}, liq)
    ok("raised and skipped, nothing said when neither year paid", [x["what"] for x in n] == ["raised", "skipped"] and
       W.said(n[0]) == "AAA raised its dividend: Rs 1.50 a share against Rs 1.25 a share a year ago" and W.said(n[1]) == "BBB paid nothing this quarter, Rs 2.00 a share a year ago")
    ok("only news since the last post", not W.announced(ann, "2026-12-15", sess, {}, liq))
    ex = W.exdates([{"company_code": "AAA", "bm_dividend": "40%", "date": datetime(2026, 12, 21)}, {"company_code": "BBB", "bm_dividend": "20%", "date": datetime(2027, 2, 1)}], sess, {"AAA": 10}, {"AAA": 40.0}, liq)
    ok("own it by Friday for a Monday ex-date; far dates left out", len(ex) == 1 and W.ex_line(ex[0]) == "AAA: Rs 4.00 a share (10.0% of the price). Own it by the close of Fri 18 Dec; ex-date Mon 21 Dec")
    b = W.build(list(got.values()), n, ex, sess, 0.129)
    t = W.text(b)
    ok("title counts, T-bill after tax, disclosure", b["title"] == "1 of 3 high-dividend shares passes all our safety checks" and "about 11.0% after tax" in t and W.NOTE.split(".")[0] in t)
    ok("no advice words", not any(w in t.lower() for w in (" buy ", " sell ", "guarantee", "should ")))
    ok("post days: first Wednesday, then weekly, Thursday when Wednesday is a holiday", W.due({}, "2026-12-30") and not W.due({}, "2026-12-28") and W.due({"last": "2026-12-30"}, "2027-01-06")
       and not W.due({"last": "2026-12-30"}, "2027-01-05") and W.due({"last": "2026-12-30"}, "2027-01-07") and not W.due({"last": "2027-01-07"}, "2027-01-08") and W.due({"last": "2027-01-07"}, "2027-01-13"))
    ok("every known risk still has a date", all(date.fromisoformat(v[1]) for v in W.KNOWN.values()))
    return bad


def houseview_tests() -> list[str]:
    """One house view per share: the call stands, the warning is told, quiet systems stay quiet, PSX hours."""
    import tempfile
    from datetime import datetime, timedelta
    from pathlib import Path
    from unittest import mock

    import pandas as pd

    from . import callwatch, cycle, houseview as H, lab, levelwatch, scan, swing, watchers
    bad = []

    def ok(name, cond):
        if not cond:
            bad.append(name)
    now = datetime(2026, 12, 28, 22)
    sw = {"last_scan": "2026-12-28", "cv_day": "2026-12-28",
          "swing_calls": [{"sym": "AAA", "status": "open", "date": "2026-12-24", "limit": 102.0, "target": 110.0, "stop": 80.0},
                          {"sym": "BBB", "status": "waiting", "date": "2026-12-28", "limit": 51.0, "target": 55.0, "stop": 40.0},
                          {"sym": "OLD", "status": "closed", "date": "2026-10-01"}],
          "conviction": [{"sym": "CCC", "date": "2026-12-28", "grade": "A", "status": "open"}, {"sym": "HELD", "date": "2026-12-28", "grade": "A-held", "status": "open"}],
          "log": [{"sig": "lower_lock", "sym": "DDD", "date": "2026-12-21"}, {"sig": "lower_lock", "sym": "AAA", "date": "2026-12-22"},
                  {"sig": "lower_lock", "sym": "PAST", "date": "2026-11-20"}, {"sig": "results_momentum", "sym": "IDEA", "date": "2026-12-28"}],
          "smart": [{"sym": "DDD", "date": "2026-12-23"}]}
    en = {"calls": [{"sym": "EEE", "eng": "income", "status": "open"}, {"sym": "FFF", "eng": "growth", "status": "sell"},
                    {"sym": "EEE", "eng": "growth", "status": "sell"}, {"sym": "GGG", "eng": "growth", "status": "buy"}]}
    pr = {"lists": [{"date": "2026-12-01", "avoid": ["AAA", "ZZZ"], "top": ["IDEA"]}]}
    items = [{"sym": "ZZZ", "side": "sell", "sell_zone": (97.0, 100.0), "exit": 88.0}, {"sym": "YYY", "side": "buy", "zone": (10, 11)}]
    cy = H.build({"cycle": [{"sym": "BOP", "status": "open", "date": "2026-12-22", "target": 34.0}, {"sym": "HMB", "status": "waiting", "date": "2026-12-28", "target": 120.0},
                            {"sym": "HUSH", "status": "open", "date": "2026-12-22", "target": 9.0, "quiet": True}]}, {}, {}, None, now)
    ok("dividend cycle is part of the view", H.line(cy.get("BOP")) == "Our view: hold (dividend cycle call of 22 Dec, sell at Rs 34.00)." and cy["HMB"]["side"] == "BUY" and "HUSH" not in cy)
    hv = H.build(sw, en, pr, items, now)
    ok("sides", {k: v["side"] for k, v in hv.items()} == {"AAA": "HOLD", "BBB": "BUY", "CCC": "BUY", "DDD": "CAREFUL", "EEE": "HOLD", "FFF": "SELL", "GGG": "BUY", "ZZZ": "CAREFUL"})
    ok("a call with warnings: both told, the call stands", H.line(hv["AAA"]) == "Our view: hold (swing call of 24 Dec, target Rs 110.00, exit Rs 80.00). Caution: closed at its "
       "lower limit in the last two weeks; on this month's Avoid 20. The call stands until its own exit.")
    ok("no call, warnings only", H.line(hv["DDD"]).startswith("Our view: be careful, no new buying (closed at its lower limit"))
    ok("one half sells, the other holds: hold, both named", H.line(hv["EEE"]).startswith("Our view: hold (hold: two-engine plan, income half; sell: "))
    ok("nothing known", H.line(None) == "Our view: no open call on this share.")
    ok("avoid list without our own calls", H.split(["AAA", "ZZZ"], hv) == (["ZZZ"], ["AAA"]))
    secs = dict(H.night_sections(hv, items))
    ok("night: what to do at the open", len(secs["Do at the open"]) == 5 and secs["Do at the open"][0].startswith("BUY BBB: swing call of 28 Dec, buy up to Rs 51.00"))
    ok("night: open calls", secs["Our open calls"] == ["AAA: swing call of 24 Dec, target Rs 110.00, exit Rs 80.00", "Two-engine plan, income half: EEE"])
    ok("night: warnings", any(x == "ZZZ: sell setup, holders can lighten at Rs 97.00 to 100.00, support breaks below Rs 88.00" for x in secs["Be careful with"])
       and any(x.startswith("Also flagged, but we have an open call there: AAA") for x in secs["Be careful with"]))
    txt = H.text(list(secs.items()), [], [], "Tue 29 Dec", "Mon 28 Dec")
    ok("night: no buy zone, no silent idea", "zone" not in txt and "IDEA" not in txt and "YYY" not in txt)
    cards_ = H.card({"brand": {"name": "PAKISTAN INVESTORS"}}, list(secs.items()), ["AAA: Board meeting tomorrow"], "Tue 29 Dec 2026", "Mon 28 Dec")
    ok("night: card drawn", cards_[:4] == b"\x89PNG")
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "state").mkdir()
        ok("files missing: says nothing instead of 'no open call'", H.line_for("AAA", root) == "")
        (root / "state" / "swing.json").write_text(json.dumps(sw))
        (root / "state" / "engines.json").write_text(json.dumps(en))
        ok("files there", H.line_for("NEW", root) == "Our view: no open call on this share.")
        got: list[str] = []
        snd = mock.Mock(admin="1", _post=lambda c, t, q: got.append(t), _photo=lambda *a: True)
        with mock.patch.object(lab, "ROOT", root), mock.patch.object(lab, "_load", lambda: {"report": {"session": "2026-12-28", "items": items}}), \
                mock.patch.object(lab, "_save", lambda s: None), mock.patch.object(lab, "now_pkt", lambda: now), \
                mock.patch.object(lab, "_since_close", lambda c, s, *a: ["News x"] if s == "AAA" else []), mock.patch.object(lab.scs, "board_meetings", lambda: []), \
                mock.patch.object(lab.scs, "book_closures", lambda: []), mock.patch("pipeline.telegram.Sender", lambda dry: snd), \
                mock.patch("pipeline.sources.scs_deep.snapshot", lambda s: {}):
            lab.night({"brand": {}}, force=True)
            book = {"report": {"session": "2026-12-28", "items": items}}
            with mock.patch.object(lab, "_load", lambda: book):   # by hand in the morning, then 22:00, then 22:00 again
                n0 = len(got)
                with mock.patch.object(lab, "now_pkt", lambda: datetime(2026, 12, 28, 2)):
                    lab.night({"brand": {}}, today_=True)
                lab.night({"brand": {}})
                lab.night({"brand": {}})
                ok("a plan sent by hand in the morning does not stop the 22:00 one, which goes out once", len(got) - n0 == 2 and "Tue 29 Dec" in got[-1])
                del got[n0:]
        ok("night message sent with the news of our own shares", len(got) == 1 and "Plan for Tue 29 Dec" in got[0] and "AAA: News x" in got[0])
    # quiet systems
    risk = {"sym": "DDD", "sig": "lower_lock", "kind": "risk", "detail": "x", "date": "2026-12-28"}
    idea = {"sym": "OLDX", "sig": "results_momentum", "kind": "long", "ret": 0.05, "edge": 0.01, "date": "2026-10-01"}
    t = swing._quiet_text([risk], [idea, {**idea, "sym": "NEWX", "date": "2027-01-05"}], pd.Timestamp("2026-12-28"), hv) or ""
    ok("radar: warnings and ideas sent before, never the silent ones", "DDD" in t and "OLDX" in t and "NEWX" not in t)
    ok("radar: nothing to say, nothing sent", swing._quiet_text([], [], pd.Timestamp("2026-12-28"), hv) is None)
    ok("scan: only warnings", scan.warning_text({"warnings": [], "session": "s"}) is None and "AAA" in scan.warning_text(
        {"session": "s", "warnings": [{"sym": "AAA", "price": 1.0, "move": 4.0, "why": "w"}]}, hv).split("Also flagged")[1])
    sent: list[str] = []
    inc = pd.DataFrame({"close": [97.0], "cons": [True], "y": [0.1], "sector": "X"}, index=["OK"])
    ap = {"sym": "OK", "ex": "2026-12-24", "close": 97.0, "target": 100.0, "dps": 3.0, "n": 9, "back": 0.95, "ok": True, "gap": 0.03, "med": 8}
    st = {"cycle": [{"sym": "SENT", "ex": "e", "date": "2026-12-20", "status": "open"}, {"sym": "HUSH", "ex": "e", "date": "2026-12-20", "status": "open", "quiet": True}]}
    day = pd.Timestamp("2026-12-28")
    with mock.patch("pipeline.engines.LAST", {"sess": day, "inc": inc, "mem": ["M"] * 90}), mock.patch.object(cycle, "candidates", lambda *a: [ap]), \
            mock.patch.object(cycle, "follow", lambda *a: ["SENT: back. Sell.", "HUSH: back. Sell."]):
        cycle.scan({"dividend_cycle": {"send": False}}, pd.DataFrame({"sym": []}), day, mock.Mock(send_admin=sent.append, send_admin_photo=lambda *a, **k: sent.append("card")), st)
    with mock.patch("pipeline.predict._read", lambda p: pr):
        ok("cycle: our own warning is told beside the call", cycle.cautions([{"sym": "ZZZ"}, {"sym": "OK"}], {}, day) == ["Caution on ZZZ: on this month's Avoid 20."])
        own2 = __import__("pipeline.swingcall", fromlist=["x"])
        with mock.patch("pipeline.engines.load", lambda: {}):
            ok("cycle calls stay private on the members' stay-away list", own2._own_calls({"cycle": [{"sym": "BOP", "status": "open", "date": "d", "target": 1.0}]}, ["BOP"]) == ([], ["BOP"]))
    ok("cycle: new call logged quietly, earlier call still gets its SELL", len(sent) == 1 and "SENT" in sent[0] and "HUSH" not in sent[0] and st["cycle"][-1].get("quiet"))
    from . import callcards, swingcall
    with mock.patch("pipeline.engines.load", lambda: en):
        own = swingcall._own_calls(sw, ["AAA", "EEE", "ZZZ"])
    ok("stay-away list: our swing call is told to members, the two-engine plan only to the owner", own == (["AAA"], ["EEE"]) and
       "We also have an open call on AAA" in callcards.avoid_text([{"sym": "AAA"}], "2026-12-28", own[0]) and "open call" not in callcards.avoid_text([{"sym": "ZZZ"}], "2026-12-28", []))
    # level alerts: switched-off events are logged, not sent
    S = mock.Mock(data={}, set_flag=lambda *a: None)
    rep = {"session": "2026-12-28", "items": [{"sym": "UPP", "side": "buy", "close": 95.0, "r1": 100.0, "label": "x"}, {"sym": "DWN", "side": "sell", "close": 95.0, "exit": 90.0, "label": "y"}]}
    vw = [{"company_code": f"K{i}", "CurrentPrice": 10.5, "LDCP": 10.0, "CurrentIndex": 1.0} for i in range(30)]
    with mock.patch.object(levelwatch, "_report", lambda: rep), mock.patch.object(levelwatch, "live_prices", lambda v, s: ({"UPP": 101.0, "DWN": 89.0}, "t")), \
            mock.patch.object(watchers, "view_session", lambda *a: "today"), mock.patch.object(watchers, "trading_started", lambda *a: True), \
            mock.patch.object(watchers, "log_price", lambda *a: None), mock.patch.object(callwatch, "load", lambda: {"house": {"DWN": "Our view: hold (x)."}}):
        m = levelwatch.check(datetime(2026, 12, 29, 11), S, {"level_alerts": {"events_off": ["in_zone", "failed", "target1", "target2"]}}, vw) or ""
    ok("level alerts: broken support sent with our own call named, target only logged",
       "DWN" in m and "UPP" not in m and "open call there: DWN" in m and {x["ev"] for x in S.data["level_log"]} == {"target1", "broke"})
    # PSX pages: every pass in filing hours, rarely otherwise, never at night
    g = watchers.filings_gap
    ok("PSX hours", (g(datetime(2026, 12, 28, 11)), g(datetime(2026, 12, 28, 20)), g(datetime(2026, 12, 28, 23)), g(datetime(2026, 12, 28, 3)), g(datetime(2026, 12, 27, 14)),
                     g(datetime(2026, 12, 27, 8)), g(datetime(2026, 12, 25, 11), True)) == (0, 30, None, None, 180, None, 180))
    n = 0
    t0 = datetime(2026, 12, 27, 0, 0)
    last = -1e9
    for i in range(144):   # a Sunday of full passes, one every 10 minutes
        x = t0 + timedelta(minutes=10 * i)
        q = g(x)
        if q is not None and i * 10 - last >= q - .5:
            n, last = n + 1, i * 10
    ok(f"a Sunday: 4 looks instead of 144 ({n})", n == 4)
    asked: list[str] = []
    P = mock.Mock(data={"psx_look": int(datetime(2026, 12, 27, 14).timestamp())}, snap=lambda k: None)
    with mock.patch("pipeline.sources.psx.company", lambda s: asked.append(s)):
        ok("inside the gap no page is asked for", watchers.psx_filings(datetime(2026, 12, 27, 14, 10), P, {}, [{"company_code": "FFC", "IndexWeightCur": 5}]) == [] and not asked)
    return bad


def run(with_live: bool = True) -> list[str]:
    import logging

    from .common import log
    # the tests use made-up data: their own log lines ('price history adjusted', 'owner command started') and
    # warnings ('PBS trade: exports - imports != balance', 'source paused ... x') would look like real events in
    # the public run log, so everything below ERROR is muted while the tests run
    logging.disable(logging.WARNING)
    try:
        bad = [f"formula: {x}" for x in formulas()] + [f"house: {x}" for x in houseview_tests()] + [f"dividend watch: {x}" for x in dividendwatch_tests()] + [f"compass: {x}" for x in marketcompass_tests()] + [f"scoring: {x}" for x in scoring()] + \
            [f"levels: {x}" for x in levels_tests()] + [f"session: {x}" for x in session_tests()] + \
            [f"portfolio: {x}" for x in portfolio_tests()] + [f"plan: {x}" for x in plan_tests()] + [f"edge: {x}" for x in edge_tests()] +             [f"guards: {x}" for x in guard_tests()] + [f"backup: {x}" for x in backup_tests()] + [f"longterm: {x}" for x in longterm_tests()] + [f"night: {x}" for x in night_tests()] + [f"trade: {x}" for x in trade_tests()] + [f"newsrisk: {x}" for x in news_risk_tests()] + [f"stocknews: {x}" for x in stocknews_tests()] + [f"report: {x}" for x in report_tests()] + [f"prices: {x}" for x in pkprices_tests()] + [f"holdwatch: {x}" for x in holdwatch_tests()] + [f"season: {x}" for x in season_tests()] + [f"history: {x}" for x in eventstats_tests()] + [f"aiguard: {x}" for x in ai_guard_tests()] + [f"conviction: {x}" for x in conviction_tests()] + [f"core20: {x}" for x in core20_tests()] + [f"money: {x}" for x in moneysys_tests()] + [f"nowcast: {x}" for x in nowcast_tests()] + [f"autounits: {x}" for x in auto_units_tests()] + [f"archive: {x}" for x in archive_tests()] + [f"sources: {x}" for x in data_tests()] + [f"khistocks: {x}" for x in khi_tests()] + [f"research: {x}" for x in research_tests()] + [f"smartflow: {x}" for x in smartflow_tests()] + [f"rebalance: {x}" for x in rebalance_tests()] + [f"predict: {x}" for x in predict_tests()] + [f"calls: {x}" for x in callwatch_tests()] + [f"engines: {x}" for x in engines_tests()] + [f"cycle: {x}" for x in cycle_tests()] + [f"swingcall: {x}" for x in swingcall_tests()] + [f"myportfolio: {x}" for x in myportfolio_tests()] + [f"mywatch: {x}" for x in mywatch_tests()] + [f"longplan: {x}" for x in longplan_tests()] + [f"value: {x}" for x in valuewatch_tests()] + groupfix_tests() + [f"right price: {x}" for x in rightprice_tests()] + [f"zones: {x}" for x in zonewatch_tests()] + [f"ipowatch: {x}" for x in ipowatch_tests()] + [f"agree: {x}" for x in agree_tests()] + [f"brokers: {x}" for x in brokercalls_tests()] + [f"botfix: {x}" for x in botfix_tests() + notecard_tests()]
    finally:
        logging.disable(logging.NOTSET)
    if with_live:
        lb = live()
        if lb:  # one failed download (12 Dec 02:12, OGDC book values) must not stop the Lab for a day: ask again
            import time
            log.info("selftest: live source check failed (%s), asking again in 45 s", "; ".join(lb)[:200])
            time.sleep(45)
            lb = live()
        bad += [f"data: {x}" for x in lb]
    for b in bad:
        log.error("SELFTEST FAILED: %s", b)
    log.info("selftest: %s", "all checks passed" if not bad else f"{len(bad)} failure(s)")
    return bad
