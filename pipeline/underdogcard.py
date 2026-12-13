"""Research Lab cards for the underdog method and the fair-value panel (experiment; bot chat only)."""
from __future__ import annotations

from datetime import datetime

from .cards import CREAM, DOWN, UP, Card, clean, plt, sp

MONTHS = ["", "January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December"]


def fv_items(fv: dict, rank: float | None) -> list:
    """Tiles for the blue-chip cards: fair value, gap, rank, and assets against liabilities."""
    fair = fv.get("fair")
    if fair and fv.get("fade") is not None:  # the two views of the future side by side, each with its gap to the price
        two = [(f"If returns stay ({fv['upside']:+.0f}%)", f"Rs {fair:,.2f}", None),
               (f"If returns fade ({fv['fade_upside']:+.0f}%)", f"Rs {fv['fade']:,.2f}", None)]
    else:
        two = [("Fair value", "none (losses)" if not fair and (fv.get("eps_used") or 0) <= 0 else
                ("not verified" if not fair else f"Rs {fair:,.2f}"), None),
               ("Gap to price", "n/a" if fv.get("upside") is None else f"{fv['upside']:+.0f}%", None)]
    items = two + [
             (("Range if returns stay" if fv.get("fade") is not None else "Range of methods", "n/a" if not fair else (f"{fv['low']:,.0f} to {fv['high']:,.0f}" if fv["high"] >= 100
                                                           else f"{fv['low']:,.2f} to {fv['high']:,.2f}"), None)
              if len(fv.get("methods") or {}) > 1 or fv.get("fair_reported") else
              ("No-growth value", "n/a" if not fv.get("epv") else f"Rs {fv['epv']:,.2f}", None)),
             ("Book value", "n/a" if fv.get("nav") is None else f"Rs {fv['nav']:,.2f}", None)]
    if fv.get("assets") and not fv.get("financial"):
        y = fv.get("bs_year", "")
        items += [(f"Assets / share, FY{y[2:]}", f"Rs {fv['assets']:,.2f}", None),
                  (f"Liabilities / share, FY{y[2:]}", f"Rs {fv['liabilities']:,.2f}", None),
                  ("Liabilities / assets", f"{fv['liab_pct']:.0f}%", None),
                  _pe_or_rank(fv, rank)]
    else:
        items += [("Earnings value gap", "n/a" if fv.get("epv_gap") is None else f"{fv['epv_gap']:+.0f}%", None),
                  ("Required return", f"{fv['coe'] * 100:.2f}%", None),
                  ("Growth used", "n/a" if fv.get("g") is None else f"{fv['g'] * 100:.1f}%", None),
                  _pe_or_rank(fv, rank)]
    return items


def _pe_or_rank(fv: dict, rank: float | None) -> tuple:
    """The radar's 'cheaper than x% of stocks' when there is one; else the trailing P/E on the checked EPS."""
    if rank is not None:
        return ("Cheaper than", f"{rank:.0f}% of stocks", None)
    e, p = fv.get("eps_used"), fv.get("price")
    lab = "Trailing P/E, one-off out" if fv.get("fair_reported") else "Trailing P/E (checked EPS)"
    return (lab, f"{p / e:.1f}x" if e and e > 0 and p else "n/a (losses)" if e is not None else "n/a", None)


def _two_pass(cfg: dict, draw, *args) -> bytes:
    probe = Card(cfg, "research", height=9000)  # tall: a short probe dropped lines and under-measured long cards
    need = draw(probe, *args)
    plt.close(probe.fig)
    c = Card(cfg, "research", height=int(need + 190))
    draw(c, *args)
    c.footer()
    return c.png()


def _head(c: Card, kicker: str, session: str) -> int:
    y = 160
    c.chip(c.L, y, kicker, "#55665b")
    c.text(c.R, y, sp(datetime.strptime(session, "%Y-%m-%d").strftime("%a %d %b %Y")), 11, c.t["muted"], ha="right")
    return y + 40


