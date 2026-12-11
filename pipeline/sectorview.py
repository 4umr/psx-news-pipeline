"""Sector lens: what drives THIS company's sector, what those drivers read today, what our tests found, and how the
sector is doing right now (11 Dec 2026, Umer: "the research pulls the same generic stuff on every stock; it should
think differently for every sector and its current scenario").

`view(sym, sector, df, res)` -> {lens, name, drivers, now, tested, perf, results}:
- drivers: the 3-4 questions that decide this kind of company's profit (banks: rates and tax; cement: demand,
  coal, rupee, debt; E&P: oil and the rupee; textiles: energy, cotton, exports ...);
- now: today's reading of each driver from the live state (SBP policy rate and the last move, next MPC, KIBOR,
  T-bill yield, real rate, Brent and its month change, the rupee, petrol, cotton, copper, CPI);
- tested: only results from our own event studies (event_stats.json, 2008-2026), said plainly, including "no
  reliable pattern" where that is what the test found;
- perf / results: the sector's liquid members over 1 and 3 months vs all liquid stocks, and the last 100 days of
  results (strong vs weak) from the results history.
Every sentence is a template filled with stored numbers (no AI). Readings that are missing are left out.
"""
from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timedelta
from pathlib import Path

log = logging.getLogger(__name__)
ROOT = Path(__file__).resolve().parents[1]

# ---------------------------------------------------------------- lenses
LENS = {
    "banks": {"name": "Banks", "sectors": ["COMMERCIAL BANKS"],
              "drivers": ["Interest rates: high rates lift what banks earn on government bonds and loans; cuts squeeze "
                          "margins after a few months.",
                          "Tax: super tax and the deposit-to-loan (ADR) linked tax decide how much profit is kept.",
                          "Bond holdings: falling yields give one-off gains on the bonds a bank holds.",
                          "Bad loans: provisions rise when the economy slows."]},
    "cement": {"name": "Cement", "sectors": ["CEMENT"],
               "drivers": ["Demand: local despatches follow construction and government development spending.",
                           "Costs: coal and power are the biggest costs, so coal prices and the rupee decide margins.",
                           "Debt: most cement makers carry expansion loans, so rate cuts cut finance costs.",
                           "Levies: royalty and taxes (Punjab's 6% royalty was upheld in Dec 2026)."]},
    "fertilizer": {"name": "Fertilizer", "sectors": ["FERTILIZER"],
                   "drivers": ["Gas: the government sets the feed-gas price, the main cost.",
                               "Urea demand and price: offtake and the bag price set by the companies.",
                               "Dividends: most profit is paid out, so the yield competes with T-bill yields."]},
    "ep": {"name": "Oil and gas exploration", "sectors": ["OIL & GAS EXPLORATION COMPANIES"],
           "drivers": ["Oil price: revenue is linked to oil in dollars.",
                       "The rupee: a weaker rupee raises rupee revenue.",
                       "Circular debt: unpaid bills from gas and power companies tie up cash and dividends.",
                       "Discoveries and output: new wells and field decline."]},
    "omc": {"name": "Oil marketing and refining", "sectors": ["OIL & GAS MARKETING COMPANIES", "REFINERY"],
            "drivers": ["Volumes: petrol and diesel sales.",
                        "Margins: set by the government per litre.",
                        "Inventory: rising oil prices give stock gains, falling prices give losses.",
                        "Receivables: circular debt and finance costs."]},
    "power": {"name": "Power", "sectors": ["POWER GENERATION & DISTRIBUTION"],
              "drivers": ["Capacity payments and contract changes with the government.",
                          "Circular debt: whether bills are paid on time decides dividends.",
                          "Rates and the rupee: returns are often indexed to dollars and interest rates."]},
    "tech": {"name": "Technology and telecom", "sectors": ["TECHNOLOGY & COMMUNICATION"],
             "drivers": ["The rupee: IT exporters earn dollars and pay salaries in rupees.",
                         "Client demand in the US and the Gulf.",
                         "Salary costs and tax rules on export income.",
                         "Telecom: tariffs, spectrum costs and the rupee on dollar-linked costs."]},
    "textile": {"name": "Textiles", "sectors": ["TEXTILE SPINNING", "TEXTILE COMPOSITE", "TEXTILE WEAVING", "APPAREL",
                                                 "SYNTHETIC & RAYON", "WOOLLEN", "JUTE"],
                "drivers": ["Energy: gas and power tariffs for industry.",
                            "Cotton: the price of the main raw material.",
                            "Exports and the rupee: most sales are in dollars.",
                            "Rates: working capital loans are large."]},
    "autos": {"name": "Autos", "sectors": ["AUTOMOBILE ASSEMBLER", "AUTOMOBILE PARTS & ACCESSORIES"],
              "drivers": ["Car sales (PAMA monthly figures).",
                          "Rates: most cars are bought on loans.",
                          "The rupee: kits and parts are imported.",
                          "Duties and taxes on cars."]},
    "pharma": {"name": "Pharmaceuticals", "sectors": ["PHARMACEUTICALS"],
               "drivers": ["Price approvals from DRAP.",
                           "The rupee: raw materials are imported.",
                           "Volumes and new products."]},
    "food": {"name": "Food and consumer", "sectors": ["FOOD & PERSONAL CARE PRODUCTS", "VANASPATI & ALLIED INDUSTRIES",
                                                      "SUGAR & ALLIED INDUSTRIES", "TOBACCO"],
             "drivers": ["Consumer spending and inflation.",
                         "Input costs: sugar, wheat, milk, edible oil.",
                         "Taxes and duties on the product."]},
    "industrial": {"name": "Chemicals, packaging and glass", "sectors": ["CHEMICAL", "PAPER, BOARD & PACKAGING",
                                                                          "GLASS & CERAMICS", "LEATHER & TANNERIES"],
                   "drivers": ["Input costs: energy and imported raw materials.",
                               "The rupee.",
                               "Demand from industry and construction."]},
    "engineering": {"name": "Steel, engineering and cables", "sectors": ["ENGINEERING", "CABLE & ELECTRICAL GOODS"],
                    "drivers": ["Construction demand.",
                                "Metal prices: scrap steel and copper.",
                                "Rates: working capital and expansion loans."]},
    "financial": {"name": "Insurance and investment firms", "sectors": ["INSURANCE", "INV. BANKS / INV. COS. / SECURITIES COS.",
                                                                        "MODARABAS", "LEASING COMPANIES"],
                  "drivers": ["Market activity: trading volumes and share prices.",
                              "Rates: income on the money they invest."]},
}
_BY_SECTOR = {s: k for k, v in LENS.items() for s in v["sectors"]}