# ---------------------------------------------------------------- Underdog Radar (one page)
def _radar(c: Card, r: dict) -> int:
    from .underdog import TRIGGER_TEXT
    t = c.t
    y = _head(c, "Research Lab · underdog radar", r["session"])
    c.text(c.L, y + 40, "UNDERDOG RADAR", 50, CREAM, bold=True, serif=True)
    c.text(c.L + 2, y + 92, "Asset-backed small and mid caps", 24, t["title2"], bold=True, serif=True)
    c.text(c.L + 4, y + 132, sp(f"{r['n']} stocks scanned · {r['n_small']} liquid small and mid · "
                                f"{r['n_backed']} at 1.2x book or less"), 10.5, t["muted"])
    y += 160
    trig = r["triggers"]
    if trig:
        y = c.entries(y, "Tested trigger today",
                      [(x["sym"], f"{x['label']}: {x['eps_line']}"[:60],
                        f"P/B {x['pb']:.2f}" + (f", fair value gap {x['fv']['upside']:+.0f}%" if x["fv"].get("upside") is not None else ""),
                        f"{x['react']:+.1f}%", x["react"]) for x in trig[:4]], right_title="move today")
    else:
        y = c.highlights(y, ["No stock met the tested trigger today: good results, up 3%+ on the day, at 1.2x book or less."],
                         title="Tested trigger today", max_lines=3)
    rows = []
    for b in r["backed"]:
        fv = b["fv"]
        gap = fv.get("epv_gap")
        bad = any(k in f for f in fv.get("flags") or [] for k in ("debt", "current", "liabilities"))
        rows.append([b["sym"], f"{b['price']:,.2f}", f"{b['pb']:.2f}x",
                     "loss" if gap is None else (f"{gap:+.0f}%", UP if gap > 0 else DOWN),
                     "financial" if fv.get("financial") else ("n/a" if fv.get("liab_pct") is None else f"{fv['liab_pct']:.0f}%"),
                     ("flag", DOWN) if bad else ("clean", UP)])
    y = c.grid(y, "Asset-backed list (P/B 1.2x or less)",
               ["Stock", "Price", "P/B", "Earnings value gap", "Liab./assets", "Debt, liquidity"], rows,
               [30, 250, 390, 580, 760, 970], ["left", "right", "right", "right", "right", "right"],
               right_title="every figure cross-checked", row_h=40, max_rows=10)
    y = c.highlights(y, [
        TRIGGER_TEXT,
        "Not enough on their own (2010-2026, versus similar stocks over 3 months): buying at a 3-year price floor "
        "-2.2%, floor plus a volume burst -2.9%, far below the all-time high -1.1%, strong season months about 0%.",
        f"Earnings value gap: the last 4 quarters' profit (checked against the company's own results) valued at a "
        f"{r['coe'] * 100:.1f}% yearly return with no growth, against the price. Small and mid caps with a 50%+ gap beat "
        "similar stocks by 4.8% over 3 months in 2022-2026; cheap P/E did not work before 2023. Refineries and other "
        "cyclicals often look cheap on this measure."],
        title="What the history says", max_lines=14)
    c.text(c.L, y + 8, "Experiment: public data screened by fixed formulas and scored against the market. Not investment advice.",
           10.5, t["muted"], italic=True)
    return y + 30


def radar_card(cfg: dict, r: dict) -> bytes:
    return _two_pass(cfg, _radar, r)


# ---------------------------------------------------------------- one watched stock (one page)
def _watch(c: Card, w: dict, session: str) -> int:
    from .underdog import TRIGGER_TEXT
    t, lv, fv = c.t, w["levels"], w["fv"]
    y = _head(c, "Research Lab · underdog watch", session)
    c.text(c.L, y + 44, w["sym"], 64, CREAM, bold=True, serif=True)
    c.text(c.L + 2, y + 104, clean(w["name"])[:48], 26, t["title2"], bold=True, serif=True)
    c.text(c.R, y + 40, f"Rs {w['price']:,.2f}", 34, CREAM, bold=True, ha="right")
    c.text(c.L + 4, y + 146, sp(clean(w["sector"]).title()[:44]), 11.5, t["muted"])
    y += 176
    az, p = w.get("asset_zone"), w["price"]
    if az:
        where = "inside" if az[0] <= p <= az[1] else ("above" if p > az[1] else "below")
        col = UP if where == "inside" else ("#b8862a" if where == "above" else DOWN)
        h = 150
        c.panel(c.L, y, 1000, h, edge=col, lw=2)
        c.rect(c.L, y, 330, h, col, radius=20, z=2)
        c.text(c.L + 30, y + 44, sp("Asset zone"), 10.5, "white", bold=True)
        c.text(c.L + 28, y + 92, where.upper(), 30, "white", bold=True)
        c.text(c.L + 360, y + 46, f"Rs {az[0]:,.2f} to Rs {az[1]:,.2f}", 24, CREAM, bold=True)
        c.text(c.L + 360, y + 88, f"0.8x to 1.2x book value of Rs {w['bv']:,.2f} (price to book now {p / w['bv']:.2f}x)", 13.5, CREAM)
        c.text(c.L + 360, y + 118, f"Zone breaks below Rs {az[0] * 0.9:,.2f}", 13.5, t["muted"])
        y += h + 16

    def rs(x):
        return "n/a" if x is None else f"Rs {x:,.2f}"

    if w.get("problems"):
        y = c.highlights(y, [f"{x}" for x in w["problems"]] + ["Figures that depend on it are not shown."],
                         title="Data check did not pass", max_lines=6)

    # the panel is AT THE YEAR END: book value from that date too (assets - liabilities); today's estimate, if the
    # latest results changed it, is labelled as such (STCL 20 Nov 2026: 6.10 now vs 7.72 at the FY26 year end)
    bv_y = fv.get("bv_year")
    bv_tile = ("Book value / share", rs(bv_y if bv_y else w["bv"]), None)  # assets - liabilities = this figure
    y = c.tiles(y, [bv_tile, ("Assets / share", rs(fv.get("assets")), None),
                    ("Liabilities / share", rs(fv.get("liabilities")), None),
                    ("Liabilities / assets", "n/a" if fv.get("liab_pct") is None else f"{fv['liab_pct']:.0f}%", None),
                    ("Debt to equity", "n/a" if fv.get("tde") is None else f"{fv['tde'] / 100:.1f}x", None),
                    ("Current ratio", "n/a" if fv.get("cr") is None else f"{fv['cr']:.2f}x", None),
                    ("Cash / share", rs(fv.get("cash")), None),
                    ("Fair value", ("none: losses" if (w.get("ttm") or 0) <= 0 else "not verified")
                     if not fv.get("fair") else rs(fv["fair"]), None)],
                title=f"Assets against liabilities (FY{str(fv.get('bs_year', ''))[2:]} year end)" if fv.get("bs_year")
                else "Assets against liabilities", cols=4, tile_h=88)
    from .fairvalue import lines as fv_lines
    y = c.highlights(y, fv_lines(fv)[:1], title="Fair value", max_lines=5)
    hist = []
    if lv.get("hf"):
        hist.append(f"3-year floor (10% of closes were lower): Rs {lv['hf']:,.2f}; price is {(p / lv['hf'] - 1) * 100:+.0f}% from it")
    if lv.get("hi52"):
        hist.append(f"52-week high Rs {lv['hi52']:,.2f}; 3-year high Rs {lv['hi3y']:,.2f}; 3-year median Rs {lv['med3y']:,.2f}")
    if lv.get("ath"):
        hist.append(f"All-time high since {w.get('since', '2008')} (adjusted for payouts) Rs {lv['ath']:,.2f}: "
                    f"the price is {lv['ath_pct']:.0f}% of it")
    sn, sx = w.get("season_now"), w.get("season_next")
    if sn:
        hist.append(f"{MONTHS[int(session[5:7])]} in past years: average {sn['avg']:+.1f}%, up in {sn['up']} of {sn['n']}")
    if sx:
        hist.append(f"{MONTHS[w['season_month']]} in past years: average {sx['avg']:+.1f}%, up in {sx['up']} of {sx['n']}")
    ig = w.get("ignition") or {}
    if ig.get("x") is not None:
        hist.append(f"Value traded on the last session {ig['x']:.1f}x its 60-day average; last 5 sessions {ig.get('x5') or 0:.1f}x")
    y = c.highlights(y, hist, title="Price history, season and volume", max_lines=9)
    if w.get("flags"):
        y = c.highlights(y, w["flags"], title="Red flags", max_lines=7)
    wait = ([f"Next board meeting: {w['meeting']}"] if w.get("meeting") else []) + [TRIGGER_TEXT]
    if w.get("notes"):
        wait.append("Data note: " + "; ".join(w["notes"]))
    y = c.highlights(y, wait, title="What to wait for", max_lines=7)
    c.text(c.L, y + 8, "Experiment: public data screened by fixed formulas. Not investment advice.", 10.5, t["muted"], italic=True)
    return y + 30


def watch_card(cfg: dict, w: dict, session: str) -> bytes:
    return _two_pass(cfg, _watch, w, session)


# ---------------------------------------------------------------- daily stock scan (one page)
def _tested_num(t: str) -> str:
    """'tested: +5.1% vs similar stocks ...' -> 'tested +5.1%' (the number on the right of each line)."""
    import re
    m = re.search(r"([+-]\d+(?:\.\d+)?%)", t)
    return (("weak " if t.startswith("weak") else "tested ") + m.group(1)) if m else "tested"