def lens_of(sector: str) -> str:
    return _BY_SECTOR.get((sector or "").strip().upper(), "general")


# ---------------------------------------------------------------- live readings
def _load_state() -> dict:
    """The news pipeline's state: state/state.json (Lab, news loop) or state/news_state.json (stock.yml)."""
    for name in ("state.json", "news_state.json"):
        p = ROOT / "state" / name
        try:
            s = json.loads(p.read_text(encoding="utf-8"))
            d = s.get("data", s)
            if (d.get("snap") or {}).get("sbp"):
                return d
        except (OSError, ValueError):
            continue
    return {}


def _num(s):
    try:
        return float(str(s).replace(",", ""))
    except (TypeError, ValueError):
        return None


def macro(state: dict | None = None, today: datetime | None = None) -> dict:
    """Today's readings, each None when missing."""
    from .pf.data import POLICY
    d = state if state is not None else _load_state()
    today = today or datetime.now()
    sn = d.get("snap") or {}
    sbp = sn.get("sbp") or {}
    m: dict = {}
    hist = [(datetime.strptime(a, "%Y-%m-%d"), b) for a, b in POLICY]
    if sbp.get("policy_rate") is not None and hist and abs(hist[-1][1] - sbp["policy_rate"]) > 1e-9:
        hist.append((today, float(sbp["policy_rate"])))  # a change newer than the table
    m["rate"] = hist[-1][1]
    moves = [(hist[i][0], hist[i][1] - hist[i - 1][1]) for i in range(1, len(hist)) if hist[i][1] != hist[i - 1][1]]
    if moves:
        last_d, last_chg = moves[-1]
        run = 0
        for _, ch in reversed(moves):
            if (ch > 0) == (last_chg > 0):
                run += 1
            else:
                break
        m.update(last_move=last_chg, last_move_date=last_d, run=run)
    nxt = [x for x in ((sn.get("mpc") or {}).get("dates") or []) if x >= f"{today:%Y-%m-%d}"]
    m["next_mpc"] = nxt[0] if nxt else None
    kib = (sbp.get("kibor") or {}).get("6M")
    m["kibor6"] = kib[1] if isinstance(kib, list) and len(kib) > 1 else None
    m["tbill12"] = ((sbp.get("mtb") or {}).get("yields") or {}).get("12-M")
    g = (sn.get("cpi") or {}).get("general") or {}
    m["cpi"], m["cpi_month"], m["cpi_prev"] = g.get("yoy"), g.get("month"), g.get("prev_yoy")
    m["real"] = (m["rate"] - m["cpi"]) if m.get("cpi") is not None else None
    usd = (sbp.get("usdpkr") or {}).get("m2m")
    m["pkr"] = usd
    uh = sorted(((d.get("hist") or {}).get("usdpkr") or {}).items())
    if usd and uh:
        ref_day = f"{today - timedelta(days=30):%Y-%m-%d}"
        old = [v for k, v in uh if k <= ref_day]
        m["pkr_1m"] = (usd / old[-1] - 1) * 100 if old else None
    mk = sn.get("mk_last") or {}
    b = mk.get("BZ=F") or {}
    m["brent"] = b.get("last")
    h = b.get("hist") or []
    m["brent_1m"] = (h[-1] / h[0] - 1) * 100 if len(h) >= 15 and h[0] else None
    fuel = (d.get("official") or {}).get("fuel") or {}
    m["petrol"] = ((fuel.get("data") or {}).get("prices") or {}).get("petrol")
    m["fuel_date"] = (fuel.get("data") or {}).get("effective")
    for line in (sn.get("khi_market") or {}).get("lines") or []:
        for key, rx in (("cotton", r"Cotton US cents/lb ([\d,.]+)"), ("copper", r"Copper USD/lb ([\d,.]+)"),
                        ("sugar_wh", r"Sugar ([\d,.]+)"), ("market_pe", r"trailing P/E ([\d.]+)x"),
                        ("market_pe_med", r"median of ([\d.]+)x")):
            mm = re.search(rx, line)
            if mm and m.get(key) is None:
                m[key] = _num(mm.group(1))
    return m


def _rate_line(m: dict) -> str:
    if m.get("rate") is None:
        return ""
    s = f"SBP policy rate {m['rate']:.1f}%"
    if m.get("last_move"):
        word = "raised" if m["last_move"] > 0 else "cut"
        s += (f" ({word} by {abs(m['last_move']) * 100:.0f} basis points on {m['last_move_date']:%d %b %Y}"
              + (f", the {_ord(m['run'])} {word[:-1] if word == 'raised' else 'cut'} in a row" if m.get("run", 1) > 1 else "")
              + ")").replace("raise in a row", "rise in a row")
    if m.get("real") is not None:
        s += f"; inflation {m['cpi']:.1f}%, so the real rate is {m['real']:+.1f} points"
    if m.get("next_mpc"):
        s += f". Next SBP decision {datetime.strptime(m['next_mpc'], '%Y-%m-%d'):%d %b}"
    return s + "."


def _ord(n: int) -> str:
    return {1: "first", 2: "second", 3: "third", 4: "fourth", 5: "fifth"}.get(n, f"{n}th")


def _pkr_line(m: dict) -> str:
    if not m.get("pkr"):
        return ""
    s = f"The rupee is at {m['pkr']:.2f} to the dollar"
    if m.get("pkr_1m") is not None:
        s += (f", {'weaker' if m['pkr_1m'] > 0 else 'stronger'} by {abs(m['pkr_1m']):.1f}% in a month"
              if abs(m["pkr_1m"]) >= 0.1 else ", almost unchanged in a month")
    return s + "."


def _brent_line(m: dict) -> str:
    if not m.get("brent"):
        return ""
    s = f"Brent oil ${m['brent']:.1f} a barrel"
    if m.get("brent_1m") is not None:
        s += f", {m['brent_1m']:+.1f}% in about a month"
    return s + "."