def _scan(c: Card, sc: dict) -> int:
    from .scan import TESTED
    t = c.t
    y = _head(c, "Research Lab · daily stock scan", sc["session"])
    c.text(c.L, y + 40, "DAILY STOCK SCAN", 48, CREAM, bold=True, serif=True)
    c.text(c.L + 2, y + 90, "Stocks that met a tested condition today", 22, t["title2"], bold=True, serif=True)
    y += 120
    sections = (("breakouts", "Results breakouts"), ("backed", "Asset-backed and improving"),
                ("volume", "Volume with good results"), ("warnings", "Warnings: volume after weak results"))
    shown = False
    hidden = set(sc.get("hidden") or [])
    for key, title in sections:
        items = sc.get(key) or []
        if not items or key in hidden:
            continue
        shown = True
        y = c.entries(y, title, [(x["sym"], f"Rs {x['price']:,.2f}" + (f"  ({x['move']:+.1f}% today)" if x.get("move") is not None else ""),
                                  x["why"], _tested_num(TESTED[x["kind"]]), -1 if x["kind"] == "warning" else 1)
                                 for x in items], right_title="")
    if not shown:
        y = c.highlights(y, ["No stock met any of the tested conditions today. Quiet days are normal: the conditions "
                             "are strict on purpose."], title="Today", max_lines=4)
    fol = sc.get("following") or []
    if fol:
        rows = [[f["sym"], f["since"][5:], {"warning": "warning"}.get(f["kind"], f["kind"].replace("_", " ")),
                 (f"{f['move']:+.1f}%", UP if f["move"] > 0 else DOWN), (f"{f['vs_kse']:+.1f}", UP if f["vs_kse"] > 0 else DOWN),
                 "n/a" if f["held"] is None else ("yes", UP) if f["held"] else ("no", DOWN)] for f in fol]
        y = c.grid(y, "Following: flagged in the last 10 sessions", ["Stock", "Flagged", "Why", "Since", "Vs KSE-100", "Near high"],
                   rows, [30, 200, 330, 640, 820, 970], ["left", "left", "left", "right", "right", "right"], row_h=40, max_rows=10)
    if sc.get("record"):
        y = c.highlights(y, [sc["record"]], title="The scan's own record", max_lines=4)
    y = c.highlights(y, [TESTED["breakout"].replace("tested", "Results breakouts, tested")]
                     + ([] if "backed" in hidden else [TESTED["backed"].replace("tested", "Asset-backed and improving, tested")])
                     + [TESTED["warning"].replace("tested", "Warnings, tested"),
                         "A volume burst on its own lagged similar stocks (-1.3% over 3 months, 0 of 19 years), so it is "
                         "only shown together with results."] + [n for n in sc.get("notes", [])],
                     title="How to read this", max_lines=10)
    c.text(c.L, y + 8, "Experiment: fixed, tested formulas on public data, scored against the market. Not investment advice.",
           10.5, t["muted"], italic=True)
    return y + 30


def scan_card(cfg: dict, sc: dict) -> bytes:
    return _two_pass(cfg, _scan, sc)


# ---------------------------------------------------------------- pre-open levels (morning)
def _preopen(c: Card, rep: dict, today: str) -> int:
    t = c.t
    y = _head(c, "Research Lab · pre-open", today)
    c.text(c.L, y + 40, "PRE-OPEN LEVELS", 48, CREAM, bold=True, serif=True)
    c.text(c.L + 2, y + 90, f"From the research after the close of {datetime.strptime(rep['session'], '%Y-%m-%d'):%d %b}",
           22, t["title2"], bold=True, serif=True)
    y += 120
    rows = []
    for it in rep["items"]:
        sell = it.get("side") == "sell"
        col = ("#b8862a" if (it.get("label") or "").startswith("MIXED") else UP if (it.get("score") or 0) >= 1
               else DOWN if (it.get("score") or 0) <= -1 else "#b8862a")
        if sell:
            z = it.get("sell_zone")
            zone = (f"sell {z[0]:,.2f}-{z[1]:,.2f}", DOWN) if z else ("at a high", DOWN)
            line = (f"{it['exit']:,.2f}", DOWN) if it.get("exit") else "n/a"
            tgt = "n/a"
        else:
            z = it.get("zone")
            zone = f"{z[0]:,.2f}-{z[1]:,.2f}" if z else "n/a"
            line = (f"{it['risk']:,.2f}", DOWN) if it.get("risk") else "n/a"
            tgt = (f"{it['r1']:,.2f}", UP) if it.get("r1") else "at a high"
        rows.append([it["sym"], ((it.get("label") or "n/a").title(), col), zone, line, tgt, f"{it['close']:,.2f}"])
    y = c.grid(y, "Levels to watch at the open (Rs)", ["Stock", "Setup", "Zone", "Fails below", "Target", "Closed"],
               rows, [30, 170, 400, 700, 845, 970], ["left", "left", "left", "right", "right", "right"], row_h=42, max_rows=14)
    new = [f"{it['sym']}: {x}" for it in rep["items"] for x in it.get("new", [])]
    y = c.highlights(y, new or ["No new PSX filing, headline, board meeting or ex-date for these stocks since the close."],
                     title="New since the close", max_lines=9)
    y = c.highlights(y, ["Setup comes from tested signals (results, value, AI view); zones and targets come from chart "
                         "support and resistance and are not tested. Buying near support keeps the loss small if the "
                         "setup fails.", "For a results breakout the tested entry is the open itself."],
                     title="How to use", max_lines=6)
    c.text(c.L, y + 8, "Experiment: fixed formulas on public data, scored against the market. Not investment advice.",
           10.5, t["muted"], italic=True)
    return y + 30