# ---------------------------------------------------------------- tested facts (our own event studies)
def _events() -> dict:
    try:
        return json.loads((ROOT / "pipeline" / "event_stats.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def tested(lens: str, sector: str, m: dict) -> list[str]:
    ev = _events()
    out = []
    cycle = "cut" if (m.get("last_move") or 0) < 0 else "hike" if (m.get("last_move") or 0) > 0 else None
    if cycle == "cut":
        later = ((ev.get("cut") or {}).get("later") or {}).get("market", {}).get("60") or {}
        if later.get("avg") is not None:
            out.append(f"After SBP rate cuts later in a cutting run, the KSE-100 rose {later['avg'] * 100:.1f}% on average "
                       f"over the next 60 sessions (up {later['up'] * 100:.0f}% of the time; 2008-2026).")
    elif cycle == "hike":
        later = ((ev.get("hike") or {}).get("later") or {}).get("market", {}).get("60") or {}
        if later.get("avg") is not None:
            out.append(f"In a hiking cycle, the KSE-100 averaged {later['avg'] * 100:+.1f}% over 60 sessions after a hike "
                       f"(up {later['up'] * 100:.0f}% of the time; 2008-2026), weaker than a normal period.")
    # sector-specific results of the same studies
    if lens == "autos":
        out.append("After rate cuts, auto stocks beat other liquid stocks by 11.4% on average over 60 sessions (our test, "
                   "2008-2026); a rising-rate cycle removes that support.")
    elif lens == "cement":
        out.append("After rate cuts, cement stocks beat other liquid stocks by 5.2% over 60 sessions (our test, 2008-2026); "
                   "in a hiking cycle there is no such support.")
    elif lens == "banks":
        out.append("After rate changes, bank stocks showed no reliable pattern either way in our tests (2008-2026): "
                   "judge banks on results and tax news, not on the rate move alone.")
    elif lens in ("ep", "omc"):
        out.append("After big oil moves (15%+ in a month) and rupee drops, our tests found no reliable pattern for E&P or "
                   "oil marketing stocks: the effect shows up in results, so check the next quarter.")
    elif lens in ("textile", "tech"):
        out.append("After the rupee weakened 4%+ in 20 days, exporters as a group showed no reliable gain in our tests; "
                   "the rupee matters through margins in the next results.")
    return out


# ---------------------------------------------------------------- driver readings per lens
def now_lines(lens: str, m: dict) -> list[str]:
    rate, pkr, brent = _rate_line(m), _pkr_line(m), _brent_line(m)
    L: list[str] = []
    if lens == "banks":
        L += [rate]
        if m.get("kibor6") is not None or m.get("tbill12") is not None:
            L.append("Lending and bond rates: " + ", ".join(
                x for x in ((f"6-month KIBOR {m['kibor6']:.2f}%" if m.get("kibor6") else ""),
                            (f"12-month T-bill {m['tbill12']:.2f}%" if m.get("tbill12") else "")) if x)
                     + ". Rates near these levels keep bank income high; a cutting cycle would squeeze it.")
    elif lens == "cement":
        L += [rate, pkr, brent and (brent[:-1] + " (energy costs move with it).")]
    elif lens == "fertilizer":
        if m.get("tbill12"):
            L.append(f"12-month T-bills pay {m['tbill12']:.2f}%: the fertilizer dividend yield has to compete with that.")
        L.append(rate)
    elif lens == "ep":
        L += [brent, pkr]
    elif lens == "omc":
        L.append(brent[:-1] + (": a fall means inventory losses this quarter, a rise means gains." if m.get("brent_1m") is not None else "."))
        if m.get("petrol"):
            try:
                fd = datetime.strptime(str(m.get("fuel_date")), "%Y-%m-%d").strftime("%d %b %Y").lstrip("0")
            except ValueError:
                fd = m.get("fuel_date") or "the latest list"
            L.append(f"Petrol is Rs {m['petrol']:,.2f} a litre (from {fd}).")
        L.append(rate)
    elif lens == "power":
        L += [rate, pkr]
    elif lens == "tech":
        L.append(pkr[:-1] + (": a stronger rupee squeezes export margins, a weaker one helps." if pkr else ""))
    elif lens == "textile":
        if m.get("cotton"):
            L.append(f"Cotton {m['cotton']:.1f} US cents a pound on PMEX.")
        L += [pkr, rate]
    elif lens == "autos":
        L += [rate + " Car loans follow this rate.", pkr[:-1] + (" (imported kits and parts)." if pkr else "")]
    elif lens == "pharma":
        L += [pkr[:-1] + (" (imported raw materials)." if pkr else "")]
        if m.get("cpi") is not None:
            L.append(f"Inflation {m['cpi']:.1f}% ({m['cpi_month']}): price approvals usually lag costs.")
    elif lens == "food":
        if m.get("cpi") is not None:
            L.append(f"Inflation {m['cpi']:.1f}% in {m['cpi_month']} (previous month {m['cpi_prev']:.1f}%).")
        if m.get("sugar_wh"):
            L.append(f"Wholesale sugar Rs {m['sugar_wh']:,.0f} per 100 kg in Lahore.")
    elif lens == "industrial":
        L += [pkr, brent]
    elif lens == "engineering":
        if m.get("copper"):
            L.append(f"Copper ${m['copper']:.2f} a pound.")
        L += [rate]
    elif lens == "financial":
        if m.get("market_pe"):
            L.append(f"The market trades at {m['market_pe']:.1f} times earnings (usual since 2020: {m['market_pe_med']:.1f}x).")
        L += [rate]
    else:
        L += [rate, pkr]
    return [x for x in L if x and len(x) > 3]


# ---------------------------------------------------------------- the sector right now (prices + results)
def sector_now(sym: str, sector: str, df=None, res=None, sectors: dict | None = None) -> tuple[str, str]:
    """(performance line, results line) for the sector's liquid members, from the price frame and results history."""
    perf = resl = ""
    try:
        if df is not None and sectors:
            import pandas as pd
            last = df["date"].max()
            liq = df[(df["date"] == last) & (df["adtv20"] >= 2e6)]["sym"]
            mem = [s for s in liq if (sectors.get(s) or "").strip().upper() == (sector or "").strip().upper()]
            piv = df[df["sym"].isin(liq)].pivot(index="date", columns="sym", values="ac").sort_index()
            if len(piv) > 64 and len(mem) >= 2:
                r1 = piv.iloc[-1] / piv.iloc[-22] - 1
                r3 = piv.iloc[-1] / piv.iloc[-64] - 1
                s1, s3, a1, a3 = r1[mem].mean(), r3[mem].mean(), r1.mean(), r3.mean()
                st3 = r3.get(sym)
                perf = (f"Sector ({len(mem)} liquid stocks): {s1 * 100:+.1f}% in a month, {s3 * 100:+.1f}% in 3 months; "
                        f"all liquid stocks {a1 * 100:+.1f}% / {a3 * 100:+.1f}%"
                        + (f"; this stock {st3 * 100:+.1f}% in 3 months" if st3 is not None and pd.notna(st3) else "") + ".")
        if res is not None and sectors:
            import pandas as pd
            cut = pd.Timestamp.now() - pd.Timedelta(days=100)
            r = res[(pd.to_datetime(res["date"]) >= cut)]
            r = r[r["sym"].map(lambda s: (sectors.get(s) or "").strip().upper() == (sector or "").strip().upper())]
            r = r.sort_values("date").groupby("sym").tail(1)
            if len(r) >= 3:
                strong = int(r["cls"].isin(["big_up", "turnaround"]).sum())
                weak = int(r["cls"].isin(["big_down", "to_loss"]).sum())
                resl = (f"Latest results in the sector (last 100 days, {len(r)} companies): {strong} strong, {weak} weak, "
                        f"{len(r) - strong - weak} in between.")
    except Exception:  # noqa: BLE001
        log.exception("sector view numbers failed")
    return perf, resl


def view(sym: str, sector: str, df=None, res=None, sectors: dict | None = None, state: dict | None = None,
         today: datetime | None = None) -> dict:
    """Never raises."""
    try:
        lens = lens_of(sector)
        info = LENS.get(lens, {"name": (sector or "General").title(), "drivers": [
            "Company results and the wider market drive this stock more than any one outside factor."]})
        m = macro(state, today)
        perf, resl = sector_now(sym, sector, df, res, sectors)
        return {"lens": lens, "name": info["name"], "sector": sector, "drivers": info["drivers"],
                "now": now_lines(lens, m), "tested": tested(lens, sector, m), "perf": perf, "results": resl, "macro": m}
    except Exception:  # noqa: BLE001
        log.exception("sector view for %s failed", sym)
        return {"lens": "general", "name": sector or "", "drivers": [], "now": [], "tested": [], "perf": "", "results": ""}


def lines(v: dict, n: int = 6) -> list[str]:
    """The most useful lines in order: today's driver readings, the sector right now, the tested fact."""
    out = list(v.get("now") or [])[:3]
    out += [x for x in (v.get("perf"), v.get("results")) if x]
    out += list(v.get("tested") or [])[:1]
    return out[:n]