def preopen_card(cfg: dict, rep: dict, today: str) -> bytes:
    return _two_pass(cfg, _preopen, rep, today)


# ---------------------------------------------------------------- distressed asset-heavy watch (one page)
def _distress(c: Card, r: dict) -> int:
    from .distress import FLAG_WORDS, TESTED, stock_lines
    t = c.t
    y = _head(c, "Research Lab · distressed assets", r["session"])
    c.text(c.L, y + 40, "DISTRESSED ASSET-HEAVY", 46, CREAM, bold=True, serif=True)
    c.text(c.L + 2, y + 92, "Big plants, weak balance sheets: a watch list, not a buy list", 22, t["title2"], bold=True, serif=True)
    c.text(c.L + 4, y + 132, sp(f"{r['n']} companies checked · {r['n_dist']} qualify · {r['n_new']} new today · "
                                f"{len(r['list'])} shown"), 10.5, t["muted"])
    y += 160

    def pb(v):
        return ("negative", DOWN) if v is None else (f"{v:.2f}x", DOWN if v > 1 else CREAM)
    rows = []
    for a in r["list"]:
        m = a["m"]
        rows.append([a["sym"] + (" *" if a.get("new") else ""), f"{a['price']:,.2f}", f"{m['fa_pct']:.0f}%",
                     pb(m["pb"]), pb(m["pbx"]) if a["x"]["reval"] > 0 else ("same", None),
                     "n/a" if m["de"] is None else (f"{m['de']:.1f}x", DOWN if m["de"] >= 1 else CREAM),
                     "n/a" if m["cover"] is None else (f"{m['cover']:.1f}x", DOWN if m["cover"] < 1 else CREAM),
                     f"{m['score']}/4"])
    y = c.grid(y, "Today's names (* = new on the list)",
               ["Stock", "Price", "Fixed/assets", "P/B", "P/B ex-reval.", "Debt/equity", "Int. cover", "Signs"], rows,
               [30, 215, 345, 470, 610, 750, 880, 970], ["left", "right", "right", "right", "right", "right", "right", "right"],
               right_title="latest annual statements", row_h=40, max_rows=8)
    for a in r["list"]:
        L = stock_lines(a)
        m = a["m"]
        first = (f"Fixed assets Rs {m['fa_ps']:,.2f} a share against a price of Rs {a['price']:,.2f}; "
                 + "; ".join(FLAG_WORDS[f] for f in m["flags"]) + ".")
        y = c.highlights(y, [first] + L[1:], title=f"{a['sym']} · {clean(a['name'])[:34]} · FY{a['year'][2:4]}", max_lines=9)
    y = c.highlights(y, [TESTED["group"], TESTED["neg_equity"], TESTED["cheap"], TESTED["turn"], TESTED["bias"],
                         "Signs: " + "; ".join(f"{v}" for v in FLAG_WORDS.values()) + ". Asset-heavy = fixed assets "
                         "50%+ of total assets. Revaluation surplus = plant and land written up to a valuer's figure."],
                     title="What the history says", max_lines=22)
    c.text(c.L, y + 8, "Figures: Karachi Stocks (Business Recorder) company statements, checked against scstrade. "
           "Not investment advice.", 10.5, t["muted"], italic=True)
    return y + 30


def distress_card(cfg: dict, r: dict) -> bytes:
    return _two_pass(cfg, _distress, r)
